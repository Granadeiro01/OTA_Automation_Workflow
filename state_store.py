"""
state_store.py — Persist booking state including reply tracking.

Uses data/state.json as the backing store.
All writes are atomic (write-to-tmp then os.replace).

Tracks:
- seen_booking_ids: Set of booking IDs already detected
- replied_confirmations: { booking_id -> message_id }
- replied_pre_arrivals: { booking_id -> message_id }
- replied_checkouts: { booking_id -> message_id }
- replied_reviews: { booking_id -> message_id }

Message ID is the Gmail message ID of the original booking confirmation email,
used for threading replies in the same conversation.
"""

import json
import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

STATE_FILE: Path = Path(__file__).parent / "data" / "state.json"


def _ensure_state_dict(data: dict) -> dict:
    """Ensure state dict has all required keys."""
    defaults = {
        "seen_booking_ids": [],
        "replied_confirmations": {},
        "replied_pre_arrivals": {},
        "replied_checkouts": {},
        "replied_reviews": {},
    }
    for key, default_val in defaults.items():
        if key not in data:
            data[key] = default_val
    return data


def load_state(path: Path = STATE_FILE) -> dict:
    """
    Load the full state dict from state.json.

    Returns:
        Dict with keys: seen_booking_ids, replied_confirmations, etc.
        Returns empty/default state if file missing or malformed.
    """
    if not path.exists():
        logger.debug("State file not found at %s — returning default state", path)
        return _ensure_state_dict({})

    try:
        raw = path.read_text(encoding="utf-8").strip()
        if not raw:
            return _ensure_state_dict({})
        data = json.loads(raw)
        if not isinstance(data, dict):
            logger.warning(
                "State file %s contains unexpected type %s — returning default state",
                path,
                type(data).__name__,
            )
            return _ensure_state_dict({})
        return _ensure_state_dict(data)
    except json.JSONDecodeError as e:
        logger.warning("State file %s is malformed JSON (%s) — returning default state", path, e)
        return _ensure_state_dict({})


