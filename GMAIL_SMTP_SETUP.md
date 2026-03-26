# Gmail SMTP Setup — Send Messages to Guests

## What This Does (In Plain English)

**The Problem**: When a guest books your property, the bot creates beautiful welcome messages (WiFi details, check-in instructions, etc.) but had no way to actually send them. They were just sitting in log files.

**The Solution**: Gmail SMTP lets the bot send these messages via email using YOUR Gmail account, directly to your guests' inboxes.

**How It Works**:
1. Guest books property → Bot detects booking
2. Bot creates personalized welcome email (address, WiFi, check-in time, etc.)
3. **Bot sends email via your Gmail account** ← THIS IS NEW
4. Guest receives email: "Welcome to our property! Here's everything you need..."

---

## What Messages Get Sent (and When)

| When | Message | Content |
|------|---------|---------|
| **Immediately** after booking detected | Confirmation | "Your booking is confirmed! Here's what to expect..." |
| **T-2 (2 days before check-in)** | Pre-arrival | "You're almost here! Address, WiFi, check-in instructions..." |
| **T-1 (1 day before check-out)** | Checkout reminder | "Check-out is tomorrow. Please leave keys, lock up..." |
| **T+5 (5 days after checkout)** | Review request | "Thanks for staying! We'd love your review..." |

---

## Setup (4 Simple Steps)

