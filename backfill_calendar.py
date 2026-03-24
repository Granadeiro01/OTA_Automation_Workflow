"""
backfill_calendar.py — Write ALL historical bookings (including past ones) to Google Calendar.

Usage:
    python backfill_calendar.py [--dry-run]

Differences from the normal sync loop:
- Includes past bookings (no checkout-date cutoff).
- Does NOT send messages or write to Sheets.
- Safe to re-run — calendar_writer is idempotent (skips existing events).
- Marks every processed booking as seen in state_store.
"""

import argparse
import logging
import sys
from datetime import date

from icalendar import Calendar

from calendar_writer import write_booking_to_calendars
from config import config
from ical_fetcher import (
    BLOCKED_DATE_SUMMARIES,
    CONFIRMED_STATUS,
    _parse_gross_price_from_description,
    _parse_num_guests_from_description,
    _to_date,
    fetch_ical_text,
)
from models import Booking
from state_store import add_seen_id

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_all_bookings(ical_text: str, platform: str, host_fee_pct: float) -> list[Booking]:
    """
    Parse raw .ics text and return ALL valid bookings — including past ones.

    Identical to ical_fetcher.parse_ical_to_bookings except the past-date
    cutoff is removed so historical bookings are included.
    """
    bookings: list[Booking] = []
    total_events = 0
    skipped = 0

    try:
        cal = Calendar.from_ical(ical_text)
    except Exception as e:
        logger.error("Failed to parse iCal data for platform %r: %s", platform, e, exc_info=True)
        return []

    for component in cal.walk():
        if component.name != "VEVENT":
            continue

        total_events += 1

        uid = str(component.get("UID", "")).strip()
        if not uid:
            logger.warning("VEVENT missing UID — skipping")
            skipped += 1
            continue

        checkin = _to_date(component.get("DTSTART"))
        checkout = _to_date(component.get("DTEND"))

        if checkin is None or checkout is None:
            logger.warning("VEVENT uid=%r missing DTSTART or DTEND — skipping", uid)
            skipped += 1
            continue

        status = str(component.get("STATUS", "")).strip().upper()
        if status and status != CONFIRMED_STATUS:
            logger.debug("VEVENT uid=%r status=%r (not CONFIRMED) — skipping", uid, status)
            skipped += 1
            continue

        summary = str(component.get("SUMMARY", "")).strip()

        if summary in BLOCKED_DATE_SUMMARIES or summary.lower().startswith("not available"):
            logger.debug("VEVENT uid=%r summary=%r is a blocked date — skipping", uid, summary)
            skipped += 1
            continue

        description = str(component.get("DESCRIPTION", "")).strip()
        num_guests = _parse_num_guests_from_description(description)
        gross_price = _parse_gross_price_from_description(description)

        try:
            booking = Booking.from_ical_event(
                uid=uid,
                platform=platform,
                summary=summary,
                checkin=checkin,
                checkout=checkout,
                num_guests=num_guests,
                gross_price=gross_price,
                host_fee_pct=host_fee_pct,
            )
            bookings.append(booking)
        except ValueError as e:
            logger.warning("Skipping uid=%r (invalid dates): %s", uid, e)
            skipped += 1

    logger.info(
        "Platform %r: %d VEVENTs found, %d skipped, %d bookings to backfill",
        platform,
        total_events,
        skipped,
        len(bookings),
    )
    return bookings


def backfill(dry_run: bool = False) -> None:
    platforms = [
        ("airbnb", config.airbnb_ical_url, config.airbnb_host_fee_pct),
        ("vrbo", config.vrbo_ical_url, 0.0),
    ]

    total_written = 0
    total_skipped = 0

    for platform, url, host_fee_pct in platforms:
        logger.info("Fetching %s iCal feed...", platform)
        try:
            ical_text = fetch_ical_text(url)
        except Exception as e:
            logger.error("Failed to fetch %s iCal: %s", platform, e)
            continue

        bookings = parse_all_bookings(ical_text, platform, host_fee_pct)

        for booking in sorted(bookings, key=lambda b: b.checkin_date):
            tag = "[DRY-RUN] " if dry_run else ""
            logger.info(
                "%sBackfilling %s: %s %s→%s (€%s)",
                tag,
                platform,
                booking.guest_first_name,
                booking.checkin_date,
                booking.checkout_date,
                booking.net_payout,
            )
            if not dry_run:
                write_booking_to_calendars(
                    booking,
                    config.google_bookings_calendar_id,
                    config.google_reminders_calendar_id,
                    config.google_service_account_json,
                )
                add_seen_id(booking.booking_id)
            total_written += 1

    action = "Would write" if dry_run else "Wrote"
    logger.info("%s %d booking(s) to Google Calendar.", action, total_written)


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill all bookings to Google Calendar.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be written without making any API calls.",
    )
    args = parser.parse_args()

    if args.dry_run:
        logger.info("DRY-RUN mode — no changes will be made.")

    backfill(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
