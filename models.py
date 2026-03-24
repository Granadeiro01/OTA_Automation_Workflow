"""
models.py — Core data model for a booking.

All inter-module data exchange uses Booking objects.
Never pass raw dicts between modules.
"""

import logging
from dataclasses import dataclass
from datetime import date, datetime

logger = logging.getLogger(__name__)

# Separator patterns used in iCal SUMMARY fields
AIRBNB_SUMMARY_SEP: str = " - "
VRBO_SUMMARY_SEP_START: str = " ("

# Default values when iCal fields are absent
DEFAULT_NUM_GUESTS: int = 1
DEFAULT_GROSS_PRICE: float = 0.0


@dataclass
class Booking:
    """Represents a single guest booking from any platform."""

    booking_id: str         # iCal UID — primary key everywhere
    platform: str           # "airbnb" | "vrbo" — always lowercase
    guest_name: str         # Full name e.g. "Sarah Connor"
    guest_first_name: str   # First token of guest_name e.g. "Sarah"
    checkin_date: date
    checkout_date: date
    nights: int             # (checkout - checkin).days
    num_guests: int         # Default 1 if not in iCal
    gross_price: float      # 0.0 if not in iCal
    net_payout: float       # gross_price * (1 - host_fee_pct)
    detected_at: datetime   # When the bot first saw this booking
    raw_summary: str        # Original iCal SUMMARY, for debugging

    @staticmethod
    def _extract_name(summary: str, platform: str) -> str:
        """
        Extract guest full name from an iCal SUMMARY string.

        Airbnb format: "Reserved - John Smith"  → "John Smith"
        VRBO format:   "John Smith (VRBO)"       → "John Smith"
        Falls back to the raw summary if parsing fails.
        """
        summary = summary.strip()

        if platform == "airbnb":
            if AIRBNB_SUMMARY_SEP in summary:
                return summary.split(AIRBNB_SUMMARY_SEP, 1)[1].strip()
            # Airbnb hides guest names in iCal for privacy — SUMMARY is just "Reserved"
            # Return empty string so the caller can substitute a generic greeting
            if summary.strip().lower() == "reserved":
                logger.debug("Airbnb SUMMARY is 'Reserved' — guest name hidden by Airbnb (privacy)")
                return ""
            logger.warning(
                "Airbnb SUMMARY did not contain expected separator '%s': %r",
                AIRBNB_SUMMARY_SEP,
                summary,
            )
            return summary

        if platform == "vrbo":
            if VRBO_SUMMARY_SEP_START in summary:
                return summary.split(VRBO_SUMMARY_SEP_START, 1)[0].strip()
            logger.warning(
                "VRBO SUMMARY did not contain expected separator '%s': %r",
                VRBO_SUMMARY_SEP_START,
                summary,
            )
            return summary

        logger.warning("Unknown platform %r — returning raw summary as guest name", platform)
        return summary

    @classmethod
    def from_ical_event(
        cls,
        uid: str,
        platform: str,
        summary: str,
        checkin: date,
        checkout: date,
        num_guests: int = DEFAULT_NUM_GUESTS,
        gross_price: float = DEFAULT_GROSS_PRICE,
        host_fee_pct: float = 0.03,
    ) -> "Booking":
        """
        Construct a Booking from raw iCal event fields.

        Args:
            uid: iCal UID string (used as booking_id)
            platform: "airbnb" or "vrbo" (lowercase)
            summary: iCal SUMMARY field (raw, unprocessed)
            checkin: check-in date
            checkout: check-out date
            num_guests: number of guests (default 1)
            gross_price: total price (default 0.0)
            host_fee_pct: host service fee fraction e.g. 0.03

        Returns:
            A fully populated Booking instance.

        Raises:
            ValueError: if checkout is not after checkin.
        """
        if checkout <= checkin:
            raise ValueError(
                f"checkout_date ({checkout}) must be after checkin_date ({checkin}) "
                f"for booking uid={uid!r}"
            )

        guest_name = cls._extract_name(summary, platform)
        # Fallback when platform hides the name (e.g. Airbnb returns plain "Reserved")
        if not guest_name:
            guest_name = "Guest"
        guest_first_name = guest_name.split()[0] if guest_name.split() else guest_name
        nights = (checkout - checkin).days
        net_payout = round(gross_price * (1.0 - host_fee_pct), 2)

        return cls(
            booking_id=uid,
            platform=platform.lower(),
            guest_name=guest_name,
            guest_first_name=guest_first_name,
            checkin_date=checkin,
            checkout_date=checkout,
            nights=nights,
            num_guests=num_guests,
            gross_price=gross_price,
            net_payout=net_payout,
            detected_at=datetime.now(),
            raw_summary=summary,
        )

    def to_sheets_row(self) -> list:
        """
        Serialise booking to an 8-element list matching the Sheets header.

        Column order: Guest name | Check-in | Check-out | Nights |
                      Guests | Net payout (€) | Platform | Booking ID
        Check-in and Check-out are ISO date strings (YYYY-MM-DD).
        """
        return [
            self.guest_name,
            self.checkin_date.isoformat(),
            self.checkout_date.isoformat(),
            self.nights,
            self.num_guests,
            self.net_payout,
            self.platform.capitalize(),
            self.booking_id,
        ]

    def __repr__(self) -> str:
        return (
            f"Booking(id={self.booking_id!r}, platform={self.platform!r}, "
            f"guest={self.guest_name!r}, "
            f"checkin={self.checkin_date}, checkout={self.checkout_date}, "
            f"nights={self.nights}, payout=€{self.net_payout})"
        )


