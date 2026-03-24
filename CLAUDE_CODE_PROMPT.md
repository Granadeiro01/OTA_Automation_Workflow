# Airbnb Host Automation Bot — Claude Code Master Prompt

Paste this entire file as your first message in Claude Code, opened at the root
of the `airbnb-host-bot/` project folder. It contains the full spec, all phases,
all subtasks, all module contracts, and all coding conventions. Read everything
before writing a single line of code.

---

## 1. Project overview

You are building a **Python automation daemon** for an Airbnb/VRBO host with
one property. It runs continuously on a VPS (or Railway.app), polls two iCal
feeds every 30 minutes, detects new bookings, sends personalised message
templates via the Airbnb/VRBO messaging interface, logs every booking to Google
Sheets, and creates Google Calendar events across two dedicated calendars.

The host is a developer. Code must be production-quality: typed, logged,
idempotent, and built so each module can be run and tested independently.

---

## 2. Tech stack — exact versions

| Layer | Library | Version | Purpose |
|---|---|---|---|
| Language | Python | 3.11+ | — |
| iCal parsing | `icalendar` | 5.0.13 | Parse .ics feed content |
| HTTP | `requests` | 2.31.0 | Fetch iCal URLs |
| Templates | `Jinja2` | 3.1.4 | Render message templates |
| Google Sheets | `gspread` | 6.1.2 | Append booking rows |
| Google Calendar | `google-api-python-client` | 2.131.0 | Create calendar events |
| Google Auth | `google-auth` | 2.29.0 | Service account auth |
| Scheduler | `APScheduler` | 3.10.4 | Job scheduling + persistence |
| Env vars | `python-dotenv` | 1.0.1 | Load .env file |
| Date utils | `python-dateutil` | 2.9.0 | Date arithmetic |

All versions are pinned in `requirements.txt`. Do not upgrade without explicit instruction.

---

## 3. Infrastructure

### Runtime
- **Local dev**: run `python main.py` with `.venv` activated
- **Production**: systemd service OR Railway.app (free tier)
  - Railway: add `Procfile` with `worker: python main.py`
  - systemd: unit file at `/etc/systemd/system/airbnb-bot.service`

### Credentials
- Google APIs use a **service account** (JSON key file, path in `.env`)
- iCal feeds are public URLs (no auth needed, just HTTP GET)
- All secrets live in `.env`, loaded once at startup via `config.py`
- `.env` is **never committed** — `.env.example` is committed instead

### Persistence
- `data/state.json` — list of seen booking UIDs (prevents duplicate processing)
- `data/jobs.sqlite` — APScheduler SQLiteJobStore (survives restarts)
- Both are git-ignored

### Logging
- Python `logging` module only — no `print()` statements anywhere
- Two handlers: `StreamHandler(stdout)` + `FileHandler(logs/bot.log)`
- Format: `%(asctime)s [%(levelname)s] %(name)s — %(message)s`
- Each module gets its own named logger: `logging.getLogger(__name__)`

---

## 4. Folder structure — complete, final

```
airbnb-host-bot/
├── .env                         ← real secrets (git-ignored)
├── .env.example                 ← committed template
├── .gitignore
├── Procfile                     ← Railway: "worker: python main.py"
├── requirements.txt
├── PLAN.md
│
├── config.py                    ← Phase 0 DONE
├── models.py                    ← Phase 0 DONE
├── main.py                      ← Phase 4 (stub exists)
│
├── ical_fetcher.py              ← Phase 1
├── booking_detector.py          ← Phase 1
├── state_store.py               ← Phase 1
│
├── message_renderer.py          ← Phase 2
│
├── sheets_writer.py             ← Phase 3
├── calendar_writer.py           ← Phase 3
│
├── scheduler.py                 ← Phase 4
│
├── templates/
│   ├── confirmation.txt         ← Phase 2
│   ├── pre_arrival.txt          ← Phase 2
│   ├── checkout_reminder.txt    ← Phase 2
│   └── review_request.txt       ← Phase 2
│
├── data/
│   ├── state.json               ← runtime (git-ignored), initialised as []
│   └── jobs.sqlite              ← runtime (git-ignored)
│
└── logs/
    └── bot.log                  ← runtime (git-ignored)
```

---

## 5. The Booking data model — already built, do not change

