# Open-source terminal patterns adopted for NSE NEXUS

This project uses GitTrend.io as a discovery index and Terminal Zero as a reference for interaction patterns. It does not copy Terminal Zero branding or imply affiliation.

## Adopted patterns

- A keyboard-first command bar with short commands and ticker-plus-command syntax.
- Existing NSE modules are opened directly from commands rather than forcing users through several navigation clicks.
- Large data modules stay on demand; company-specific records are fetched only after selection.
- Source-status output remains visible and market values remain labelled as EOD or source-specific.
- Existing watchlist/portfolio, screener, historical charts, F&O and company analysis are reused rather than creating duplicate data pipelines.

## NSE command map

| Command | Action |
|---|---|
| `WEI` | Market overview |
| `DES RELIANCE` | Selected company workspace |
| `EQS` / `MOST` | Quantitative stock rankings |
| `UNIV` | NSE market universe |
| `FNO` | NSE futures and options workspace |
| `GP INFY` / `HP INFY` | Technical / historical chart |
| `VAL TCS` | Company valuation section |
| `CF TCS` | Annual-report statements |
| `SUPPLY` | Separate supply-chain workspace |
| `PORT` / `MON` | Browser-local portfolio |
| `ALRT` | Research alerts |
| `SRC` | Published source-status manifest |
| `AI` | AI research desk |
| `HELP` | Command reference |

Press `/` to focus the command bar. A plain NSE symbol or company name still opens the company workspace.

## Other GitTrend-discovered projects reviewed

- [OpenBB](https://github.com/OpenBB-finance/OpenBB): provider-normalisation, Python/REST/MCP integration. NSE NEXUS already has its own read-only OpenBB NSE extension.
- [Gloomberb](https://gittrend.io/repo/gloom-sh/gloomberb): command-palette and plugin patterns; its cloud/live-data dependencies are not adopted.
- [FinanceToolkit](https://gittrend.io/repo/JerBouma/FinanceToolkit): transparent formula library; use as a calculation audit/reference, not as an unverified source of company inputs.
- [FinanceDatabase](https://gittrend.io/repo/JerBouma/FinanceDatabase): broad instrument taxonomy; NSE's exchange master remains canonical for listed NSE instruments.
- [OpenCharts](https://gittrend.io/repo/dylanpersonguy/OpenCharts): charting interaction ideas; its bundled Binance data is not used as an NSE market feed.

## Data and licensing boundaries

Terminal Zero is MIT-licensed. This implementation adopts interaction and architecture ideas only; no Terminal Zero source files are vendored. No paid API, login, broker order placement, or unofficial simulated live quote is introduced. NSE market values remain sourced from the project's published exchange EOD pipeline. Public browser APIs may be used only where the source permits direct access and the panel clearly labels their provenance. Official real-time NSE quotes and complete exchange option-chain access are not assumed to be freely available.

## Reference

- [Terminal Zero source](https://github.com/RitOnchain/terminal-zero)
- [Terminal Zero hosted demo](https://ritonchain.github.io/terminal-zero/)
- [GitTrend.io](https://gittrend.io/)
