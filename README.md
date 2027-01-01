# NSE Investment Intelligence

A public, read-only NSE market research terminal built with Python, Pandas, GitHub Actions and GitHub Pages.

**Live website:** https://bharath2212-dec.github.io/NSE-Investment-Intelligence/

## What the platform does

- **Market overview:** market breadth, trend regime proxy, participation above moving averages, signal mix and liquidity-weighted market map.
- **Company research:** search NSE symbols and inspect price, risk, trend, momentum and available disclosure evidence.
- **Investment rankings:** transparent cross-sectional quantitative scores and rule-based BUY / HOLD / SELL screening labels.
- **Market universe:** separate cash-market instruments and categories such as equities, ETFs, REITs and InvITs where the NSE security master identifies them.
- **Technical analysis:** daily price history, moving averages, RSI, MACD, ADX, ATR, Bollinger measures, volatility and drawdown.
- **F&O intelligence:** end-of-day futures positioning and options open-interest views when valid official NSE F&O files are available.
- **Portfolio lab and alerts:** browser-side portfolio calculations and rule-based watch alerts; these do not place orders.
- **Supply-chain intelligence:** A–Z discovery across the full NSE listed-equity universe, official NSE annual-report/BRSR filing retrieval first, up to three report attachments per issuer refresh, page-linked table and narrative candidates, and a separate verified relationship register. Discovery is batched across scheduled runs to respect runtime limits; companies with no accessible public filing remain explicitly uncovered rather than being assigned guessed counterparties. A relationship is published as verified only when its review status, source URL, page number and evidence excerpt are present.
- **Progressive loading:** large research datasets are split into on-demand JSON modules to keep the public Pages payload small.

## Data pipeline

The GitHub Actions orchestrator runs three engines:

1. **Data Engine** downloads official NSE cash-market Bhavcopies, normalizes legacy and UDiFF formats, builds the security datasets and attempts an independent public-data cross-check.
2. **Analysis Engine** builds the market universe, quantitative indicators, historical series and supply-chain disclosure outputs.
3. **Dashboard Deploy Engine** builds the terminal, splits data into lazy-loaded modules, validates the public payload and deploys GitHub Pages.

The historical data processor accepts genuine NSE legacy and UDiFF archives and rejects a dataset that does not span at least five calendar years. Coverage must still be confirmed from the latest successful production run's first/last trading dates and session count before describing a particular symbol as having a complete five-year record.

## Quantitative methodology

The initial cross-sectional score combines:
- Momentum: 30%
- Trend: 20%
- Risk: 20%
- Liquidity: 15%
- Stability: 15%

The EOD screening labels use explicit confirmation rules. BUY requires at least 6 of 7 positive checks, a score of at least 75 and at least 180 sessions. SELL requires a score below 35 and at least 4 of 6 bearish checks. Other cases are HOLD.

These thresholds are research hypotheses, not validated predictive models. The score currently uses price/volume-derived data and does not include verified company fundamentals, news sentiment or a complete point-in-time backtest. Historical forward-return analogs are descriptive statistics, not calibrated probabilities or price targets.

## Data availability and limitations

| Area | Current interpretation |
|---|---|
| NSE cash equities | Official end-of-day data; no intraday/tick feed |
| Five-year history | Pipeline now supports legacy + UDiFF archives and enforces a five-year date-span gate; confirm actual latest coverage before presenting it as complete |
| ETFs / REITs / InvITs | Classification depends on the official security master and instrument descriptions |
| F&O | Official EOD source only; if NSE archives are unavailable, the dashboard reports unavailable rather than inventing values |
| Fundamentals / valuation | Annual-report statement ratios are calculated where reported inputs exist; P/E, P/B and P/S use dated NSE EOD prices and reported capital inputs where available. EV/EBITDA is a clearly labelled PBT-based proxy, not standard EBIT-based EV/EBITDA. Per-ratio coverage and missing-input reasons remain explicit. |
| Supply chain | Full NSE equity-universe queue; report retrieval and extraction are batched; named relationships remain incomplete until source evidence is found and reviewed |
| Intraday / live streaming | Not implemented; no every-second market feed |
| Trading / broker execution | Disabled; this is a read-only research project |

## Open-source ecosystem

The platform's provider and project integration register documents compatible resources including TejHQ, nselib, candL, StockLens and OpenBB, their licence/data restrictions, canonical-source hierarchy and integration gates. See [Open-source ecosystem integration](docs/OPEN_SOURCE_ECOSYSTEM.md). The TejHQ independent market-data check compares all overlapping NSE EQ rows across available yearly partitions; it never replaces NSE canonical prices.

## Data sources

- **Primary:** official NSE cash-market Bhavcopy archives and NSE security master.
- **Derivatives:** official NSE F&O Bhavcopy archives, subject to availability.
- **Cross-check:** TejHQ public Indian-markets archive as a secondary validation source, not a replacement for NSE.

Third-party broker data is not republished without explicit redistribution permission. The project does not store broker credentials in the public repository.

## Running and deployment

The public site is deployed through GitHub Actions and GitHub Pages. A successful workflow proves that the pipeline built and published its artifacts; it does not by itself prove every browser interaction, data field or external CDN is working. Before a live demonstration, open the public URL in a browser and test company search, technical history, market-universe filters, F&O availability, supply-chain evidence links and mobile layout.

## Annual-report financial statements\n\nThe analysis pipeline imports the attributed CC BY 4.0 [NSE annual-report financial dataset](https://github.com/PhdSatyam/Phddata) for matched NSE issuers, preserving standalone/consolidated basis and source quality flags. See [annual-report data pipeline and limitations](docs/ANNUAL_REPORT_DATA_PIPELINE.md). Original issuer PDFs remain the primary evidence and must be checked for important figures.\n\n## Exchange data permissions\n\nSee [exchange data access and connector activation](docs/EXCHANGE_DATA_ACCESS.md). NSE/BSE automated filing retrieval is permission-gated; public visibility is not a blanket licence to automate, store or redistribute exchange content.\n\n## Risk and use disclaimer

This project is educational market research software, not investment advice. Quantitative labels are not personalised recommendations, guaranteed forecasts or trade instructions. All displayed market prices are end-of-day and may be stale outside the latest published NSE session. Verify information against official exchange filings and consult a qualified professional before making financial decisions.

No live orders are placed by this project.


## Feature modules and later connections

The deployed app includes the Company Research, Valuation, Peer Benchmarks, DCF, Business DNA and Integration Centre workspaces. Their current data-connector readiness is published in `integration_status.json`; missing data is shown as pending rather than filled with sample figures. Read [the feature scaffold and connector plan](docs/FEATURE_SCAFFOLDS_AND_CONNECTOR_PLAN.md) for the financial-data contract, valuation calculation engines, evidence requirements and the later read-only Angel One service setup. The Angel One backend is a disconnected scaffold and is not active until private credentials and paid cloud hosting are configured.


## Terminal command interface and open-source references

The NSE terminal includes a keyboard-first command launcher inspired by open-source terminal interaction patterns. Use `RELIANCE DES`, `INFY GP`, `TCS VAL`, `EQS`, `FNO`, `SUPPLY`, `SRC`, or `HELP`; press `/` to focus the command bar. Commands route into existing NSE modules and retain the project's source-date and EOD limitations. See [the terminal pattern review and command map](docs/OPEN_SOURCE_TERMINAL_PATTERNS.md). The reference projects are not bundled as runtime dependencies; no paid feed, login, or broker order execution is added.