`models.py` is complete and tested. Every other module must use it.
Never pass raw dicts between modules — always pass `Booking` objects.

```python
@dataclass
class Booking:
    booking_id: str        # iCal UID — primary key everywhere
    platform: str          # "airbnb" | "vrbo" — always lowercase
    guest_name: str        # Full name e.g. "Sarah Connor"
    guest_first_name: str  # First token of guest_name e.g. "Sarah"
    checkin_date: date
    checkout_date: date
    nights: int            # (checkout - checkin).days
    num_guests: int        # Default 1 if not in iCal
    gross_price: float     # 0.0 if not in iCal
    net_payout: float      # gross_price * (1 - host_fee_pct)
    detected_at: datetime  # When the bot first saw this booking
    raw_summary: str       # Original iCal SUMMARY, for debugging
```

Constructor: `Booking.from_ical_event(uid, platform, summary, checkin, checkout, ...)`
Sheets serialiser: `booking.to_sheets_row()` → 8-element list

iCal SUMMARY parsing rules (already implemented in `_extract_name`):
- Airbnb: `"Reserved - John Smith"` → extract after `" - "`
- VRBO: `"John Smith (VRBO)"` → extract before `" ("`

---

## 6. Environment variables — complete reference

`.env.example` (already on disk — do not modify):

```dotenv
# iCal feed URLs
AIRBNB_ICAL_URL=https://www.airbnb.com/calendar/ical/YOUR_LISTING_ID.ics
VRBO_ICAL_URL=https://www.vrbo.com/icalendar/YOUR_LISTING_ID.ics

# Google API
GOOGLE_SERVICE_ACCOUNT_JSON=./credentials.json
GOOGLE_SHEETS_ID=your_spreadsheet_id_here
GOOGLE_BOOKINGS_CALENDAR_ID=your_bookings_calendar_id@group.calendar.google.com
GOOGLE_REMINDERS_CALENDAR_ID=your_reminders_calendar_id@group.calendar.google.com

# Property details (used in message templates)
PROPERTY_NAME=My Apartment
PROPERTY_ADDRESS=123 Example Street, City
CHECKIN_TIME=15:00
CHECKOUT_TIME=11:00
WIFI_NAME=MyWifi
WIFI_PASSWORD=your_wifi_password_here
CHECKIN_INSTRUCTIONS=The keys are under the doormat at the front door.

# Airbnb host fee
AIRBNB_HOST_FEE_PCT=0.03

# Scheduler
POLL_INTERVAL_MINUTES=30
```

`config.py` is complete. Import everywhere as: `from config import config`
Access as attributes: `config.property_name`, `config.checkin_time`, etc.
`_require()` raises `EnvironmentError` if a key is missing.
Never call `os.getenv()` directly outside `config.py`.

---

## 7. Coding conventions — mandatory for every file

1. **Every function has a complete type signature.**
   No `def foo(x)` — always `def foo(x: str) -> list[Booking]`.

2. **Every function has a docstring** — minimum one line. Complex functions
   get Args / Returns / Raises sections.

3. **No magic values.** Every constant used more than once is named at module top.
   Example: `AIRBNB_STATUS_CONFIRMED: str = "CONFIRMED"`

4. **Explicit over implicit.** Prefer verbose clarity over clever one-liners.
   A reader who has never seen this codebase should understand every line
   without needing to look up library internals.

5. **Early returns over nested ifs.** Flatten control flow.

6. **All errors are logged before being raised or swallowed.**
   Never `except: pass`. Minimum: `except Exception as e: logger.error("...", exc_info=True); raise`

7. **Every module ends with `if __name__ == "__main__":` smoke test.**
   It exercises the module with real or mock data and logs/prints the result.
   This is the primary test strategy — no separate test files needed.

8. **Idempotency everywhere.**
   - `state_store.py`: booking_id already in state → skip
   - `sheets_writer.py`: booking_id already in Sheets column H → skip
   - `calendar_writer.py`: event with booking_id in description already exists → skip
   - APScheduler: `replace_existing=True` on all scheduled jobs

9. **All datetime objects are timezone-naive unless explicitly noted.**
   Use `date` (not `datetime`) for checkin/checkout. Calendar events specify
   timezone as a string parameter, not as a tzinfo on the datetime object.

