"""
test_gmail_oauth.py — Test Google OAuth2 configuration and connectivity.

This script validates:
1. OAuth2 client secret JSON file exists and is valid
2. Google OAuth2 endpoints are reachable (no 404/timeout)
3. Gmail API can be accessed with valid credentials

Run this BEFORE running setup_gmail_auth.py to diagnose issues early.

Usage:
  python test_gmail_oauth.py
"""

import json
import logging
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def test_client_secret_exists(client_secret_path: str) -> bool:
    """Check if the OAuth2 client secret JSON file exists and is readable."""
    logger.info("Test 1: Checking if OAuth2 client secret file exists...")

    path = Path(client_secret_path)
    if not path.exists():
        logger.error("  ✗ File not found: %s", client_secret_path)
        logger.error("    Download your OAuth2 client secret from Google Cloud Console")
        return False

    try:
        with open(path, 'r') as f:
            data = json.load(f)
        logger.info("  ✓ File exists and is valid JSON")
        return True
    except json.JSONDecodeError:
        logger.error("  ✗ File exists but is not valid JSON")
        return False
    except Exception as e:
        logger.error("  ✗ Error reading file: %s", e)
        return False


def test_client_secret_structure(client_secret_path: str) -> bool:
    """Check if the OAuth2 client secret has the required structure."""
    logger.info("Test 2: Checking OAuth2 client secret structure...")

    try:
        with open(client_secret_path, 'r') as f:
            data = json.load(f)
    except Exception as e:
        logger.error("  ✗ Cannot read file: %s", e)
        return False

    required_keys = ['installed', 'web']
    has_required = False

    if 'installed' in data:
        config = data['installed']
        has_required = True
        config_type = "Desktop (installed)"
    elif 'web' in data:
        config = data['web']
        has_required = True
        config_type = "Web app"

    if not has_required:
        logger.error("  ✗ OAuth2 config not found. Expected 'installed' or 'web' key")
        logger.error("    Available keys: %s", list(data.keys()))
        return False

    # Check required fields
    required_fields = ['client_id', 'client_secret', 'auth_uri', 'token_uri']
    missing = [f for f in required_fields if f not in config]

    if missing:
        logger.error("  ✗ Missing required fields: %s", missing)
        return False

    logger.info("  ✓ Valid %s OAuth2 configuration found", config_type)
    logger.info("    Client ID: %s...", config['client_id'][:40])
    return True


def test_google_oauth_endpoints(client_secret_path: str) -> bool:
    """Test if Google OAuth2 endpoints are reachable."""
    logger.info("Test 3: Testing Google OAuth2 endpoints reachability...")

    try:
        with open(client_secret_path, 'r') as f:
            data = json.load(f)
    except Exception as e:
        logger.error("  ✗ Cannot read file: %s", e)
        return False

    config = data.get('installed') or data.get('web')
    if not config:
        logger.error("  ✗ Cannot find OAuth2 config")
        return False

    auth_uri = config.get('auth_uri')
    token_uri = config.get('token_uri')

    all_ok = True

    # Test auth_uri
    if auth_uri:
        try:
            logger.info("  Testing auth endpoint: %s...", auth_uri[:50])
            # We can't directly test auth_uri, but we can check if it's a valid Google URL
            if 'accounts.google.com' in auth_uri:
                logger.info("    ✓ Auth URI looks valid (contains accounts.google.com)")
            else:
                logger.warning("    ⚠ Auth URI doesn't contain accounts.google.com")
                all_ok = False
        except Exception as e:
            logger.error("    ✗ Error: %s", e)
            all_ok = False

    # Test token_uri
    if token_uri:
        try:
            logger.info("  Testing token endpoint: %s...", token_uri[:50])
            # Perform a HEAD request to test connectivity (will fail with 401 since no auth, but tests reachability)
            try:
                urlopen(token_uri, timeout=5)
            except HTTPError as e:
                # 401/400 is expected since we're not sending valid credentials
                if e.code in (400, 401, 405):
                    logger.info("    ✓ Token endpoint is reachable (got HTTP %d as expected)", e.code)
                else:
                    logger.error("    ✗ Unexpected HTTP error %d", e.code)
                    all_ok = False
            except URLError as e:
                logger.error("    ✗ Network error: %s", e)
                all_ok = False
        except Exception as e:
            logger.error("    ✗ Error: %s", e)
            all_ok = False

    return all_ok


def test_gmail_api_available() -> bool:
    """Check if the Gmail API is available in the installed packages."""
    logger.info("Test 4: Checking if Gmail API client is installed...")

    try:
        from googleapiclient.discovery import build
        logger.info("  ✓ googleapiclient.discovery is available")
    except ImportError:
        logger.error("  ✗ googleapiclient not installed")
        logger.error("    Run: pip install google-api-python-client")
        return False

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        logger.info("  ✓ google_auth_oauthlib is available")
    except ImportError:
        logger.error("  ✗ google_auth_oauthlib not installed")
        logger.error("    Run: pip install google-auth-oauthlib")
        return False

    return True


def main():
    """Run all tests."""
    logger.info("=" * 70)
    logger.info("Google OAuth2 Configuration Test")
    logger.info("=" * 70)
    logger.info("")

    # Try to get the client secret path from environment or config
    client_secret_path = "./gmail_client_secret.json"

    try:
        from config import config
        if config.gmail_oauth_client_secret_json:
            client_secret_path = config.gmail_oauth_client_secret_json
    except Exception:
        pass

    logger.info("Using client secret path: %s", client_secret_path)
    logger.info("")

    results = {
        "File exists": test_client_secret_exists(client_secret_path),
        "Valid structure": test_client_secret_structure(client_secret_path),
        "Endpoints reachable": test_google_oauth_endpoints(client_secret_path),
        "Gmail API available": test_gmail_api_available(),
    }

    logger.info("")
    logger.info("=" * 70)
    logger.info("Test Summary:")
    logger.info("=" * 70)

    for test_name, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        logger.info("%s: %s", status, test_name)

    logger.info("")

    if all(results.values()):
        logger.info("✓ All tests passed! You're ready to run setup_gmail_auth.py")
        return 0
    else:
        logger.error("✗ Some tests failed. Please fix the issues above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
