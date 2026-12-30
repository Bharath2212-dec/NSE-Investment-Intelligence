# Advanced Quant and Trading Research Suite

Five NSE-focused research engines are being introduced. Every engine is read-only research or simulation; no broker execution is connected.

1. Limit order book: C++20 price-time priority, FIFO matching and cancellation. The sub-400ns figure is a target only. It must be measured on documented hardware with repeatable benchmark runs and tail latency before any performance claim. EOD OHLCV cannot reconstruct queue position or real fills; realistic microstructure work requires timestamped order events.
2. Statistical arbitrage: online Kalman hedge-ratio estimation, rolling spread z-score and explicit fee/slippage filtering. Pair admission requires training-only cointegration/stability tests and point-in-time adjusted data.
3. Options and SVI: Black-Scholes-Merton European pricing and raw-SVI total-variance fitting. A numerical fit is not an arbitrage-free certification. Add quote quality, calendar/butterfly checks, Indian expiry/lot conventions and discrete dividends before production use.
4. Avellaneda-Stoikov: inventory-skewed reservation price and quotes for simulation only. Realistic validation needs tick/order-book events, queue priority, adverse selection, fees, latency and partial fills; EOD candles are insufficient.
5. Walk-forward ML alpha: expanding folds with purge/embargo and approximate deflated-Sharpe probability accounting for trial count. Promotion additionally requires nested feature selection, leakage tests, an untouched final holdout, realistic costs and regime stability.

Integration policy: canonical NSE data only; preserve timestamp, symbol, series, adjustment basis, source and quality metadata; separate equities, ETFs and derivatives; one coordinator aggregates immutable run manifests; no agent can weaken risk gates. Zero passing strategies is a valid outcome.

Implementation boundary: Python primitives live in src/advanced_quant/engines.py, C++20 prototype in cpp/order_book, and regression tests in tests/test_advanced_quant.py. This is not yet a deployed dashboard feature, validated strategy, or certified latency result. UI wiring, scheduled data outputs, full exchange-contract integration and hardware benchmarks remain gates.
