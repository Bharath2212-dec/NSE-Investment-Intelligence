# NSE Investment Intelligence — open-source ecosystem integration

## Purpose

Use compatible open-source projects as independently labelled providers and research references. The platform's canonical universe, NSE price history, security master, filings, financial facts and generated research remain owned by this repository's pipeline. External datasets must enrich or validate them; they must never silently replace them.

## Provider and project register

| Project | Intended use | Code licence / data caveat | Integration decision |
|---|---|---|---|
| [TejHQ tej-bazaar](https://github.com/tejhq/tej-bazaar) and [Indian-markets dataset](https://huggingface.co/datasets/tejhq/indian-markets) | Independent NSE EOD price, adjusted-price, corporate-action and delivery cross-check | Pipeline/SDK are MIT; dataset/source terms and attribution must be checked separately. API quotas and paid endpoints are not assumed free. | Existing TejHQ check is expanded to compare every overlapping EQ row in available yearly Parquet partitions. NSE remains canonical. |
| [nselib](https://github.com/RuchiTanmay/nselib) | Optional NSE endpoint adapter reference for cash, derivatives, filings and market activity | Apache-2.0 package; it accesses NSE public endpoints. Exchange terms, access controls, rate limits and availability still apply. | Do not use as a way around NSE denials or permissions. Add individual endpoints only after schema, rate-limit and permission tests. |
| [candL](https://github.com/indubitablysrivathsan/candL) | Research reference for DuckDB storage, historical OI, futures basis, PCR, max pain, participant positioning and breadth | No clearly verified repository licence in the inspected metadata. | Reimplement independently from documented formulas and our own licensed NSE source data; do not copy code until licence is verified. |
| [StockLens](https://github.com/marketcalls/StockLens) | Screener UX, saved screens, SQL filter design, company pages | MIT code, but its README describes a FinEdge API dependency; API data access is not presumed free or redistributable. | Use product patterns only; keep our own data and query engine. |
| [Market Lab](https://github.com/heysanjeevv/market-lab) | NSE sector map, swing research/backtests, confirmed market structure (BOS/CHoCH), support/resistance, fair-value gaps, replay and read-only broker market-data adapters | MIT code; broker credentials and any broker-provided data remain user/account-specific and must never enter public Pages artifacts. | Adapted daily confirmed-pivot structure, S/R zones and three-candle gap analytics in this branch. EOD only; no broker secrets, intraday replay or order execution. Attribution is in THIRD_PARTY_NOTICES.md. |
| [OpenBB](https://github.com/openbq-org/OpenBB) | Provider contracts, typed datasets, REST/MCP/analyst integrations | Apache-2.0 code; OpenBB itself does not provide market data. Provider terms remain separate. | Adopt provider architecture; do not install the full distribution in the critical GitHub Pages pipeline without a tested need. |
| [jugaad-data](https://github.com/jugaad-py/jugaad-data) | Additional reference for NSE/RBI download handling | Verify current licence, endpoint behaviour and exchange terms before production use. | Candidate adapter only; not a silent fallback around source restrictions. |
| [PhdSatyam/Phddata](https://github.com/PhdSatyam/Phddata) | Existing secondary annual-financial coverage seed | Pinned dataset commit and CC BY 4.0 attribution are retained by the existing importer. Values still require original-report verification. | Keep and reconcile; never replace original NSE data or issuer PDFs. |

## Market Lab-inspired daily research added in this branch

- `src/build_market_structure.py` computes daily structure bias, confirmed swing highs/lows, BOS/CHoCH close-break events, nearby support/resistance zones and unfilled three-candle gaps from our NSE EQ OHLCV archive.
- Pivots are only published after three later sessions confirm them, avoiding the common look-ahead error in swing-point detection.
- The feature is wired into the analysis workflow, the generated terminal data and the selected-company research panel.
- These are descriptive chart-pattern calculations. They do not identify actual institutional orders, establish "smart money" intent or produce trade instructions.
- Market Lab's live broker adapters and minute-by-minute replay are not imported: the current public product is a static EOD research terminal and must not publish user broker credentials.

## Adaptive regime intelligence added in this branch

- `src/build_market_regime.py` derives daily BULL, BEAR, SIDEWAYS, HIGH_VOLATILITY and TRANSITION states from the NSE EQ equal-weight return proxy, advancing-stock breadth, realised volatility and 20/60-session trend.
- The current regime selects an explicit, normalised factor-weight policy for momentum, trend, risk, liquidity and stability. Those weights feed the existing quant score and are published with the score payload.
- The market command centre displays the derived state, its inputs and the active factor weights. Regime history is retained for later walk-forward validation.
- Thresholds and weights are initial research hypotheses. They must be evaluated out-of-sample with corporate-action handling, realistic delivery costs, turnover, drawdown and survivorship controls before any claim of predictive value.
- [VectorBT](https://github.com/polakowo/vectorbt) is retained as an optional isolated backtesting benchmark, not a runtime dependency or source of market facts. Integrate it only behind a reproducible adapter after compatibility, licensing and transaction-cost behaviour are checked.

## Canonical source hierarchy

1. Original issuer annual reports, quarterly results and official company disclosures, with document URL, page, publication date, basis, currency, units and checksum.
2. Official NSE security master, cash-market Bhavcopy and official F&O EOD files, subject to availability and permissions.
3. Existing pinned CC BY 4.0 extracted annual-report dataset, clearly labelled secondary and reconciled against issuer reports when possible.
4. TejHQ public yearly Parquet as an independent market-price / corporate-action / delivery validation provider.
5. Other public repositories as separately labelled corroboration only after licence, provenance, coverage and schema review.

Conflicts remain visible as separate observations. No source is silently overwritten. No inferred supplier/customer relationship is shown as verified.

## Target ecosystem services

- **Market data:** NSE canonical EOD, symbol history, corporate actions, adjusted-return series, liquidity and delivery analytics.
- **Derivatives:** multi-session F&O history, options OI/volume changes, PCR, max pain, futures basis/carry and participant positioning. Every metric requires a date/expiry and source record. Current official F&O availability remains distinct from a complete historical archive.
- **Fundamentals:** standalone/consolidated P&L, balance sheet and cash-flow facts with original PDF page evidence; financial-sector-specific templates for banks, NBFCs and insurers.
- **Valuation:** P/E, P/B, P/S, EV/EBITDA, EV/EBIT, DCF and peer medians only with correctly aligned price, shares, statement basis, fiscal period and units.
- **Quant:** factor scores, risk/return, drawdown, volatility, beta, Sharpe/Sortino and walk-forward/backtest controls with survivorship and corporate-action handling.
- **Business intelligence:** verified supplier/customer/distributor/subsidiary graph with page-linked evidence; unverified candidates remain separate.
- **Delivery surfaces:** static GitHub Pages first; versioned read-only JSON/API contracts; optional OpenBB-compatible FastAPI provider later. No paid service is required for the static public terminal.

## Data and compliance guardrails

- Code licence does not automatically grant redistribution rights for collected data.
- Do not bypass 403 responses, bot controls, authentication, rate limits or permission gates.
- Do not commit API keys, broker credentials, cookies or tokens.
- Do not add live order placement. Any future broker feed must remain read-only unless a separate, explicitly reviewed product decision is made.
- Keep source URL, retrieval time, licence, data as-of date, units, basis and quality status with each observation.
- Null is not zero. Missing is not complete. A green workflow means build success, not full source coverage.

## Release gates

1. Provider unit tests and schema tests pass.
2. Secondary source comparisons report matched rows, dates, difference distribution and unavailable years.
3. Original-report facts retain page-level evidence and statement basis.
4. Valuation tests cover zero/negative denominators, scale mismatches, stale prices and basis mismatch.
5. Supply-chain tests require URL, page and excerpt for verified edges.
6. Public Pages build and browser smoke tests pass.
7. Integration status is published with explicit AVAILABLE / PARTIAL / PERMISSION_REQUIRED / UNAVAILABLE states.
