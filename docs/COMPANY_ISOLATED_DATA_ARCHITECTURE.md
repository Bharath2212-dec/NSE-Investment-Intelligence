# Company-isolated research storage

## Data flow

NSE market data, annual-report statements and the separate supply-chain engine feed the company-store builder during dashboard deployment. The builder emits a compact issuer index plus one directory per NSE symbol. Each company directory contains a manifest and independent module payloads. The main dashboard selects one symbol, loads its fundamentals module, and fetches other modules only when the user opens them.

## Storage layout

- `output/company_store/index.json`: compact NSE issuer directory for search and selection.
- `output/company_store/companies/<SYMBOL>/manifest.json`: symbol-level module routing and readiness.
- `output/company_store/companies/<SYMBOL>/modules/profile.json`
- `output/company_store/companies/<SYMBOL>/modules/market_data.json` (compact per-symbol NSE EOD OHLCV history)
- `output/company_store/companies/<SYMBOL>/modules/fundamentals.json`
- `output/company_store/companies/<SYMBOL>/modules/quant.json`
- `output/company_store/companies/<SYMBOL>/modules/supply_chain.json`
- `output/company_store/companies/<SYMBOL>/modules/derivatives.json`
- `output/company_store/companies/<SYMBOL>/modules/corporate_events.json`
- `output/company_store/companies/<SYMBOL>/modules/annual_reports.json`
- `output/company_store/companies/<SYMBOL>/modules/news.json`

The investment catalogue is also split: `investment_catalogue_index.json` contains the NSE stock directory; `investment_catalogue_products.json` contains mutual-fund NAV and NSE filing records, loaded only when Research or Mutual Funds is opened.

## Analysis pipes

Each module is an independent input boundary for later analysis. Market history is stored as columnar arrays in the selected company module (date, OHLC, volume, turnover and trades), so the dashboard does not download every company’s history when it opens. A downstream engine can consume one symbol and one module without reading every company or every research module. Module outputs preserve their own status and source records. Verified supply-chain relationships and unverified extraction candidates remain in different arrays.

## Performance intent

- Initial app load: compact NSE stock index only.
- Research entry: compact issuer directory and deferred product catalogue.
- Company selection: one company's fundamentals module.
- Module selection: one module for the selected company.
- The complete company financial-coverage JSON is not shipped as a public main-dashboard payload.

## Data integrity

Unavailable module data has explicit status values. Missing facts are not zero-filled. Unverified candidates are not displayed as confirmed suppliers or customers. Report links are not treated as extracted financial facts. Historical market data is labelled NSE EOD and never described as live; company events are included only when present in the source event dataset.
