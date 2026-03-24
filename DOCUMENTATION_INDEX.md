# Gmail Conditional Review Request — Complete Documentation

## Start Here 👇

Pick ONE based on your situation:

### I Want the Fast Path (5 min read)
**→ Read: `README_GMAIL.md`**
- Overview of what's done
- Quick start steps
- FAQ section

### I Want Step-by-Step Instructions
**→ Read: `SETUP_CHECKLIST.md`**
- Numbered checklist format
- Clear phases (1-5)
- Common issues section

### I Can't Find the OAuth File
**→ Read: `DOWNLOAD_OAUTH_CREDENTIALS.md`**
- Detailed Google Cloud Console navigation
- Screenshot-like instructions
- Troubleshooting section
- "You have vs. you need" section

### I Want Visual Guides
**→ Read: `OAUTH_VISUAL_GUIDE.txt`**
- ASCII diagrams and boxes
- Shows exact UI elements
- Step-by-step with visuals

### I Want the Quick Version
**→ Read: `QUICK_OAUTH_SETUP.md`**
- Condensed checklist
- Essential steps only
- Fallback troubleshooting

### I Want to Understand the Differences
**→ Read: `SERVICE_ACCOUNT_VS_OAUTH2.md`**
- Why you have credentials.json
- Why you need gmail_client_secret.json
- Why they're different
- When each is used

### I Want Technical Details
**→ Read: `GMAIL_SETUP.md`**
- Security notes
- Gmail search query format
- Decision logic
- Monitoring instructions

### I Already Did the Setup
**→ Read: `OAUTH_TEST_REPORT.md`**
- Verification that all systems work
- Test results summary
- What it means

---

## Timeline

**Total setup time: ~10 minutes**

Breakdown:
- Getting OAuth2 file: 5 min (mostly clicking)
- Running setup script: 1 min (automatic)
- Updating .env: 1 min
- Deploy: 2 min

Code implementation: ✓ 100% COMPLETE

---

## Files Delivered

### Implementation (Code)

| File | Purpose | Lines |
|------|---------|-------|
| `gmail_checker.py` | Gmail API integration | 170 |
| `scheduler.py` | Modified for conditional logic | 50 changes |
| `setup_gmail_auth.py` | OAuth2 one-time setup | 80 |
| `test_gmail_oauth.py` | Configuration validation | 200 |
| `config.py` | Added Gmail OAuth fields | 5 changes |
| `main.py` | Pass config to scheduler | 1 change |
| `requirements.txt` | Added google-auth-oauthlib | 1 addition |

### Documentation (Guides)

| File | Audience | Length |
|------|----------|--------|
| `README_GMAIL.md` | Everyone (start here) | 1 page |
| `SETUP_CHECKLIST.md` | Detail-oriented | 2 pages |
| `QUICK_OAUTH_SETUP.md` | Impatient people | 1 page |
| `OAUTH_VISUAL_GUIDE.txt` | Visual learners | 2 pages |
| `SERVICE_ACCOUNT_VS_OAUTH2.md` | Technical readers | 2 pages |
| `DOWNLOAD_OAUTH_CREDENTIALS.md` | If you're stuck | 3 pages |
| `GMAIL_SETUP.md` | Security-conscious | 2 pages |
| `OAUTH_TEST_REPORT.md` | After setup | 1 page |
| `GMAIL_CHECKLIST.txt` | Quick reference | 1 page |

---

## How It Works (Summary)

```
Booking detected
  ↓
schedule_messages_for_booking()
  ├─ pre_arrival (checkin - 2 days)
  ├─ checkout_reminder (checkout - 1 day)
  └─ review_request (checkout + 5 days) ← CONDITIONAL
       ↓
     Gmail check:
       "Any review emails in past 5 days?"
       ↓
       YES → Skip dispatch
       NO → Send dispatch
       ERROR → Send anyway (fail-open)
```

---

## Key Features

✓ **No Code Needed** — Already implemented
✓ **One-Time Setup** — Token saved automatically
✓ **Graceful Fallback** — Always sends if Gmail unavailable
✓ **Read-Only** — Never modifies Gmail
✓ **Secure** — User-initiated OAuth2
✓ **Smart Timing** — Waits 5 days for review to arrive
✓ **Transparent** — Logs what it's doing

---

## Testing

Before deployment:
```bash
python test_gmail_oauth.py
```

After setup:
```bash
python -c "from gmail_checker import check_for_review_email; print('✓ Ready')"
```

---

## Quick Links

- **Google Cloud Console:** https://console.cloud.google.com/apis/credentials
- **Your Project:** airbnb-bot-491210
- **Your Client ID:** 142373879135-a5sqbdk9457ovfqe8fhn4i89tu66ejna.apps.googleusercontent.com

---

## Configuration

After setup, your `.env` will have:
```
GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json
GMAIL_OAUTH_TOKEN_JSON=./data/gmail_token.json
```

Both optional — bot works fine without them.

---

## Troubleshooting Flow

```
Error → Run test_gmail_oauth.py
  ↓
Still stuck? → Check SETUP_CHECKLIST.md "Common Issues"
  ↓
Still stuck? → Check DOWNLOAD_OAUTH_CREDENTIALS.md
  ↓
Still stuck? → Check SERVICE_ACCOUNT_VS_OAUTH2.md
```

---

## FAQ

**Q: Which guide should I read?**
A: `README_GMAIL.md` if short on time. Otherwise `SETUP_CHECKLIST.md`.

**Q: How long does setup take?**
A: ~10 minutes, mostly Google Cloud UI navigation.

**Q: Do I need to do anything after setup?**
A: No. Token is saved. Bot uses it automatically.

**Q: What if Gmail API breaks?**
A: Bot sends review_request anyway. See logs for details.

**Q: Can I disable this feature?**
A: Yes. Leave `GMAIL_OAUTH_CLIENT_SECRET_JSON` empty in .env.

**Q: Is my Gmail password needed?**
A: No. OAuth2 means Google handles login, bot doesn't see password.

---

## Success Criteria

Setup is complete when:
- [ ] `gmail_client_secret.json` exists in project root
- [ ] `python test_gmail_oauth.py` shows all tests passing
- [ ] `data/gmail_token.json` was created by setup script
- [ ] `.env` has both Gmail variables
- [ ] Bot logs show "Gmail check completed" messages

---

## Files to Read in Order

1. **`README_GMAIL.md`** ← Start here
2. Then pick ONE:
   - `SETUP_CHECKLIST.md` (if following steps)
   - `QUICK_OAUTH_SETUP.md` (if in a hurry)
   - `OAUTH_VISUAL_GUIDE.txt` (if visual learner)
   - `DOWNLOAD_OAUTH_CREDENTIALS.md` (if stuck)
3. `OAUTH_TEST_REPORT.md` (after setup)

---

## Support Matrix

| Issue | Read |
|-------|------|
| "What do I do?" | README_GMAIL.md |
| "Where's the button?" | OAUTH_VISUAL_GUIDE.txt |
| "Can't find file" | DOWNLOAD_OAUTH_CREDENTIALS.md |
| "Why two files?" | SERVICE_ACCOUNT_VS_OAUTH2.md |
| "Did it work?" | OAUTH_TEST_REPORT.md |
| "Step 5 fails?" | SETUP_CHECKLIST.md → Common Issues |

---

**All code is implemented. You're 90% done. Pick a guide and spend 10 minutes on the OAuth setup. Done!**

🚀 Start with `README_GMAIL.md`