10. **No module imports from a sibling whose phase is not yet complete.**
    Build and test each phase fully before starting the next.

---

## 8. Phases — full subtask breakdown

---

### Phase 0 — Scaffold ✅ COMPLETE

All files built and smoke-tested. Do not touch unless fixing a bug.

Files complete: `config.py`, `models.py`, `main.py` (stub), `requirements.txt`,
`.env.example`, `.gitignore`, `PLAN.md`, `data/state.json` (`[]`), `logs/bot.log`

Verified: `Booking.from_ical_event()` parses correctly, calculates nights and
net_payout, `to_sheets_row()` returns 8-element list in correct column order.

---

### Phase 1 — iCal poller + booking detector

Build in this order: `state_store.py` → `ical_fetcher.py` → `booking_detector.py`

---

#### `state_store.py`

Responsibility: read/write the set of already-processed booking IDs to
`data/state.json`. This is the single idempotency guard for booking detection.

```python
# Module-level constant
STATE_FILE: Path = Path(__file__).parent / "data" / "state.json"

def load_seen_ids(path: Path = STATE_FILE) -> set[str]:
    """
    Read state.json and return the set of already-processed booking IDs.

    Returns an empty set if the file is missing, empty, or malformed JSON.
    Logs a warning on malformed JSON — never raises on read errors.
    """

def save_seen_ids(ids: set[str], path: Path = STATE_FILE) -> None:
    """
    Atomically write the full set of booking IDs to state.json.

    Writes to a .tmp file first, then os.replace() to the real path.
    Serialises as a sorted JSON array for human readability.
    Raises OSError if the write fails (caller handles).
    """

def add_seen_id(booking_id: str, path: Path = STATE_FILE) -> None:
    """
    Add a single booking ID to the state file.

    Convenience wrapper: load → add → save.
    Called by main.py after a booking is fully processed.
    """
```

Smoke test (`if __name__ == "__main__"`):
```
1. Write IDs {"abc", "def", "ghi"} to a temp file
2. Read them back — assert set equality
3. add_seen_id("jkl") — read back — assert 4 IDs
4. Print "state_store smoke test passed"
```

---

#### `ical_fetcher.py`

Responsibility: fetch one iCal URL and return a list of `Booking` objects.

```python
# Module-level constants
ICAL_FETCH_TIMEOUT_SECONDS: int = 10
CONFIRMED_STATUS: str = "CONFIRMED"
PAST_CUTOFF_DAYS: int = 1  # skip events that ended more than N days ago

def fetch_ical_text(url: str, timeout_seconds: int = ICAL_FETCH_TIMEOUT_SECONDS) -> str:
    """
    HTTP GET the iCal URL and return the raw .ics text.

    Logs the URL (truncated to 60 chars) and HTTP status code.
    Raises requests.HTTPError on non-2xx responses.
    Raises requests.Timeout if no response within timeout_seconds.
    Never catches exceptions — caller decides how to handle failures.
    """

def _parse_num_guests_from_description(description: str) -> int:
    """
    Attempt to extract number of guests from iCal DESCRIPTION field.

    Airbnb format includes lines like "Guests: 2".
    Returns 1 if not found or unparseable.
    This is best-effort — never raises.
    """

def _parse_gross_price_from_description(description: str) -> float:
    """
    Attempt to extract gross price from iCal DESCRIPTION field.

    Airbnb format includes lines like "Total: $240.00" or "Total: €240.00".
    Returns 0.0 if not found or unparseable.
    This is best-effort — never raises.
    """

def parse_ical_to_bookings(
    ical_text: str,
    platform: str,
    host_fee_pct: float,
) -> list[Booking]:
    """
    Parse raw .ics text and return a list of Booking objects.

    Iterates VEVENT components only. Skips:
    - Events where STATUS != "CONFIRMED"
    - Events where DTEND is more than PAST_CUTOFF_DAYS days in the past
    - Events with missing UID, DTSTART, or DTEND

    Extracts: UID → booking_id, SUMMARY → name, DTSTART → checkin,
    DTEND → checkout, DESCRIPTION → num_guests + gross_price (best-effort).

    Logs count of events found and count skipped.
    """

def fetch_bookings_from_platform(
    url: str,
    platform: str,
    host_fee_pct: float,
) -> list[Booking]:
    """
    Public API: fetch + parse bookings for one platform.

    Composes fetch_ical_text() and parse_ical_to_bookings().
    On ANY exception: logs the error (with exc_info=True) and returns [].
    The caller (booking_detector) must never crash due to one platform failing.
    """
```

