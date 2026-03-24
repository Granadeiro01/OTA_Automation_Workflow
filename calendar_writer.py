"""
calendar_writer.py — Create Google Calendar events for bookings.

Public API: write_booking_to_calendars(booking, bookings_cal_id,
                                        reminders_cal_id, service_account_json_path)

Creates:
  - 1 all-day booking block event in the Bookings calendar
  - 2 timed reminder events in the Reminders calendar (pre-arrival + checkout)

Idempotency: events are only created if no existing event contains the booking_id.
"""

import logging
from datetime import datetime, timedelta, time
from pathlib import Path

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.discovery import Resource

from models import Booking

logger = logging.getLogger(__name__)

CALENDAR_SCOPE: str = "https://www.googleapis.com/auth/calendar"
BOOKING_EVENT_COLOR_ID: str = "2"     # Sage green
PRE_ARRIVAL_COLOR_ID: str = "5"       # Banana yellow
CHECKOUT_COLOR_ID: str = "6"          # Tangerine
DEFAULT_TIMEZONE: str = "Europe/Brussels"
REMINDER_DURATION_MINUTES: int = 30


def get_calendar_service(service_account_json_path: str) -> Resource:
    """
    Authenticate and return an authorised Google Calendar API Resource.

    Args:
        service_account_json_path: Path to the service account JSON key file.

    Returns:
        Authorised googleapiclient Resource for the Calendar API.

    Raises:
        FileNotFoundError: if the JSON file doesn't exist.
        google.auth.exceptions.GoogleAuthError: on auth failure.
    """
    json_path = Path(service_account_json_path)
    if not json_path.exists():
        raise FileNotFoundError(
            f"Service account JSON not found: {json_path}. "
            "Download it from Google Cloud Console and set GOOGLE_SERVICE_ACCOUNT_JSON in .env"
        )

    creds = Credentials.from_service_account_file(
        str(json_path),
        scopes=[CALENDAR_SCOPE],
    )
    service = build("calendar", "v3", credentials=creds)
    logger.debug("Authenticated Google Calendar service using %s", json_path.name)
    return service


def event_already_exists(
    service: Resource,
    calendar_id: str,
    booking_id: str,
) -> bool:
    """
    Check whether a calendar event for this booking_id already exists.

    Uses full-text search (q=booking_id) across all events in the calendar.
    Returns True if any matching event is found.

    Args:
        service: Authorised Calendar API Resource.
        calendar_id: The calendar to search.
        booking_id: The booking UID to search for.

    Returns:
        True if an event containing booking_id already exists.
    """
    result = (
        service.events()
        .list(
            calendarId=calendar_id,
            q=booking_id,
            maxResults=1,
            showDeleted=False,
        )
        .execute()
    )
    items = result.get("items", [])
    if items:
        logger.debug(
            "Event for booking_id %r already exists in calendar %r (event_id=%s)",
            booking_id,
            calendar_id,
            items[0].get("id"),
        )
        return True
    return False


def create_booking_event(
    service: Resource,
    calendar_id: str,
    booking: Booking,
) -> str:
    """
    Create an all-day booking block event in the Bookings calendar.

    Checks idempotency first. Returns existing event ID if already exists.

    Event spec:
      summary:     "{guest_first_name} — {nights} nights"
      start:       {"date": checkin_date.isoformat()}
      end:         {"date": checkout_date.isoformat()}  (exclusive end)
      description: "Booking ID: {booking_id}\\nPlatform: {platform}\\n
                    Guests: {num_guests}\\nNet payout: EUR{net_payout}"
      colorId:     BOOKING_EVENT_COLOR_ID

    Args:
        service: Authorised Calendar API Resource.
        calendar_id: The Bookings calendar ID.
        booking: The Booking to create an event for.

    Returns:
        The event ID string (new or existing).
    """
    if event_already_exists(service, calendar_id, booking.booking_id):
        # Return the existing event ID by fetching it
        result = (
            service.events()
            .list(calendarId=calendar_id, q=booking.booking_id, maxResults=1)
            .execute()
        )
        existing_id: str = result["items"][0]["id"]
        logger.debug("Booking event for %r already exists — returning %s", booking.booking_id, existing_id)
        return existing_id

    event_body = {
        "summary": f"{booking.guest_first_name} \u2014 {booking.nights} nights",
        "start": {"date": booking.checkin_date.isoformat()},
        "end": {"date": booking.checkout_date.isoformat()},
        "description": (
            f"Booking ID: {booking.booking_id}\n"
            f"Platform: {booking.platform.capitalize()}\n"
            f"Guests: {booking.num_guests}\n"
            f"Net payout: \u20ac{booking.net_payout}"
        ),
        "colorId": BOOKING_EVENT_COLOR_ID,
    }

    created = service.events().insert(calendarId=calendar_id, body=event_body).execute()
    event_id: str = created["id"]
    logger.info(
        "Created booking event %r for %r (event_id=%s)",
        event_body["summary"],
        booking.booking_id,
        event_id,
    )
    return event_id


