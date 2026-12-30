# Feature shells and later connector plan

## Release mode

This release deploys the UI surfaces, calculation primitives, source-status reporting and a read-only backend scaffold. It does **not** claim that the unavailable external sources have been connected. The Pages app remains a static, read-only research interface.

The generated `integration_status.json` is the deployment manifest for the Integration Centre. Each module publishes a machine-readable status, evidence counts (where available), a short explanation and its next integration step. The app reads this file at runtime; it does not infer connector success from an empty output file.

## Modules now included

| Module | Delivered now | Later connection required |
|---|---|---|
| NSE company financial statements | Coverage UI and missing-input visibility | NSE / issuer annual and quarterly filing adapters, document parsing and review |
| SEC issuer / XBRL | Contact guard and source status | Valid `SEC_CONTACT` secret and successful SEC access; SEC is not a substitute for NSE filings |
| Annual statement ratios | Net margin, ROA/ROE, revenue growth, current/quick ratio, debt/equity, net debt, asset turnover, FCF/FCF margin and clearly labelled PBT-based EBITDA/interest-coverage proxies where reported inputs exist | Wider reported-field coverage; original PDF verification for consequential use |\n| P/E, P/B, P/S, EV/EBITDA | P/E from dated NSE close / annual EPS; P/B, P/S and EV/EBITDA calculation functions | Date-aligned market cap/share count, book value, sales, debt and cash for the remaining multiples |
| Peer benchmarks | Strict same-sector, same-industry and same-period median engine | Verified company classification and enough comparable observations |
| DCF | Input-driven DCF function with WACC / terminal-growth validation | Filing-backed free cash flow, share count, net debt and explicit assumptions |
| Business DNA | NSE issuer directory, evidence status and search page | Document discovery, extraction and human review of named relationships |
| Angel One live market data | Read-only FastAPI/WebSocket scaffold and deployment files | Broker credentials, private secret storage, cloud project, billing and service deployment |
| F&O | Existing EOD research workspace | Source-backed updates and any future live feed separately |

## Financial statement adapter contract

The later NSE filing adapter must preserve at least:

- NSE symbol / issuer identity and ISIN where available.
- Statement name and reported metric / XBRL concept.
- Value, currency and unit / scale.
- Fiscal year, fiscal period, period start and end.
- Filing / publication date.
- Original document URL, document title and page number.
- Extraction method and review status.

Do not merge values with different periods, currencies or units. Keep restatements and consolidated / standalone statements distinguishable. An unavailable fact remains null with a source status.

## Valuation functions

`src/valuation_models.py` exports:

- `calculate_multiples(...)`: computes the four common multiples only when the required denominator is positive and inputs are finite.
- `calculate_peer_median(...)`: excludes the subject company and unverified classifications; requires identical sector, industry and fiscal period; hides the median below the minimum peer count.
- `calculate_dcf(...)`: requires explicit current FCF, annual growth assumptions, WACC, terminal growth, net debt and shares outstanding. It rejects WACC less than or equal to terminal growth.

No default growth rate, WACC, peer set or market data are silently inserted. These functions are calculation engines, not a market-data provider or investment recommendation.

## Business DNA evidence rules

A supplier / buyer / customer / distributor edge must be separately reviewed and must keep its source URL, title, fiscal year, page and supporting excerpt. Candidate relationships remain unverified and cannot be rendered as confirmed links. Aggregate concentration disclosures (for example, top-customer share without a named customer) should remain metrics, not named counterparties.

## Live-feed security boundary

The Angel One service is separate from GitHub Pages. It has no order placement, modification or cancellation endpoints. API key, client code, PIN, TOTP seed, JWT and feed token must remain in private server-side secrets. Never add them to browser JavaScript, the Pages artifact, repository files or public workflow logs.

The Cloud Run setup is a paid / potentially billable configuration. The scaffold is intentionally inactive until the owner configures a project, private secrets, service permissions, budget controls and deployment.

## Release checks

The analysis workflow runs unit tests, the model-health checker and integration-status generator. The Pages workflow requires and publishes:

- `model_health_report.json`
- `integration_status.json`
- `business_dna_graph.json`
- `company_data_coverage.json`
- `investment_catalogue.json`

A green deployment confirms that the feature shells and generated artifacts passed build validation. It does not turn WARN or connector-pending modules into connected data services.
