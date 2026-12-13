# Angel One live-feed integration plan

## Architecture

`Angel One SmartAPI WebSocket` → `live_service` on Google Cloud Run → authenticated read-only API/WebSocket → GitHub Pages research terminal.

The existing NSE EOD pipeline remains the historical source of truth for daily analytics and GitHub Pages deployment. Live events are a separate intraday overlay. Do not silently merge incomplete live ticks into EOD history.

## Rollout gates

1. Create/confirm an Angel One trading account and enable SmartAPI.
2. Create an API key and store all four credentials in Google Secret Manager.
3. Connect the GitHub repository to Google Cloud Build and deploy the private Cloud Run service.
4. Confirm authentication, WebSocket connection, exchange timestamps and real market updates.
5. Add reconnect/backoff, daily re-authentication monitoring, persistent tick storage and stale-feed indicators.
6. Add an authenticated browser-to-backend path before connecting the public GitHub Pages frontend.
7. Only after measured validation, expand the subscription universe and add quote/depth mode.

## Current implementation boundary

The repository contains the first read-only service and Google Cloud Run deployment configuration. It is not an active live feed yet: no Angel One credentials or Google Cloud project/permissions have been configured, and the service must be deployed and authenticated before it can stream actual data.
