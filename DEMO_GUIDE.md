# Demo guide — NSE Investment Intelligence

## Suggested five-minute walkthrough

1. Open the public website and point out the latest EOD data date shown in the terminal.
2. Start with Market Overview: explain that breadth and the market regime are descriptive indicators built from the available NSE EQ universe.
3. Search a known NSE company symbol. Explain that the company view is built from historical price and quantitative risk/trend metrics.
4. Open Investment Rankings and show the score components and rule-based BUY / HOLD / SELL criteria. Emphasise that these are screening labels, not validated forecasts.
5. Open Market Universe and demonstrate the instrument/category filters. Show that an equity and an ETF are distinct instrument records.
6. Open Technical Charts and demonstrate the daily history and technical indicators.
7. Open F&O Intelligence and explain that the page uses official NSE end-of-day files; if the source is unavailable, the terminal displays that status rather than fabricated option-chain values.
8. Open Supply Chain Intelligence and distinguish confirmed reviewed relationships from candidate disclosure evidence.
9. Finish with the three-engine GitHub Actions pipeline and Pages deployment artifact.

## Claims to avoid

- Do not call the data real-time, intraday or every-second. It is EOD.
- Do not claim a complete five-year history for every stock until the latest production artifact confirms the actual date span and per-symbol session counts.
- Do not claim PE, valuation, audited financial ratios or fundamentals are live/populated until a source-linked fundamentals dataset is implemented and checked.
- Do not call candidate supplier/customer matches confirmed relationships.
- Do not claim F&O is populated if the latest source status is UNAVAILABLE or the futures/options tables are empty.
- Do not describe BUY / SELL as investment advice or a backtested strategy.
- No broker order placement is enabled.

## Pre-demo checklist

- [ ] Open the live website in Chrome and refresh with cache disabled.
- [ ] Confirm the displayed EOD as-of date.
- [ ] Search one large-cap symbol and one ETF; check that they are classified separately.
- [ ] Open the Technical Charts tab and load a symbol's history.
- [ ] Open Market Universe and test category/series filters.
- [ ] Check F&O source status before showing derivatives tables.
- [ ] Open Supply Chain Intelligence and click at least one source link.
- [ ] Test the layout at desktop and mobile widths.
- [ ] Keep the latest successful Actions run and this README available for questions.
