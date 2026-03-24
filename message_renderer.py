"""
message_renderer.py — Render Jinja2 message templates for a booking.

Public API:
  render_message(template_name, context)       → str
  build_template_context(booking, cfg)         → dict
  render_all_messages(booking, cfg)            → dict[str, str]
"""

import logging
from pathlib import Path
from typing import TYPE_CHECKING

import jinja2

from models import Booking

if TYPE_CHECKING:
    from config import Config

logger = logging.getLogger(__name__)

TEMPLATES_DIR: Path = Path(__file__).parent / "templates"
TEMPLATE_NAMES: tuple[str, ...] = (
    "confirmation",
    "pre_arrival",
    "checkout_reminder",
    "review_request",
)

# Date format: "Monday 10 April 2026"
# Note: %-d (Linux) strips leading zero; %#d (Windows) does the same.
# We handle both platforms by formatting manually.
_DATE_WEEKDAY_FMT: str = "%A"
_DATE_MONTH_FMT: str = "%B %Y"


def _format_date(d) -> str:
    """
    Format a date as "Weekday D Month YYYY" (e.g. "Monday 10 April 2026").

    Uses strftime without platform-specific zero-stripping flags.
    """
    return f"{d.strftime('%A')} {d.day} {d.strftime('%B %Y')}"


def build_template_context(
    booking: Booking,
    cfg: "Config",
) -> dict[str, str | int | float]:
    """
    Build the complete Jinja2 context dict from a Booking and Config.

    Formats checkin_date and checkout_date as "Weekday D Month YYYY".
    Capitalises platform: booking.platform.capitalize()
    Returns a flat dict — no nested objects, no Booking or Config instances.
    All values are directly renderable by Jinja2 (str, int, float).

    Args:
        booking: The Booking to render messages for.
        cfg: The loaded Config singleton.

    Returns:
        Flat dict of template variables.
    """
    return {
        "guest_first_name": booking.guest_first_name,
        "guest_name": booking.guest_name,
        "checkin_date": _format_date(booking.checkin_date),
        "checkout_date": _format_date(booking.checkout_date),
        "checkin_time": cfg.checkin_time,
        "checkout_time": cfg.checkout_time,
        "nights": booking.nights,
        "num_guests": booking.num_guests,
        "property_name": cfg.property_name,
        "property_address": cfg.property_address,
        "wifi_name": cfg.wifi_name,
        "wifi_password": cfg.wifi_password,
        "checkin_instructions": cfg.checkin_instructions,
        "platform": booking.platform.capitalize(),
    }


def render_message(
    template_name: str,
    context: dict[str, str | int | float],
) -> str:
    """
    Render one Jinja2 template file and return the result as a string.

    Loads from TEMPLATES_DIR/{template_name}.txt.
    Uses Environment(autoescape=False, undefined=StrictUndefined).
    StrictUndefined: unknown variable raises UndefinedError immediately.
    Returns the rendered string stripped of leading/trailing whitespace.

    Args:
        template_name: One of TEMPLATE_NAMES (without .txt extension).
        context: Dict of variables to inject into the template.

    Raises:
        jinja2.TemplateNotFound: if the .txt file doesn't exist.
        jinja2.UndefinedError: if a variable used in the template is missing.
    """
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=False,
        undefined=jinja2.StrictUndefined,
        keep_trailing_newline=False,
    )
    template = env.get_template(f"{template_name}.txt")
    rendered = template.render(**context)
    return rendered.strip()


def render_all_messages(
    booking: Booking,
    cfg: "Config",
) -> dict[str, str]:
    """
    Render all 4 templates for a booking and return a dict.

    Keys:   "confirmation", "pre_arrival", "checkout_reminder", "review_request"
    Values: rendered message strings.

    Raises on any template error — partial results are not returned.

    Args:
        booking: The Booking to render messages for.
        cfg: The loaded Config singleton.

    Returns:
        Dict mapping template name to rendered message string.
    """
    context = build_template_context(booking, cfg)
    messages: dict[str, str] = {}

    for name in TEMPLATE_NAMES:
        logger.debug("Rendering template %r for booking %r", name, booking.booking_id)
        messages[name] = render_message(name, context)

    logger.info("Rendered %d message templates for booking %r", len(messages), booking.booking_id)
    return messages


if __name__ == "__main__":
    import sys
    from dataclasses import dataclass
    from datetime import date, datetime

    logging.basicConfig(level=logging.DEBUG, format="%(levelname)s %(name)s — %(message)s")

    print("message_renderer.py smoke test")

    # --- Minimal mock Config that matches the Config dataclass interface ---
    @dataclass(frozen=True)
    class MockConfig:
        property_name: str = "Sunset Studio"
        property_address: str = "42 Ocean Drive, Lisbon"
        checkin_time: str = "15:00"
        checkout_time: str = "11:00"
        wifi_name: str = "SunsetWifi"
        wifi_password: str = "placeholder123"
        checkin_instructions: str = (
            "The lockbox is next to the front door. Code: 1234. "
            "Leave the key inside when you check out."
        )
        airbnb_host_fee_pct: float = 0.03
        poll_interval_minutes: int = 30

    mock_cfg = MockConfig()

    mock_booking = Booking.from_ical_event(
        uid="test-uid-999",
        platform="airbnb",
        summary="Reserved - Maria Santos",
        checkin=date(2026, 7, 14),
        checkout=date(2026, 7, 17),
        num_guests=2,
        gross_price=450.0,
        host_fee_pct=0.03,
    )

    SEPARATOR = "-" * 60

    # --- Test 1: render all 4 templates ---
    messages = render_all_messages(mock_booking, mock_cfg)

    assert set(messages.keys()) == set(TEMPLATE_NAMES), "Missing template keys"

    for name, text in messages.items():
        print(f"\n{SEPARATOR}")
        print(f"[ {name.upper()} ]")
        print(SEPARATOR)
        print(text)

    # --- Test 2: verify key content in each template ---
    assert "Maria" in messages["confirmation"]
    assert "July 2026" in messages["confirmation"]
    assert "15:00" in messages["confirmation"]

    assert "1234" in messages["pre_arrival"]  # from checkin_instructions
    assert "SunsetWifi" in messages["pre_arrival"]
    assert "placeholder123" in messages["pre_arrival"]
    assert "42 Ocean Drive" in messages["pre_arrival"]

    assert "11:00" in messages["checkout_reminder"]

    assert "Airbnb" in messages["review_request"]
    assert "Sunset Studio" in messages["review_request"]

    print(f"\n{SEPARATOR}")
    print("Content assertions: OK")

    # --- Test 3: StrictUndefined — missing variable raises UndefinedError ---
    try:
        render_message("confirmation", {"guest_first_name": "Test"})  # missing most vars
        assert False, "Should have raised UndefinedError"
    except jinja2.UndefinedError:
        pass
    print("StrictUndefined raises on missing variable: OK")

    # --- Test 4: TemplateNotFound on bad name ---
    try:
        render_message("nonexistent_template", {})
        assert False, "Should have raised TemplateNotFound"
    except jinja2.TemplateNotFound:
        pass
    print("TemplateNotFound on bad template name: OK")

    # --- Test 5: Date formatting ---
    from datetime import date as dt
    formatted = _format_date(dt(2026, 7, 14))
    assert "14" in formatted
    assert "July" in formatted
    assert "Tuesday" in formatted or "2026" in formatted  # basic sanity
    print(f"Date formatting: {formatted!r} — OK")

    print("\nmessage_renderer smoke test PASSED")
