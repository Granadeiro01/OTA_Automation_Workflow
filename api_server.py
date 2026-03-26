"""
api_server.py — Simple Flask API for frontend dashboard.

Public API:
  run_api_server(port=8000)

Endpoints:
  GET /api/bookings - Returns JSON with booking status for dashboard

This is a minimal server to serve state.json data to the frontend.
Can be run in a separate thread alongside the main bot.
"""

import logging
from pathlib import Path
from flask import Flask, jsonify
from flask_cors import CORS

from state_store import load_state, STATE_FILE

logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)  # Enable CORS for localhost frontend


@app.route("/api/bookings", methods=["GET"])
def get_bookings():
    """
    Get all bookings with their message send status.

    Returns JSON:
    {
      "bookings": [
        {
          "booking_id": "airbnb-123",
          "status": {
            "confirmation": True,      # True = sent, False = not sent
            "pre_arrival": True,
            "checkout_reminder": False,
            "review_request": False
          }
        },
        ...
      ]
    }
    """
    try:
        state = load_state(STATE_FILE)

        # Build list of bookings with their send status
        bookings = []
        seen_ids = set(state.get("seen_booking_ids", []))

        for booking_id in seen_ids:
            booking_data = {
                "booking_id": booking_id,
                "status": {
                    "confirmation": booking_id in state.get("replied_confirmations", {}),
                    "pre_arrival": booking_id in state.get("replied_pre_arrivals", {}),
                    "checkout_reminder": booking_id in state.get("replied_checkouts", {}),
                    "review_request": booking_id in state.get("replied_reviews", {}),
                },
            }
            bookings.append(booking_data)

        # Sort by booking_id for consistent ordering
        bookings.sort(key=lambda x: x["booking_id"])

        return jsonify({"bookings": bookings, "timestamp": str(Path(STATE_FILE).stat().st_mtime)})

    except Exception as e:
        logger.error("Error getting bookings: %s", e, exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route("/api/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok"})


def run_api_server(port: int = 8000, debug: bool = False):
    """
    Start the Flask API server.

    Args:
        port: Port to listen on (default 8000)
        debug: Enable debug mode (default False)
    """
    logger.info("Starting API server on http://localhost:%d", port)
    app.run(host="127.0.0.1", port=port, debug=debug)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s — %(message)s")
    run_api_server(port=8000, debug=True)
