"""
gmail_reply_sender.py — Find Airbnb/VRBO booking emails and reply with templates.

Public API:
  find_and_reply_to_booking_email(booking, message_type, rendered_text, gmail_creds) -> dict
  extract_airbnb_email_data(email_body) -> dict

This module:
1. Searches Gmail for Airbnb/VRBO booking confirmation emails
2. Matches them to iCal bookings by guest name + check-in date
3. Extracts guest data from email body
4. Replies to the email with templated messages
5. Returns Message-ID for future replies in same thread
"""

import logging
import re
from datetime import datetime, date
from typing import Optional
from base64 import urlsafe_b64decode

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import base64

from models import Booking

logger = logging.getLogger(__name__)

GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]  # Need modify to send replies


# ─────────────────────────────────────────────────────────────────────────────
# EMAIL DATA EXTRACTION (Regex patterns for Airbnb/VRBO emails)
# ─────────────────────────────────────────────────────────────────────────────

def extract_airbnb_email_data(email_body: str) -> dict:
    """
    Extract guest information from Airbnb/VRBO booking confirmation email body.

    Extracts:
    - guest_full_name: "Inge Rid"
    - checkin_date_str: "Mon, Apr 6" or "Monday, April 6"
    - checkin_time: "3:00 PM"
    - checkout_date_str: "Fri, Apr 10" or "Friday, April 10"
    - checkout_time: "1:00 PM"

    Args:
        email_body: Raw email body text from Airbnb/VRBO

    Returns:
        Dict with extracted fields, or empty dict if extraction fails.
        Fields may be None if not found.
    """
    data = {
        "guest_full_name": None,
        "checkin_date_str": None,
        "checkin_time": None,
        "checkout_date_str": None,
        "checkout_time": None,
    }

    if not email_body:
        return data

    # ─── Extract guest full name ───
    # Pattern: "Inge Rid" (appears after "New booking confirmed! Inge arrives...")
    # Look for a line with a capitalized name (First Last format)
    name_pattern = r"^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s*\n"
    match = re.search(name_pattern, email_body, re.MULTILINE)
    if match:
        # Verify it's likely a real name (2 words with spaces, or 1 word)
        candidate = match.group(1).strip()
        if len(candidate) > 2 and len(candidate) < 100:
            data["guest_full_name"] = candidate
            logger.debug("Extracted guest name: %s", candidate)

    # Alternative: Extract from "New booking confirmed! X arrives Apr 6"
    if not data["guest_full_name"]:
        intro_pattern = r"New booking confirmed!\s+([A-Z][a-z]+)\s+arrives"
        match = re.search(intro_pattern, email_body)
        if match:
            data["guest_full_name"] = match.group(1)
            logger.debug("Extracted guest name from intro: %s", match.group(1))

    # ─── Extract check-in date and time ───
    # Pattern: "Check-in" followed by date line, then time line
    # "Check-in\nMon, Apr 6\n3:00 PM"
    checkin_pattern = r"Check-in\s*\n\s*([A-Za-z]{3},\s+[A-Za-z]{3}\s+\d{1,2})\s*\n\s*(\d{1,2}:\d{2}\s+(?:AM|PM))"
    match = re.search(checkin_pattern, email_body)
    if match:
        data["checkin_date_str"] = match.group(1).strip()
        data["checkin_time"] = match.group(2).strip()
        logger.debug("Extracted check-in: %s at %s", data["checkin_date_str"], data["checkin_time"])
    else:
        # Try alternative format without newline
        checkin_pattern_alt = r"Check-in[:\s]*([A-Za-z]{3},\s+[A-Za-z]{3}\s+\d{1,2})[^\d]*(\d{1,2}:\d{2}\s+(?:AM|PM))"
        match = re.search(checkin_pattern_alt, email_body, re.IGNORECASE)
        if match:
            data["checkin_date_str"] = match.group(1).strip()
            data["checkin_time"] = match.group(2).strip()

    # ─── Extract check-out date and time ───
    # Pattern: "Checkout\nFri, Apr 10\n1:00 PM"
    checkout_pattern = r"Checkout\s*\n\s*([A-Za-z]{3},\s+[A-Za-z]{3}\s+\d{1,2})\s*\n\s*(\d{1,2}:\d{2}\s+(?:AM|PM))"
    match = re.search(checkout_pattern, email_body)
    if match:
        data["checkout_date_str"] = match.group(1).strip()
        data["checkout_time"] = match.group(2).strip()
        logger.debug("Extracted check-out: %s at %s", data["checkout_date_str"], data["checkout_time"])
    else:
        # Try alternative format
        checkout_pattern_alt = r"Checkout[:\s]*([A-Za-z]{3},\s+[A-Za-z]{3}\s+\d{1,2})[^\d]*(\d{1,2}:\d{2}\s+(?:AM|PM))"
        match = re.search(checkout_pattern_alt, email_body, re.IGNORECASE)
        if match:
            data["checkout_date_str"] = match.group(1).strip()
            data["checkout_time"] = match.group(2).strip()

    return data


