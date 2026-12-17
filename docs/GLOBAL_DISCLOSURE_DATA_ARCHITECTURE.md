# Global Company Disclosure & Financial Data Foundation

## Product objective

Build a free-first public research index for companies and securities worldwide. Discover issuers and exchange listings, retrieve company-published financial statements and regulatory filings, normalise reported facts, and retain a traceable link from every displayed figure to its source document and reporting period.

This is a coverage programme, not a claim that one API contains every company. Publicly listed issuers are the first priority. Private companies are included only where a public registry or company voluntarily publishes usable information; missing private-company accounts must remain unavailable.

## Data layers

1. **Issuer master** — legal name, former names, jurisdiction, legal identifier (LEI where available), official website, industry, status and source.
2. **Security master** — ticker, exchange/MIC, ISIN, FIGI, instrument type, currency, listing status and issuer link. A company may have many listings and instruments.
3. **Disclosure catalogue** — regulator/exchange, filing type, filing date, period end, accession/document ID, canonical source URL, language, document format and retrieval status.
4. **Reported financial facts** — concept/tag, taxonomy, value, unit/currency, period start/end, instant-vs-duration, consolidated/standalone scope, dimensions, restatement flag and source filing.
5. **Standardised statements** — income statement, balance sheet and cash flow. Preserve original reported facts alongside mapped/common labels; never silently overwrite issuer-specific concepts.
6. **Company intelligence** — business description, segments, subsidiaries, ownership, peers and supplier/customer relationships. Every relationship must have a source, evidence excerpt/reference, date and confidence; inferred links must be labelled as inferred.
7. **Quality and provenance** — provider, retrieval timestamp, filing timestamp, freshness, coverage window, validation outcome, licence/terms and stale/unavailable/error status.

## Initial public-source connector roadmap

| Jurisdiction / source | Initial use | Important boundary |
|---|---|---|
| US SEC EDGAR / data.sec.gov | Issuer submissions, filing history and XBRL company facts | US SEC registrants; descriptive User-Agent and fair-access policy required |
| UK Companies House API | Company identity, filing history and available accounts documents | UK entities; accounts availability varies by company and filing |
| EU ESEF / national OAMs | Annual financial reports and Inline XBRL disclosures | Coverage and access differ by national mechanism |
| Japan EDINET | Statutory securities reports and XBRL | Japanese filings; API credentials/terms may apply |
| India NSE/BSE/MCA | Listed-company announcements, exchange filings and available financial disclosures | Exchange and registry endpoints have distinct formats, access rules and availability |
| Canada SEDAR+ | Issuer profiles and continuous disclosure documents | Canadian reporting issuers |
| Australia ASIC/ASX | Listed issuer announcements and public company records | Separate regulator and exchange access/terms |
| Other exchanges/regulators | Add country adapters incrementally | Do not claim coverage until tested and measured |

Use official sources first. Open-source parsers and public datasets may help transform or map data, but are not substitutes for the original disclosure. Respect robots, rate limits, authentication, copyright, redistribution and provider terms. Do not bypass access controls.

## Canonical data model

- `issuer(issuer_id, legal_name, jurisdiction, lei, website, industry_code, status)`
- `security(security_id, issuer_id, ticker, mic, isin, figi, asset_type, currency, listing_status)`
- `filing(filing_id, issuer_id, regulator, form_type, filed_at, period_end, source_url, language, status)`
- `fact(fact_id, issuer_id, filing_id, taxonomy, concept, value, unit, period_start, period_end, dimensions, scope, restated)`
- `relationship(source_issuer_id, target_issuer_id, relation_type, evidence_filing_id, source_url, observed_at, confidence, evidence_type)`
- `source_run(source_id, started_at, completed_at, records_seen, records_saved, status, error_code)`

Use stable internal IDs. Tickers are not primary keys: they can change, be reused, or refer to different securities on different exchanges.

## Financial statement normalisation rules

- Store the original fact exactly as reported, including units, dimensions, fiscal period and consolidation scope.
- Map to a common metric only when taxonomy and context support the mapping.
- Distinguish annual, quarterly, trailing-twelve-month and instant balance-sheet values.
- Never compare currencies without an explicit FX source, rate date and conversion method.
- Preserve restatements and amended filings as new versions; show which version is used.
- Do not fill missing periods with estimates. Estimates belong in a separate modelled-data layer.
- Ratios such as P/E, ROE, debt/equity and free-cash-flow yield require defined formulas and compatible inputs.

## Delivery architecture

- Scheduled GitHub Actions jobs ingest incremental issuer/security/disclosure updates.
- Cache raw source responses and immutable filing metadata; avoid re-downloading unchanged documents.
- Parse large filings in batch jobs, not in the public browser.
- Publish compact, partitioned JSON/Parquet datasets by region and issuer; lazy-load company-level data.
- Keep the existing NSE engine operational as the India market adapter.
- Dashboard displays source, as-of date, fiscal period, currency, filing link and coverage status for each dataset.
- A source outage must mark that source stale/unavailable and must not erase previously validated records or fail unrelated regions.

## Acceptance gates before calling a region covered

1. Official issuer/listing universe imported with counts and a dated source manifest.
2. Duplicate and identifier-collision checks passed.
3. Filing discovery works for a representative sample of large, mid and small issuers.
4. Income statement, balance sheet and cash-flow facts reconcile to original filings for sampled companies.
5. Currency, fiscal period, units, dimensions and restatements are preserved.
6. Every displayed figure opens its source filing.
7. Missing, stale, blocked and unsupported data are visibly distinguished.
8. Automated tests and a production deployment pass.

## Release sequence

- **Phase A:** robust global issuer/security identity and source registry.
- **Phase B:** US SEC XBRL ingestion end-to-end as the first fully testable financial-data adapter.
- **Phase C:** UK, EU, Japan, India and Canada adapters, each with independent coverage metrics.
- **Phase D:** cross-market statement normalisation and peer comparison.
- **Phase E:** sourced ownership, subsidiary and supply-chain graph.
- **Phase F:** AI research summaries grounded in stored filing facts, with citations to source documents.

## Honest coverage promise

The interface must report actual issuer, listing, filing and financial-fact coverage by country and date. “Global” means the system can search and progressively connect supported jurisdictions; it must never imply that every company worldwide has complete, current, machine-readable financial statements.
