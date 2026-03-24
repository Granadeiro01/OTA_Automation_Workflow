# Gmail OAuth2 Setup Checklist

Your project: **airbnb-bot-491210**
Your Client ID: **142373879135-a5sqbdk9457ovfqe8fhn4i89tu66ejna.apps.googleusercontent.com**

---

## What You Have ✓

- [x] `credentials.json` — Service Account (for Sheets/Calendar)
- [x] Code implementation complete
- [x] `setup_gmail_auth.py` ready to run
- [x] `test_gmail_oauth.py` for verification

## What You Need to Do

### Phase 1: Create OAuth2 Credential in Google Cloud

- [ ] 1. Open: https://console.cloud.google.com/apis/credentials
- [ ] 2. Verify project is: `airbnb-bot-491210` (top left)
- [ ] 3. Click: `+ Create Credentials`
- [ ] 4. Select: `OAuth Client ID`
- [ ] 5. Click: `Configure Consent Screen` (if prompted)
      - [ ] 5a. Select: `External`
      - [ ] 5b. Fill: App name = `Gmail Review Checker`
      - [ ] 5c. Fill: User support email = your email
      - [ ] 5d. Click: `Save and Continue`
      - [ ] 5e. Skip optional fields, click `Save and Continue` again
      - [ ] 5f. Go back to Credentials
- [ ] 6. Click: `+ Create Credentials` again
- [ ] 7. Select: `OAuth Client ID`
- [ ] 8. Choose: `Desktop application` (important!)
- [ ] 9. Name: `Gmail Review Checker` (optional)
- [ ] 10. Click: `Create`
- [ ] 11. Click: `Download` (save the JSON file)

### Phase 2: Setup Files

- [ ] 12. Rename downloaded file to: `gmail_client_secret.json`
- [ ] 13. Move to project root:
   ```bash
   cd "/Users/andregranadeiro/Library/CloudStorage/OneDrive-IESEG/Property sync"
   mv ~/Downloads/client_secret_*.json ./gmail_client_secret.json
   ```
- [ ] 14. Verify it exists: `ls -la gmail_client_secret.json`

### Phase 3: Test & Setup

- [ ] 15. Run test script:
   ```bash
   cd "/Users/andregranadeiro/Library/CloudStorage/OneDrive-IESEG/Property sync"
   python test_gmail_oauth.py
   ```
   Expected: ✓ All tests passed!

- [ ] 16. Run setup script (will open browser):
   ```bash
   GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json python setup_gmail_auth.py
   ```
   Expected:
   - Browser opens
   - You see Google login
   - You see "Gmail Review Checker wants to access your Gmail"
   - You click "Allow"
   - Script saves `data/gmail_token.json`

### Phase 4: Configure Environment

- [ ] 17. Edit: `.env`
- [ ] 18. Add these two lines:
   ```
   GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json
   GMAIL_OAUTH_TOKEN_JSON=./data/gmail_token.json
   ```
- [ ] 19. Save `.env`

### Phase 5: Deploy

- [ ] 20. Commit changes:
   ```bash
   git add requirements.txt config.py .env.example scheduler.py main.py gmail_checker.py setup_gmail_auth.py
   git commit -m "Add conditional review request with Gmail integration"
   git push
   ```

- [ ] 21. For Railway: Ensure `data/` directory is persistent
      - Option A: Mount a volume at `/app/data/`
      - Option B: Store token as Railway secret

---

## Files Status

| File | Status | Purpose |
|------|--------|---------|
| `credentials.json` | ✓ Have | Service Account (Sheets/Calendar) |
| `gmail_client_secret.json` | ⬜ Creating | OAuth2 (Gmail) |
| `data/gmail_token.json` | ⬜ Auto-created | Gmail auth token |
| `.env` | ⬜ Adding vars | Configuration |

---

## Verification

After Phase 3 (setup), test that it works:

```bash
python -c "from gmail_checker import check_for_review_email; print('✓ Gmail integration ready')"
```

Expected output:
```
✓ Gmail integration ready
```

---

## Common Issues & Solutions

### "I can't find Create Credentials button"
- Check you're at: https://console.cloud.google.com/apis/credentials
- Check project selector shows: `airbnb-bot-491210`

### "OAuth Client ID option is missing"
- Go to: https://console.cloud.google.com/apis/library
- Search: "Gmail API"
- Click and "Enable" it
- Go back to Credentials

### "Downloaded file looks wrong"
- Should start with: `"installed": {`
- Should NOT start with: `"type": "service_account"`

### "Browser doesn't open for setup"
- Copy the URL from terminal
- Paste it manually in browser
- Complete the OAuth flow

### "setup_gmail_auth.py fails"
- Run: `python test_gmail_oauth.py` first
- It will tell you what's wrong

---

## After Setup

✓ Your bot will:
1. Detect bookings via iCal
2. Schedule messages (pre_arrival, checkout_reminder, review_request)
3. 5 days after checkout, check Gmail for review notifications
4. Skip review_request if review found, send if not found

✓ No further action needed until next booking!

---

## Support Files

If you get stuck, read:
- `QUICK_OAUTH_SETUP.md` — Fast version (recommended)
- `OAUTH_VISUAL_GUIDE.txt` — Screenshots & diagrams
- `SERVICE_ACCOUNT_VS_OAUTH2.md` — Detailed explanation
- `DOWNLOAD_OAUTH_CREDENTIALS.md` — Comprehensive guide

---

## Timeline

Estimated time: **5-10 minutes** (mostly waiting for browser/downloads)

Most time spent on:
- Opening Google Cloud Console
- Clicking through UI
- Downloading file

Actual coding: 0 minutes (already done! ✓)

---

## You're Ready!

All code is implemented. You just need to:
1. Get the OAuth2 JSON file (5 min)
2. Run setup script (1 min)
3. Update .env (1 min)
4. Deploy (2 min)

Total: ~10 minutes

**Start at Step 1 above ↑**