### Step 1: Enable 2-Factor Authentication on Gmail
1. Go to [myaccount.google.com/security](https://myaccount.google.com/security)
2. Click **"2-Step Verification"**
3. Follow prompts (your phone will be used)

(Gmail App Passwords only work if 2FA is enabled)

### Step 2: Get an App Password
1. Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
2. Select:
   - **App**: Mail
   - **Device**: Windows Computer (or your OS)
3. Google generates a **16-character password** (with spaces): `xxxx xxxx xxxx xxxx`
4. **Copy this password** — you'll need it next

### Step 3: Update .env File

Add these two lines to your `.env`:

```env
GMAIL_SMTP_ADDRESS=your.email@gmail.com
GMAIL_SMTP_APP_PASSWORD=xxxx xxxx xxxx xxxx
```

Replace:
- `your.email@gmail.com` with your actual Gmail address
- `xxxx xxxx xxxx xxxx` with the 16-char password from Step 2

### Step 4: Add Guest Emails to Google Sheets

The bot needs to know where to send emails. Add a new column to your booking Sheets:

**How to add email column:**
1. Open your Google Sheets (the one you use for bookings)
2. Add a new column titled: **Email**
3. For each booking, manually enter or look up the guest's email

**Where to find guest emails:**
- Airbnb: Check your confirmation email or booking message
- VRBO: Same place
- Or ask the guest directly via the platform message

**Example Sheets layout:**
```
| Guest name | Check-in | Check-out | Platform | Booking ID | Email |
| Maria      | 3/28/26  | 3/31/26   | Airbnb   | airbnb-123 | maria@example.com |
| John       | 4/5/26   | 4/7/26    | VRBO     | vrbo-456   | john@example.com |
```

---

## How Email Lookup Works

When a new booking is detected:
1. Bot gets the booking ID (from iCal)
2. Bot searches Google Sheets for that booking ID
3. Bot reads the **Email** column in that row
4. Bot sends message to that email address

**If email not found:**
- Bot logs: `"No guest email found for booking X — will log instead of sending"`
- Message still gets logged (you can send manually if needed)
- **Bot doesn't crash** — continues processing normally

---

## Important Security Notes

### 🔐 App Password vs Regular Password

**Why use App Password?**
- ✅ Safe: Only lets bots send emails, can't access Gmail inbox
- ✅ Revocable: Can delete it anytime without changing Gmail password
- ✅ Limited: App can't read mail, change settings, or access other Google services

**Regular Gmail password would be:**
- ❌ Risky: Full access to all Gmail features
- ❌ Dangerous: If compromised, hackers can read all your emails
- ❌ Not allowed: Gmail blocks regular passwords for "less secure apps"

### 🔒 Where Credentials Live

- **Gmail address**: Visible in `.env` (doesn't matter — it's public anyway)
- **App Password**: In `.env` file, **should be in `.gitignore`** (don't commit to repo)

---

## Troubleshooting

### "Authentication failed"
**Problem**: Wrong password or 2FA not enabled

**Solution:**
1. Verify you have 2FA enabled on Gmail
2. Check you're using the App Password (16 chars with spaces), NOT regular Gmail password
3. Copy the App Password again from [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)

### "Connection timeout"
**Problem**: Firewall or network issue blocking Gmail SMTP

**Test it:**
```bash
python -c "from email_sender import send_guest_email, SmtpConfig; print('✓ Module loads')"
```

### "No guest email found for booking"
**Problem**: Email column missing in Sheets or empty cell

**Solution:**
1. Check your Google Sheets has an "Email" column
2. Verify column is in range J, K, or L
3. Make sure the cell is filled with email address (not empty)
4. Verify booking ID in column H or I matches

### "Emails not sending but no error in logs"
**Problem**: SMTP credentials missing from `.env`

**Check:**
```bash
python -c "from config import config; print(f'SMTP address: {config.gmail_smtp_address}')"
```

If output is empty → add credentials to `.env`

---

## Testing

### Test 1: Module Loading
```bash
python -c "from email_sender import send_guest_email; print('✓ Ready')"
```

### Test 2: Full Flow (Requires Live Gmail)
```bash
python -c "
from email_sender import send_guest_email, SmtpConfig
config = SmtpConfig(gmail_address='YOUR_EMAIL@gmail.com', gmail_app_password='YOUR_APP_PASSWORD')
result = send_guest_email('test@example.com', 'Test', 'Test body', config)
print(f'✓ Send result: {result}')
"
```

### Test 3: Check Current Config
```bash
python config.py
```

Should show: `gmail_smtp_address: your.email@gmail.com` (without password)

---

## What Happens If SMTP Is Disabled

If you leave `GMAIL_SMTP_ADDRESS` or `GMAIL_SMTP_APP_PASSWORD` empty:
- ✅ Bot still works normally
- ✅ All other features unchanged (Sheets, Calendar, scheduling)
- ✅ Messages are logged instead of sent
- ⚠️ Guests don't receive emails

**Use cases for disabling:**
- Testing the bot without sending real emails
- Manual email sending (you send the log messages yourself)
- Before guests are in Sheets yet

---

## Email Message Templates

### Confirmation (Sent Immediately)
```
Subject: Your booking is confirmed! 🎉

Dear Maria,

Your booking is confirmed!! I'm genuinely excited to have you
staying with us, in our beautiful property by the sea :)

I wanted to reach out before you arrive because I know the
anticipation of a new place comes with questions...

[Full message from templates/confirmation.txt]
```

### Pre-Arrival (T-2)
```
Subject: Everything you need to know before arrival

Dear Maria,

Two days before you arrive... Here's everything to make sure
your arrival feels effortless:

You'll find our lovely property at [address]. Come by anytime
after [checkin_time]...

[Includes: WiFi, check-in instructions, property details]
```

### Checkout Reminder (T-1)
```
Subject: Checkout reminder for tomorrow

[Checkout instructions, timing, key return process]
```

### Review Request (T+5)
```
Subject: How was your stay with us?

[Request for review on Airbnb/VRBO, thank you message]
```

---

## Monitoring

### In the Logs
After deployment, you'll see messages like:

```
[INFO] Email sent successfully to maria@example.com (subject: 'Everything you need to know before arrival')
[WARNING] No guest email found for booking X — will log instead of sending
[ERROR] Gmail SMTP authentication failed: Invalid credentials
```

### Check Sent History
Gmail automatically archives all emails sent via SMTP in your **Sent folder**.

---

## FAQ

**Q: Can guests reply to these emails?**
A: No. These are one-way informational emails. Guests can only reply via Airbnb/VRBO directly. (This is intentional — keeps communication on the platform.)

**Q: What if a guest's email is wrong?**
A: Email bounces, appears in your Gmail Failures. You'll see in logs and can follow up manually via Airbnb/VRBO.

**Q: Can I customize the email templates?**
A: Yes! Edit files in `templates/` folder:
- `templates/confirmation.txt`
- `templates/pre_arrival.txt`
- `templates/checkout_reminder.txt`
- `templates/review_request.txt`

**Q: Is this official Airbnb/VRBO integration?**
A: No. This sends regular emails to guests. It's not integrated with the booking platforms themselves (those don't provide public APIs for messaging). Guests see a regular email in their inbox, not in the Airbnb/VRBO app.

**Q: Can I use a different email provider (Outlook, Gmail alias, etc.)?**
A: Gmail SMTP works with Gmail accounts only. For other providers, you'd need to change `smtp.gmail.com:587` to their SMTP server (different setup).

**Q: Will Gmail rate-limit me?**
A: No. Gmail allows thousands of emails/day via SMTP. You're well under that.

**Q: What if I have multiple properties?**
A: Use separate Gmail accounts or the same account for all. Each property's bot config uses the same GMAIL_SMTP_ADDRESS (no issue having multiple bots use the same "send from" email).

---

## Disabling Later

If you want to stop sending emails:
1. Comment out lines in `.env`:
```env
# GMAIL_SMTP_ADDRESS=your.email@gmail.com
# GMAIL_SMTP_APP_PASSWORD=xxxx xxxx xxxx xxxx
```

2. Or delete the App Password at [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)

3. Restart the bot

---

## Next Steps

1. ✅ Enable 2FA on Gmail
2. ✅ Generate App Password
3. ✅ Add to `.env`
4. ✅ Add Email column to Google Sheets
5. ✅ Fill in guest emails
6. ✅ Restart bot: `python main.py`
7. ✅ Create test booking to verify emails send

**That's it!** Your T-2 messages will now send via email. 🚀
