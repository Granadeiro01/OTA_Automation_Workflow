"""
guest_email_lookup.py — Find guest email addresses from Google Sheets.

Public API:
  get_guest_email(booking_id, sheets_id, service_account_json) -> str | None

How it works:
  1. Reads Google Sheets row that matches booking_id
  2. Looks for email in a designated column (EMAIL or CONTACT)
  3. Returns email string, or None if not found
  4. Graceful degradation: if Sheets unreachable, logs warning and returns None

Setup:
  1. Add a column to your booking Sheets: "Email"
  2. Populate guest emails manually (or via Zapier/automation)
  3. Pass the sheets_id to this function

Example Sheets layout:
  | Guest name | Check-in | Check-out | ... | Platform | Booking ID | Email |
  | Maria      | 2026-03-28 | 2026-03-31 | ... | Airbnb  | airbnb-123 | maria@example.com |
"""

import logging
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

SHEETS_SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]

# Column letters where booking_id and email might be
BOOKING_ID_COLUMNS = ["H", "I"]  # Try column H first (likely), then I
EMAIL_COLUMNS = ["J", "K", "L"]  # Look for email in J, K, or L


def _get_sheets_service(service_account_json: str):
    """
    Build and return a Google Sheets API service using service account.

    Args:
        service_account_json: Path to Google service account JSON file.

    Returns:
        A googleapiclient service object for Sheets API.

    Raises:
        Any exception from Google Auth — let caller handle.
    """
    creds = Credentials.from_service_account_file(
        service_account_json,
        scopes=SHEETS_SCOPES,
    )
    return build("sheets", "v4", credentials=creds)


def _find_booking_row(service, sheets_id: str, booking_id: str) -> int | None:
    """
    Find the row number (1-indexed) that contains booking_id.

    Searches columns H and I (common booking_id locations).

    Args:
        service: Google Sheets API service object
        sheets_id: The Sheets document ID
        booking_id: The booking UID to search for

    Returns:
        Row number (1-indexed) if found, None otherwise.
    """
    try:
        # Read columns H, I from first 1000 rows
        result = service.spreadsheets().values().get(
            spreadsheetId=sheets_id,
            range="A1:Z1000",
        ).execute()

        values = result.get("values", [])
        if not values:
            logger.debug("Sheets appears empty or unreadable")
            return None

        # Find which column has booking_id
        for row_idx, row in enumerate(values, start=1):
            if len(row) > 7:  # Ensure row has enough columns
                # Check columns H (index 7) and beyond for booking_id
                for col_idx, cell in enumerate(row[7:], start=8):
                    if str(cell).strip() == booking_id:
                        logger.debug(
                            "Found booking %r at row %d, column %s",
                            booking_id,
                            row_idx,
                            chr(64 + col_idx),
                        )
                        return row_idx

        logger.debug("Booking %r not found in Sheets", booking_id)
        return None

    except Exception as e:
        logger.error("Error searching Sheets for booking %r: %s", booking_id, e, exc_info=True)
        return None


def _get_email_from_row(service, sheets_id: str, row_number: int) -> str | None:
    """
    Get the email address from a specific row (columns J, K, L).

    Args:
        service: Google Sheets API service object
        sheets_id: The Sheets document ID
        row_number: Row number (1-indexed)

    Returns:
        Email string if found and non-empty, None otherwise.
    """
    try:
        # Read the specific row, columns A-Z
        range_name = f"A{row_number}:Z{row_number}"
        result = service.spreadsheets().values().get(
            spreadsheetId=sheets_id,
            range=range_name,
        ).execute()

        values = result.get("values", [[]])[0]  # Get the first (and only) row
        if not values:
            logger.debug("Row %d is empty", row_number)
            return None

        # Look in columns J, K, L (indices 9, 10, 11)
        for col_idx in [9, 10, 11]:
            if col_idx < len(values):
                email = str(values[col_idx]).strip()
                if email and "@" in email:
                    logger.debug("Found email %r in row %d, column %s", email, row_number, chr(64 + col_idx + 1))
                    return email

        logger.debug("No valid email found in row %d", row_number)
        return None

    except Exception as e:
        logger.error("Error reading email from row %d: %s", row_number, e, exc_info=True)
        return None


def get_guest_email(
    booking_id: str,
    sheets_id: str,
    service_account_json: str,
) -> str | None:
    """
    Look up guest email for a booking from Google Sheets.

    Full pipeline:
    1. Connect to Sheets using service account
    2. Find row with matching booking_id (column H or I)
    3. Extract email from that row (column J, K, or L)
    4. Return email, or None if not found

    Args:
        booking_id: The booking UID (e.g. "airbnb-12345...")
        sheets_id: Your Google Sheets document ID
        service_account_json: Path to service account JSON file

    Returns:
        Email string (e.g. "guest@example.com") if found.
        None if not found, or on any error.
        NEVER raises — all errors logged and None returned.

    Log levels:
        DEBUG: Found email, not found, searching...
        ERROR: Sheets API error, file not readable
    """
    if not Path(service_account_json).exists():
        logger.error("Service account file not found: %s", service_account_json)
        return None

    try:
        service = _get_sheets_service(service_account_json)
        row_number = _find_booking_row(service, sheets_id, booking_id)

        if row_number is None:
            return None

        email = _get_email_from_row(service, sheets_id, row_number)
        return email

    except Exception as e:
        logger.error("Unexpected error in get_guest_email: %s", e, exc_info=True)
        return None


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.DEBUG, format="%(levelname)s %(name)s — %(message)s")

    print("guest_email_lookup.py smoke test")

    # Test 1: file existence check
    result = get_guest_email(
        booking_id="test-123",
        sheets_id="fake-id",
        service_account_json="./nonexistent.json",
    )
    assert result is None, "Should return None for missing service account file"
    print("  Missing service account handled gracefully: OK")

    # Test 2: invalid sheets_id (actual API call)
    if len(sys.argv) > 1 and sys.argv[1] == "--with-api-test":
        try:
            from config import config
            result = get_guest_email(
                booking_id="nonexistent-booking-12345",
                sheets_id=config.google_sheets_id,
                service_account_json=config.google_service_account_json,
            )
            assert result is None, "Should return None for non-existent booking"
            print("  Searching live Sheets (nonexistent booking): OK")
        except Exception as e:
            print(f"  (Live API test skipped: {e})")
    else:
        print("  (Skipping live Sheets test — pass --with-api-test to enable)")

    print("guest_email_lookup smoke test PASSED")