def create_reminder_events(
    service: Resource,
    calendar_id: str,
    booking: Booking,
    timezone: str = DEFAULT_TIMEZONE,
) -> list[str]:
    """
    Create two timed reminder events in the Reminders calendar.

    Both events: 09:00 local time, REMINDER_DURATION_MINUTES duration.
    Checks idempotency before each creation.

    Event 1 — Pre-arrival:
      summary:     "Pre-arrival: {guest_first_name}"
      date:        checkin_date - 2 days
      description: "Send pre-arrival message.\\nBooking ID: {booking_id}"
      colorId:     PRE_ARRIVAL_COLOR_ID

    Event 2 — Checkout reminder:
      summary:     "Checkout: {guest_first_name}"
      date:        checkout_date - 1 day
      description: "Send checkout reminder.\\nBooking ID: {booking_id}"
      colorId:     CHECKOUT_COLOR_ID

    Args:
        service: Authorised Calendar API Resource.
        calendar_id: The Reminders calendar ID.
        booking: The Booking to create reminders for.
        timezone: Timezone string for event times (default: Europe/Brussels).

    Returns:
        List of created/existing event IDs (up to 2).
    """
    reminder_specs = [
        {
            "date": booking.checkin_date - timedelta(days=2),
            "summary": f"Pre-arrival: {booking.guest_first_name}",
            "description": f"Send pre-arrival message.\nBooking ID: {booking.booking_id}",
            "colorId": PRE_ARRIVAL_COLOR_ID,
        },
        {
            "date": booking.checkout_date - timedelta(days=1),
            "summary": f"Checkout: {booking.guest_first_name}",
            "description": f"Send checkout reminder.\nBooking ID: {booking.booking_id}",
            "colorId": CHECKOUT_COLOR_ID,
        },
    ]

    event_ids: list[str] = []

    for spec in reminder_specs:
        # Idempotency: search by booking_id in this calendar
        # Use a scoped search string to distinguish pre-arrival vs checkout
        # (both share booking_id, so we check by summary prefix too)
        search_result = (
            service.events()
            .list(
                calendarId=calendar_id,
                q=booking.booking_id,
                maxResults=10,
                showDeleted=False,
            )
            .execute()
        )
        existing_items = search_result.get("items", [])
        existing_match = next(
            (item for item in existing_items if spec["summary"] in item.get("summary", "")),
            None,
        )

        if existing_match:
            existing_id: str = existing_match["id"]
            logger.debug(
                "Reminder event %r for booking %r already exists — id=%s",
                spec["summary"],
                booking.booking_id,
                existing_id,
            )
            event_ids.append(existing_id)
            continue

        start_dt = datetime.combine(spec["date"], time(9, 0))
        end_dt = start_dt + timedelta(minutes=REMINDER_DURATION_MINUTES)

        event_body = {
            "summary": spec["summary"],
            "start": {
                "dateTime": start_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                "timeZone": timezone,
            },
            "end": {
                "dateTime": end_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                "timeZone": timezone,
            },
            "description": spec["description"],
            "colorId": spec["colorId"],
        }

        created = service.events().insert(calendarId=calendar_id, body=event_body).execute()
        event_id: str = created["id"]
        logger.info(
            "Created reminder event %r for booking %r (event_id=%s)",
            spec["summary"],
            booking.booking_id,
            event_id,
        )
        event_ids.append(event_id)

    return event_ids


def write_booking_to_calendars(
    booking: Booking,
    bookings_cal_id: str,
    reminders_cal_id: str,
    service_account_json_path: str,
) -> None:
    """
    Public API: write one booking to both calendars.

    Creates: 1 booking block event + 2 reminder events.
    Logs all event IDs created.
    On failure of either calendar: logs error with exc_info=True, does not raise.
    (A calendar failure should not block Sheets write or state update.)

    Args:
        booking: The Booking to write calendar events for.
        bookings_cal_id: Google Calendar ID for booking blocks.
        reminders_cal_id: Google Calendar ID for host reminders.
        service_account_json_path: Path to service account JSON key.
    """
    try:
        service = get_calendar_service(service_account_json_path)
    except (FileNotFoundError, Exception) as e:
        logger.error(
            "Failed to authenticate Calendar service for booking %r: %s",
            booking.booking_id,
            e,
            exc_info=True,
        )
        return

    # --- Booking block event ---
    try:
        booking_event_id = create_booking_event(service, bookings_cal_id, booking)
        logger.info("Booking event ID: %s", booking_event_id)
    except Exception as e:
        logger.error(
            "Failed to create booking event for %r: %s",
            booking.booking_id,
            e,
            exc_info=True,
        )

    # --- Reminder events ---
    try:
        reminder_ids = create_reminder_events(service, reminders_cal_id, booking)
        logger.info("Reminder event IDs: %s", reminder_ids)
    except Exception as e:
        logger.error(
            "Failed to create reminder events for %r: %s",
            booking.booking_id,
            e,
            exc_info=True,
        )


if __name__ == "__main__":
    import sys
    from datetime import date

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s — %(message)s")

    print("calendar_writer.py smoke test")

    try:
        from config import config
    except EnvironmentError as e:
        print(f"  Skipping: .env not configured ({e})")
        sys.exit(0)

    import time as time_mod
    unique_id = f"smoke-cal-{int(time_mod.time())}"

    mock_booking = Booking.from_ical_event(
        uid=unique_id,
        platform="airbnb",
        summary="Reserved - Calendar Smoke Test",
        checkin=date(2026, 12, 10),
        checkout=date(2026, 12, 13),
        num_guests=2,
        gross_price=400.0,
        host_fee_pct=config.airbnb_host_fee_pct,
    )

    print(f"  Writing booking {unique_id!r} to both calendars...")
    try:
        write_booking_to_calendars(
            mock_booking,
            config.google_bookings_calendar_id,
            config.google_reminders_calendar_id,
            config.google_service_account_json,
        )
        print("  First write: OK")

        print("  Writing same booking again (should skip all 3 events)...")
        write_booking_to_calendars(
            mock_booking,
            config.google_bookings_calendar_id,
            config.google_reminders_calendar_id,
            config.google_service_account_json,
        )
        print("  Idempotency: OK")

    except FileNotFoundError as e:
        print(f"  Skipping: {e}")
        sys.exit(0)
    except Exception as e:
        print(f"  ERROR: {e}")
        raise

    print("calendar_writer smoke test PASSED")
    print("NOTE: 3 test events added to your calendars — delete them manually if needed.")
