# NSE Investment Intelligence — Agentic Research & Decision Ecosystem

## Operating boundary
This is an NSE-first research, portfolio-risk and paper/backtest ecosystem. It is not a broker, does not route orders, does not connect crypto venues and must not place live trades. All external code is pinned to a commit and retains its upstream licence and notices. Do not copy a repository merely because it is popular; use compatible modules and document adaptations.

## Desk architecture

### 1. Research Desk
- **OpenBB**: provider abstraction / Python, API and agent-tool patterns. It is not a free data feed by itself; provider licences, quotas and data provenance remain mandatory.
- **NSE-native sources**: official NSE security master, bhavcopies, corporate announcements and permitted integrated filing data remain the system of record.
- **Qlib + RD-Agent**: factor research and experiment orchestration. Run generated code in a disposable sandbox with no secrets, no write access to production data and strict compute/time limits. Promote a factor only after frozen out-of-sample validation.
- **Kronos**: optional candle-sequence forecasting experiment. Treat model output as a scenario distribution, not a target price or guaranteed prediction; evaluate against simple baselines on NSE data.
- **Trader News**: source-linked, timestamped NSE issuer news and announcements. Deduplicate, classify event type, retain original URL/time and distinguish exchange filings from media commentary. No unsourced summaries.
- **Daily report**: scheduled research digest can be added only after source freshness and alert delivery are validated.

### 2. Investment Committee
- **TradingAgents**: independent analyst, bull, bear, trader and risk-agent workflow; adapt roles to NSE facts and EOD data.
- **AI Hedge Fund**: investor-style viewpoints as an additional opinion layer, not a vote that overrides verified data.
- **Decision judge**: evidence-weighted, repeatable result; every claim links to an input field and source. The current project-level AI debate remains deterministic until a private server-side LLM gateway is deployed.
- Agents may disagree. Missing facts remain unknown; agent consensus is not proof.

### 3. Decision & Risk Desk
- **Time Machine**: 10,000-run historical-return bootstrap, with target/stop/expiry probabilities, fixed seed for reproducibility and explicit model limitations.
- **Position Sizer**: risk-budget sizing in rupees; whole NSE shares or whole F&O lots; include stop distance, estimated costs and exposure cap.
- **Portfolio risk**: correlation/covariance, concentration, sector exposure, liquidity, drawdown, stress and historical-simulation views.
- **Risk manager veto**: enforce predeclared limits before a candidate can advance. Missing stop, stale price, weak history, failed validation or breached drawdown means no trade.
- The included defaults are configurable research controls, not personal investment advice or universal optimal thresholds.

### 4. Execution Desk
- **NautilusTrader**: study its event-driven architecture and deterministic backtest patterns; use only in isolated paper/backtest mode after NSE instrument and data adapters are validated. LGPL obligations must be reviewed before copying/embedding.
- **Freqtrade** and **Hummingbot**: crypto-specific; excluded from the NSE product. Their GPL/Apache licences do not make their exchange scope suitable here.
- **CCXT**: crypto exchange connector; excluded. No crypto accounts, API keys or trading routes in this repository.
- No live execution adapter is enabled. Any future broker integration remains read-only unless separately authorised and reviewed.

## Agent workflow
1. Validate NSE symbol, timestamp, corporate-action adjustment and source provenance.
2. Build a point-in-time research snapshot; reject look-ahead and survivorship leakage.
3. Run deterministic factors and baseline comparisons; optional forecasting is a challenger, not the source of truth.
4. Run bull, bear, value, quant and risk reviewers independently.
5. Judge evidence quality, freshness, disagreement and missing inputs.
6. Run Monte Carlo scenarios and calculate size from the configured rupee risk budget.
7. Risk manager can veto. Only a passing candidate enters paper/backtest evaluation.
8. Store the full decision record: data snapshot, code/model version, assumptions, output, costs, benchmark and reviewer findings.
9. Walk-forward and untouched holdout tests; paper trading before any future live discussion.

## Upstream inventory and reuse policy
| Project | Use in this NSE ecosystem | Treatment |
|---|---|---|
| OpenBB | Provider and agent-tool architecture | Adapt provider contracts; upstream repository/licence identity needs a fresh legal check before source vendoring; never assume free underlying data |
| ccxt | Crypto exchange API | Excluded from NSE project |
| Kronos | Candle forecasting research | MIT; optional isolated evaluation; no forecast treated as fact |
| Microsoft Qlib | Quant research/backtest framework | MIT; adapt only after point-in-time NSE data adapter |
| Microsoft RD-Agent | Factor/model R&D automation | MIT; sandbox only; no secrets or production writes |
| ZhuLinsen/daily_stock_analysis | MIT-licensed multi-market AI reports, news and scheduled notifications | Rebuild only the NSE-specific report/data-provider layer; its current upstream is multi-market and relies on configurable external providers; never copy secrets or treat AI output as verified facts |
| TradingAgents | Multi-agent committee design | Apache-2.0; adapt role logic; pin upstream version and test claims |
| ai-hedge-fund | Investor persona research | Optional independent opinion; not an authority |
| NautilusTrader | Event-driven backtest/paper architecture | LGPL-3.0; study/adapt after legal review; no live venue adapter |
| freqtrade | Crypto execution bot | Excluded; GPL-3.0 and wrong asset scope |
| hummingbot | Crypto market making | Excluded; wrong asset scope |
| QuantOS | Valuation, risk, factor and portfolio modules | Vendored separately in PR #102 under Apache-2.0 notices |

## Safety and validation gates
- Never run an autonomous code-writing agent with GitHub tokens, broker credentials or production secrets in its environment.
- No strategy promotion based only on in-sample Sharpe, win rate or agent consensus.
- Include fees, taxes, spread, slippage, corporate actions and realistic liquidity in backtests.
- Freeze parameters before out-of-sample tests; record every experiment to limit selection bias.
- Fail closed on stale or missing price, missing stop, missing source, unsupported instrument or policy breach.
- LLM output is untrusted text. It cannot write data, modify risk policy or execute trades.