def save_state(state: dict, path: Path = STATE_FILE) -> None:
    """
    Atomically write the full state dict to state.json.

    Args:
        state: Full state dict
        path: Path to state.json
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")

    try:
        tmp_path.write_text(
            json.dumps(state, indent=2),
            encoding="utf-8",
        )
        os.replace(tmp_path, path)
        logger.debug("Saved state to %s", path)
    except OSError:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def load_seen_ids(path: Path = STATE_FILE) -> set[str]:
    """
    Read state.json and return the set of already-processed booking IDs.

    For backward compatibility. Returns set of booking IDs.
    """
    state = load_state(path)
    return set(state.get("seen_booking_ids", []))


def save_seen_ids(ids: set[str], path: Path = STATE_FILE) -> None:
    """
    Atomically write the full set of booking IDs to state.json.

    For backward compatibility. Updates seen_booking_ids in the state dict.
    """
    state = load_state(path)
    state["seen_booking_ids"] = sorted(ids)
    save_state(state, path)


# ─────────────────────────────────────────────────────────────────────────────
# MESSAGE ID TRACKING (for Gmail reply threading)
# ─────────────────────────────────────────────────────────────────────────────

def save_message_id(
    booking_id: str,
    message_type: str,
    message_id: str,
    path: Path = STATE_FILE,
) -> None:
    """
    Save the Gmail message ID for a booking reply.

    Args:
        booking_id: The booking UID
        message_type: "confirmation", "pre_arrival", "checkout_reminder", "review_request"
        message_id: The Gmail message ID of the original booking email
        path: Path to state.json
    """
    state = load_state(path)

    # Map message_type to state key
    type_to_key = {
        "confirmation": "replied_confirmations",
        "pre_arrival": "replied_pre_arrivals",
        "checkout_reminder": "replied_checkouts",
        "review_request": "replied_reviews",
    }

    key = type_to_key.get(message_type)
    if not key:
        logger.warning("Unknown message_type: %s", message_type)
        return

    state[key][booking_id] = message_id
    save_state(state, path)
    logger.debug(
        "Saved message ID for booking %r (%s): %s",
        booking_id,
        message_type,
        message_id,
    )


def get_message_id(
    booking_id: str,
    message_type: str,
    path: Path = STATE_FILE,
) -> str | None:
    """
    Get the Gmail message ID for a booking reply.

    Used to find the right email thread to reply to for T-2, T-1, T+5 messages.

    Args:
        booking_id: The booking UID
        message_type: "confirmation", "pre_arrival", "checkout_reminder", "review_request"
        path: Path to state.json

    Returns:
        The message ID string, or None if not found.
    """
    state = load_state(path)

    type_to_key = {
        "confirmation": "replied_confirmations",
        "pre_arrival": "replied_pre_arrivals",
        "checkout_reminder": "replied_checkouts",
        "review_request": "replied_reviews",
    }

    key = type_to_key.get(message_type)
    if not key:
        return None

    return state.get(key, {}).get(booking_id)


def add_seen_id(booking_id: str, path: Path = STATE_FILE) -> None:
    """
    Add a single booking ID to the state file.

    Convenience wrapper: load → add → save.
    Called by main.py after a booking is fully processed.

    Args:
        booking_id: The booking UID to mark as processed.
        path: Path to the state JSON file.
    """
    current_ids = load_seen_ids(path)
    if booking_id in current_ids:
        logger.debug("booking_id %r already in state — no-op", booking_id)
        return
    current_ids.add(booking_id)
    save_seen_ids(current_ids, path)
    logger.info("Marked booking %r as seen (%d total)", booking_id, len(current_ids))


if __name__ == "__main__":
    import tempfile

    print("state_store.py smoke test")

    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        tmp = Path(f.name)

    try:
        # Test 1: Save and reload
        ids_in = {"abc", "def", "ghi"}
        save_seen_ids(ids_in, path=tmp)
        ids_out = load_seen_ids(path=tmp)
        assert ids_out == ids_in, f"Round-trip mismatch: {ids_out!r}"
        print("  Round-trip write/read: OK")

        # Test 2: add_seen_id
        add_seen_id("jkl", path=tmp)
        ids_out2 = load_seen_ids(path=tmp)
        assert ids_out2 == {"abc", "def", "ghi", "jkl"}, f"After add: {ids_out2!r}"
        assert len(ids_out2) == 4
        print("  add_seen_id: OK")

        # Test 3: add_seen_id is idempotent
        add_seen_id("jkl", path=tmp)
        ids_out3 = load_seen_ids(path=tmp)
        assert len(ids_out3) == 4, "Duplicate add should not grow the set"
        print("  add_seen_id idempotency: OK")

        # Test 4: Missing file returns empty set
        missing = tmp.parent / "does_not_exist_xyz.json"
        assert load_seen_ids(missing) == set()
        print("  Missing file returns empty set: OK")

        # Test 5: Malformed JSON returns empty set
        tmp.write_text("not valid json{{", encoding="utf-8")
        assert load_seen_ids(tmp) == set()
        print("  Malformed JSON returns empty set: OK")

        # Test 6: Empty file returns empty set
        tmp.write_text("", encoding="utf-8")
        assert load_seen_ids(tmp) == set()
        print("  Empty file returns empty set: OK")

        # Test 7: Save and retrieve message IDs
        tmp.unlink()
        save_message_id("airbnb-123", "confirmation", "msg_id_abc", path=tmp)
        assert get_message_id("airbnb-123", "confirmation", path=tmp) == "msg_id_abc"
        print("  Message ID save/retrieve: OK")

        # Test 8: Different message types stored separately
        save_message_id("airbnb-123", "pre_arrival", "msg_id_def", path=tmp)
        assert get_message_id("airbnb-123", "confirmation", path=tmp) == "msg_id_abc"
        assert get_message_id("airbnb-123", "pre_arrival", path=tmp) == "msg_id_def"
        print("  Multiple message types: OK")

        # Test 9: Missing message ID returns None
        assert get_message_id("unknown-booking", "confirmation", path=tmp) is None
        print("  Missing message ID returns None: OK")

        # Test 10: Full state load/save
        state = load_state(path=tmp)
        assert "seen_booking_ids" in state
        assert "replied_confirmations" in state
        assert "replied_pre_arrivals" in state
        print("  Full state structure: OK")

    finally:
        tmp.unlink(missing_ok=True)

    print("state_store smoke test PASSED")
