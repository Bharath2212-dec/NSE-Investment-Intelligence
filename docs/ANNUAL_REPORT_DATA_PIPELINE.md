# Annual-report financial data pipeline

## Current free secondary dataset

The analysis workflow imports the public **NSE Annual Report Data** dataset maintained by PhdSatyam:

- Repository: https://github.com/PhdSatyam/Phddata
- Pinned source commit: `51a6909436220536e7aedf91bcf1d3624b80776c`
- Data licence: CC BY 4.0 (attribution is retained in generated JSON and the company research panel).
- Dataset methodology and quality notes: https://github.com/PhdSatyam/Phddata/blob/51a6909436220536e7aedf91bcf1d3624b80776c/about.html
- Per-company data is read from `data/f/{SYMBOL}.json`; the company index is `data/companies.json`.

The dataset describes 1,270 NSE-listed companies and extracted annual financial statements from FY2008-09 through FY2025-26, with separate consolidated/standalone statements and special statement fields for banks, NBFCs and insurers.

## Import behaviour

`src/import_annual_report_dataset.py`:
1. Loads the current NSE cash-equity universe.
2. Intersects NSE symbols with the dataset index; it does not guess symbol mappings.
3. Fetches only matched per-company JSON records from the pinned public GitHub source.
4. Caches each issuer record in `data/annual_report_dataset/cache` for reuse across GitHub Actions.
5. Retains annual values, year, basis, INR crore unit convention, EPS as printed, source commit, licence and methodology URL.
6. Retains source scale-outlier flags. Flagged company-years remain visible for audit but are excluded from calculated ratios.
7. Emits `annual_report_financials.json` and `annual_report_financials_status.json`.

The company research panel displays the last ten available annual periods and allows switching consolidated/standalone. The dataset's original PDF URLs and page-level citations are not present in its per-company JSON; the app clearly discloses this and links to the dataset's record and quality methodology.

## Quality controls

The upstream maintainer reports automatic extraction, about 7% of company-year financial records failing plausibility checks, and a random PDF spot-check in which 96.7% of sampled core values were found on the statement page (94.8% for NBFCs and 83.5% for banks). These are the maintainer's reported validation results, not an independent audit by this project. Values should be checked against original issuer reports before consequential use.

- Never treat flagged values as validated.
- Never silently substitute a standalone value for consolidated; the selected basis is displayed.
- Do not calculate P/E, P/B, P/S or EV/EBITDA without date-aligned price, shares, and balance-sheet/earnings inputs.
- The imported dataset is a seed coverage source, not a complete archive of every listed issuer's PDF.

## Original annual report evidence layer

For issuers absent from the dataset, the next source of truth is the issuer's own investor-relations / annual-report page and the official filing document. A document record should preserve symbol, issuer name, financial year, basis, publication date, original URL, retrieval time, document checksum, PDF page number and extracted evidence. Annual-report documents remain issuer-owned. Do not bypass exchange bot controls or automate exchange collection without express written permission; do not republish full PDFs unless the relevant rights permit it.

## Kaggle and other public datasets

Kaggle may be used only after verifying the exact dataset owner, licence, date range, company universe, schema, provenance and quality. A Kaggle upload without a clear licence or original-report references is not imported as production financial facts. The pinned CC BY dataset above is the current primary secondary-source import; other datasets can be added as independently labelled corroborating sources.

## Outputs

- `annual_report_financials.json`
- `annual_report_financials_status.json`
- `fundamentals_data.json` (annual history + calculated quality ratios)
- `company_data_coverage.json`
- `integration_status.json`


## Calculated annual statement ratios

The fundamentals engine calculates net margin, ROA, ROE, equity/assets, revenue growth, current ratio, quick ratio, borrowings/equity, net debt, asset turnover, free cash flow and FCF margin when the underlying reported fields are present and unflagged. EBITDA margin and interest coverage are displayed only as explicitly labelled PBT-based proxies because PBT may include non-operating income. Each metric is null when its required source facts are absent. P/E uses a dated NSE EOD close divided by annual reported EPS; it is not TTM P/E. P/B, P/S and EV/EBITDA remain pending until dated market capitalisation/share-count and aligned valuation inputs are available.


## Dated market valuation inputs

The NSE security-master parser preserves the official `ParVal` face value by symbol and equity series. Where a dated NSE EOD close, positive face value and reported paid-up equity share capital are all present, shares outstanding (crore) are derived as equity share capital (INR crore) divided by face value (INR/share), and market capitalisation is derived from the dated close. P/B and P/S then use the latest unflagged reported book equity and revenue. EV/EBITDA is emitted only as an explicitly labelled PBT-based proxy when both borrowings fields, cash and positive proxy EBITDA exist. This method is not suitable for non-standard/multiple share classes and must be reviewed against issuer filings; missing inputs remain null. Standard EBIT-based EV/EBITDA remains pending.
