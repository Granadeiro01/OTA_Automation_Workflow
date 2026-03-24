"""
state_store.py — Persist the set of already-processed booking IDs.

Uses data/state.json as the backing store.
All writes are atomic (write-to-tmp then os.replace).
"""

import json
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

STATE_FILE: Path = Path(__file__).parent / "data" / "state.json"


def load_seen_ids(path: Path = STATE_FILE) -> set[str]:
    """
    Read state.json and return the set of already-processed booking IDs.

    Returns an empty set if the file is missing, empty, or malformed JSON.
    Logs a warning on malformed JSON — never raises on read errors.
    """
    if not path.exists():
        logger.debug("State file not found at %s — returning empty set", path)
        return set()

    try:
        raw = path.read_text(encoding="utf-8").strip()
        if not raw:
            return set()
        data = json.loads(raw)
        if not isinstance(data, list):
            logger.warning(
                "State file %s contains unexpected type %s — returning empty set",
                path,
                type(data).__name__,
            )
            return set()
        return set(data)
    except json.JSONDecodeError as e:
        logger.warning("State file %s is malformed JSON (%s) — returning empty set", path, e)
        return set()


def save_seen_ids(ids: set[str], path: Path = STATE_FILE) -> None:
    """
    Atomically write the full set of booking IDs to state.json.

    Writes to a .tmp file first, then os.replace() to the real path.
    Serialises as a sorted JSON array for human readability.

    Raises:
        OSError: if the write fails (caller handles).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")

    try:
        tmp_path.write_text(
            json.dumps(sorted(ids), indent=2),
            encoding="utf-8",
        )
        os.replace(tmp_path, path)
        logger.debug("Saved %d booking IDs to %s", len(ids), path)
    except OSError:
        # Clean up temp file if it exists, then re-raise so caller can handle
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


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

    finally:
        tmp.unlink(missing_ok=True)

    print("state_store smoke test PASSED")
