# Live NSE market quote snapshots

The Live Market workspace is a provider-quote snapshot monitor, not a tick-by-tick exchange terminal.

## Enablement
1. Add `TWELVE_DATA_API_KEY` as the primary provider secret and/or `FINNHUB_API_KEY` as the fallback secret. Finnhub is used only when its NSE `.NS` quote probe returns a valid price.
2. Confirm the provider plan covers NSE quote access and explicitly permits public redistribution on a public website.
3. Only after that licence check, add `NSE_MARKET_DATA_PUBLIC_DISPLAY_ALLOWED=true` as a GitHub Actions secret.
4. Optionally define the repository Actions variable `NSE_LIVE_SYMBOLS` as a comma-separated NSE cash-equity watchlist (maximum 8 symbols). The default watchlist is RELIANCE, TCS, HDFCBANK, ICICIBANK and INFY.

## Refresh and display
- Scheduled polling runs every 15 minutes on weekdays during the NSE session window.
- The public site reads the latest snapshot from the dedicated `market-data` branch and refreshes its view every 60 seconds.
- Up to 200 timestamped snapshots are retained per symbol for a same-session price trace.
- Missing symbols are omitted, never filled with guessed prices.
- Twelve Data is attempted first; Finnhub is a fallback only when its NSE quote endpoint returns valid data. Provider timestamps and exchange delays depend on the account plan. The UI must not label this as exchange-certified real-time or websocket data.

## Guardrails
- No price values are published unless the public-redistribution permission secret is enabled.
- No live quote requests are made when the market is closed, credentials are absent, or redistribution permission is absent.
- API quotas apply per symbol. Keep the watchlist small and review the provider plan before increasing it.
- This workflow does not place trades, execute orders or generate guaranteed signals.
