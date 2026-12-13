
# NSE Investment Intelligence

Cloud-based NSE Investment Analysis and Automation System.

## Data Source
Official NSE daily market reports.

Initial dataset: PR101226.zip

## Features
- NSE equity tracking
- ETF tracking
- Daily price history
- 20, 50 and 200-day moving averages
- RSI and MACD
- Sharpe ratio
- Annualised volatility
- Maximum drawdown
- Buy / Hold / Sell research signals
- Automated cloud updates
- Excel dashboard

## Technology
- Python
- Pandas
- GitHub Actions
- Excel

## Data Frequency
Daily end-of-day data. Not a real-time trading system.

## Disclaimer
Signals are for research purposes only and do not guarantee investment returns.


## Independent public-data validation
- TejHQ's public `tejhq/indian-markets` Hugging Face dataset is used as a secondary end-of-day price cross-check.
- The workflow compares the latest common trading date and matching NSE EQ symbols against the project's official NSE Bhavcopy data.
- Validation is supplementary: it does not replace NSE as the primary source, and missing/stale public snapshots are reported rather than silently treated as confirmed.
- TejHQ documents its public price, adjusted-price, corporate-action, delivery and metrics datasets. Its F&O tree is private, so this project will source F&O reports separately from NSE.


## Public product: NSE Intelligence Research Terminal

Public website: https://bharath2212-dec.github.io/NSE-Investment-Intelligence/

The project is designed as a free, read-only public research tool. No brokerage login, trading credentials, paid AI subscription, or order execution is required for the core static website.

### Current capabilities
- NSE cash-equity and instrument universe discovery, with category-separated search for equity, ETFs, futures, options, REITs and InvITs where exchange metadata supports classification.
- Five-year target daily EOD history where official archives and listing age permit.
- Technical and risk metrics: moving averages, RSI, MACD, ADX, ATR, Bollinger measures, realised/downside volatility, Sharpe, Sortino, drawdown, VaR/CVaR and liquidity.
- Transparent cross-sectional factor scores and rule-based research labels.
- Historical forward-return analog ranges for 1M/3M/6M; these are descriptive historical distributions, not calibrated forecasts.
- F&O end-of-day futures positioning and option open-interest snapshots when NSE archives are available.
- Portfolio workspace stored in the visitor's browser; do not enter sensitive account credentials.
- Local explainable Research Copilot for simple natural-language numeric screening. This is a deterministic filter engine, not a hosted LLM.

### Development roadmap
1. **Data integrity:** five-year coverage checks, missing/stale data monitor, source provenance, corporate-action-aware adjusted prices and robust per-symbol coverage.
2. **Quant research:** walk-forward out-of-sample backtests, transaction costs, slippage, benchmark-relative performance, factor attribution and regime-aware risk.
3. **Market intelligence:** sector/industry mapping, breadth, relative strength rotation, market regime and liquidity/volatility dashboards.
4. **Company intelligence:** verified financial statements, valuation, shareholding, corporate actions, exchange filings and results calendar from permitted sources.
5. **Derivatives intelligence:** expiry-aware futures basis, OI change, PCR, option chain concentration and risk scenarios, with explicit data timestamps.
6. **AI research:** cited summaries of filings and announcements, peer comparisons, explainable screen generation and question answering over verified source documents. Any LLM integration must use a protected server-side service; never put API keys in public JavaScript.
7. **Public reliability:** responsive terminal, accessibility, data-source health, deployment checks, caching and performance budgets.

### Public hosting and cost model
The public site is published with GitHub Pages and GitHub Actions from this public repository. The static website can be accessed by anyone without a paid subscription. GitHub Pages does not run server-side Python or Node services, so private-key-backed LLM requests and user accounts would require a separate backend. Public data access, provider terms, rate limits and exchange redistribution rights must be respected; free hosting does not make every market-data feed free to redistribute.

### Data and research limitations
- The primary pipeline is daily end-of-day NSE data, not guaranteed live or intraday data.
- Missing exchange archives, suspended securities and recent listings can have shorter history.
- Public price/volume snapshots are not a substitute for audited financial statements or official filings.
- Scores, screens and historical analogs are research aids, not personalised investment advice or guaranteed returns.
- The project is not affiliated with NSE or any broker.