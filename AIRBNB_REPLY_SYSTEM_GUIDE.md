# Airbnb Reply System Guide

## 🎯 What This System Does (In Plain English)

Your bot now **automatically replies to Airbnb booking emails** sent to your Gmail inbox, and all replies appear in the guest's **Airbnb message thread** (not their email inbox).

### The Flow

```
Guest books on Airbnb
  ↓
Airbnb sends email to your Gmail: "Reservation confirmed - Maria arrives Apr 28"
  ↓
Bot detects email in your Gmail inbox
  ↓
Bot searches for the original booking confirmation email
  ↓
Bot replies to that email with your templated message:
   "Hi Maria, Welcome! Here's your address, WiFi, check-in time..."
  ↓
Guest sees reply in their Airbnb message thread (not email) ✅
```

---

## 📁 New Files Created

### Backend
- **gmail_reply_sender.py** - Finds Airbnb emails, extracts guest data, sends replies
- **api_server.py** - Flask API that serves booking status to the dashboard
- **state_store.py** (updated) - Now tracks message IDs for threading replies

### Frontend
- **dashboard/** - Complete Next.js project with dashboard UI
  - `app/page.tsx` - Main dashboard displaying booking status
  - `package.json` - Dependencies
  - `tailwind.config.js` - Styling

---

## 🚀 Quick Start (3 Steps)

### Step 1: Prerequisites

Make sure you have Gmail OAuth configured (from earlier setup):
- `gmail_client_secret.json` in project root
- `data/gmail_token.json` (created after first auth)
- Both in your `.env` file:
  ```env
  GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json
  GMAIL_OAUTH_TOKEN_JSON=./data/gmail_token.json
  ```

### Step 2: Install Dashboard Dependencies

```bash
cd dashboard
npm install
cd ..
```

### Step 3: Run Everything

**Terminal 1 - API Server** (serves data to dashboard):
```bash
python api_server.py
# Starts on http://localhost:8000
```

**Terminal 2 - Main Bot** (detects bookings, sends replies):
```bash
python main.py
# Starts detecting bookings and replying
```

**Terminal 3 - Dashboard** (local development):
```bash
cd dashboard
npm run dev
# Opens http://localhost:3000
```

**That's it!** Dashboard shows real-time email status.

---

## 📊 How the System Works

### Email Detection

When a booking is detected:

```python
# Bot finds the Airbnb email by searching Gmail for:
# - Sender: automated@airbnb.com (Airbnb) or VRBO equivalent
# - Subject contains: guest name + "arrives" + check-in month
```

**Example search:**
```
from:automated@airbnb.com "Maria" "April 2026"
```

### Data Extraction

Bot extracts from the email body:
```
Guest name:     "Maria Santos"
Check-in date:  "Mon, Apr 28"
Check-in time:  "3:00 PM"
Check-out date: "Fri, May 1"
Check-out time: "1:00 PM"
```

Using regex patterns to parse the email structure.

### Reply Threading

All 4 messages stay in ONE thread:

```
Original Airbnb Email (Message-ID: abc123)
  ↓
Reply 1: Confirmation (replies to Message-ID abc123) ← Same thread
  ↓
Reply 2: Pre-Arrival T-2 (replies to Message-ID abc123) ← Same thread
  ↓
Reply 3: Checkout T-1 (replies to Message-ID abc123) ← Same thread
  ↓
Reply 4: Review Request T+5 (replies to Message-ID abc123) ← Same thread

Guest sees entire conversation in ONE Airbnb thread ✅
```

### State Tracking

All message IDs stored in `data/state.json`:

```json
{
  "seen_booking_ids": ["airbnb-123", "vrbo-456"],
  "replied_confirmations": {
    "airbnb-123": "original_email_message_id"
  },
  "replied_pre_arrivals": {
    "airbnb-123": "original_email_message_id"
  },
  "replied_checkouts": {
    "airbnb-123": "original_email_message_id"
  },
  "replied_reviews": {
    "airbnb-123": "original_email_message_id"
  }
}
```

The **message_id** points to the original Airbnb booking email, so all replies thread correctly.

---

## 📈 Timeline (T-2 Now Works!)

| When | What Happens | Guest Sees |
|------|--------------|-----------|
| **T0 (Booking)** | Guest books property | Airbnb sends confirmation email to host |
| **Immediately** | Bot finds email, replies with confirmation | ✅ Confirmation message in Airbnb thread |
| **T-2 @ 09:00** | Scheduled job fires, replies with pre_arrival | ✅ Pre-arrival info (address, WiFi, etc.) in same thread |
| **T-1 @ 09:00** | Scheduled job fires, replies with checkout | ✅ Checkout instructions in same thread |
| **T+5 @ 10:00** | Scheduled job fires, replies with review request | ✅ Review request in same thread |

**Result**: Guest gets all 4 messages in a single Airbnb message thread, at the right times.

---

## 🎨 Dashboard (Real-time UI)

Located at: `http://localhost:3000` (local development)

### What It Shows

```
┌─────────────────────────────────────────────────────────┐
│ Airbnb Bot Dashboard                                    │
│ Real-time email automation status                       │
├─────────────────────────────────────────────────────────┤
│ Booking ID      │ Confirmation │ Pre-Arrival │ Checkout │
├─────────────────────────────────────────────────────────┤
│ airbnb-123      │     ✅       │     ✅      │    ❌    │
│ airbnb-124      │     ✅       │     ❌      │    ❌    │
│ vrbo-567        │     ❌       │     ❌      │    ❌    │
└─────────────────────────────────────────────────────────┘

✅ = Email was sent
❌ = Email not yet sent (pending scheduled time or not yet triggered)
```

### Features

- **Auto-refresh**: Updates every 30 seconds automatically
- **Manual refresh**: "Refresh Now" button
- **Real-time**: Shows current state from `data/state.json`
- **Error handling**: Shows if API is unreachable

---

## 🔧 How Replies Actually Work

### What Gmail SMTP Could NOT Do

The old implementation I made (before you clarified) would send emails to guest's email address. This is wrong because:
- ❌ Guest sees email in their email inbox, not Airbnb app
- ❌ No connection to Airbnb booking thread
- ❌ Guests miss it because they're looking in Airbnb app

### What This System DOES (Correct)

This system replies to Airbnb's email, which automatically:
- ✅ Appears in guest's **Airbnb message thread**
- ✅ Uses Email threading (In-Reply-To, Message-ID headers)
- ✅ Guest sees it in the Airbnb platform where they expect it
- ✅ All 4 messages in one conversation thread

**How it works technically:**
```
Original email from Airbnb to host:
  From: automated@airbnb.com
  To: your.email@gmail.com
  Message-ID: <abc123@airbnb.com>
  Subject: Reservation confirmed - Maria arrives Apr 28

Bot's reply:
  From: your.email@gmail.com
  To: automated@airbnb.com
  In-Reply-To: <abc123@airbnb.com>      ← Links to original
  References: <abc123@airbnb.com>       ← Threads conversation
  Subject: Re: Reservation confirmed...  ← Reply syntax

  When Airbnb processes this reply, it delivers it to guest's
  Airbnb message thread (their API detects the In-Reply-To header)
```

---

## 📝 Email Extraction (Technical Details)

The bot uses regex to extract guest data from Airbnb email body:

```python
# Email body contains:
"""
Airbnb
New booking confirmed! Inge arrives Apr 6.

Inge Rid

Check-in
Mon, Apr 6
3:00 PM

Checkout
Fri, Apr 10
1:00 PM
"""

# Regex extracts:
- Guest name: "Inge Rid"
- Check-in: "Mon, Apr 6" at "3:00 PM"
- Checkout: "Fri, Apr 10" at "1:00 PM"
```

**For VRBO**: Same process, just different sender email.

---

## 🔐 Security

### Gmail Permissions

This system only needs:
- **Read**: Access to Gmail inbox (to find booking emails)
- **Send**: Permission to send replies

It does NOT:
- ❌ Delete emails
- ❌ Read other people's emails
- ❌ Access calendar or other Google services
- ❌ Change account settings

### API Security

- **API endpoint** (`/api/bookings`) is open (localhost only in dev)
- **No authentication** (runs on localhost:8000, not internet-accessible)
- When deployed to production:
  - API should be behind authentication
  - Or run on private network only
  - Or use API key

---

## 🐛 Troubleshooting

### "Email not found for booking"

**Problem**: Bot can't find the Airbnb email for a booking

**Why it happens:**
- Email hasn't arrived in Gmail yet
- Email went to spam/trash
- Guest name in iCal doesn't match email subject
- Gmail search is too restrictive

**Solution:**
- Check that Airbnb emails are arriving in your Gmail inbox
- Verify guest name spelling
- Check spam folder
- Bot logs will show: `"Email not found for booking: airbnb-123"`

### "Email sent but guest doesn't see it"

**Problem**: Bot says email was sent, but guest doesn't see message in Airbnb

**Why it happens:**
- Airbnb's system is delayed processing the reply
- Reply wasn't properly threaded (wrong In-Reply-To)
- Airbnb spam filters blocked it

**Debug:**
1. Check bot logs for any errors
2. Check your Gmail **Sent** folder - do you see the reply there?
3. If reply is in Sent, wait 24 hours for Airbnb to process
4. Check dashboard shows ✅ (email was sent by bot)

### "Dashboard shows ❌ but I thought we sent it"

**Problem**: Dashboard shows "not sent" but bot says it sent

**Reason:**
- ❌ means "no confirmation stored in state.json yet"
- This is normal for pending scheduled messages (T-2, T-1, T+5)
- ❌ becomes ✅ when the scheduled job actually fires

**Timeline:**
```
T0: Confirmation sent → ✅ (immediately)
T-2: Pre-arrival job hasn't fired yet → ❌
(wait 2 days for T-2 to happen)
T-2 at 09:00: Job fires → ✅ (now shows as sent)
```

### API Server Won't Start

**Error**: `ModuleNotFoundError: No module named 'flask'`

**Solution:**
```bash
pip install flask flask-cors
```

Then try again:
```bash
python api_server.py
```

### Dashboard Says "Failed to fetch bookings"

**Error**: Blank dashboard or error message

**Why:** API server not running or wrong URL

**Solution:**
1. Make sure API server is running:
   ```bash
   python api_server.py
   ```
   Should show: `Starting API server on http://localhost:8000`

2. Check in browser console for errors (F12 → Console)

3. Verify the API URL in dashboard code matches (should be `http://localhost:8000/api/bookings`)

---

## 📚 File Locations

```
/project-root/
├── gmail_reply_sender.py          ← Find & reply to Airbnb emails
├── state_store.py (updated)       ← Track message IDs
├── api_server.py                  ← Flask API for dashboard
├── data/
│   └── state.json                 ← Booking state & message IDs
├── dashboard/                     ← Next.js frontend
│   ├── app/page.tsx              ← Dashboard UI
│   ├── package.json              ← Dependencies
│   └── README.md                 ← Dashboard instructions
└── templates/
    ├── confirmation.txt           ← Messages (unchanged)
    ├── pre_arrival.txt
    ├── checkout_reminder.txt
    └── review_request.txt
```

---

## 🚢 Deploying to Vercel

See **dashboard/README.md** for detailed Vercel deployment instructions.

Quick version:
1. Push to GitHub
2. Go to vercel.com
3. Import project
4. Set root directory to `dashboard`
5. Deploy
6. Update API URL in env variables

---

## 🤔 FAQ

**Q: What if guest doesn't see the message in Airbnb?**
A: Airbnb processes email replies asynchronously. Wait 24 hours. Check your Gmail Sent folder to confirm it was sent from your account.

**Q: Can guest reply to these messages?**
A: Only if they reply through Airbnb. Direct email replies won't reach the bot (they'll reply to your Gmail address, which is read-only for this system).

**Q: What if the Airbnb email is in spam?**
A: Add `automated@airbnb.com` to your Gmail contacts to prevent spam filtering.

**Q: Can we use the old Gmail SMTP email sending too?**
A: Not with this system - they conflict. This system is better because it uses Airbnb's own email threading.

**Q: What about VRBO guests?**
A: Same system works for VRBO. Bot detects VRBO emails and replies the same way.

**Q: Can we edit the message templates?**
A: Yes! Edit files in `templates/` folder. Bot will use your changes on next message send.

**Q: Do we need to look up guest emails in Google Sheets?**
A: No! This system gets everything from the Airbnb email itself (guest name, check-in time, etc.).

---

## ✅ Implementation Checklist

Before going live:

- [ ] Gmail OAuth configured (client_secret.json + token.json)
- [ ] Both Gmail files listed in `.env`
- [ ] Test with a sample Airbnb email:
  - [ ] Email is in your Gmail inbox
  - [ ] Subject looks like "Reservation confirmed - [Name] arrives [Date]"
  - [ ] Has check-in/checkout times in body
- [ ] Dependencies installed:
  - [ ] Main bot: `pip install -r requirements.txt`
  - [ ] API server: `pip install flask flask-cors`
  - [ ] Dashboard: `cd dashboard && npm install`
- [ ] All 3 servers can start:
  - [ ] `python api_server.py` (port 8000)
  - [ ] `python main.py` (bot process)
  - [ ] `cd dashboard && npm run dev` (port 3000)
- [ ] Dashboard shows bookings from state.json
- [ ] Create a test booking to verify end-to-end

---

## 🎯 What Happens Now (T-2 Timeline)

```
T0 (Booking Made)
  Guest books → Airbnb sends confirmation email to host

T0 + 1 minute (Bot Detection)
  Bot detects new iCal event
  Bot searches Gmail for matching Airbnb email
  Bot finds: "Reservation confirmed - Maria arrives Apr 28"
  Bot replies: "Hi Maria, Welcome! Here's your address & WiFi..."
  Dashboard shows: ✅ (Confirmation sent)

T0 + 2 days = T-2 (Pre-Arrival)
  Scheduled job fires at 09:00 UTC
  Bot loads Message-ID from state.json
  Bot replies to SAME email thread with: "2 days to go! Address: 123 Main St..."
  Dashboard shows: ✅ (Pre-Arrival sent)
  Guest sees new message in Airbnb thread

T0 + 3 days = T-1 (Checkout Reminder)
  Scheduled job fires at 09:00 UTC
  Bot replies to SAME thread with checkout info
  Dashboard shows: ✅ (Checkout sent)

T0 + 6 days = T+5 (Review Request)
  Scheduled job fires at 10:00 UTC
  Bot replies to SAME thread with review request
  Dashboard shows: ✅ (Review request sent)

RESULT: Guest received all 4 messages in one Airbnb thread,
        at the right times, fully automated! 🎉
```

---

## 📞 Support

If something doesn't work:
1. Check bot logs: `tail -f logs/bot.log`
2. Check API server output in terminal
3. Check browser console (Dashboard): F12 → Console
4. Check dashboard README: `dashboard/README.md`
5. Verify state.json has data: `cat data/state.json`

Good luck! 🚀
