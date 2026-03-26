"""
main.py — Entry point and orchestrator for the Airbnb Host Bot.

Starts APScheduler, runs an immediate poll cycle, then blocks while the
scheduler fires timed message jobs in the background.

Usage:
  python main.py            (local dev with .venv activated)
  Railway / systemd:        see Procfile and PLAN.md
"""

import logging
import sys
import time
from pathlib import Path

# ── Logging setup FIRST — before any other imports that log at module level ──
_file_handler = logging.FileHandler(
    Path(__file__).parent / "logs" / "bot.log",
    encoding="utf-8",
)
_stream_handler = logging.StreamHandler(sys.stdout)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[_file_handler, _stream_handler],
)

logger = logging.getLogger(__name__)

# ── Project imports (after logging is configured) ──
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from booking_detector import run_detection_cycle
from calendar_writer import write_booking_to_calendars
from message_renderer import build_template_context, render_message, render_all_messages
from models import Booking
from scheduler import get_scheduler, schedule_messages_for_booking
from sheets_writer import append_booking_row
from state_store import STATE_FILE, add_seen_id

STATE_FILE_PATH: Path = STATE_FILE


def dispatch_message(
    template_name: str,
    message_text: str,
    guest_email: str = None,
    smtp_config=None,
) -> None:
    """
    Dispatch a rendered message to the guest via email + log.

    If guest_email and SMTP credentials are available: sends via Gmail SMTP.
    Otherwise: logs the message (graceful degradation).

    Always logs the template name and first 80 chars as a preview.
    Never raises — a dispatch failure must not abort the booking pipeline.

    Args:
        template_name: The template that was rendered (e.g. "pre_arrival").
        message_text: The full rendered message string.
        guest_email: Guest's email address (optional).
        smtp_config: SmtpConfig with Gmail credentials (optional).
    """
    try:
        preview = message_text[:80].replace("\n", " ")
        logger.info(
            "DISPATCH [%s] preview: %s...",
            template_name,
            preview,
        )

        # Try to send via email if credentials available
        if guest_email and smtp_config:
            from email_sender import send_guest_email

            subject = _get_email_subject(template_name)
            success = send_guest_email(guest_email, subject, message_text, smtp_config)
            if success:
                logger.info("DISPATCH [%s] sent to %r via email", template_name, guest_email)
                return

        # Fallback: log the full message
        logger.info("DISPATCH [%s] full message:\n%s", template_name, message_text)

    except Exception as e:
        logger.error("dispatch_message failed for template %r: %s", template_name, e, exc_info=True)


def _get_email_subject(template_name: str) -> str:
    """Return appropriate email subject for each template type."""
    subjects = {
        "confirmation": "Your booking is confirmed! 🎉",
        "pre_arrival": "Everything you need to know before arrival",
        "checkout_reminder": "Checkout reminder for tomorrow",
        "review_request": "How was your stay with us?",
    }
    return subjects.get(template_name, "Message from your host")


def process_new_booking(
    booking: Booking,
    cfg,
    scheduler: BackgroundScheduler,
    state_path: Path = STATE_FILE_PATH,
) -> None:
    """
    Full pipeline for one newly-detected booking. Steps run in this order:

    1. Build template context (message_renderer.build_template_context)
    2. Look up guest email from Google Sheets
    3. Render + dispatch confirmation message immediately
    4. Append row to Google Sheets (sheets_writer.append_booking_row)
    5. Write events to Google Calendar (calendar_writer.write_booking_to_calendars)
    6. Schedule 3 delayed message jobs (scheduler.schedule_messages_for_booking)
    7. Mark booking as seen: state_store.add_seen_id — ALWAYS LAST

    Step 7 is intentionally last. If any earlier step raises, the booking is
    NOT marked as seen and will be retried on the next poll cycle.

    Steps 4 and 5 have their own error handling (they log and continue).
    Steps 1, 2, 3, 6 failures are logged and the exception is re-raised so
    step 7 is not reached.

    Args:
        booking: The new Booking to process.
        cfg: The loaded Config singleton.
        scheduler: The running BackgroundScheduler.
        state_path: Path to state.json.
    """
    logger.info("Processing new booking: %r", booking)

    # Step 1: Build template context
    try:
        context = build_template_context(booking, cfg)
    except Exception as e:
        logger.error("Failed to build template context for %r: %s", booking.booking_id, e, exc_info=True)
        raise

    # Step 2: Look up guest email from Sheets (non-fatal on failure)
    guest_email = None
    try:
        from guest_email_lookup import get_guest_email

        guest_email = get_guest_email(
            booking.booking_id,
            cfg.google_sheets_id,
            cfg.google_service_account_json,
        )
        if guest_email:
            logger.info("Found guest email for %r: %s", booking.booking_id, guest_email)
        else:
            logger.warning("No guest email found for %r — will log instead of sending", booking.booking_id)
    except Exception as e:
        logger.error("Email lookup failed for %r: %s", booking.booking_id, e, exc_info=True)
        # Continue — email lookup failure does not block the pipeline

    # Build SMTP config if credentials available
    smtp_config = None
    if cfg.gmail_smtp_address and cfg.gmail_smtp_app_password:
        from email_sender import SmtpConfig

        smtp_config = SmtpConfig(
            gmail_address=cfg.gmail_smtp_address,
            gmail_app_password=cfg.gmail_smtp_app_password,
        )

    # Step 3: Render + dispatch confirmation immediately
    try:
        confirmation = render_message("confirmation", context)
        dispatch_message("confirmation", confirmation, guest_email, smtp_config)
    except Exception as e:
        logger.error("Failed to render/dispatch confirmation for %r: %s", booking.booking_id, e, exc_info=True)
        raise

    # Step 4: Append to Google Sheets (non-fatal on failure)
    try:
        append_booking_row(
            cfg.google_sheets_id,
            booking,
            cfg.google_service_account_json,
        )
    except Exception as e:
        logger.error("Sheets write failed for %r: %s", booking.booking_id, e, exc_info=True)
        # Continue — Sheets failure does not block the rest of the pipeline

    # Step 5: Write Google Calendar events (non-fatal on failure)
    try:
        write_booking_to_calendars(
            booking,
            cfg.google_bookings_calendar_id,
            cfg.google_reminders_calendar_id,
            cfg.google_service_account_json,
        )
    except Exception as e:
        logger.error("Calendar write failed for %r: %s", booking.booking_id, e, exc_info=True)
        # Continue — Calendar failure does not block the rest of the pipeline

    # Step 6: Schedule delayed messages
    try:
        schedule_messages_for_booking(
            scheduler,
            booking,
            dispatch_message,
            render_message,
            context,
            cfg,
            guest_email,
            smtp_config,
        )
    except Exception as e:
        logger.error("Failed to schedule messages for %r: %s", booking.booking_id, e, exc_info=True)
        raise

    # Step 7: Mark as seen — ALWAYS LAST
    add_seen_id(booking.booking_id, state_path)
    logger.info("Booking %r fully processed.", booking.booking_id)


