# Gmail SMTP — Simple Explanation

## What Is It? (In One Sentence)
**It's letting your bot use your Gmail account to send emails to guests.**

---

## Analogy

Imagine you have a personal assistant. You write them instructions:
- "When someone books, send them a welcome email with WiFi details"
- "Two days before they arrive, send them the address and check-in time"

**Without SMTP**: Your assistant writes the message on a piece of paper and puts it in a drawer. The guest never sees it.

**With SMTP**: Your assistant uses YOUR email account to actually send the message to the guest's inbox. The guest gets the email.

---

## What SMTP Means

**SMTP** = Simple Mail Transfer Protocol

In plain English: **A way for programs to send emails.**

Think of it like:
- 📮 **Post office**: Gmail's SMTP server is like a post office
- 📝 **Letter**: Your message is the letter
- 🔑 **Key to the post office**: Your email address + App Password
- 📬 **Mailbox**: Guest's email inbox

You're giving the bot a key to use your post office to mail letters to guests.

---

## Why Can't We Just Use Airbnb/VRBO Messaging?

**Airbnb/VRBO don't provide an API for bots to send messages** (they want hosts to message guests personally, not via automation).

So instead, we send emails directly to guests' email addresses.

**Why emails work:**
- Guests always provide their email on booking
- Everyone checks email
- No platform restriction
- Automatic delivery

---

## What You're Setting Up

### 1. Gmail Address
**Your email**: `your.email@gmail.com`
- This is who the email comes from
- Guests see: `From: your.email@gmail.com`

### 2. App Password
**16-character password**: `xxxx xxxx xxxx xxxx`
- Different from your regular Gmail password
- Only lets the bot send emails
- Safer than giving your actual password
- Can be deleted anytime

---

## The Flow

```
Guest books property
    ↓
Bot detects booking
    ↓
Bot looks up guest's email from Google Sheets
    ↓
Bot creates message:
  "Hi Maria, Welcome! Here's your address, WiFi, check-in time..."
    ↓
Bot connects to Gmail SMTP using:
  - Your Gmail address
  - Your App Password
    ↓
Bot says: "Send this email to maria@example.com"
    ↓
Gmail sends the email
    ↓
Maria's inbox: "Everything you need to know before arrival"
```

---

## The Four Messages

| When | What | Example |
|------|------|---------|
| **Right now** (after booking) | Confirmation | "Your booking is confirmed! Here's what to expect..." |
| **2 days before** | Pre-arrival | "You're arriving in 2 days! Here's the address and WiFi..." |
| **1 day before checkout** | Checkout reminder | "You're checking out tomorrow. Please..." |
| **5 days after checkout** | Review request | "Thanks for staying! Would you leave a review?" |

---

## What You Need to Do (TL;DR)

1. **Enable 2FA on Gmail** (security requirement)
2. **Generate App Password** on Google
3. **Add to `.env` file**:
   ```env
   GMAIL_SMTP_ADDRESS=your.email@gmail.com
   GMAIL_SMTP_APP_PASSWORD=xxxx xxxx xxxx xxxx
   ```
4. **Add Email column to Google Sheets** with guest emails
5. **Restart the bot**

That's it. Emails start sending.

---

## Common Misconceptions

❌ **"This costs money"**
✅ True: It uses Gmail, which is free

❌ **"Guests will see my password"**
✅ False: Guests only see your email address, never the password

❌ **"I'm hacking into Gmail"**
✅ False: You're using YOUR OWN Gmail account with permission

❌ **"Guests can't reply"**
✅ True: These are one-way informational emails. Guests message you via Airbnb/VRBO directly. (This is intentional)

❌ **"Will Gmail block this as spam?"**
✅ False: Gmail trusts you sending from your own account

---

## Is It Secure?

**Yes. Here's why:**

1. **You control the password**: Generate it yourself, can delete it anytime
2. **Limited scope**: App Password only sends emails, can't read inbox
3. **Google-approved**: Gmail specifically made App Passwords for this
4. **Revocable**: One click to disable if compromised
5. **Not in code**: Credentials are in `.env`, not in the bot code

**More secure than:**
- Giving someone your Gmail password (which they could use for anything)
- Sending emails from a public bot service (they see your messages)

---

## What Happens With Errors

If something goes wrong:
- ✅ Bot logs the error
- ✅ Bot doesn't crash
- ✅ Message gets logged instead
- ✅ You can read it and send manually

Example:
```
[ERROR] Gmail SMTP authentication failed: Invalid credentials
[WARNING] No guest email found for booking XYZ
[INFO] Email sent successfully to maria@example.com
```

---

## After Setup: What You'll See

### In Your Gmail:
- **Sent folder**: All emails the bot sent appear here
- **View anytime**: Check if email was actually sent

### In Bot Logs:
```
[INFO] Found guest email for booking XYZ: maria@example.com
[INFO] Email sent successfully to maria@example.com (subject: 'Everything you need to know before arrival')
```

### In Guest's Email:
```
From: your.email@gmail.com
Subject: Everything you need to know before arrival

Dear Maria,

You're arriving in 2 days! Here's everything you need...

Address: 123 Main Street
Check-in time: 15:00
WiFi: MyNetwork / password123

Looking forward to having you!
```

---

## Quick FAQ

**Q: What if the guest's email is wrong?**
A: Email bounces. You'll see in Gmail, can contact guest via Airbnb/VRBO.

**Q: Can guests reply?**
A: No, these are informational only. They message you via Airbnb/VRBO.

**Q: Do I have to use Gmail?**
A: For now, yes. (Easy to add other providers later.)

**Q: What if I change my mind?**
A: Delete the App Password. Emails stop. Restart bot. Done.

**Q: Will this send SPAM?**
A: No. It's legitimate transactional emails to people who booked YOUR property.

**Q: Can guests unsubscribe?**
A: These aren't marketing emails, so legally they don't have an unsubscribe button. (They're booking confirmations.)

---

## Bottom Line

**Gmail SMTP = Your bot can now actually contact guests via email**

Before: Messages written but not sent (just logged)
After: Messages sent directly to guests' inboxes

Setup takes 5 minutes. Zero cost. Guests get the information they need before arrival.

🚀 [Ready? Follow GMAIL_SMTP_SETUP.md](./GMAIL_SMTP_SETUP.md)
