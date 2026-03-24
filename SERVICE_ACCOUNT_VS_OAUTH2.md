# Service Account vs OAuth2: What's the Difference?

## Your Situation

You have `credentials.json` which is a **Service Account** credential.
You need `gmail_client_secret.json` which is an **OAuth2 Desktop Application** credential.

**These are DIFFERENT things and both can coexist.**

---

## Comparison

### Service Account (What You Have)

**File:** `credentials.json`
**Purpose:** Sheets/Calendar API
**Type:** `"type": "service_account"`

```json
{
  "type": "service_account",
  "project_id": "airbnb-bot-491210",
  "private_key_id": "...",
  "private_key": "-----BEGIN PRIVATE KEY-----...",
  "client_email": "granadeiroproperty@airbnb-bot-491210.iam.gserviceaccount.com",
  "client_id": "103400389005596796989",
  ...
}
```

**Authentication:** Uses private key (server-to-server, no user login)
**Use Case:** App accessing Google Sheets/Calendar on behalf of a service account
**Permissions:** Granted via Google Cloud IAM
**Who Uses It:** Your bot automatically

---

### OAuth2 Desktop Application (What You Need)

**File:** `gmail_client_secret.json`
**Purpose:** Gmail API (with user consent)
**Type:** `"installed"` (Desktop app)

```json
{
  "installed": {
    "client_id": "142373879135-a5sqbdk9457ovfqe8fhn4i89tu66ejna.apps.googleusercontent.com",
    "client_secret": "GOCSPX-...",
    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
    "token_uri": "https://oauth2.googleapis.com/token",
    ...
  }
}
```

**Authentication:** Opens browser for user to log in (user consent)
**Use Case:** App accessing Gmail on behalf of the logged-in user
**Permissions:** Granted by user clicking "Allow" in browser
**Who Uses It:** Your bot asks permission once, stores token for future

---

## Why You Need Both

| API | Credential Type | Your Files |
|-----|-----------------|------------|
| Google Sheets | Service Account | `credentials.json` ✓ (have it) |
| Google Calendar | Service Account | `credentials.json` ✓ (have it) |
| Gmail | OAuth2 Desktop App | `gmail_client_secret.json` ✗ (need to create) |

The bot uses different credentials for different APIs because they have different security models.

---

## Flow Comparison

### Service Account Flow (Sheets/Calendar)
```
Bot starts
  ↓
Reads credentials.json (has private key built-in)
  ↓
Authenticates directly to Google using private key
  ↓
No human approval needed
  ↓
Can read/write Sheets and Calendar
```

### OAuth2 Flow (Gmail)
```
Bot starts
  ↓
Reads gmail_client_secret.json (has public client ID)
  ↓
First time only:
  - Opens browser
  - User logs in with Google
  - User clicks "Allow" to grant Gmail access
  - Token saved to data/gmail_token.json
  ↓
Future times:
  - Uses saved token (no browser needed)
  ↓
Can read Gmail
```

---

## Why Gmail Requires OAuth2

**Gmail API doesn't allow service accounts.** This is by design:
- Gmail is personal/sensitive data
- Google wants explicit user consent
- Service accounts require domain-wide delegation (complicated)
- OAuth2 is simpler for personal Gmail

---

## Creating Your OAuth2 Credential

You have the right project (`airbnb-bot-491210`).
You just need to create a new credential **in the same project**.

### In Google Cloud Console:

1. Make sure project is: `airbnb-bot-491210` ✓
2. Go to: **APIs & Services** → **Credentials**
3. Click: **+ Create Credentials**
4. Select: **OAuth Client ID**
5. Type: **Desktop application** ← Important!
6. Name: `Gmail Review Checker` (optional)
7. Click: **Create**
8. Click: **Download** (the JSON file)
9. Save as: `gmail_client_secret.json`

That's it! The credential is created in your existing project.

---

## After You Create It

Two files will exist in your project:

```
/Users/andregranadeiro/Library/CloudStorage/OneDrive-IESEG/Property sync/
├── credentials.json              ← Service account (Sheets/Calendar)
├── gmail_client_secret.json      ← OAuth2 (Gmail) [you're creating]
└── data/
    └── gmail_token.json          ← Token created by setup script
```

Both `.json` files are needed. They serve different purposes.

---

## Security Note

- **credentials.json** — Contains private key, keep it secret
- **gmail_client_secret.json** — Contains client secret, keep it secret
- **data/gmail_token.json** — Contains refresh token, keep it secret

All three should be in `.gitignore` and never committed to public repos.

Your `.gitignore` likely already excludes these. ✓

---

## Summary

| Item | Status | Next Step |
|------|--------|-----------|
| Service Account (Sheets/Calendar) | ✓ Have it | Nothing needed |
| OAuth2 (Gmail) | ✗ Need to create | Follow QUICK_OAUTH_SETUP.md |
| Gmail API enabled | ? Check | Enable if needed (see QUICK_OAUTH_SETUP.md) |

Both live in the same Google Cloud project: `airbnb-bot-491210`

Both are needed for the bot to work.

---

## Questions?

- **"Can I use my service account for Gmail?"** No, Gmail requires OAuth2.
- **"Do I need a second Google Cloud project?"** No, create both credentials in the same project.
- **"Is this extra step permanent?"** One-time setup. After that, the bot uses saved token automatically.
- **"Who logs in?"** You do, once. You're granting permission to access your Gmail inbox.
