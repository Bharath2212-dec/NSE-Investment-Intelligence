# NSE Investment Intelligence — Project Blueprint

## Objective
Build an automated, cloud-hosted, end-of-day research system for NSE-listed cash-market equities and ETFs. It collects exchange/company data, validates it, maintains a durable history, computes transparent metrics, links news and disclosures, and creates a daily ranked research report.

This is a decision-support tool, not an execution bot. It must never claim guaranteed or perfect predictions.

## Daily universe
- Ingest the full eligible NSE cash-market equity universe from the official security master.
- Exclude suspended, SME, illiquid, and non-equity instruments from the primary long-term ranking unless explicitly enabled.
- Analyse ETFs separately.
- Rank a liquid, investable shortlist (for example, top 50) while retaining the full-market scan.

## Data-source hierarchy
1. NSE official reports: current UDiFF bhavcopy, security master, daily volatility, delivery data, bulk/block deals, corporate actions, surveillance and price-band reports.
2. NSE/BSE official corporate filings: announcements, financial results, shareholding, board actions, investor presentations and annual reports.
3. Company investor-relations publications for source documents not available in exchange feeds.
4. Reputable news RSS/API feeds for context. News is secondary to exchange/company filings and must retain publisher, timestamp, URL and matched symbol.
5. Benchmark/index data from official exchange sources.

Respect exchange data-sharing terms, robots/access controls, publisher terms and API limits. Do not bypass access controls or treat a webpage screenshot as the authoritative data record.

## Pipeline
1. Scheduler starts after the NSE cash-market close on trading days.
2. Collector downloads official source files and records retrieval time, source URL, file hash and trading date.
3. Parser normalises symbol/ISIN, series, OHLC, volume, turnover, delivery and corporate-action fields.
4. Quality checks detect missing files, duplicate symbols, stale dates, impossible OHLC values, abnormal row counts and corporate-action discontinuities.
5. Validated rows are upserted into persistent cloud storage; raw source files and run logs are retained.
6. Metrics engine calculates technical, risk, valuation, quality, growth and relative-strength measures.
7. News/disclosure engine links events to symbols and classifies event type, materiality and sentiment with source citations.
8. Ranking engine produces explainable factor scores, risk flags and confidence/data-completeness labels.
9. Report builder creates CSV/XLSX and a concise daily research note with source links.
10. Failure alerts identify missing/late data; no report should present stale or incomplete data as current.

## Analysis modules
- Price/technical: 20/50/200-session moving averages, RSI, MACD, momentum, relative strength and trend.
- Liquidity/market activity: turnover, traded quantity, delivery percentage where available, volume spikes, volatility and market-cap/liquidity filters.
- Risk: annualised volatility, beta versus a selected benchmark, Sharpe ratio, maximum drawdown, downside volatility and correlation.
- Fundamentals: revenue/profit growth, operating and net margins, ROE/ROCE, leverage, interest coverage, operating cash flow, free cash flow and dilution.
- Valuation: P/E, P/B, EV/EBITDA, dividend yield and sector-relative valuation, only where data definitions and periods are comparable.
- Events/news: results, guidance, order wins/losses, management changes, pledges, auditor matters, litigation, corporate actions, regulatory action and material disclosures.
- Portfolio context: sector concentration, correlation, downside risk and position sizing scenarios.

## Ranking and prediction policy
- Use a documented multi-factor score with sector-aware comparisons and configurable weights.
- Keep fundamental quality, valuation, momentum, risk and event/news scores separate before combining them.
- Show the exact inputs, dates, sources and reason codes behind every score.
- Label forecasts as scenarios/probabilities with uncertainty, not certainties.
- Backtest using point-in-time data and avoid look-ahead/survivorship bias. Include transaction costs, slippage and corporate actions.
- Track subsequent 1M/3M/6M/12M outcomes and calibration; do not publish a model as validated until out-of-sample tests pass.
- Output labels are research classifications (Watchlist / Positive setup / Neutral / High risk), not personalised instructions to buy or sell.

## Reliability and audit
- Store raw files, normalised data, source metadata, timestamps, file hashes, code version and run status.
- Never silently forward-fill missing prices or overwrite a source record without audit history.
- Every report displays data-as-of date, coverage, stale/missing-data warnings and model version.
- News summaries must link to original articles/filings; conflicting reports are flagged.
- A failed or partial pipeline must produce a visible failure status, not a seemingly complete ranking.

## Build phases
1. Reliable daily NSE data ingestion and durable historical storage.
2. Historical backfill (target at least 3–5 years where legally and technically available).
3. Metrics and data-quality engine.
4. Official filings and news ingestion.
5. Explainable ranking, backtesting and calibration.
6. Excel dashboard and automated daily research note.

## Current status
- GitHub Actions can process the user's uploaded NSE PR archive and create an artifact.
- Current workflow is not yet a daily automatic collector.
- Current output is not yet a durable historical database.
- The current sample is one trading date only; long-window indicators and backtests are not yet valid.
