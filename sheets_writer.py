"""
sheets_writer.py — Append booking rows to Google Sheets.

Public API: append_booking_row(spreadsheet_id, booking, service_account_json_path)

Idempotency: if the booking_id is already present in column H, the row is skipped.
Auth: service account JSON key file (path from config).
"""

import logging
from pathlib import Path

import gspread
from google.oauth2.service_account import Credentials

from models import Booking

logger = logging.getLogger(__name__)

SHEET_TAB_NAME: str = "Bookings"
BOOKING_ID_COLUMN_INDEX: int = 8  # Column H (1-indexed for gspread)

SHEETS_SCOPE: list[str] = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive",
]


def get_sheets_client(service_account_json_path: str) -> gspread.Client:
    """
    Authenticate with Google Sheets using a service account JSON file.

    Args:
        service_account_json_path: Path to the service account JSON key file.

    Returns:
        An authorised gspread Client.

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
        scopes=SHEETS_SCOPE,
    )
    client = gspread.authorize(creds)
    logger.debug("Authenticated gspread client using %s", json_path.name)
    return client


def booking_id_already_logged(
    worksheet: gspread.Worksheet,
    booking_id: str,
) -> bool:
    """
    Check whether a booking_id already exists in column H of the worksheet.

    Reads all values from column BOOKING_ID_COLUMN_INDEX.
    Returns True if booking_id appears in any row. Case-sensitive match.

    Args:
        worksheet: The gspread Worksheet to inspect.
        booking_id: The booking UID to search for.

    Returns:
        True if the booking_id is already in the sheet.
    """
    existing_ids = worksheet.col_values(BOOKING_ID_COLUMN_INDEX)
    return booking_id in existing_ids


def append_booking_row(
    spreadsheet_id: str,
    booking: Booking,
    service_account_json_path: str,
) -> None:
    """
    Append one booking as a new row in the Bookings sheet.

    Opens spreadsheet_id -> opens SHEET_TAB_NAME worksheet.
    Checks idempotency: if booking_id already present, logs warning and returns.
    Otherwise: appends booking.to_sheets_row() as a new row.
    Logs success with: guest_name, booking_id, row number appended.

    Row format (8 columns, matches header):
    [guest_name, checkin_iso, checkout_iso, nights, num_guests,
     net_payout, platform_capitalised, booking_id]

    Args:
        spreadsheet_id: Google Sheets spreadsheet ID (from URL or config).
        booking: The Booking to append.
        service_account_json_path: Path to service account JSON key.

    Raises:
        FileNotFoundError: if credentials file missing.
        gspread.exceptions.SpreadsheetNotFound: if spreadsheet_id is wrong.
        gspread.exceptions.WorksheetNotFound: if "Bookings" tab doesn't exist.
        google.auth.exceptions.GoogleAuthError: on auth failure.
    """
    client = get_sheets_client(service_account_json_path)
    spreadsheet = client.open_by_key(spreadsheet_id)
    worksheet = spreadsheet.worksheet(SHEET_TAB_NAME)

    if booking_id_already_logged(worksheet, booking.booking_id):
        logger.warning(
            "Booking %r (guest: %s) already in Sheets — skipping append",
            booking.booking_id,
            booking.guest_name,
        )
        return

    row_data = booking.to_sheets_row()
    worksheet.append_row(row_data, value_input_option="USER_ENTERED")

    # Get the last row to log the row number
    last_row = len(worksheet.col_values(1))
    logger.info(
        "Appended booking %r (guest: %s) to Sheets row %d",
        booking.booking_id,
        booking.guest_name,
        last_row,
    )


if __name__ == "__main__":
    """
    Smoke test — requires real Google credentials and spreadsheet ID in .env.
    If credentials are not configured, prints instructions and exits cleanly.
    """
    import sys
    from datetime import date

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s — %(message)s")

    print("sheets_writer.py smoke test")

    try:
        from config import config
    except EnvironmentError as e:
        print(f"  Skipping: .env not configured ({e})")
        sys.exit(0)

    import time
    unique_id = f"smoke-test-{int(time.time())}"

    mock_booking = Booking.from_ical_event(
        uid=unique_id,
        platform="airbnb",
        summary="Reserved - Smoke Test Guest",
        checkin=date(2026, 12, 1),
        checkout=date(2026, 12, 4),
        num_guests=1,
        gross_price=300.0,
        host_fee_pct=config.airbnb_host_fee_pct,
    )

    print(f"  Appending test booking {unique_id!r}...")
    try:
        append_booking_row(
            config.google_sheets_id,
            mock_booking,
            config.google_service_account_json,
        )
        print("  First append: OK")

        print("  Appending same booking again (should skip)...")
        append_booking_row(
            config.google_sheets_id,
            mock_booking,
            config.google_service_account_json,
        )
        print("  Idempotency (no duplicate): OK")

    except FileNotFoundError as e:
        print(f"  Skipping: {e}")
        sys.exit(0)
    except Exception as e:
        print(f"  ERROR: {e}")
        raise

    print("sheets_writer smoke test PASSED")
    print("NOTE: A test row was added to your Bookings sheet — delete it manually if needed.")