Smoke test: fetch real Airbnb iCal URL from config, print all returned bookings.

---

#### `booking_detector.py`

Responsibility: compare fresh bookings from both platforms against state and
return only the genuinely new ones.

```python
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
    """

def run_detection_cycle(
    airbnb_url: str,
    vrbo_url: str,
    host_fee_pct: float,
    state_path: Path,
) -> list[Booking]:
    """
    Full detection cycle: load state → fetch both feeds → return new bookings.

    Does NOT mark bookings as seen. Caller does that after successful processing.
    This separation ensures a crash mid-processing doesn't lose the booking.
    Logs: total found on each platform, total new detected.
    """
```

Smoke test:
```
1. Mock 3 bookings (2 Airbnb, 1 VRBO)
2. Pre-seed state with 1 Airbnb booking ID
3. Call detect_new_bookings — assert 2 returned
4. Assert sorted by checkin_date
5. Print "booking_detector smoke test passed"
```

---

### Phase 2 — Message template engine

Build templates first, then `message_renderer.py`.

---

#### Templates in `templates/`

All templates are Jinja2 `.txt` files with `{{ variable }}` merge fields.
Use `StrictUndefined` — a typo in a variable name raises an error immediately.

**Available variables in every template** (exact names, case-sensitive):
```
{{ guest_first_name }}      — e.g. "Sarah"
{{ guest_name }}            — e.g. "Sarah Connor"
{{ checkin_date }}          — formatted as "Monday 10 April 2026"
{{ checkout_date }}         — formatted as "Thursday 13 April 2026"
{{ checkin_time }}          — from config, e.g. "15:00"
{{ checkout_time }}         — from config, e.g. "11:00"
{{ nights }}                — integer e.g. 3
{{ num_guests }}            — integer e.g. 2
{{ property_name }}         — from config
{{ property_address }}      — from config
{{ wifi_name }}             — from config
{{ wifi_password }}         — from config
{{ checkin_instructions }}  — from config (full key/access paragraph)
{{ platform }}              — "Airbnb" or "VRBO" (capitalised)
```

Write warm, professional, host-to-guest tone. No corporate filler.
One blank line between paragraphs. No subject line (these are messages, not emails).

**`confirmation.txt`** — fires instantly on new booking:
- Greet by first name
- Confirm: dates, nights, number of guests, check-in time
- Tell them full check-in instructions will follow 2 days before arrival
- Express genuine welcome (one warm sentence)

**`pre_arrival.txt`** — fires 2 days before check-in at 09:00:
- Address by first name, note check-in is in 2 days
- Provide check-in time + full `{{ checkin_instructions }}`
- Provide property address
- Provide WiFi name and password
- Close with offer to answer questions

**`checkout_reminder.txt`** — fires 1 day before checkout at 09:00:
- Address by first name
- Remind: checkout tomorrow at `{{ checkout_time }}`
- Instruction: leave keys inside / on the doormat (matches check-in instructions)
- Thank them briefly
- Max 4 sentences

**`review_request.txt`** — fires 1 day after checkout at 10:00:
- Address by first name
- Thank for staying, hope they enjoyed `{{ property_name }}`
- One polite sentence asking for a review if they had a good experience
- Invite them back
- One short paragraph only — do not be pushy

---

#### `message_renderer.py`

