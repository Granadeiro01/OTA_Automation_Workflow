# Airbnb Bot Dashboard

Real-time dashboard showing the status of automated guest email messaging.

## Features

- ✅ Real-time email send status for all bookings
- 🔄 Auto-refreshes every 30 seconds
- 📊 Clean, simple table interface
- 🎨 Dark mode ready with Tailwind CSS
- 📱 Responsive design

## Setup (Local Development)

### Prerequisites
- Node.js 18+ (install from https://nodejs.org/)
- Main bot running on localhost:8000 (Flask API)

### Installation

1. Install dependencies:
```bash
cd dashboard
npm install
```

2. Start development server:
```bash
npm run dev
```

3. Open http://localhost:3000 in your browser

## How It Works

- **Frontend** (Next.js on localhost:3000):
  - Displays bookings and their email send status
  - Fetches data from bot API every 30 seconds
  - Shows ✅ (sent) or ❌ (pending) for each message type

- **Backend API** (Flask on localhost:8000):
  - Serves booking data from `../data/state.json`
  - Endpoint: `GET /api/bookings`
  - Returns JSON with booking IDs and send status

## Building for Production (Vercel)

### Deploy to Vercel

1. **Push code to GitHub**:
```bash
git add .
git commit -m "Add dashboard"
git push origin main
```

2. **Import to Vercel**:
   - Go to https://vercel.com
   - Click "Import Project"
   - Select your GitHub repo
   - In "Root Directory", set to `dashboard`
   - Click "Deploy"

3. **Update API URL in Production**:
   - The dashboard currently calls `http://localhost:8000/api/bookings`
   - For production, you'll need to:
     - Run the bot API on a public server (not localhost)
     - Update the `API_URL` in `app/page.tsx`
     - Or set an environment variable: `NEXT_PUBLIC_API_URL`

### Environment Variables for Vercel

Create a `.env.local` file (local) or set in Vercel dashboard:

```env
NEXT_PUBLIC_API_URL=https://your-bot-api.com
```

Then in `app/page.tsx`, change:
```typescript
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/bookings';
```

## Development

### Project Structure
```
dashboard/
├── app/
│   ├── page.tsx          # Main dashboard page
│   ├── layout.tsx        # Root layout
│   └── globals.css       # Global styles
├── next.config.js        # Next.js config
├── tailwind.config.js    # Tailwind config
├── tsconfig.json         # TypeScript config
└── package.json          # Dependencies
```

### Technologies

- **Next.js 14** - React framework
- **TypeScript** - Type safety
- **Tailwind CSS** - Styling
- **Axios** - HTTP client

## Troubleshooting

### "Failed to fetch bookings"
- Make sure bot API is running: `python api_server.py`
- Check that bot is writing to `../data/state.json`
- Verify API is listening on http://localhost:8000

### "No bookings yet"
- Detected bookings appear only after bot processes a new booking
- Check bot logs to see if bookings are being detected

### CORS errors
- Flask API has CORS enabled
- If still getting errors, check that API URL is correct

## Development Commands

```bash
# Start dev server
npm run dev

# Build for production
npm run build

# Start production server
npm start

# Run linter
npm run lint
```

## Future Improvements

- [ ] Add filters (by platform, date range, status)
- [ ] Add detailed booking info modal
- [ ] Add email log/history
- [ ] Add dark mode toggle
- [ ] Add database backend instead of state.json
