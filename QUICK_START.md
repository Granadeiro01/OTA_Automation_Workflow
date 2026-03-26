# Quick Start — Gmail SMTP (5 Minutes)

## What It Does
**Your bot will now email guests instead of just logging messages.**

**When**: T-2 (2 days before arrival), immediately after booking, 1 day before checkout, 5 days after checkout.

**To whom**: Guest email addresses you add to Google Sheets.

---

## Setup (4 Steps, 5 Minutes)

### Step 1: Enable 2FA (1 min)
Go to: [myaccount.google.com/security](https://myaccount.google.com/security)
- Click "2-Step Verification"
- Add your phone

### Step 2: Get App Password (2 min)
Go to: [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
- Select: Mail + your device
- Copy the 16-char password: `xxxx xxxx xxxx xxxx`

### Step 3: Update .env (1 min)
Add these lines:
```env
GMAIL_SMTP_ADDRESS=your.email@gmail.com
GMAIL_SMTP_APP_PASSWORD=xxxx xxxx xxxx xxxx
```

### Step 4: Add Email Column to Sheets (1 min)
- Open your booking Sheets
- Add column header: **Email**
- Add guest emails manually as bookings come in

---

## Verify It Works

```bash
# Test module loads
python -c "from email_sender import send_guest_email; print('✓ Ready')"
```

---

## After Setup

1. Restart bot: `python main.py`
2. Create a test booking (or wait for real one)
3. Check logs for: `[INFO] Email sent successfully to ...`
4. Check Gmail **Sent** folder

---

## What Emails Say

**T-2 Message** (the key one):
```
Dear [Guest Name],

You're arriving in 2 days!

Address: [Your Property Address]
Check-in: [Checkin Time]
WiFi: [Network Name] / [Password]

[Your Check-in Instructions]

Looking forward to having you!
```

---

## If Something Breaks

| Problem | Solution |
|---------|----------|
| "Authentication failed" | Check 2FA is ON, app password is correct |
| "No email found" | Add Email column to Sheets, fill in emails |
| "Email sent but guest didn't get it" | Check email is spelled correctly in Sheets |
| "Bot crashed" | It shouldn't crash. Check logs for errors. |

---

## That's It!

Your T-2 automation is now **actually sending emails to guests** instead of just logging them.

Questions? Read [GMAIL_SMTP_EXPLAINED.md](./GMAIL_SMTP_EXPLAINED.md) or [GMAIL_SMTP_SETUP.md](./GMAIL_SMTP_SETUP.md)

🚀 Ready to go!
