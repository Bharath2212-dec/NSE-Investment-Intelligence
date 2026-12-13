# Angel One read-only live market-data service

This is a separate, always-on backend for the NSE Investment Intelligence terminal.
It does not replace or modify the existing NSE end-of-day GitHub Actions pipeline.

## What it does

- Authenticates to Angel One SmartAPI using private environment variables and a TOTP secret.
- Resolves configured NSE cash symbols against Angel One's public instrument master.
- Opens SmartAPI WebSocket Streaming 2.0 and subscribes in LTP mode.
- Exposes `GET /health`, `GET /api/live/status`, `GET /api/live/snapshot`, and `WS /ws/market`.
- Keeps the broker API key, PIN, TOTP seed, JWT and feed token on the server only.

## Intentionally excluded

There are no order placement, modify, cancel, GTT, or trading endpoints. Do not add broker credentials to GitHub Pages, browser JavaScript, repository files, or a public GitHub Actions log.

## Deploy

Deploy this directory as a Docker web service on an always-on host that supports outbound WebSockets. Build context: `live_service`; Dockerfile: `Dockerfile`; exposed port: `8000` (the service reads the host's `PORT` variable).

Add these private environment variables in the host dashboard:

- `ANGEL_API_KEY`: API key created in Angel One SmartAPI.
- `ANGEL_CLIENT_CODE`: Angel One client code.
- `ANGEL_PIN`: account PIN/password required by SmartAPI login.
- `ANGEL_TOTP_SECRET`: TOTP authenticator secret (not a current OTP).
- `ANGEL_SYMBOLS`: optional comma-separated NSE symbols. Default list is in `.env.example`.
- `CORS_ORIGINS`: set to the exact deployed terminal origin once the frontend is connected.

Never place these values in this repository. If any secret is exposed, revoke/rotate it with Angel One immediately.

## Local smoke test

```bash
cd live_service
python -m venv .venv
# activate the environment, then:
pip install -r requirements.txt
cp .env.example .env
# populate .env locally; do not commit it
set -a && . ./.env && set +a
python app.py
```

Check `/health` and `/api/live/status`. Without credentials, health stays available and status reports that configuration is missing. With valid credentials, check `connected: true`, then `/api/live/snapshot` for received packets.

## Important operating notes

- SmartAPI documents a maximum of 1,000 token/mode subscriptions per WebSocket session. This service starts with a small watchlist; expand in batches only after validating the subscription quota.
- This is an event-driven feed. A symbol with no new market event will not necessarily emit a new tick every second.
- This is broker-provided market data, not an exchange-authorized full tick-by-tick order-book feed.
- SmartAPI authentication, TOTP requirements, rate limits and terms can change. Confirm current account/API eligibility with Angel One before deployment.
- The current implementation uses LTP mode. Quote/Snap Quote depth and historical candle ingestion are later phases.
- A cloud host is required; GitHub Pages and scheduled GitHub Actions are not always-on WebSocket servers.
- Live data must be labeled with exchange timestamps and stale-feed status in the UI before being used in research decisions.
