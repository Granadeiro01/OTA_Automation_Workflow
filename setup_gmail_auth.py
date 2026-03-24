"""
setup_gmail_auth.py — One-time setup script for Gmail OAuth2 authentication.

Run this script ONCE locally (with a browser available) to authenticate with Gmail.
It will open a browser window for Google OAuth2 consent, then save the token to disk.

The generated token file can then be deployed to production servers.

Usage:
  python setup_gmail_auth.py

Prerequisites:
  - GMAIL_OAUTH_CLIENT_SECRET_JSON env var must point to a valid OAuth2 client secret JSON
    (download from Google Cloud Console)
  - A web browser must be available
"""

import logging
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def main():
    """Run the one-time Gmail OAuth2 authentication flow."""
    try:
        from config import config
        from gmail_checker import _get_gmail_credentials, GmailNotConfiguredError
    except ImportError as e:
        logger.error("Failed to import required modules: %s", e)
        logger.error("Make sure you're running this from the project root with dependencies installed.")
        sys.exit(1)

    logger.info("=" * 60)
    logger.info("Gmail OAuth2 Setup")
    logger.info("=" * 60)

    # Check if client secret is configured
    if not config.gmail_oauth_client_secret_json:
        logger.error(
            "GMAIL_OAUTH_CLIENT_SECRET_JSON is not set. "
            "Please download your OAuth2 client secret from Google Cloud Console and set the env var."
        )
        sys.exit(1)

    client_secret_path = Path(config.gmail_oauth_client_secret_json)
    if not client_secret_path.exists():
        logger.error(
            "Client secret file not found at: %s",
            client_secret_path,
        )
        sys.exit(1)

    logger.info("Using client secret: %s", client_secret_path)
    logger.info("Token will be saved to: %s", config.gmail_oauth_token_json)
    logger.info("")

    try:
        # Run the OAuth2 flow (opens browser)
        creds = _get_gmail_credentials(
            config.gmail_oauth_client_secret_json,
            config.gmail_oauth_token_json,
        )

        logger.info("")
        logger.info("✓ Gmail authentication successful!")
        logger.info("✓ Token saved to: %s", config.gmail_oauth_token_json)
        logger.info("")
        logger.info("You can now:")
        logger.info("  1. Commit the token file to your repo (or upload to your server)")
        logger.info("  2. Set GMAIL_OAUTH_TOKEN_JSON env var to the token file path")
        logger.info("  3. The bot will now check for review emails before sending review_request")
        logger.info("")
        logger.info("=" * 60)

    except GmailNotConfiguredError as e:
        logger.error("Gmail setup failed: %s", e)
        sys.exit(1)
    except Exception as e:
        logger.error("Unexpected error during Gmail setup: %s", e, exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
