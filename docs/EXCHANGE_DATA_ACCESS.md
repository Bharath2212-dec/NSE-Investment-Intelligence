# Exchange data access and connector activation

## Why exchange connectors are gated

The NSE website Terms of Use prohibit systematic or automated data collection (including scraping, extraction and harvesting) without express written permission. They also restrict copying, storing, disseminating and redistributing website content without the required rights.

BSE's website terms likewise restrict automated collection and redistribution. A publicly viewable filing page or an undocumented website JSON route is not a free, licensed developer API.

This repository therefore does not bypass bot protection, replay browser cookies, rotate identities, or scrape either exchange by default.

## NSE XBRL adapter

The repository includes `src/build_nse_financials.py`, which can:
- query the official Integrated Filing - Financials endpoint;
- retrieve XBRL/XML or ZIP attachments;
- retain raw numeric facts with taxonomy concept, context, period, unit, audit/consolidation flags and filing URL;
- process the NSE cash-equity universe in bounded batches with a weekly cache.

The workflow passes `secrets.NSE_DATA_PERMISSION` into the adapter. It remains disabled unless that secret is set to the exact value `approved`, and it should only be set after written NSE permission expressly covers the intended automated retrieval, storage and publication. A permission to view/download for personal use is not necessarily permission to automate or republish.

## NSE corporate-announcement feed

The corporate transaction intelligence adapter uses the NSE corporate-announcements endpoint. It is subject to the same written-permission gate as other automated NSE filing retrieval. Without `NSE_DATA_PERMISSION=approved`, the adapter makes no NSE network request and reports `permission_required`; it does not silently fall back to scraping. The secret must only be set after written permission explicitly covers automated collection, storage and intended publication.

## BSE connector

BSE financial-results and integrated-filing pages are registered in the Integration Centre. Automated retrieval is not enabled. It requires written permission or a suitable data licence and a verified mapping between the platform's issuer identity/ISIN and BSE scrip code. Never infer a BSE scrip code from an NSE symbol.

## SEC connector

The SEC connector is separate from Indian filings. It requires a valid contact email in the GitHub Actions secret `SEC_CONTACT`. SEC issuer/XBRL facts must not be mistaken for NSE company financials.

## Local filing analysis

For research using a filing that the user is entitled to download and process, place the issuer's original XBRL/XML or ZIP attachment in a local, private workspace and preserve its official source URL, filing date, period, standalone/consolidated flag and audit status. Do not commit confidential or licensed exchange data into this public repository.

## Activation checklist

- [ ] Written NSE permission covers automated collection, storage and the intended display/redistribution.
- [ ] Set GitHub Actions secret `NSE_DATA_PERMISSION=approved` only after the above.
- [ ] Written BSE permission or licence covers the intended use.
- [ ] Add a verified BSE scrip-code-to-ISIN mapping source.
- [ ] Configure valid `SEC_CONTACT` if SEC coverage is wanted.
- [ ] Validate sample filings against issuer-published statements before enabling standardised ratios.
- [ ] Keep all missing values null; do not publish estimated or inferred financials as reported facts.