def run_poll_cycle(
    cfg,
    scheduler: BackgroundScheduler,
    state_path: Path = STATE_FILE_PATH,
) -> None:
    """
    One complete poll + process cycle.

    1. run_detection_cycle() -> list of new bookings
    2. For each new booking: process_new_booking()
    3. Log summary: "Poll complete — N new bookings processed."

    Never raises. All exceptions in process_new_booking are caught here,
    logged with exc_info=True, and the cycle continues with the next booking.

    Args:
        cfg: The loaded Config singleton.
        scheduler: The running BackgroundScheduler.
        state_path: Path to state.json.
    """
    try:
        new_bookings = run_detection_cycle(
            airbnb_url=cfg.airbnb_ical_url,
            vrbo_url=cfg.vrbo_ical_url,
            host_fee_pct=cfg.airbnb_host_fee_pct,
            state_path=state_path,
        )
    except Exception as e:
        logger.error("Detection cycle failed: %s", e, exc_info=True)
        return

    processed = 0
    for booking in new_bookings:
        try:
            process_new_booking(booking, cfg, scheduler, state_path)
            processed += 1
        except Exception as e:
            logger.critical(
                "Failed to process booking %r: %s — will retry on next poll",
                booking.booking_id,
                e,
                exc_info=True,
            )

    logger.info("Poll complete — %d new booking(s) processed.", processed)


def main() -> None:
    """
    Entry point. Starts the scheduler and poll loop.

    1. Log startup banner: Python version, config summary, poll interval, timezone
    2. Initialise scheduler via get_scheduler(), start it
    3. Schedule run_poll_cycle as IntervalTrigger every poll_interval_minutes
    4. Run one immediate poll cycle (don't wait for first interval)
    5. Block: keep process alive (scheduler runs in background threads)
    6. On KeyboardInterrupt: scheduler.shutdown(wait=False), log clean shutdown
    7. On any startup exception: log critical + traceback, sys.exit(1)
    """
    try:
        from config import config
    except EnvironmentError as e:
        logger.critical("Configuration error at startup: %s", e)
        sys.exit(1)

    try:
        logger.info("=" * 60)
        logger.info("Airbnb Host Bot starting")
        logger.info("Python %s", sys.version.split()[0])
        logger.info("Property: %s", config.property_name)
        logger.info("Poll interval: %d minutes", config.poll_interval_minutes)
        logger.info("Scheduler timezone: Europe/Brussels")
        logger.info("=" * 60)

        scheduler = get_scheduler()
        scheduler.start()

        scheduler.add_job(
            func=run_poll_cycle,
            trigger=IntervalTrigger(minutes=config.poll_interval_minutes),
            args=[config, scheduler],
            kwargs={"state_path": STATE_FILE_PATH},
            id="poll_cycle",
            replace_existing=True,
            name="iCal poll cycle",
        )
        logger.info(
            "Scheduled poll_cycle job: every %d minutes",
            config.poll_interval_minutes,
        )

        # Run one immediate poll without waiting for the first interval
        logger.info("Running immediate poll cycle on startup...")
        run_poll_cycle(config, scheduler)

        logger.info("Bot running. Press Ctrl+C to stop.")
        while True:
            time.sleep(60)

    except KeyboardInterrupt:
        logger.info("KeyboardInterrupt received — shutting down cleanly.")
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass
        logger.info("Bot stopped.")
        sys.exit(0)

    except Exception as e:
        logger.critical("Unhandled startup exception: %s", e, exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
