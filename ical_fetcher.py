"""
ical_fetcher.py — Fetch one iCal URL and return a list of Booking objects.

Public API: fetch_bookings_from_platform(url, platform, host_fee_pct)
"""

import logging
import re
from datetime import date, datetime, timezone

import requests
from icalendar import Calendar

from models import Booking

logger = logging.getLogger(__name__)

ICAL_FETCH_TIMEOUT_SECONDS: int = 10
CONFIRMED_STATUS: str = "CONFIRMED"
PAST_CUTOFF_DAYS: int = 1  # skip events that ended more than N days ago

# Airbnb uses these SUMMARY values for manual blocks / unavailability — not real bookings
BLOCKED_DATE_SUMMARIES: frozenset[str] = frozenset({
    "Not available",
    "Airbnb (Not available)",
    "Blocked",
    "Owner Block",
    "Unavailable",
})

# Regex patterns for DESCRIPTION field extraction
_GUESTS_PATTERN: re.Pattern = re.compile(r"Guests?:\s*(\d+)", re.IGNORECASE)
_PRICE_PATTERN: re.Pattern = re.compile(r"Total:\s*[€$£]?\s*([\d,]+\.?\d*)", re.IGNORECASE)


def fetch_ical_text(url: str, timeout_seconds: int = ICAL_FETCH_TIMEOUT_SECONDS) -> str:
    """
    HTTP GET the iCal URL and return the raw .ics text.

    Logs the URL (truncated to 60 chars) and HTTP status code.

    Raises:
        requests.HTTPError: on non-2xx responses.
        requests.Timeout: if no response within timeout_seconds.
        (other requests exceptions propagate as-is — caller decides)
    """
    truncated_url = url[:60] + ("..." if len(url) > 60 else "")
    logger.debug("Fetching iCal from %s", truncated_url)

    response = requests.get(url, timeout=timeout_seconds)
    logger.info("iCal fetch %s — HTTP %d", truncated_url, response.status_code)
    response.raise_for_status()

    return response.text


def _parse_num_guests_from_description(description: str) -> int:
    """
    Attempt to extract number of guests from iCal DESCRIPTION field.

    Airbnb format includes lines like "Guests: 2".
    Returns 1 if not found or unparseable. Never raises.
    """
    if not description:
        return 1
    match = _GUESTS_PATTERN.search(description)
    if match:
        try:
            return int(match.group(1))
        except ValueError:
            pass
    return 1


def _parse_gross_price_from_description(description: str) -> float:
    """
    Attempt to extract gross price from iCal DESCRIPTION field.

    Airbnb format includes lines like "Total: $240.00" or "Total: €240.00".
    Returns 0.0 if not found or unparseable. Never raises.
    """
    if not description:
        return 0.0
    match = _PRICE_PATTERN.search(description)
    if match:
        try:
            return float(match.group(1).replace(",", ""))
        except ValueError:
            pass
    return 0.0


def _to_date(dt_value) -> date | None:
    """
    Coerce an icalendar DTSTART/DTEND value to a plain date.

    Handles: date objects, datetime objects (strips tzinfo), vDate, vDatetime.
    Returns None if conversion fails.
    """
    if dt_value is None:
        return None

    # icalendar returns vDate or vDatetime — both have .dt attribute
    actual = getattr(dt_value, "dt", dt_value)

    if isinstance(actual, datetime):
        return actual.date()
    if isinstance(actual, date):
        return actual

    logger.warning("Unrecognised DTSTART/DTEND type: %r (%s)", actual, type(actual).__name__)
    return None


def parse_ical_to_bookings(
    ical_text: str,
    platform: str,
    host_fee_pct: float,
) -> list[Booking]:
    """
    Parse raw .ics text and return a list of Booking objects.

    Iterates VEVENT components only. Skips:
    - Events where STATUS != "CONFIRMED"
    - Events where DTEND is more than PAST_CUTOFF_DAYS days in the past
    - Events with missing UID, DTSTART, or DTEND

    Extracts: UID → booking_id, SUMMARY → name, DTSTART → checkin,
    DTEND → checkout, DESCRIPTION → num_guests + gross_price (best-effort).

    Logs count of events found and count skipped.
    """
    today = date.today()
    cutoff = today  # events ending before today - PAST_CUTOFF_DAYS are skipped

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

        # --- Extract UID ---
        uid = str(component.get("UID", "")).strip()
        if not uid:
            logger.warning("VEVENT missing UID — skipping (raw: %r)", str(component.get("SUMMARY", "")))
            skipped += 1
            continue

        # --- Extract dates ---
        checkin = _to_date(component.get("DTSTART"))
        checkout = _to_date(component.get("DTEND"))

        if checkin is None or checkout is None:
            logger.warning("VEVENT uid=%r missing DTSTART or DTEND — skipping", uid)
            skipped += 1
            continue

        # --- Skip events too far in the past ---
        if checkout < cutoff:
            logger.debug("VEVENT uid=%r ended %s (before cutoff %s) — skipping", uid, checkout, cutoff)
            skipped += 1
            continue

        # --- Check STATUS ---
        status = str(component.get("STATUS", "")).strip().upper()
        if status and status != CONFIRMED_STATUS:
            logger.debug("VEVENT uid=%r status=%r (not CONFIRMED) — skipping", uid, status)
            skipped += 1
            continue

        # --- Extract optional fields ---
        summary = str(component.get("SUMMARY", "")).strip()

        # --- Skip blocked / unavailable dates (not real bookings) ---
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
            logger.warning(
                "Skipping VEVENT uid=%r (invalid dates): %s — raw_summary=%r",
                uid,
                e,
                summary,
            )
            skipped += 1

    logger.info(
        "Platform %r: %d VEVENTs found, %d skipped, %d bookings parsed",
        platform,
        total_events,
        skipped,
        len(bookings),
    )
    return bookings