```python
# Module-level constants
TEMPLATES_DIR: Path = Path(__file__).parent / "templates"
TEMPLATE_NAMES: tuple[str, ...] = (
    "confirmation",
    "pre_arrival",
    "checkout_reminder",
    "review_request",
)

def build_template_context(booking: Booking, cfg: "Config") -> dict[str, str | int | float]:
    """
    Build the complete Jinja2 context dict from a Booking and Config.

    Formats checkin_date and checkout_date as "Weekday D Month YYYY".
    Uses: booking.checkin_date.strftime("%A %-d %B %Y")
    Capitalises platform: booking.platform.capitalize()
    Returns a flat dict — no nested objects, no Booking or Config instances.
    All values must be directly renderable by Jinja2 (str, int, float).
    """

def render_message(template_name: str, context: dict[str, str | int | float]) -> str:
    """
    Render one Jinja2 template file and return the result as a string.

    Loads from TEMPLATES_DIR/{template_name}.txt.
    Uses Environment(autoescape=False, undefined=StrictUndefined).
    StrictUndefined: unknown variable → UndefinedError immediately.
    Returns the rendered string stripped of leading/trailing whitespace.
    Raises jinja2.TemplateNotFound if the file doesn't exist.
    Raises jinja2.UndefinedError if a variable in the template is missing from context.
    """

def render_all_messages(booking: Booking, cfg: "Config") -> dict[str, str]:
    """
    Render all 4 templates for a booking and return a dict.

    Keys: "confirmation", "pre_arrival", "checkout_reminder", "review_request"
    Values: rendered message strings.
    Raises on any template error — partial results are not returned.
    """
```

Smoke test: render all 4 templates with a mock Booking + config values, print
each rendered message with a separator. Confirm no UndefinedError.

---

### Phase 3 — Google sinks

#### Google API one-time setup (do this before writing code)

1. `console.cloud.google.com` → create project `airbnb-host-bot`
2. Enable: Google Sheets API + Google Calendar API
3. IAM → Service accounts → Create → download JSON key → save as `credentials.json`
4. Google Sheets: share spreadsheet with service account email (Editor)
5. Google Calendar: share both calendars with service account email
   ("Make changes to events")
6. Spreadsheet tab "Bookings" must have this header row:
   `Guest name | Check-in | Check-out | Nights | Guests | Net payout (€) | Platform | Booking ID`

---

#### `sheets_writer.py`

```python
# Module-level constants
SHEET_TAB_NAME: str = "Bookings"
BOOKING_ID_COLUMN_INDEX: int = 8   # Column H (1-indexed for gspread)
SHEETS_SCOPE: list[str] = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive",
]

def get_sheets_client(service_account_json_path: str) -> gspread.Client:
    """
    Authenticate with Google Sheets using a service account JSON file.

    Returns an authorised gspread Client.
    Raises FileNotFoundError if the JSON file doesn't exist.
    Raises google.auth.exceptions.GoogleAuthError on auth failure.
    """

def booking_id_already_logged(
    worksheet: gspread.Worksheet,
    booking_id: str,
) -> bool:
    """
    Check whether a booking_id already exists in column H of the worksheet.

    Reads all values from column BOOKING_ID_COLUMN_INDEX.
    Returns True if booking_id appears in any row. Case-sensitive match.
    This is the Sheets idempotency guard.
    """

def append_booking_row(
    spreadsheet_id: str,
    booking: Booking,
    service_account_json_path: str,
) -> None:
    """
    Append one booking as a new row in the Bookings sheet.

    Opens spreadsheet_id → opens SHEET_TAB_NAME worksheet.
    Checks idempotency: if booking_id already present, logs warning and returns.
    Otherwise: appends booking.to_sheets_row() as a new row.
    Logs success with: guest_name, booking_id, row number appended.

    Row format (8 columns, matches header):
    [guest_name, checkin_iso, checkout_iso, nights, num_guests,
     net_payout, platform_capitalised, booking_id]
    """
```

Smoke test: append one mock row with a unique booking_id, verify it appears in
the spreadsheet, then call again with same booking_id and verify no duplicate.

---

#### `calendar_writer.py`

