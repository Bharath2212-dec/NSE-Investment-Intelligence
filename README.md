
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
