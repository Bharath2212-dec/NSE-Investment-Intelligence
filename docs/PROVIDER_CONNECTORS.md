# Optional market-data provider connectors

The terminal's primary price and volume source remains the official NSE pipeline. This module adds connection diagnostics for optional external providers; it does not replace NSE data or publish third-party quotes.

## Configure credentials

Add only the providers you have accounts for under GitHub repository Settings -> Secrets and variables -> Actions:

- `TWELVE_DATA_API_KEY`
- `FINNHUB_API_KEY`
- `ALPHAVANTAGE_API_KEY`

Never place keys in source files, dashboard JavaScript, committed workflow YAML, or chat messages. The workflow probes at most one symbol per configured provider per analysis run (default: RELIANCE). Change the probe symbol with `NSE_PROVIDER_PROBE_SYMBOL` if required.

## What the status means

- **connected**: the provider returned a usable response for the specific probe.
- **check_required / coverage_or_key_check**: the key exists but the response did not prove the requested symbol coverage.
- **not_configured**: no credential was supplied.
- **research_only**: an unofficial source such as yfinance is documented but not called by the production workflow.

Finnhub's probe uses the Yahoo-style `.NS` suffix and must be treated as a coverage test, not an assumption that NSE is supported. Alpha Vantage is tested against a BSE symbol as a supplementary cross-check only, not an NSE primary feed. Twelve Data is probed for an NSE daily series.

## Quotas, licensing and safety

The diagnostics make one request per configured provider per analysis run. They do not crawl the NSE universe and do not run every second. Respect the provider's current plan limits and terms. A successful API response does not grant redistribution rights. Public display is disabled in the connector payload until the relevant licence explicitly permits it. Third-party records must never overwrite official NSE records without a separate, documented reconciliation and source-precedence policy.
