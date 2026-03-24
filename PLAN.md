# Airbnb Host Bot — Build Plan

## Status

| Phase | Status | Files |
|-------|--------|-------|
| 0 — Scaffold | ✅ COMPLETE | config.py, models.py, main.py (stub) |
| 1 — iCal poller | ✅ COMPLETE | state_store.py, ical_fetcher.py, booking_detector.py |
| 2 — Messaging | ✅ COMPLETE | templates/*.txt, message_renderer.py |
| 3 — Google sinks | ✅ COMPLETE | sheets_writer.py, calendar_writer.py |
| 4 — Scheduler | ✅ COMPLETE | scheduler.py, main.py (full) |
| 5 — Conditional review request | ✅ COMPLETE | gmail_checker.py, scheduler.py, setup_gmail_auth.py |

## Architecture

```
main.py (orchestrator)
  └── run_poll_cycle()
        ├── booking_detector.run_detection_cycle()
        │     ├── ical_fetcher.fetch_bookings_from_platform() × 2
        │     └── state_store.load_seen_ids()
        └── process_new_booking() for each new booking
              ├── message_renderer.render_all_messages()
              ├── sheets_writer.append_booking_row()
              ├── calendar_writer.write_booking_to_calendars()
              ├── scheduler.schedule_messages_for_booking()
              └── state_store.add_seen_id()
```

## Idempotency guards

- `state_store.py` — primary guard: booking UID in state.json → skip entirely
- `sheets_writer.py` — secondary: booking_id in column H → skip append
- `calendar_writer.py` — secondary: event with booking_id in description → skip create
- `scheduler.py` — `replace_existing=True` on all jobs

## Gmail Conditional Review Request (Phase 5)

### Logic
The bot now checks if a guest has already left a review before sending the `review_request` message:
- **Check timing**: `checkout_date + 5 days` at 10:00 (changed from +1 day)
- **Search**: Gmail inbox for emails from Airbnb/VRBO with "review" in subject
- **Result**: If found → skip dispatch (log INFO); if not found → dispatch

### Setup (One-Time)
1. Download OAuth2 client secret JSON from [Google Cloud Console](https://console.cloud.google.com):
   - Create OAuth 2.0 Client ID → Desktop application
2. Run setup script locally (requires browser):
   ```bash
   GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json python setup_gmail_auth.py
   ```
   This generates `data/gmail_token.json`
3. Set environment variables:
   ```
   GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json
   GMAIL_OAUTH_TOKEN_JSON=./data/gmail_token.json
   ```

### Graceful Degradation
If Gmail is not configured, the bot sends `review_request` unconditionally with a WARNING log entry. This ensures the feature is optional — the bot works fine without it.

### Files
- **gmail_checker.py** — Gmail API integration (public: `check_for_review_email()`)
- **scheduler.py** — Modified `review_request` job (uses `make_review_request_callback()`)
- **setup_gmail_auth.py** — One-time OAuth2 setup utility

## Deployment

- **Railway.app**: set env vars in dashboard, Procfile already present
- **systemd**: see `/etc/systemd/system/airbnb-bot.service` example in spec
- **Gmail token**: commit `data/gmail_token.json` to repo OR store as Railway secret volume