```python
# Module-level constants
CALENDAR_SCOPE: str = "https://www.googleapis.com/auth/calendar"
BOOKING_EVENT_COLOR_ID: str = "2"    # Sage green
PRE_ARRIVAL_COLOR_ID: str = "5"      # Banana yellow
CHECKOUT_COLOR_ID: str = "6"         # Tangerine
DEFAULT_TIMEZONE: str = "Europe/Brussels"
REMINDER_DURATION_MINUTES: int = 30

def get_calendar_service(service_account_json_path: str) -> Resource:
    """
    Authenticate and return an authorised Google Calendar API Resource.

    Raises FileNotFoundError if the JSON file doesn't exist.
    Raises google.auth.exceptions.GoogleAuthError on auth failure.
    """

def event_already_exists(
    service: Resource,
    calendar_id: str,
    booking_id: str,
) -> bool:
    """
    Check whether a calendar event for this booking_id already exists.

    Searches events using q=booking_id (full-text search).
    Returns True if any event found. This is the Calendar idempotency guard.
    """

def create_booking_event(
    service: Resource,
    calendar_id: str,
    booking: Booking,
) -> str:
    """
    Create an all-day booking block event in the Bookings calendar.

    Checks idempotency first. Returns existing event ID if already exists.

    Event spec:
      summary:     "{guest_first_name} — {nights} nights"
      start:       {"date": checkin_date.isoformat()}
      end:         {"date": checkout_date.isoformat()}  ← exclusive end
      description: "Booking ID: {booking_id}\\nPlatform: {platform}\\n
                    Guests: {num_guests}\\nNet payout: €{net_payout}"
      colorId:     BOOKING_EVENT_COLOR_ID

    Returns the event ID (str).
    Logs: created event summary + event ID.
    """

def create_reminder_events(
    service: Resource,
    calendar_id: str,
    booking: Booking,
    timezone: str = DEFAULT_TIMEZONE,
) -> list[str]:
    """
    Create two timed reminder events in the Reminders calendar.

    Both events: 09:00 local time, REMINDER_DURATION_MINUTES duration.
    Checks idempotency before each creation.

    Event 1 — Pre-arrival:
      summary:     "Pre-arrival: {guest_first_name}"
      date:        checkin_date - 2 days
      description: "Send pre-arrival message.\\nBooking ID: {booking_id}"
      colorId:     PRE_ARRIVAL_COLOR_ID

    Event 2 — Checkout reminder:
      summary:     "Checkout: {guest_first_name}"
      date:        checkout_date - 1 day
      description: "Send checkout reminder.\\nBooking ID: {booking_id}"
      colorId:     CHECKOUT_COLOR_ID

    Returns list of created/existing event IDs.
    """

def write_booking_to_calendars(
    booking: Booking,
    bookings_cal_id: str,
    reminders_cal_id: str,
    service_account_json_path: str,
) -> None:
    """
    Public API: write one booking to both calendars.

    Creates: 1 booking block event + 2 reminder events.
    Logs all event IDs created.
    On failure of either calendar: logs error with exc_info=True, does not raise.
    (A calendar failure should not block Sheets write or state update.)
    """
```

Smoke test: call `write_booking_to_calendars` with a mock booking and real
calendar IDs. Verify 3 events appear in Google Calendar UI. Call again — verify
no duplicates created.

---

### Phase 4 — Scheduler + main orchestrator

---

#### `scheduler.py`

```python
# Module-level constants
JOBS_DB_PATH: Path = Path(__file__).parent / "data" / "jobs.sqlite"
SCHEDULER_TIMEZONE: str = "Europe/Brussels"
EXECUTOR_MAX_WORKERS: int = 4

def get_scheduler() -> BackgroundScheduler:
    """
    Create and configure an APScheduler BackgroundScheduler.

    JobStore: SQLiteJobStore at JOBS_DB_PATH (jobs survive process restart).
    Executor: ThreadPoolExecutor with EXECUTOR_MAX_WORKERS workers.
    Timezone: SCHEDULER_TIMEZONE.
    Does NOT start the scheduler — returns it ready to have jobs added.
    """

def schedule_messages_for_booking(
    scheduler: BackgroundScheduler,
    booking: Booking,
    dispatch_fn: Callable[[str, str], None],
    renderer_fn: Callable[[str, dict], str],
    template_context: dict[str, str | int | float],
) -> None:
    """
    Schedule 3 delayed message-dispatch jobs for one booking.

    Job 1 — Pre-arrival (id: "pre_arrival_{booking_id}"):
      run_date = datetime.combine(checkin_date - timedelta(days=2), time(9, 0))
      calls: dispatch_fn("pre_arrival", renderer_fn("pre_arrival", template_context))

    Job 2 — Checkout reminder (id: "checkout_reminder_{booking_id}"):
      run_date = datetime.combine(checkout_date - timedelta(days=1), time(9, 0))
      calls: dispatch_fn("checkout_reminder", renderer_fn("checkout_reminder", template_context))

    Job 3 — Review request (id: "review_request_{booking_id}"):
      run_date = datetime.combine(checkout_date + timedelta(days=1), time(10, 0))
      calls: dispatch_fn("review_request", renderer_fn("review_request", template_context))

    All jobs use replace_existing=True (safe to re-run on same booking).
    If run_date is in the past: log a warning and skip that job (do not schedule).
    The confirmation message is NOT scheduled here — it fires immediately in main.py.
    """
```

