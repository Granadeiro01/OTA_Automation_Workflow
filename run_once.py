"""
run_once.py — Single poll cycle, then exit.

Designed to be called by Windows Task Scheduler (or any cron).
Detects new bookings, sends confirmation, writes to Sheets + Calendar,
schedules timed messages, then exits cleanly.

Usage:
  python run_once.py
"""

import logging
import sys
from pathlib import Path

# ── Logging ──────────────────────────────────────────────────────────────────
_log_path = Path(__file__).parent / "logs" / "bot.log"
_log_path.parent.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.FileHandler(_log_path, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

# ── Imports ───────────────────────────────────────────────────────────────────
from apscheduler.triggers.date import DateTrigger

from booking_detector import run_detection_cycle
from calendar_writer import write_booking_to_calendars
from message_renderer import build_template_context, render_message
from scheduler import get_scheduler, schedule_messages_for_booking
from sheets_writer import append_booking_row
from state_store import STATE_FILE, add_seen_id


def dispatch_message(template_name: str, message_text: str) -> None:
    """Log the rendered message. Replace with real send logic when ready."""
    preview = message_text[:80].replace("\n", " ")
    logger.info("DISPATCH [%s] preview: %s...", template_name, preview)
    logger.info("DISPATCH [%s] full message:\n%s", template_name, message_text)


def main() -> None:
    """Run one detection + processing cycle and exit."""
    try:
        from config import config
    except EnvironmentError as e:
        logger.critical("Configuration error: %s", e)
        sys.exit(1)

    logger.info("=" * 55)
    logger.info("run_once.py — weekly poll starting")
    logger.info("=" * 55)

    try:
        new_bookings = run_detection_cycle(
            airbnb_url=config.airbnb_ical_url,
            vrbo_url=config.vrbo_ical_url,
            host_fee_pct=config.airbnb_host_fee_pct,
            state_path=STATE_FILE,
        )
    except Exception as e:
        logger.critical("Detection cycle failed: %s", e, exc_info=True)
        sys.exit(1)

    if not new_bookings:
        logger.info("No new bookings detected. Exiting.")
        sys.exit(0)

    # Scheduler needed to persist timed message jobs even in run-once mode
    scheduler = get_scheduler()
    scheduler.start()

    processed = 0
    try:
        for booking in new_bookings:
            logger.info("Processing: %r", booking)
            try:
                context = build_template_context(booking, config)

                # Confirmation — fire immediately (log it)
                confirmation = render_message("confirmation", context)
                dispatch_message("confirmation", confirmation)

                # Google Sheets
                try:
                    append_booking_row(
                        config.google_sheets_id,
                        booking,
                        config.google_service_account_json,
                    )
                except Exception as e:
                    logger.error("Sheets write failed for %r: %s", booking.booking_id, e, exc_info=True)

                # Google Calendar
                try:
                    write_booking_to_calendars(
                        booking,
                        config.google_bookings_calendar_id,
                        config.google_reminders_calendar_id,
                        config.google_service_account_json,
                    )
                except Exception as e:
                    logger.error("Calendar write failed for %r: %s", booking.booking_id, e, exc_info=True)

                # Schedule timed messages (stored in SQLite, fired by next run)
                schedule_messages_for_booking(
                    scheduler,
                    booking,
                    dispatch_message,
                    render_message,
                    context,
                )

                # Mark seen — always last
                add_seen_id(booking.booking_id)
                logger.info("Booking %r fully processed.", booking.booking_id)
                processed += 1

            except Exception as e:
                logger.critical(
                    "Failed to process booking %r: %s — will retry next run",
                    booking.booking_id,
                    e,
                    exc_info=True,
                )
    finally:
        scheduler.shutdown(wait=False)

    logger.info("Done — %d new booking(s) processed.", processed)


if __name__ == "__main__":
    main()