# ─────────────────────────────────────────────────────────────────────────────
# GMAIL SEARCH & REPLY
# ─────────────────────────────────────────────────────────────────────────────

def _get_gmail_credentials_for_replies(client_secret_path: str, token_path: str):
    """
    Load or create Gmail OAuth2 credentials with MODIFY scope (for replies).

    Similar to gmail_checker but with modify scope instead of readonly.
    """
    creds = None
    from pathlib import Path
    token_path_obj = Path(token_path) if token_path else None

    # Try to load cached token
    if token_path_obj and token_path_obj.exists():
        try:
            creds = Credentials.from_authorized_user_file(token_path, GMAIL_SCOPES)
            logger.debug("Loaded Gmail credentials from token file for replies: %s", token_path)
        except Exception as e:
            logger.warning("Failed to load Gmail token file: %s — will re-authenticate", e)
            creds = None

    # If token expired, refresh
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            logger.debug("Refreshed Gmail credentials for replies")
            if token_path_obj:
                token_path_obj.parent.mkdir(parents=True, exist_ok=True)
                creds.to_json(str(token_path_obj))
        except Exception as e:
            logger.error("Failed to refresh Gmail token: %s", e)
            creds = None

    # If no valid creds, run OAuth flow
    if not creds or not creds.valid:
        from pathlib import Path
        if not client_secret_path or not Path(client_secret_path).exists():
            raise Exception(
                f"Gmail not configured. Please set GMAIL_OAUTH_CLIENT_SECRET_JSON. "
                f"Expected: {client_secret_path or 'not set'}"
            )

        try:
            flow = InstalledAppFlow.from_client_secrets_file(client_secret_path, GMAIL_SCOPES)
            creds = flow.run_local_server(port=0)
            logger.info("Completed Gmail OAuth2 authentication for replies")

            if token_path_obj:
                token_path_obj.parent.mkdir(parents=True, exist_ok=True)
                creds.to_json(str(token_path_obj))
                logger.debug("Saved Gmail token to: %s", token_path)
        except Exception as e:
            raise Exception(f"Gmail OAuth2 flow failed: {e}") from e

    return creds