Smoke test: schedule 3 jobs for a mock booking with a future date. Inspect
`scheduler.get_jobs()` and assert 3 jobs exist with correct IDs.

---

#### `main.py` — final implementation

```python
# Module-level constants
STATE_FILE: Path = Path(__file__).parent / "data" / "state.json"

def dispatch_message(template_name: str, message_text: str) -> None:
    """
    Dispatch a rendered message to the guest.

    Current implementation: log the full message text at INFO level.
    Future: send via Gmail reply-by-email to Airbnb/VRBO thread.

    Always logs the template name and first 80 chars of message as preview.
    Never raises — a dispatch failure must not abort the booking pipeline.
    """

def process_new_booking(
    booking: Booking,
    cfg: "Config",
    scheduler: BackgroundScheduler,
    state_path: Path = STATE_FILE,
) -> None:
    """
    Full pipeline for one newly-detected booking. Steps run in this order:

    1. Build template context (message_renderer.build_template_context)
    2. Render + dispatch confirmation message immediately
    3. Append row to Google Sheets (sheets_writer.append_booking_row)
    4. Write events to Google Calendar (calendar_writer.write_booking_to_calendars)
    5. Schedule 3 delayed message jobs (scheduler.schedule_messages_for_booking)
    6. Mark booking as seen: state_store.add_seen_id — ALWAYS LAST

    Step 6 is intentionally last. If any earlier step raises, the booking is
    NOT marked as seen and will be retried on the next poll cycle.

    Steps 3 and 4 have their own error handling (they log and continue).
    Steps 1, 2, 5 failures are logged and the exception is re-raised so
    step 6 is not reached.

    Logs: booking repr at start, "fully processed" at end.
    """

def run_poll_cycle(
    cfg: "Config",
    scheduler: BackgroundScheduler,
    state_path: Path = STATE_FILE,
) -> None:
    """
    One complete poll + process cycle.

    1. run_detection_cycle() → list of new bookings
    2. For each new booking: process_new_booking()
    3. Log summary: "Poll complete — {N} new bookings processed."

    Never raises. All exceptions in process_new_booking are caught here,
    logged with exc_info=True, and the cycle continues with the next booking.
    """

def main() -> None:
    """
    Entry point. Starts the scheduler and poll loop.

    1. Log startup banner: Python version, config summary (no secrets),
       poll interval, scheduler timezone
    2. Initialise scheduler via get_scheduler(), start it
    3. Schedule run_poll_cycle as IntervalTrigger every
       cfg.poll_interval_minutes minutes, id="poll_cycle"
    4. Run one immediate poll cycle (don't wait for first interval)
    5. Block: keep process alive (scheduler runs in background threads)
    6. On KeyboardInterrupt: scheduler.shutdown(wait=False), log clean shutdown
    7. On any startup exception: log critical + traceback, sys.exit(1)
    """
```

---

## 9. Google Sheets column schema

Spreadsheet tab name: `Bookings`
Must have this header row before first run:

| A | B | C | D | E | F | G | H |
|---|---|---|---|---|---|---|---|
| Guest name | Check-in | Check-out | Nights | Guests | Net payout (€) | Platform | Booking ID |

`booking.to_sheets_row()` returns values in this exact column order.
Check-in and Check-out are ISO date strings (`YYYY-MM-DD`).

---

## 10. Google Calendar event spec

**Bookings calendar** — one all-day event per booking:
```
summary:     "{guest_first_name} — {nights} nights"
start:       { "date": "YYYY-MM-DD" }          ← check-in date
end:         { "date": "YYYY-MM-DD" }          ← check-out date (exclusive)
description: "Booking ID: {booking_id}\nPlatform: {platform}\nGuests: {num_guests}\nNet payout: €{net_payout}"
colorId:     "2"  (sage green)
```

