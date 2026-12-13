# Angel One live-feed integration plan

## Architecture

`Angel One SmartAPI WebSocket` → `live_service` (always-on Docker backend) → read-only HTTP/WebSocket endpoints → terminal frontend.

The existing NSE EOD pipeline remains the historical source of truth for daily analytics and GitHub Pages deployment. Live events are a separate intraday overlay. Do not silently merge incomplete live ticks into the EOD history.

## Rollout gates

1. Create/confirm an Angel One trading account and enable SmartAPI.
2. Create an API key and configure private backend environment variables.
3. Deploy `live_service` on an always-on host.
4. Confirm authentication, WebSocket connection, exchange timestamps and several real market updates.
5. Add reconnect/backoff, daily re-authentication monitoring, persistent tick storage and stale-feed indicators.
6. Connect the deployed terminal to the service URL; keep all secrets server-side.
7. Only after measured validation, expand the subscription universe and add quote/depth mode.

## Current implementation boundary

This repository commit adds the first read-only service and deployment instructions. It does not claim that a live feed is active: no Angel One account/API credentials or cloud-host URL have been supplied, and the static GitHub Pages frontend cannot host a persistent broker WebSocket. The current service is an initial integration scaffold that must be deployed and authenticated before it can stream actual data.
