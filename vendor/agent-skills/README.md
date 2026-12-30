# Vendored agent skills and source provenance

This directory contains selected source files copied from the upstream projects below. Files remain in their upstream folder structure and are not silently represented as production-integrated.

## Sources
- Jake Schincariol, day-trader-skill: https://github.com/Jakeschincariol/day-trader-skill
  - Upstream branch: main; inspected tree commit: 3d0f4ef6986f4984b7c6bd46f7ff4f87744c3abd
  - License: MIT; original LICENSE retained.
  - Selected skills: alerts, analyst, budget/position sizing, entry, exit, news, risk, scanner, Time Machine. Python helpers copied where available.
- TraderMonty, claude-trading-skills: https://github.com/tradermonty/claude-trading-skills
  - Upstream branch: main; inspected tree commit: bb99b25cc901c7cdfbe4e4b42fd1929903c86119
  - Original LICENSE retained. See upstream license terms before redistributing beyond this repository.
  - Selected skills: strategy research journal, quant method selection, strategy review, look-ahead-bias test, execution feasibility, backtest review, market/news/sector/technical/scenario analysis, and position sizing guidance.

## NSE adaptation boundary
The upstream implementations are preserved for reference. US-specific SEC, Nasdaq, House Clerk, US symbol, US intraday and US market assumptions are not treated as NSE data sources. The production adapter must use the existing NSE security master, EOD OHLCV, NSE filings/annual-report facts, corporate actions, F&O contract master and permitted news sources. Any source that is unavailable or not licensed must remain visibly unavailable rather than be fabricated.

## Agent safety
All agents are research-only. No agent may submit, modify or cancel broker orders. No agent may claim a trade is safe or guaranteed. Every recommendation must carry data timestamps, source provenance, missing-data warnings, risk limits and an uncertainty statement. The tester is isolated from the strategy writer; the holdout set is sealed from idea generation and tuning.