**Reminders calendar** — two timed events per booking:
```
Pre-arrival (checkin - 2 days at 09:00):
  summary:     "Pre-arrival: {guest_first_name}"
  start:       { "dateTime": "YYYY-MM-DDT09:00:00", "timeZone": "Europe/Brussels" }
  end:         { "dateTime": "YYYY-MM-DDT09:30:00", "timeZone": "Europe/Brussels" }
  description: "Send pre-arrival message.\nBooking ID: {booking_id}"
  colorId:     "5"  (banana yellow)

Checkout reminder (checkout - 1 day at 09:00):
  summary:     "Checkout: {guest_first_name}"
  start:       { "dateTime": "YYYY-MM-DDT09:00:00", "timeZone": "Europe/Brussels" }
  end:         { "dateTime": "YYYY-MM-DDT09:30:00", "timeZone": "Europe/Brussels" }
  description: "Send checkout reminder.\nBooking ID: {booking_id}"
  colorId:     "6"  (tangerine)
```

---

## 11. Error handling policy

| Situation | Behaviour |
|---|---|
| iCal URL unreachable / timeout | Log error, return `[]`, continue cycle |
| iCal parse error on one event | Log warning + raw SUMMARY, skip that event |
| Google Sheets auth failure | Log error + traceback, skip Sheets step |
| Google Sheets duplicate booking_id | Log warning, return early (no append) |
| Google Calendar auth failure | Log error + traceback, skip Calendar step |
| Calendar event already exists | Log debug, return existing ID |
| Booking already in state.json | Log debug, skip silently |
| Scheduled job run_date in past | Log warning, skip job (do not schedule) |
| Any step in process_new_booking fails | Log critical + traceback, do NOT mark seen |
| `config.py` missing required var | Raise EnvironmentError immediately at startup |
| Unhandled exception in main() | Log critical + traceback, sys.exit(1) |

---

## 12. Build order — strictly sequential

```
Phase 0  ✅ DONE
  config.py, models.py verified

Phase 1  ← START HERE
  state_store.py      → smoke test: write/read/add IDs
  ical_fetcher.py     → smoke test: fetch real iCal URL, print bookings
  booking_detector.py → smoke test: mock bookings, assert deduplication

Phase 2
  templates/*.txt     → write all 4 template files
  message_renderer.py → smoke test: render all 4 with mock booking

Phase 3
  sheets_writer.py    → smoke test: append + idempotency check
  calendar_writer.py  → smoke test: 3 events created, no duplicates on re-run

Phase 4
  scheduler.py        → smoke test: 3 jobs scheduled, inspect job store
  main.py             → integration test: full cycle with real iCal URLs
```

Each phase gate: the `if __name__ == "__main__":` smoke test must pass before
starting the next file. Do not skip gates.

---

## 13. Deployment — Procfile + systemd

**Railway.app** (`Procfile` in project root):
```
worker: python main.py
```
Set all `.env` variables as Railway environment variables (not a file).

**systemd** (`/etc/systemd/system/airbnb-bot.service`):
```ini
[Unit]
Description=Airbnb host automation bot
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/airbnb-host-bot
EnvironmentFile=/home/ubuntu/airbnb-host-bot/.env
ExecStart=/home/ubuntu/airbnb-host-bot/.venv/bin/python main.py
Restart=on-failure
RestartSec=30

[Install]
WantedBy=multi-user.target
```

---

## 14. Instructions for Claude Code

1. **Read this entire document before writing any code.**

2. **Start with Phase 1, `state_store.py` first** — it has no external deps
   and establishes the idempotency pattern used by everything else.

3. **After completing each file, run its smoke test** and confirm the output
   before moving to the next file.

4. **Follow Section 7 conventions on every function**: type hints, docstrings,
   named constants, logged errors, early returns, deterministic return types.

5. **Do not invent new abstractions.** The module contracts above are the spec.
   Implement exactly what is described — no more, no less.

6. **Do not change `config.py` or `models.py`** (Phase 0). They are complete.
   If a later phase reveals a needed change, flag it explicitly.

7. **One file at a time.** Announce which file you are building, write it
   completely including the smoke test block, then stop and wait for the
   smoke test to be confirmed before proceeding.

8. **If a library behaves differently than described** (API changed, method
   renamed, etc.) — flag it, describe the discrepancy, propose the correct
   implementation, and wait for approval before proceeding.

---

*End of spec. Begin with Phase 1: build `state_store.py`.*
