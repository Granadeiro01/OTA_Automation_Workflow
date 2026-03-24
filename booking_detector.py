"""
booking_detector.py — Compare fresh bookings against state and return only new ones.

Does NOT modify state — the caller marks bookings as seen after successful processing.
"""

import logging
from pathlib import Path

from ical_fetcher import fetch_bookings_from_platform
from models import Booking
from state_store import STATE_FILE, load_seen_ids

logger = logging.getLogger(__name__)


def detect_new_bookings(
    airbnb_bookings: list[Booking],
    vrbo_bookings: list[Booking],
    seen_ids: set[str],
) -> list[Booking]:
    """
    Return bookings not present in seen_ids, sorted by checkin_date ascending.

    Merges both platform lists. Filters by booking_id not in seen_ids.
    Does NOT mutate seen_ids — caller marks bookings as seen after processing.
    Deterministic: output order is always sorted by checkin_date.

    Args:
        airbnb_bookings: Bookings from the Airbnb feed.
        vrbo_bookings: Bookings from the VRBO feed.
        seen_ids: Set of booking IDs already processed.

    Returns:
        Sorted list of new (unseen) Booking objects.
    """
    all_bookings = airbnb_bookings + vrbo_bookings

    new_bookings = [b for b in all_bookings if b.booking_id not in seen_ids]

    # Deduplicate by booking_id in case both feeds somehow return the same UID
    seen_in_result: set[str] = set()
    deduplicated: list[Booking] = []
    for booking in new_bookings:
        if booking.booking_id not in seen_in_result:
            deduplicated.append(booking)
            seen_in_result.add(booking.booking_id)
        else:
            logger.warning(
                "Duplicate booking_id %r across platforms — keeping first occurrence",
                booking.booking_id,
            )

    deduplicated.sort(key=lambda b: b.checkin_date)

    logger.info(
        "detect_new_bookings: %d Airbnb + %d VRBO -> %d total, %d new",
        len(airbnb_bookings),
        len(vrbo_bookings),
        len(all_bookings),
        len(deduplicated),
    )
    return deduplicated


def run_detection_cycle(
    airbnb_url: str,
    vrbo_url: str,
    host_fee_pct: float,
    state_path: Path = STATE_FILE,
) -> list[Booking]:
    """
    Full detection cycle: load state → fetch both feeds → return new bookings.

    Does NOT mark bookings as seen. Caller does that after successful processing.
    This separation ensures a crash mid-processing doesn't lose the booking.

    Args:
        airbnb_url: Airbnb iCal feed URL.
        vrbo_url: VRBO iCal feed URL.
        host_fee_pct: Host fee fraction (e.g. 0.03).
        state_path: Path to state.json.

    Returns:
        List of new Booking objects sorted by checkin_date.
    """
    seen_ids = load_seen_ids(state_path)
    logger.info("Detection cycle — %d previously seen booking IDs", len(seen_ids))

    airbnb_bookings = fetch_bookings_from_platform(airbnb_url, "airbnb", host_fee_pct)
    vrbo_bookings = fetch_bookings_from_platform(vrbo_url, "vrbo", host_fee_pct)

    logger.info(
        "Fetched: %d Airbnb bookings, %d VRBO bookings",
        len(airbnb_bookings),
        len(vrbo_bookings),
    )

    return detect_new_bookings(airbnb_bookings, vrbo_bookings, seen_ids)


if __name__ == "__main__":
    import tempfile
    from datetime import date

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s — %(message)s")

    print("booking_detector.py smoke test")

    def _make_booking(uid: str, platform: str, checkin: date, checkout: date) -> Booking:
        return Booking.from_ical_event(
            uid=uid,
            platform=platform,
            summary=f"Reserved - Guest {uid}" if platform == "airbnb" else f"Guest {uid} (VRBO)",
            checkin=checkin,
            checkout=checkout,
        )

    # --- Test 1: Basic deduplication ---
    airbnb = [
        _make_booking("ab-001", "airbnb", date(2026, 8, 1), date(2026, 8, 5)),
        _make_booking("ab-002", "airbnb", date(2026, 9, 10), date(2026, 9, 14)),
    ]
    vrbo = [
        _make_booking("vr-001", "vrbo", date(2026, 7, 15), date(2026, 7, 20)),
    ]
    seen = {"ab-001"}  # ab-001 already processed

    new = detect_new_bookings(airbnb, vrbo, seen)
    assert len(new) == 2, f"Expected 2 new bookings, got {len(new)}"
    ids = [b.booking_id for b in new]
    assert "ab-001" not in ids, "ab-001 should be filtered out"
    assert "ab-002" in ids
    assert "vr-001" in ids
    print(f"  Deduplication: {len(new)} new bookings, ab-001 filtered: OK")

    # --- Test 2: Sorted by checkin_date ---
    assert new[0].checkin_date <= new[1].checkin_date, "Not sorted by checkin_date"
    assert new[0].booking_id == "vr-001", f"Expected vr-001 first (Jul), got {new[0].booking_id}"
    print("  Sorted by checkin_date: OK")

    # --- Test 3: Empty platforms ---
    empty = detect_new_bookings([], [], set())
    assert empty == []
    print("  Empty lists -> empty result: OK")

    # --- Test 4: All already seen → empty result ---
    all_seen = {"ab-001", "ab-002", "vr-001"}
    none_new = detect_new_bookings(airbnb, vrbo, all_seen)
    assert none_new == []
    print("  All seen -> empty result: OK")

    # --- Test 5: Cross-platform duplicate UID → keep first, warn ---
    dup_airbnb = [_make_booking("dup-001", "airbnb", date(2026, 8, 1), date(2026, 8, 3))]
    dup_vrbo = [_make_booking("dup-001", "vrbo", date(2026, 8, 1), date(2026, 8, 3))]
    dup_result = detect_new_bookings(dup_airbnb, dup_vrbo, set())
    assert len(dup_result) == 1, f"Expected 1 after dedup, got {len(dup_result)}"
    print("  Cross-platform duplicate UID deduplicated: OK")

    # --- Test 6: State integration with temp file ---
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as f:
        import json
        json.dump(["ab-001"], f)
        tmp_path = Path(f.name)

    try:
        new_from_state = detect_new_bookings(airbnb, vrbo, load_seen_ids(tmp_path))
        assert "ab-001" not in [b.booking_id for b in new_from_state]
        assert len(new_from_state) == 2
        print("  State file integration: OK")
    finally:
        tmp_path.unlink(missing_ok=True)

    print("booking_detector smoke test PASSED")
