# NSE Agentic Decision Intelligence Ecosystem

## Objective
Create one coordinated research ecosystem for NSE equities and exchange-traded products. The ecosystem searches broadly, researches deeply, challenges conclusions and returns a traceable decision brief. It is not an order-execution system.

## Agent topology
1. **Orchestrator / Chief Investment Research Agent** — resolves the user query, selects agents, enforces evidence and time boundaries, merges outputs and writes the final decision brief.
2. **Universe & Discovery Agent** — NSE listed-security master, liquidity/turnover, sector, industry, corporate actions and instrument classification. Equity and ETF universes stay separate.
3. **Market Regime Agent** — Nifty/Sensex and sector breadth, volatility, trend, advance/decline, market stress and regime changes.
4. **Company Fundamental Agent** — annual reports and NSE filings; P&L, balance sheet, cash flow, quality, growth, leverage and accounting consistency.
5. **Valuation Agent** — P/E, P/B, P/S, EV/EBITDA, DCF, sensitivity and peer-relative valuation. Missing inputs block unsupported outputs.
6. **Technical & Market Structure Agent** — EOD trend, confirmed pivots, support/resistance, gaps, volume, volatility and structure. No look-ahead.
7. **News & Event Agent** — timestamped NSE announcements, results, corporate actions and reputable news; classifies event, materiality, source and confidence.
8. **Supply-chain & Corporate Network Agent** — named counterparties only when supported by issuer disclosures; distinguishes verified, candidate and inferred edges.
9. **F&O & Derivatives Agent** — permitted EOD contract data, open-interest/volume changes, PCR and parity diagnostics; explicitly labels EOD proxies and unavailable live feeds.
10. **Strategy Research Agent** — pre-registers hypothesis, method, benchmark, costs, sample window and holdout before testing.
11. **Backtest Developer Agent** — implements the frozen strategy contract; cannot select settings from holdout results.
12. **Independent Tester Agent** — runs tests/backtests and reports results; cannot edit strategy code or parameters.
13. **Bias & Robustness Agent** — leakage, look-ahead, survivorship, overfit, multiple testing, regime splits, walk-forward and holdout audits.
14. **Time Machine / Monte Carlo Agent** — 10,000 reproducible bootstrap paths by default, target/stop/expiry frequencies and outcome distribution. EOD-only mode is explicit; no intraday claims.
15. **Position Sizer & Portfolio Risk Agent** — rupee risk budget, whole shares/lots, costs, concentration, covariance, drawdown and portfolio exposure.
16. **Bull Case Agent** — strongest evidence-based upside thesis, catalysts and valuation path.
17. **Bear Case / Red Team Agent** — falsification, downside scenarios, accounting red flags, liquidity and thesis-break conditions.
18. **Decision Judge** — weighs evidence quality and disagreement; may return avoid/watch/insufficient evidence. It must not force a BUY/SELL answer.
19. **Portfolio Monitor Agent** — watchlist/holdings monitoring, thesis changes, risk alerts and event calendar. Read-only; no broker order placement.
20. **Research Journal Agent** — records hypothesis, source snapshot, model version, parameters, rejected ideas and decision outcome.

## Decision protocol
- First establish instrument, source timestamps, data coverage and whether the query is investment or trade research.
- Separate verified facts, calculated metrics, estimates and model inferences.
- Never use post-decision data in historical tests; point-in-time filings and corporate actions are mandatory.
- Keep idea generation separate from test execution. Seal holdout data from researchers and developers.
- Include realistic brokerage, STT, exchange charges, GST, stamp duty, slippage and liquidity constraints when cost inputs are available. Otherwise mark net performance incomplete.
- Monte Carlo output is a conditional historical resampling estimate, not a forecast or guarantee.
- Position sizing is bounded by user-entered capital and risk fraction; quantity is rounded down to a whole share or F&O lot.
- News must include source URL, publication timestamp, event timestamp when known, and age.
- Decision report includes bull case, bear case, base case, valuation range, probability estimates with method, risk/reward, position-size ceiling, invalidation conditions, confidence, missing data and source ledger.
- If agents disagree materially or data is stale/incomplete, the judge reports uncertainty instead of averaging away disagreement.

## NSE data boundaries
Use only permitted NSE/BSE/AMFI/company-public data already available in the project. SEC-only, Nasdaq and US political-trading connectors are not NSE evidence. Do not bypass exchange access restrictions or data licensing. Never fabricate missing filings, news, relationships or financial facts.

## Deployment stages
A. Source vendoring and license/provenance inventory (this branch).
B. NSE adapter layer and unit tests.
C. Research-agent orchestration and decision contract.
D. Risk lab integration and dashboard panels.
E. End-to-end artifact validation and production deployment.