def _search_gmail_for_booking_email(service, booking: Booking) -> Optional[dict]:
    """
    Search Gmail for Airbnb/VRBO booking confirmation email matching booking.

    Matches by:
    - Sender: automated@airbnb.com or VRBO equivalent
    - Guest name: from booking.guest_name
    - Check-in date: from booking.checkin_date

    Returns:
        Dict with keys: message_id, from, subject, body
        Or None if not found.
    """
    # Build search query
    # Look for emails from Airbnb/VRBO with guest name
    query_parts = []

    if booking.platform == "airbnb":
        query_parts.append('from:automated@airbnb.com')
    elif booking.platform == "vrbo":
        query_parts.append('from:vrbo')
    else:
        logger.warning("Unknown platform %r, skipping email search", booking.platform)
        return None

    # Add guest name (first name at least)
    guest_first_name = booking.guest_first_name
    if guest_first_name:
        query_parts.append(f'"{guest_first_name}"')

    # Add check-in month/year
    checkin_month = booking.checkin_date.strftime("%B %Y")
    query_parts.append(f'"{checkin_month}"')

    query = " ".join(query_parts)
    logger.debug("Gmail search query: %s", query)

    try:
        result = service.users().messages().list(
            userId="me",
            q=query,
            maxResults=5,  # Get top 5, we'll match on details
        ).execute()

        messages = result.get("messages", [])
        if not messages:
            logger.debug("No emails found for booking %r (guest: %s)", booking.booking_id, guest_first_name)
            return None

        # Get full message details and find best match
        for msg in messages:
            msg_id = msg["id"]
            try:
                msg_data = service.users().messages().get(
                    userId="me",
                    id=msg_id,
                    format="full",
                ).execute()

                headers = {h["name"]: h["value"] for h in msg_data["payload"]["headers"]}
                subject = headers.get("Subject", "")
                sender = headers.get("From", "")

                # Get body
                body = ""
                if "parts" in msg_data["payload"]:
                    # Multipart
                    for part in msg_data["payload"]["parts"]:
                        if part["mimeType"] == "text/plain":
                            data = part["body"].get("data", "")
                            if data:
                                body = urlsafe_b64decode(data).decode("utf-8", errors="ignore")
                                break
                else:
                    # Simple message
                    data = msg_data["payload"]["body"].get("data", "")
                    if data:
                        body = urlsafe_b64decode(data).decode("utf-8", errors="ignore")

                # Verify match: guest name in subject, check-in date in body
                if guest_first_name.lower() in subject.lower():
                    if str(booking.checkin_date.day) in body:  # At least verify day is in email
                        logger.debug(
                            "Found matching email for booking %r: subject=%r",
                            booking.booking_id,
                            subject,
                        )
                        return {
                            "message_id": msg_id,
                            "from": sender,
                            "subject": subject,
                            "body": body,
                        }

            except Exception as e:
                logger.error("Error reading message %s: %s", msg_id, e)
                continue

        logger.debug("No matching email found for booking %r", booking.booking_id)
        return None

    except Exception as e:
        logger.error("Gmail search failed for booking %r: %s", booking.booking_id, e, exc_info=True)
        return None


def _send_reply_to_email(service, message_id: str, reply_text: str, from_address: str) -> Optional[str]:
    """
    Send a reply to an existing email message.

    Args:
        service: Gmail API service
        message_id: The ID of the email to reply to
        reply_text: The reply message body (plaintext)
        from_address: The from address (your Gmail address)

    Returns:
        The ID of the sent reply message, or None on failure.
    """
    try:
        # Get original message to extract thread ID and headers
        original_msg = service.users().messages().get(
            userId="me",
            id=message_id,
            format="full",
        ).execute()

        headers = {h["name"]: h["value"] for h in original_msg["payload"]["headers"]}
        subject = headers.get("Subject", "")
        message_id_header = headers.get("Message-ID", "")
        to_address = headers.get("From", "")

        # Build reply
        # Subject should be "Re: [original subject]"
        reply_subject = f"Re: {subject}" if not subject.startswith("Re:") else subject

        # Create reply message
        message = MIMEText(reply_text, "plain", "utf-8")
        message["to"] = to_address
        message["from"] = from_address
        message["subject"] = reply_subject
        message["In-Reply-To"] = message_id_header
        message["References"] = message_id_header

        # Send reply
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        send_message = {
            "raw": raw_message,
            "threadId": original_msg.get("threadId"),
        }

        result = service.users().messages().send(
            userId="me",
            body=send_message,
        ).execute()

        reply_msg_id = result["id"]
        logger.info(
            "Sent reply to message %s (thread %s): %s",
            message_id,
            original_msg.get("threadId"),
            reply_msg_id,
        )

        return reply_msg_id

    except Exception as e:
        logger.error("Failed to send reply to message %s: %s", message_id, e, exc_info=True)
        return None


# ─────────────────────────────────────────────────────────────────────────────
# PUBLIC API
# ─────────────────────────────────────────────────────────────────────────────

