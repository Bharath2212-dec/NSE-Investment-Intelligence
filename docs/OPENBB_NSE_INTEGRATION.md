# OpenBB-Inspired NSE Research Platform Integration

## Objective

Upgrade NSE Investment Intelligence using the OpenBB Open Data Platform (ODP) architecture while preserving the existing NSE-first product, data pipeline, and public GitHub Pages deployment.

OpenBB is an open-source data integration platform for analysts, quants, and AI agents. It is a data/backend foundation, not a ready-made drop-in replacement for this repository's static website. OpenBB Workspace is a separate product. This project will adopt compatible data-provider and API patterns without making the public terminal dependent on a paid Workspace account.

References:
- https://github.com/openbq-org/OpenBB
- https://docs.openbb.co/python
- OpenBB source is licensed under Apache License 2.0. Retain required notices when redistributing OpenBB code.

## Non-negotiable product boundaries
1. NSE cash equities, NSE ETFs, and NSE derivatives remain the product scope.
2. Do not add ZAVREN.
3. Keep the current GitHub Actions data, analysis, supply-chain, and Pages deployment stages.
4. Preserve existing NSE market data and the public CC BY 4.0 annual financial dataset. OpenBB must enrich/standardize, never replace either.
5. Do not require paid data subscriptions or OpenBB Workspace for the public terminal.
6. Never fabricate fundamentals, supplier links, prices, filings, or valuation inputs. Every fact must carry provenance and a status.
7. Keep the current static Pages terminal usable when an optional API service is offline.

## Target architecture

### A. Source adapters
- NSE market adapter: existing NSE EOD prices, security master, corporate actions, indices, ETF/NAV, and F&O files.
- Public annual-financial adapter: existing pinned PhdSatyam/Phddata importer, with CC BY 4.0 attribution and commit pin.
- Official filing adapter: existing NSE XBRL adapter, respecting the permission gate.
- Issuer-report adapter: company IR/annual-report discovery and extraction, retaining original PDF URL, document date, page/section evidence, statement basis, currency, and units.
- Optional OpenBB adapters: use OpenBB-supported provider interfaces for compatible data sources only where they add a source not already covered. Do not fetch a second copy of NSE data through an unrelated provider and silently replace the canonical NSE feed.

### B. Canonical data contract
Normalize data into a provider-neutral contract before calculations:
- instrument: NSE symbol, ISIN where available, instrument type, issuer name, sector, industry.
- observation: metric/concept, value, currency, unit/scale, period start/end, fiscal year, statement basis (standalone/consolidated), filing/publication date.
- provenance: provider, source URL, retrieval timestamp, source commit/version, license, original document URL, page/section citation, raw source concept.
- quality: verified-from-original-report, exchange-filed, secondary-extracted, inferred-candidate, conflicting, stale, or unavailable.

Never merge records solely on company name. Reconcile by NSE symbol/ISIN, fiscal period, statement basis, currency, unit, and concept. Keep conflicting records side by side and flag them. A secondary extracted dataset must not be labelled verified against an issuer PDF unless PDF evidence was actually checked.

### C. Research and calculation layer
Use a deterministic calculation layer with explicit formulas and input lineage:
- Profitability: gross/operating/net margins, ROA, ROE, ROCE.
- Financial strength: current/quick ratio, debt/equity, net debt, interest coverage.
- Efficiency and cash flow: asset turnover, CFO, FCF, FCF margin, cash conversion.
- Valuation: annual and TTM P/E, P/B, P/S, EV/EBITDA, EV/EBIT, dividend yield, DCF, and peer comparison only when all inputs are present, correctly scaled, and date-aligned.
- Quant research: returns, volatility, drawdown, Sharpe/Sortino, beta, liquidity, momentum, and risk flags using existing NSE time series.

Each calculated value must expose formula, inputs, input dates, basis, source quality, and calculation status. Do not mix standalone and consolidated inputs or use annual EPS as TTM EPS. A missing input means null plus a clear reason, not a guessed value.

### D. API and application layer
- Keep GitHub Pages as the no-cost public static terminal.
- Define a versioned, read-only JSON API contract that mirrors the canonical research datasets.
- If an OpenBB-compatible backend is deployed later, expose normalized NSE datasets through a separate FastAPI service and OpenBB provider integration. Keep this service optional and independently deployable.
- The frontend should consume the same versioned JSON schema whether served as static artifacts or by an API.
- Do not add the OpenBB Python package to core Actions requirements until a concrete provider integration is implemented and tested; the full package is not required merely to adopt the architecture.

### E. First-class terminal experience
The unified company workspace should have one symbol search and one company context across:
1. Overview and price/volume chart.
2. Financial statements and multi-year trend.
3. Valuation and peer comparison.
4. Quant signals, risk, and backtest context.
5. Corporate actions, filings, and events.
6. ETF/F&O views where relevant to the instrument.
7. Supply-chain evidence with verified and candidate relationships visually separated.
8. Data provenance and coverage panel.

Use consistent units, Indian numbering where appropriate, clear as-of dates, responsive layouts, fast search, keyboard accessibility, and meaningful loading/error states. Never show sample/demo values as live research data.

## Delivery sequence and acceptance gates
### Phase 1 — Architecture and compatibility
- Freeze canonical schemas and provider interface.
- Map existing NSE, annual dataset, XBRL, report-document, and market outputs to the contract.
- Add schema/version tests and provenance tests.
- No production data source is removed.

### Phase 2 — Data reconciliation
- Merge existing NSE and annual dataset records without destructive overwrite.
- Add original issuer PDF evidence only after extraction and page-level traceability.
- Produce conflict, coverage, freshness, and source-quality reports.
- Reject unit/basis/date mismatches in ratio calculations.

### Phase 3 — Quant and valuation
- Add missing valuation ratios only when underlying data is verified and aligned.
- Validate calculations against hand-checked company examples and independent tests.
- Keep unavailable metrics null and explain exactly which input is missing.

### Phase 4 — Product UX
- Integrate canonical data into the unified company workspace.
- Add interactive peer, financial-history, risk, and valuation views.
- Add browser-level smoke tests for search, navigation, data rendering, and mobile layout.

### Phase 5 — Optional OpenBB backend
- Implement and test a small OpenBB-compatible provider/API service.
- Deploy separately from GitHub Pages, with no mandatory paid dependency.
- Verify provider discovery, schema compatibility, authentication/CORS, rate limits, and fallback behavior before enabling publicly.

## Definition of done
The project is not first class merely because OpenBB is installed. Completion requires:
- reproducible green pipeline;
- all displayed data linked to source and as-of date;
- reconciled company/fiscal-year/basis records;
- no fabricated or silently overwritten facts;
- tested formulas and valuation inputs;
- responsive, browser-tested company workspace;
- clear coverage for all supported NSE instruments;
- static public site continues to work without optional backend services.

## Current known gaps to close
At the time this integration plan was drafted, the existing production pipeline had calculated annual-EPS P/E for a subset of companies, while P/B, P/S, and EV/EBITDA lacked aligned inputs. Official NSE XBRL ingestion was permission-gated. Original issuer-report discovery/extraction and verified supply-chain relationships were incomplete. F&O history coverage also needed expansion beyond a single session. These are explicit engineering work items, not features to mark complete by adding UI labels.