def fetch_bookings_from_platform(
    url: str,
    platform: str,
    host_fee_pct: float,
) -> list[Booking]:
    """
    Public API: fetch + parse bookings for one platform.

    Composes fetch_ical_text() and parse_ical_to_bookings().
    On ANY exception: logs the error (with exc_info=True) and returns [].
    The caller (booking_detector) must never crash due to one platform failing.

    Args:
        url: The iCal feed URL.
        platform: "airbnb" or "vrbo".
        host_fee_pct: Host service fee fraction e.g. 0.03.

    Returns:
        List of Booking objects (empty list on any failure).
    """
    try:
        ical_text = fetch_ical_text(url)
        return parse_ical_to_bookings(ical_text, platform, host_fee_pct)
    except Exception as e:
        logger.error(
            "Failed to fetch/parse bookings for platform %r: %s",
            platform,
            e,
            exc_info=True,
        )
        return []


if __name__ == "__main__":
    """
    Smoke test: parse a synthetic .ics payload covering all edge cases,
    then (optionally) fetch real iCal URL if .env is present.
    """
    import sys
    import textwrap

    logging.basicConfig(level=logging.DEBUG, format="%(levelname)s %(name)s — %(message)s")

    print("ical_fetcher.py smoke test")

    # --- Synthetic iCal payload ---
    SYNTHETIC_ICS = textwrap.dedent("""\
        BEGIN:VCALENDAR
        VERSION:2.0
        PRODID:-//Test//Test//EN
        BEGIN:VEVENT
        UID:airbnb-confirmed-001
        SUMMARY:Reserved - Alice Wonderland
        DTSTART;VALUE=DATE:20261010
        DTEND;VALUE=DATE:20261013
        STATUS:CONFIRMED
        DESCRIPTION:Guests: 2\\nTotal: $300.00
        END:VEVENT
        BEGIN:VEVENT
        UID:airbnb-pending-002
        SUMMARY:Reserved - Bob Pending
        DTSTART;VALUE=DATE:20261015
        DTEND;VALUE=DATE:20261017
        STATUS:TENTATIVE
        END:VEVENT
        BEGIN:VEVENT
        UID:airbnb-past-003
        SUMMARY:Reserved - Charlie Past
        DTSTART;VALUE=DATE:20200101
        DTEND;VALUE=DATE:20200105
        STATUS:CONFIRMED
        END:VEVENT
        BEGIN:VEVENT
        SUMMARY:Reserved - NoUID Guest
        DTSTART;VALUE=DATE:20261020
        DTEND;VALUE=DATE:20261022
        STATUS:CONFIRMED
        END:VEVENT
        BEGIN:VEVENT
        UID:airbnb-no-dates-004
        SUMMARY:Reserved - NoDates Guest
        STATUS:CONFIRMED
        END:VEVENT
        END:VCALENDAR
    """)

    bookings = parse_ical_to_bookings(SYNTHETIC_ICS, platform="airbnb", host_fee_pct=0.03)

    # Expect exactly 1 booking (the CONFIRMED, non-past, has UID+dates one)
    assert len(bookings) == 1, f"Expected 1 booking, got {len(bookings)}: {bookings}"
    b = bookings[0]
    assert b.booking_id == "airbnb-confirmed-001", f"Wrong UID: {b.booking_id}"
    assert b.guest_name == "Alice Wonderland"
    assert b.num_guests == 2
    assert b.gross_price == 300.0
    assert b.net_payout == 291.0
    print(f"  Synthetic parse — 1 valid booking returned: {b}")
    print("  Skipped: TENTATIVE, past, no-UID, no-dates: OK")

    # --- Guest count parsing edge cases ---
    assert _parse_num_guests_from_description("Guests: 3") == 3
    assert _parse_num_guests_from_description("guests: 1") == 1  # case-insensitive
    assert _parse_num_guests_from_description("No count here") == 1
    assert _parse_num_guests_from_description("") == 1
    print("  _parse_num_guests_from_description: OK")

    # --- Price parsing edge cases ---
    assert _parse_gross_price_from_description("Total: $240.00") == 240.0
    assert _parse_gross_price_from_description("Total: €1,200.00") == 1200.0
    assert _parse_gross_price_from_description("Total: £75") == 75.0
    assert _parse_gross_price_from_description("No price here") == 0.0
    assert _parse_gross_price_from_description("") == 0.0
    print("  _parse_gross_price_from_description: OK")

    # --- Platform error handling: bad URL returns [] without raising ---
    result = fetch_bookings_from_platform("http://127.0.0.1:19999/nonexistent.ics", "airbnb", 0.03)
    assert result == [], f"Expected [] on bad URL, got {result}"
    print("  Bad URL returns [] without raising: OK")

    # --- Optionally test with real URLs from .env ---
    try:
        from config import config
        print(f"\n  Trying real Airbnb iCal URL: {config.airbnb_ical_url[:50]}...")
        real_bookings = fetch_bookings_from_platform(
            config.airbnb_ical_url, "airbnb", config.airbnb_host_fee_pct
        )
        print(f"  Real Airbnb feed: {len(real_bookings)} bookings")
        for b in real_bookings[:3]:
            print(f"    {b}")
    except EnvironmentError:
        print("  (Skipping real URL test — .env not configured)")

    print("ical_fetcher smoke test PASSED")
