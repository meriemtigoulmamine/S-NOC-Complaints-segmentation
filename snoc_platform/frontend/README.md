# SNOC Platform Frontend

React + Vite + TypeScript frontend for the SNOC Platform.

## Setup

```bash
npm install
cp .env.example .env
```

Edit `.env` with your backend URL (default: `http://localhost:8000`).

## Development

```bash
npm run dev
```

## Build

```bash
npm run build
```

## API Integration

The frontend connects to the FastAPI backend at `VITE_API_URL`. API services are in `src/api/`:

- `accounts.ts` - Account CRUD operations
- `vpn.ts` - VPN account creation
- `unlock.ts` - Account unlocking
- `otp.ts` - OTP number updates
- `password.ts` - Password resets
- `escalate.ts` - Escalation requests

## Project Structure

```
src/
├── api/           # API client and services
├── components/    # React components
├── types/         # TypeScript type definitions
├── App.tsx        # Main app with routing
└── main.tsx       # Entry point
```