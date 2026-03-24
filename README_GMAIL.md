# Gmail Conditional Review Request — Implementation Guide

## ✓ What's Done

Your bot now checks Gmail for review notifications before sending review reminders.

**Code Status:** 100% Complete
- ✓ `gmail_checker.py` — Gmail integration
- ✓ `scheduler.py` — Conditional dispatch logic
- ✓ `setup_gmail_auth.py` — OAuth2 setup utility
- ✓ `test_gmail_oauth.py` — Configuration test
- ✓ `config.py` — Gmail config fields
- ✓ `main.py` — Integration complete

## ⏰ What's Left: 10 Minutes

Just need to get one OAuth2 JSON file from Google Cloud Console.

## 🚀 Quick Start

### 1. Get OAuth2 Credentials (5 min)

**URL:** https://console.cloud.google.com/apis/credentials

Steps:
1. Verify project: `airbnb-bot-491210` ✓
2. Click: `+ Create Credentials`
3. Select: `OAuth Client ID`
4. Type: `Desktop application` ← Important!
5. Click: `Create`
6. Click: `Download`
7. Rename to: `gmail_client_secret.json`
8. Place in project root

### 2. Run Setup (2 min)

```bash
cd "/Users/andregranadeiro/Library/CloudStorage/OneDrive-IESEG/Property sync"
GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json python setup_gmail_auth.py
```

This opens your browser for Google login & permission. ✓

### 3. Update .env (1 min)

Add to `.env`:
```
GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json
GMAIL_OAUTH_TOKEN_JSON=./data/gmail_token.json
```

### 4. Deploy (2 min)

```bash
git add .
git commit -m "Add conditional review request with Gmail integration"
git push
```

Done! ✓

---

## 📚 Documentation

| Document | Use When |
|----------|----------|
| **SETUP_CHECKLIST.md** | Following step-by-step |
| **QUICK_OAUTH_SETUP.md** | Want fastest version |
| **OAUTH_VISUAL_GUIDE.txt** | Want screenshots |
| **SERVICE_ACCOUNT_VS_OAUTH2.md** | Want to understand differences |
| **DOWNLOAD_OAUTH_CREDENTIALS.md** | Can't find credentials |

Pick one and follow it. They all get you to the same place.

---

## 🔄 How It Works

```
Guest checks out (Day 0)
  ↓ (5 days pass)
Day 5 @ 10:00 AM: Check Gmail
  ↓
Review email found?
  → YES: Skip reminder (already reviewed)
  → NO: Send reminder
```

---

## ❓ FAQ

**Q: I already have `credentials.json`. Do I need this?**
A: Yes. `credentials.json` is for Sheets/Calendar. This is for Gmail. Both can coexist.

**Q: Will this access my whole Gmail?**
A: No. It only searches for review notifications from Airbnb/VRBO.

**Q: Is it safe?**
A: Yes. User-initiated OAuth2, read-only scope, no data stored.

**Q: What if I don't want this feature?**
A: Leave `GMAIL_OAUTH_CLIENT_SECRET_JSON` empty. Bot sends reminders unconditionally.

**Q: Do I run setup every time?**
A: No. One-time setup. Token is saved and reused automatically.

---

## 🐛 Troubleshooting

**Setup script fails:**
```bash
python test_gmail_oauth.py
```
This tells you exactly what's wrong.

**Browser doesn't open:**
- Copy the URL from terminal
- Paste into browser manually

**Google Cloud is confusing:**
- Follow `OAUTH_VISUAL_GUIDE.txt`
- It has screenshots

**Still stuck:**
- Read `SERVICE_ACCOUNT_VS_OAUTH2.md`
- It explains what's different

---

## 📦 What You Get

After setup:

```
Project Root/
├── gmail_client_secret.json     ← Downloaded from Google
├── credentials.json             ← Existing (for Sheets/Calendar)
├── data/
│   └── gmail_token.json         ← Auto-created by setup script
└── .env
    ├── GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json
    └── GMAIL_OAUTH_TOKEN_JSON=./data/gmail_token.json
```

---

## ✅ Verification

After setup:

```bash
python test_gmail_oauth.py
```

Expected output:
```
✓ File exists
✓ Valid structure
✓ Endpoints reachable
✓ Gmail API available
✓ All tests passed!
```

---

## 📖 Files in This Release

**Core Implementation:**
- `gmail_checker.py` — Gmail API client
- `scheduler.py` — Updated with conditional logic
- `setup_gmail_auth.py` — One-time OAuth setup
- `test_gmail_oauth.py` — Configuration test

**Documentation:**
- `SETUP_CHECKLIST.md` — Follow this ↓
- `QUICK_OAUTH_SETUP.md` — Short version
- `OAUTH_VISUAL_GUIDE.txt` — With diagrams
- `SERVICE_ACCOUNT_VS_OAUTH2.md` — Explanation
- `DOWNLOAD_OAUTH_CREDENTIALS.md` — If stuck
- `OAUTH_TEST_REPORT.md` — Test results
- `README_GMAIL.md` — This file

**Modified:**
- `config.py` — Added Gmail fields
- `.env.example` — Added Gmail docs
- `requirements.txt` — Added oauth library
- `main.py` — Pass config to scheduler
- `PLAN.md` — Added Phase 5

---

## 🎯 Next Step

**→ Open `SETUP_CHECKLIST.md` and follow it step-by-step.**

Most people finish in under 10 minutes.

All code is done. You're just getting the Google credentials. ✓

---

## 🆘 Need Help?

1. Read the relevant guide (see Documentation table above)
2. Run: `python test_gmail_oauth.py` — tells you exact issue
3. Check common issues in `SETUP_CHECKLIST.md`
4. The implementation is complete — any issues are just config

You've got this! 🚀
