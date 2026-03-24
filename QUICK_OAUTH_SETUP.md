# Quick OAuth2 Setup Guide

## What You Have vs. What You Need

**What you have:** `credentials.json` — A **Service Account** (used by Google Sheets/Calendar API)
- Uses private key authentication
- Good for server-to-server communication
- NOT suitable for Gmail (can't read inboxes)

**What you need:** OAuth2 **Client Secret JSON** — A **Desktop Application** credential
- Uses user authentication (opens browser for login)
- Good for accessing personal Gmail inbox
- Different from service account

## Quick Setup (5 minutes)

### Step 1: Go to Google Cloud Console
**URL:** https://console.cloud.google.com/apis/credentials

### Step 2: Check Your Project
At the top left, make sure you're in project: **`airbnb-bot-491210`**
(This is the project ID from your credentials.json)

### Step 3: Create OAuth2 Credential
1. Click blue **"+ Create Credentials"** button (top)
2. Select **"OAuth Client ID"**
3. Choose Application Type: **"Desktop application"**
4. Name it: `Gmail Review Checker` (optional)
5. Click **"Create"**

### Step 4: Download the JSON
A popup appears with your new Client ID. Click the **Download** button (⬇️).

The downloaded file will be named something like:
```
client_secret_142373879135-a5sqbdk9457ovfqe8fhn4i89tu66ejna.apps.googleusercontent.com.json
```

### Step 5: Rename and Place
```bash
cd "/Users/andregranadeiro/Library/CloudStorage/OneDrive-IESEG/Property sync"

# Rename the downloaded file to:
mv ~/Downloads/client_secret_*.json ./gmail_client_secret.json

# Verify it's there:
ls -la gmail_client_secret.json
```

### Step 6: Run Setup
```bash
GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json python setup_gmail_auth.py
```

This will:
- Open your browser for Google login
- Ask permission to read Gmail
- Save token to `data/gmail_token.json`

### Step 7: Update .env
Add to `.env`:
```
GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json
GMAIL_OAUTH_TOKEN_JSON=./data/gmail_token.json
```

Done! ✓

---

## If You're Stuck

### "I can't find the Create Credentials button"
- Make sure you're at: https://console.cloud.google.com/apis/credentials
- You need to be signed in
- The button is blue at the top of the page

### "I don't see OAuth Client ID option"
1. Check if **Gmail API is enabled**:
   - Go to: https://console.cloud.google.com/apis/library
   - Search for "Gmail API"
   - Click it and click "Enable"
2. Go back to Credentials and try again

### "I need to configure Consent Screen first"
If you get this error:
1. Click "Configure Consent Screen"
2. Select "External"
3. Fill in App name: `Gmail Review Checker`
4. Fill in User support email: your@email.com
5. Click "Save and Continue"
6. Skip optional fields
7. Click "Save and Continue"
8. Add your email as test user (optional)
9. Click "Back to Credentials"
10. Now try creating OAuth2 credential again

### "The downloaded file looks wrong"
The file should start with:
```json
{
  "installed": {
    "client_id": "142373879135-...",
```

NOT:
```json
{
  "type": "service_account",
```

If it starts with `"type": "service_account"`, that's your existing Sheets/Calendar credential. You need a different one.

---

## Summary

| What | Location | Purpose |
|------|----------|---------|
| `credentials.json` | Project root | Google Sheets/Calendar API (existing) |
| `gmail_client_secret.json` | Project root | Gmail API (you need to create) |
| `data/gmail_token.json` | Created by setup script | Gmail authentication token |

Both can coexist. Your bot uses both.

---

## Once You Have the File

Test it works:
```bash
python test_gmail_oauth.py
```

Then run setup:
```bash
GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json python setup_gmail_auth.py
```

The browser will open and ask you to sign in. Sign in with the Google account that owns your Airbnb/VRBO listings (the one that receives review emails).

Done! 🎉
