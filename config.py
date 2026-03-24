"""
config.py — Load and validate all environment variables at startup.

Import everywhere as: from config import config
Access as attributes: config.property_name, config.airbnb_ical_url, etc.
Never call os.getenv() directly outside this module.
"""

import logging
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


def _require(key: str) -> str:
    """Return the value of an env var, raising EnvironmentError if missing or empty."""
    value = os.getenv(key, "").strip()
    if not value:
        raise EnvironmentError(
            f"Required environment variable '{key}' is missing or empty. "
            "Check your .env file against .env.example."
        )
    return value


def _optional(key: str, default: str = "") -> str:
    """Return the value of an env var, or a default if missing."""
    return os.getenv(key, default).strip()


@dataclass(frozen=True)
class Config:
    """All runtime configuration, loaded once at startup."""

    # iCal feeds
    airbnb_ical_url: str
    vrbo_ical_url: str

    # Google API
    google_service_account_json: str
    google_sheets_id: str
    google_bookings_calendar_id: str
    google_reminders_calendar_id: str

    # Property details
    property_name: str
    property_address: str
    checkin_time: str
    checkout_time: str
    wifi_name: str
    wifi_password: str
    checkin_instructions: str

    # Fees
    airbnb_host_fee_pct: float

    # Scheduler
    poll_interval_minutes: int

    # Gmail OAuth (conditional review request logic)
    gmail_oauth_client_secret_json: str
    gmail_oauth_token_json: str


def _load_config() -> Config:
    """Read all environment variables and return a validated Config instance."""
    try:
        airbnb_host_fee_pct = float(_require("AIRBNB_HOST_FEE_PCT"))
    except ValueError as e:
        raise EnvironmentError(
            f"AIRBNB_HOST_FEE_PCT must be a float (e.g. 0.03): {e}"
        ) from e

    try:
        poll_interval_minutes = int(_require("POLL_INTERVAL_MINUTES"))
    except ValueError as e:
        raise EnvironmentError(
            f"POLL_INTERVAL_MINUTES must be an integer (e.g. 30): {e}"
        ) from e

    return Config(
        airbnb_ical_url=_require("AIRBNB_ICAL_URL"),
        vrbo_ical_url=_require("VRBO_ICAL_URL"),
        google_service_account_json=_require("GOOGLE_SERVICE_ACCOUNT_JSON"),
        google_sheets_id=_require("GOOGLE_SHEETS_ID"),
        google_bookings_calendar_id=_require("GOOGLE_BOOKINGS_CALENDAR_ID"),
        google_reminders_calendar_id=_require("GOOGLE_REMINDERS_CALENDAR_ID"),
        property_name=_require("PROPERTY_NAME"),
        property_address=_require("PROPERTY_ADDRESS"),
        checkin_time=_require("CHECKIN_TIME"),
        checkout_time=_require("CHECKOUT_TIME"),
        wifi_name=_require("WIFI_NAME"),
        wifi_password=_require("WIFI_PASSWORD"),
        checkin_instructions=_require("CHECKIN_INSTRUCTIONS"),
        airbnb_host_fee_pct=airbnb_host_fee_pct,
        poll_interval_minutes=poll_interval_minutes,
        gmail_oauth_client_secret_json=_optional("GMAIL_OAUTH_CLIENT_SECRET_JSON"),
        gmail_oauth_token_json=_optional("GMAIL_OAUTH_TOKEN_JSON", "data/gmail_token.json"),
    )


# Module-level singleton — imported by all other modules
config: Config = _load_config()


if __name__ == "__main__":
    # Smoke test: print config summary (no secrets)
    print("config.py smoke test")
    print(f"  property_name:        {config.property_name}")
    print(f"  property_address:     {config.property_address}")
    print(f"  checkin_time:         {config.checkin_time}")
    print(f"  checkout_time:        {config.checkout_time}")
    print(f"  airbnb_host_fee_pct:  {config.airbnb_host_fee_pct}")
    print(f"  poll_interval_minutes:{config.poll_interval_minutes}")
    print(f"  airbnb_ical_url:      {config.airbnb_ical_url[:40]}...")
    print(f"  google_sheets_id:     {config.google_sheets_id[:10]}...")
    print("config smoke test PASSED")
