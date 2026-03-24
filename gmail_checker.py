"""
gmail_checker.py — Check for review notification emails in Gmail inbox.

Public API:
  check_for_review_email(checkout_date, platform, client_secret_path, token_path) -> bool
  GmailNotConfiguredError: Exception raised when Gmail is not configured.

The check queries the host's Gmail inbox for review notification emails from
Airbnb/VRBO received within 5 days of checkout. Returns True if found, False otherwise.

Gmail credentials use OAuth2 user flow (not service account — Gmail API does not
permit service account access without domain-wide delegation on Workspace).
"""

import logging
from datetime import date, timedelta
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


class GmailNotConfiguredError(Exception):
    """Raised when Gmail OAuth credentials are not available."""
    pass


def _get_gmail_credentials(client_secret_path: str, token_path: str):
    """
    Load or create Gmail OAuth2 credentials.

    Args:
        client_secret_path: Path to google_oauth_client_secret.json (from Google Cloud Console)
        token_path: Path where the auth token is stored/cached

    Returns:
        An authenticated google.oauth2.credentials.Credentials object.

    Raises:
        GmailNotConfiguredError: If neither client_secret nor a valid token exists.
    """
    creds = None
    token_path_obj = Path(token_path) if token_path else None

    # Step 1: Try to load a cached token
    if token_path_obj and token_path_obj.exists():
        try:
            creds = Credentials.from_authorized_user_file(token_path, GMAIL_SCOPES)
            logger.debug("Loaded Gmail credentials from token file: %s", token_path)
        except Exception as e:
            logger.warning("Failed to load Gmail token file: %s — will re-authenticate", e)
            creds = None

    # Step 2: If token exists but expired, try to refresh
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            logger.debug("Refreshed Gmail credentials")
            # Save the refreshed token
            if token_path_obj:
                token_path_obj.parent.mkdir(parents=True, exist_ok=True)
                creds.to_json(str(token_path_obj))
        except Exception as e:
            logger.error("Failed to refresh Gmail token: %s", e)
            creds = None

    # Step 3: If no valid creds, run the one-time OAuth flow
    if not creds or not creds.valid:
        if not client_secret_path or not Path(client_secret_path).exists():
            raise GmailNotConfiguredError(
                f"Gmail not configured. Please set GMAIL_OAUTH_CLIENT_SECRET_JSON to a valid "
                f"Google OAuth2 client secret JSON file (download from Google Cloud Console). "
                f"Expected path: {client_secret_path or 'not set'}"
            )

        try:
            flow = InstalledAppFlow.from_client_secrets_file(client_secret_path, GMAIL_SCOPES)
            creds = flow.run_local_server(port=0)
            logger.info("Completed Gmail OAuth2 authentication")

            # Save the token for future use
            if token_path_obj:
                token_path_obj.parent.mkdir(parents=True, exist_ok=True)
                creds.to_json(str(token_path_obj))
                logger.debug("Saved Gmail token to: %s", token_path)
        except Exception as e:
            raise GmailNotConfiguredError(f"Gmail OAuth2 flow failed: {e}") from e

    return creds


def _build_search_query(checkout_date: date, platform: str) -> str:
    """
    Build a Gmail API search query for review notification emails.

    Args:
        checkout_date: The booking's checkout date
        platform: "airbnb" or "vrbo" (used as a hint; query matches both domains)

    Returns:
        A Gmail search query string.
    """
    after_str = checkout_date.strftime("%Y/%m/%d")
    before_str = (checkout_date + timedelta(days=6)).strftime("%Y/%m/%d")
    return f"from:(airbnb.com OR vrbo.com) subject:(review) after:{after_str} before:{before_str}"


def _search_gmail(service, query: str) -> bool:
    """
    Query Gmail for messages matching the search query.

    Args:
        service: An authenticated gmail service object (from googleapiclient.discovery.build)
        query: The Gmail search query string

    Returns:
        True if any messages matched, False otherwise.
    """
    try:
        result = service.users().messages().list(
            userId="me",
            q=query,
            maxResults=1,
        ).execute()
        return bool(result.get("messages"))
    except Exception as e:
        logger.error("Gmail search query failed: %s", e, exc_info=True)
        raise


def check_for_review_email(
    checkout_date: date,
    platform: str,
    client_secret_path: str,
    token_path: str,
) -> bool:
    """
    Check if a review notification email was received within 5 days of checkout.

    Args:
        checkout_date: The booking's checkout date
        platform: "airbnb" or "vrbo" (informational, query matches both)
        client_secret_path: Path to OAuth2 client secret JSON
        token_path: Path to store/load OAuth2 token

    Returns:
        True if a review email was found in the inbox, False if not.

    Raises:
        GmailNotConfiguredError: If Gmail credentials are not available.
    """
    # Get or refresh credentials
    creds = _get_gmail_credentials(client_secret_path, token_path)

    # Build the Gmail API service
    service = build("gmail", "v1", credentials=creds)

    # Build and execute the search query
    query = _build_search_query(checkout_date, platform)
    logger.debug("Gmail search query: %s", query)

    found = _search_gmail(service, query)
    logger.debug("Gmail search result: found=%s", found)

    return found