if __name__ == "__main__":
    # Smoke test
    from datetime import date

    print("models.py smoke test")

    # Test 1: Airbnb name parsing
    b1 = Booking.from_ical_event(
        uid="airbnb-uid-001",
        platform="airbnb",
        summary="Reserved - Sarah Connor",
        checkin=date(2026, 5, 10),
        checkout=date(2026, 5, 13),
        num_guests=2,
        gross_price=300.0,
        host_fee_pct=0.03,
    )
    assert b1.guest_name == "Sarah Connor", f"Expected 'Sarah Connor', got {b1.guest_name!r}"
    assert b1.guest_first_name == "Sarah"
    assert b1.nights == 3
    assert b1.net_payout == 291.0
    assert b1.platform == "airbnb"
    print(f"  Airbnb booking: {b1}")

    row = b1.to_sheets_row()
    assert len(row) == 8, f"Expected 8-column row, got {len(row)}"
    assert row[7] == "airbnb-uid-001"
    assert row[6] == "Airbnb"
    print(f"  Sheets row:     {row}")

    # Test 2: VRBO name parsing
    b2 = Booking.from_ical_event(
        uid="vrbo-uid-002",
        platform="vrbo",
        summary="John Smith (VRBO)",
        checkin=date(2026, 6, 1),
        checkout=date(2026, 6, 8),
        num_guests=4,
        gross_price=1000.0,
        host_fee_pct=0.0,
    )
    assert b2.guest_name == "John Smith", f"Expected 'John Smith', got {b2.guest_name!r}"
    assert b2.guest_first_name == "John"
    assert b2.nights == 7
    assert b2.net_payout == 1000.0
    print(f"  VRBO booking:   {b2}")

    # Test 3: checkout before checkin should raise
    try:
        Booking.from_ical_event(
            uid="bad-uid",
            platform="airbnb",
            summary="Reserved - Bad Guest",
            checkin=date(2026, 6, 8),
            checkout=date(2026, 6, 1),
        )
        assert False, "Should have raised ValueError"
    except ValueError:
        pass
    print("  ValueError on bad dates: OK")

    # Test 4: Single-name guest
    b3 = Booking.from_ical_event(
        uid="airbnb-uid-003",
        platform="airbnb",
        summary="Reserved - Madonna",
        checkin=date(2026, 7, 1),
        checkout=date(2026, 7, 2),
    )
    assert b3.guest_first_name == "Madonna"
    print("  Single-name guest: OK")

    print("models smoke test PASSED")
