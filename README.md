# NSE Investment Intelligence

Cloud-based NSE Investment Analysis and Automation System.

## Data sources and frequency

- **Historical baseline:** official NSE daily market reports processed by the existing GitHub Actions pipeline.
- **Live-data extension:** optional, separate Angel One SmartAPI read-only WebSocket service in `live_service/`.
- The live service is not active until an eligible Angel One account/API key is configured and the service is deployed on an always-on cloud host.
- Do not treat the static GitHub Pages dashboard or scheduled GitHub Actions as a real-time data server.

## Features

- NSE equity and ETF tracking
- Daily price history
- 20, 50 and 200-day moving averages
- RSI, MACD, Sharpe ratio, annualised volatility and maximum drawdown
- Buy / Hold / Sell research signals
- F&O end-of-day scans and options open-interest analysis
- Automated cloud updates and company supply-chain disclosure research
- Optional Angel One live market-data bridge (read-only; no order execution)

## Angel One live service

See [live service setup](live_service/README.md) and [integration rollout plan](docs/ANGELONE_LIVE_FEED_PLAN.md).

The service exposes read-only health, snapshot and WebSocket endpoints. Credentials belong only in the private environment-variable settings of the backend host. Never put broker credentials in GitHub files, GitHub Pages, browser code, or chat.

## Technology

- Python, Pandas, NumPy
- GitHub Actions and GitHub Pages for the EOD pipeline
- FastAPI, Uvicorn and Angel One SmartAPI for the optional live service

## Disclaimer

Signals and analytics are for research purposes only. They are not guaranteed forecasts or personalized investment advice. Live data may be delayed, incomplete or disconnected; check timestamps and feed health before relying on it.
