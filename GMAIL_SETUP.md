# Gmail Conditional Review Request Setup

## What This Feature Does

When a guest leaves a review on Airbnb or VRBO, the platform sends you a notification email. This feature prevents sending redundant review reminders if a review already exists.

**Timeline:**
- Guest checks out
- You wait 5 days for them to potentially leave a review
- On day 5, the bot checks your Gmail inbox
- If a review notification email exists → skip the reminder (guest already reviewed)
- If no review email exists → send the reminder

## Your Google OAuth2 Client ID

You have provided:
```
Client ID: 142373879135-a5sqbdk9457ovfqe8fhn4i89tu66ejna.apps.googleusercontent.com
```

Use this when downloading your OAuth2 client secret JSON.

## Setup Steps (One-Time)

### Step 1: Download the OAuth2 Client Secret JSON

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Select the project associated with your Client ID
3. Navigate to **APIs & Services** → **Credentials**
4. Find your OAuth 2.0 Client ID (`142373879135-...`)
5. Click the download icon (↓) to download the JSON file
6. Save it as `gmail_client_secret.json` in the project root:
   ```
   /Users/andregranadeiro/Library/CloudStorage/OneDrive-IESEG/Property sync/gmail_client_secret.json
   ```

### Step 2: Run the Setup Script

Open terminal in the project directory and run:

```bash
cd "/Users/andregranadeiro/Library/CloudStorage/OneDrive-IESEG/Property sync"

# First, install dependencies if you haven't already
pip install -r requirements.txt

# Set the path to your client secret and run setup
GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json python setup_gmail_auth.py
```

This will:
1. Open a browser window asking you to sign in to Google
2. Ask for permission to read your Gmail inbox (read-only)
3. Save a token to `data/gmail_token.json`

### Step 3: Update `.env`

Add these two lines to your `.env` file:

```
GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json
GMAIL_OAUTH_TOKEN_JSON=./data/gmail_token.json
```

You can also use the new `!ENV` syntax if you prefer to keep secrets in the OS environment:

```
GMAIL_OAUTH_CLIENT_SECRET_JSON=!ENV:GMAIL_OAUTH_CLIENT_SECRET_JSON
GMAIL_OAUTH_TOKEN_JSON=!ENV:GMAIL_OAUTH_TOKEN_JSON
```

### Step 4: Deploy

**For local/development:**
- Commit both files and push to your repo

**For Railway (production):**
- **Option A**: Create a Railway Volume mounted at `/app/data/` to persist the token file
- **Option B**: Store the token content as a Railway secret, then the bot reads it at startup

## How It Works

### Gmail Search Query

The bot searches your Gmail inbox for:
```
from:(airbnb.com OR vrbo.com) subject:(review) after:YYYY/MM/DD before:YYYY/MM/DD
```

This matches review notification emails from either platform within 5 days of checkout.

### Decision Logic

```
Checkout happens on Day 0
↓
Day 5 at 10:00 AM: Scheduler job fires
↓
Gmail check runs:
  "Any review emails between Day 0 and Day 5?"
↓
YES → log info "Review email found" → SKIP sending review_request
NO  → log info "No review email found" → SEND review_request to guest
ERROR → log warning/error → SEND anyway (fail-open)
```

### Graceful Degradation

If Gmail is not configured or any error occurs:
- The bot will **always send** the review_request (fail-open)
- A warning/error will be logged explaining why the check failed
- The feature is **completely optional** — the bot works fine without it

## Monitoring

Check your bot logs for these messages:

**Success:**
```
INFO — Review email detected for booking 'ABC123' — skipping review_request dispatch.
INFO — No review email found for booking 'XYZ789' — dispatching review_request.
```

**Not configured:**
```
WARNING — Gmail not configured — sending review_request unconditionally for booking 'ABC123'.
```

**Errors:**
```
ERROR — Gmail check failed for booking 'ABC123': [error details] — dispatching review_request anyway.
```

## Security Notes

- **Token file** (`data/gmail_token.json`) — refresh token to access Gmail. Keep it secret!
- **Permissions** — The bot only has read-only access to your Gmail inbox
- **Scope** — Only search emails, not read content
- **No data stored** — The bot only checks if a matching email exists (yes/no), doesn't save or forward anything

## Troubleshooting

### "ModuleNotFoundError: No module named 'google_auth_oauthlib'"

Make sure you installed the updated dependencies:
```bash
pip install -r requirements.txt
```

### "Client secret file not found at: ./gmail_client_secret.json"

Download the OAuth2 client secret JSON from Google Cloud Console and save it in the project root with that exact filename.

### "Gmail not configured — sending review_request unconditionally"

Either:
1. `GMAIL_OAUTH_CLIENT_SECRET_JSON` is not set in `.env`, OR
2. The token file doesn't exist yet (run `setup_gmail_auth.py` first)

### Browser doesn't open for OAuth consent

If `setup_gmail_auth.py` doesn't open your browser automatically:
1. Copy the URL it prints in the terminal
2. Paste it into your browser manually
3. Complete the OAuth flow

### Token expired error

The bot automatically refreshes the token. If refresh fails (e.g., you revoked access):
1. Delete `data/gmail_token.json`
2. Run `setup_gmail_auth.py` again to re-authenticate

## Questions?

Review the main `PLAN.md` file for architecture details, or check `gmail_checker.py` for the implementation.