def find_and_reply_to_booking_email(
    booking: Booking,
    message_type: str,
    rendered_text: str,
    client_secret_path: str,
    token_path: str,
    from_address: str,
) -> dict:
    """
    Find Airbnb/VRBO booking email and reply with rendered template.

    Full pipeline:
    1. Get Gmail credentials
    2. Search for email matching booking (by guest name + check-in date)
    3. Extract data from email
    4. Send reply with rendered template
    5. Return result dict with status

    Args:
        booking: The Booking object (has guest_name, checkin_date, platform, etc.)
        message_type: "confirmation", "pre_arrival", "checkout_reminder", "review_request"
        rendered_text: The rendered template text to send
        client_secret_path: Path to Gmail OAuth client secret JSON
        token_path: Path to Gmail token JSON
        from_address: Your Gmail address (from config.gmail_smtp_address)

    Returns:
        Dict:
        {
            "success": bool,
            "message_id": str | None,  # ID of sent reply
            "thread_id": str | None,   # Gmail thread ID
            "guest_email": str | None, # Guest's email address
            "error": str | None,       # Error message if failed
        }
    """
    result = {
        "success": False,
        "message_id": None,
        "thread_id": None,
        "guest_email": None,
        "error": None,
    }

    try:
        # Step 1: Get credentials
        creds = _get_gmail_credentials_for_replies(client_secret_path, token_path)
        service = build("gmail", "v1", credentials=creds)

        # Step 2: Search for booking email
        email_info = _search_gmail_for_booking_email(service, booking)
        if not email_info:
            result["error"] = f"Booking email not found for guest {booking.guest_name}"
            logger.warning(result["error"])
            return result

        message_id = email_info["message_id"]
        guest_email = email_info["from"]
        body = email_info["body"]

        # Step 3: Extract data from email
        email_data = extract_airbnb_email_data(body)
        logger.debug("Extracted email data: %s", email_data)

        # Step 4: Send reply
        reply_msg_id = _send_reply_to_email(service, message_id, rendered_text, from_address)
        if not reply_msg_id:
            result["error"] = "Failed to send reply"
            return result

        # Step 5: Build result
        result["success"] = True
        result["message_id"] = message_id  # Original message ID (for threading future replies)
        result["guest_email"] = guest_email
        logger.info(
            "Successfully replied to booking %r (type=%s): message_id=%s",
            booking.booking_id,
            message_type,
            reply_msg_id,
        )

        return result

    except Exception as e:
        result["error"] = str(e)
        logger.error("find_and_reply_to_booking_email failed: %s", e, exc_info=True)
        return result


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.DEBUG, format="%(levelname)s %(name)s — %(message)s")

    print("gmail_reply_sender.py smoke test")

    # Test 1: Regex extraction from sample email
    sample_email = """
Airbnb
New booking confirmed! Inge arrives Apr 6.
Send a message to confirm check-in details or welcome Inge.

Inge Rid

Identity verified · 12 reviews

Konstanz, Germany

Check-in

Mon, Apr 6

3:00 PM

Checkout

Fri, Apr 10

1:00 PM

Guests
4 adults

Confirmation code
HMCHKHXJ9N
"""

    data = extract_airbnb_email_data(sample_email)
    assert data["guest_full_name"] == "Inge Rid", f"Expected 'Inge Rid', got {data['guest_full_name']}"
    assert data["checkin_date_str"] == "Mon, Apr 6", f"Wrong check-in date: {data['checkin_date_str']}"
    assert data["checkin_time"] == "3:00 PM", f"Wrong check-in time: {data['checkin_time']}"
    assert data["checkout_date_str"] == "Fri, Apr 10", f"Wrong check-out date: {data['checkout_date_str']}"
    assert data["checkout_time"] == "1:00 PM", f"Wrong check-out time: {data['checkout_time']}"
    print("  Email data extraction: OK")

    # Test 2: Module loads
    print("  Module imports: OK")

    print("gmail_reply_sender smoke test PASSED")
