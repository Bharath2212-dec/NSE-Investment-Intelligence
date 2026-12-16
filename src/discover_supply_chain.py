import argparse
import json
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup

try:
    import fitz
except ImportError:
    fitz = None

BASE = Path("data/supply_chain")
CACHE_FILE = BASE / "cache" / "discovery_cache.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; NSEInvestmentIntelligence/1.0; public-disclosure-research)",
    "Accept": "text/html,application/pdf,*/*",
}
MAX_COMPANIES = 250
# Bound network discovery per scheduled run; cached companies remain effectively free.
MAX_REFRESH_PER_RUN = 20
MAX_PDFS_PER_COMPANY = 1
MAX_PDF_BYTES = 20 * 1024 * 1024
RELATION_WORDS = {
    "supplier": ("supplier", "suppliers", "vendor", "vendors", "raw material supplier"),
    "customer": ("customer", "customers", "buyer", "buyers", "client", "clients"),
    "distributor": ("dealer", "dealers", "distributor", "distributors", "retailer", "retailers"),
}

def clean(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()

def load_cache():
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def save_cache(cache):
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")

def get_company_universe(output_dir):
    universe_path = Path(output_dir) / "market_universe.csv"
    if not universe_path.exists():
        raise SystemExit("Missing market_universe.csv; build the NSE universe before supply-chain discovery.")
    frame = pd.read_csv(universe_path, low_memory=False).fillna("")
    frame = frame[
        frame.get("instrument_type", pd.Series("", index=frame.index)).astype(str).str.upper().eq("CASH")
        & frame.get("series", pd.Series("", index=frame.index)).astype(str).str.upper().eq("EQ")
    ].copy()
    frame = frame.drop_duplicates("symbol", keep="first")
    metric_path = Path(output_dir) / "quantitative_stock_metrics.csv"
    if metric_path.exists():
        metrics = pd.read_csv(metric_path, low_memory=False)
        if "symbol" in metrics and "median_turnover_20d" in metrics:
            frame = frame.merge(metrics[["symbol", "median_turnover_20d"]], on="symbol", how="left")
            frame["median_turnover_20d"] = pd.to_numeric(frame["median_turnover_20d"], errors="coerce").fillna(0)
            frame = frame.sort_values("median_turnover_20d", ascending=False)
    return frame.head(MAX_COMPANIES)[["symbol", "security_name"]].to_dict("records")

def unwrap_url(href):
    href = unquote(href or "")
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc:
        target = parse_qs(parsed.query).get("uddg", [])
        if target:
            return target[0]
    return href

def search_documents(session, symbol, company_name):
    query = f'"{company_name}" {symbol} annual report BRSR sustainability report filetype:pdf'
    url = "https://html.duckduckgo.com/html/"
    response = session.get(url, params={"q": query}, timeout=10)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    found = []
    for link in soup.select("a.result__a"):
        href = unwrap_url(link.get("href", ""))
        title = clean(link.get_text(" ", strip=True))
        if not href.startswith("http"):
            continue
        host = urlparse(href).netloc.lower()
        path = urlparse(href).path.lower()
        # Exclude search/social/market-data aggregators; prioritize issuer, NSE and BSE-hosted documents.
        if any(x in host for x in ("duckduckgo.", "google.", "facebook.", "linkedin.", "moneycontrol.", "screener.", "trendlyne.")):
            continue
        if not (path.endswith(".pdf") or any(k in (path + " " + title.lower()) for k in ("annual", "brsr", "sustainability", "investor", "integrated-report"))):
            continue
        found.append({"url": href, "title": title, "host": host})
    # Prefer direct PDF links and official exchange/company-hosted URLs.
    found.sort(key=lambda x: (
        0 if urlparse(x["url"]).path.lower().endswith(".pdf") else 1,
        0 if any(k in x["host"] for k in ("nseindia.com", "bseindia.com")) else 1,
    ))
    unique = []
    seen = set()
    for item in found:
        if item["url"] not in seen:
            seen.add(item["url"])
            unique.append(item)
    return unique[:MAX_PDFS_PER_COMPANY]

def relation_type(text):
    low = text.lower()
    for kind, words in RELATION_WORDS.items():
        if any(w in low for w in words):
            return kind
    return ""

def is_plausible_name(value):
    value = clean(value)
    if len(value) < 3 or len(value) > 140 or not re.search(r"[A-Za-z]", value):
        return False
    low = value.lower()
    blocked = ("supplier name", "customer name", "vendor name", "dealer name", "particulars", "description",
               "total", "amount", "percentage", "share of", "not applicable", "not available",
               "confidential", "name of the", "relationship", "counterparty")
    if any(x in low for x in blocked):
        return False
    if re.fullmatch(r"[\d\s.,%()/\-]+", value):
        return False
    return True

def extract_pdf(symbol, company_name, doc, session):
    records = []
    evidence = []
    try:
        response = session.get(doc["url"], timeout=20, stream=True)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").lower()
        raw = response.raw.read(MAX_PDF_BYTES + 1, decode_content=True)
        if len(raw) > MAX_PDF_BYTES or not (raw.startswith(b"%PDF") or "pdf" in content_type):
            return records, evidence, "not a supported PDF or exceeds size limit"
        if fitz is None:
            return records, evidence, "PyMuPDF unavailable"
        pdf = fitz.open(stream=raw, filetype="pdf")
        for page_index in range(len(pdf)):
            page = pdf.load_page(page_index)
            text = page.get_text("text") or ""
            if not text.strip():
                continue
            kind = relation_type(text)
            terms = [w for group in RELATION_WORDS.values() for w in group]
            matching = [w for w in terms if w in text.lower()]
            if matching:
                excerpt = clean(text)
                for word in matching[:3]:
                    pos = excerpt.lower().find(word)
                    if pos >= 0:
                        excerpt = excerpt[max(0, pos - 220):pos + 650]
                        break
                evidence.append({
                    "company_symbol": symbol, "company_name": company_name,
                    "document_url": doc["url"], "document_title": doc["title"],
                    "page_number": page_index + 1, "evidence_type": "keyword_context",
                    "relationship_type_hint": kind or "value_chain",
                    "evidence_excerpt": excerpt[:900], "review_status": "context_only_not_a_relationship"
                })
            # Only propose names from tables whose page context and column headers identify a relationship.
            try:
                finder = page.find_tables()
                tables = finder.tables if finder else []
            except Exception:
                tables = []
            for table in tables:
                try:
                    rows = table.extract()
                except Exception:
                    continue
                if not rows or len(rows) < 2:
                    continue
                header = [clean(x).lower() for x in rows[0]]
                header_text = " ".join(header)
                page_kind = relation_type(header_text + " " + text[:1800])
                if not page_kind:
                    continue
                name_col = next((i for i, h in enumerate(header) if "name" in h and any(w in h for w in ("supplier","vendor","customer","buyer","dealer","distributor"))), None)
                if name_col is None:
                    # A table with a relationship-specific heading and a clear first-column name is still only a candidate.
                    name_col = 0 if any(w in text[:1800].lower() for w in RELATION_WORDS[page_kind]) else None
                if name_col is None:
                    continue
                for row in rows[1:]:
                    if name_col >= len(row):
                        continue
                    name = clean(row[name_col])
                    if not is_plausible_name(name) or name.lower() == company_name.lower():
                        continue
                    records.append({
                        "company_symbol": symbol, "company_name": company_name,
                        "counterparty": name, "relationship_type": page_kind,
                        "segment": "", "product_or_service": "",
                        "geography": "", "value": "", "value_currency": "",
                        "share_pct": "", "fiscal_year": "",
                        "source_url": doc["url"], "source_title": doc["title"],
                        "source_page": page_index + 1, "evidence_excerpt": clean(text)[:700],
                        "confidence": "low_candidate", "disclosure_status": "candidate_needs_review"
                    })
        pdf.close()
        return records, evidence, "PDF parsed"
    except Exception as exc:
        return records, evidence, "fetch/parse error: " + clean(exc)[:180]

def write_csv(path, rows, columns):
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=columns).drop_duplicates().to_csv(path, index=False)

def run(output_dir):
    companies = get_company_universe(output_dir)
    cache = load_cache()
    session = requests.Session()
    session.headers.update(HEADERS)
    all_sources, all_candidates, all_evidence = [], [], []
    now = datetime.now(timezone.utc)
    refreshed = 0
    for index, company in enumerate(companies, start=1):
        symbol = clean(company.get("symbol")).upper()
        name = clean(company.get("security_name")) or symbol
        if not symbol:
            continue
        cached = cache.get(symbol, {})
        cached_at = cached.get("checked_at", "")
        fresh = False
        docs = cached.get("documents", [])
        # Empty search results must not be cached for 30 days. Retry them daily;
        # only successful document discovery receives the longer 30-day cache.
        try:
            checked = datetime.fromisoformat(cached_at.replace("Z", "+00:00"))
            cache_days = 30 if docs else 1
            fresh = checked > now - timedelta(days=cache_days)
        except Exception:
            pass
        if fresh:
            if "candidates" in cached and "evidence" in cached:
                all_candidates.extend(cached.get("candidates", []))
                all_evidence.extend(cached.get("evidence", []))
                for doc in docs:
                    all_sources.append({
                        "company_symbol": symbol, "source_type": "discovered_annual_report_or_BRSR",
                        "source_url": doc["url"], "source_title": doc["title"], "fiscal_year": "",
                        "source_status": "cached_extraction"
                    })
                if index % 25 == 0:
                    print(f"Discovery progress: {index}/{len(companies)} companies")
                continue
        else:
            # Spread uncached / expired lookups over successive daily runs instead of
            # letting slow search providers hold the entire dashboard deployment.
            if refreshed >= MAX_REFRESH_PER_RUN:
                # Keep previously collected evidence visible while refresh work is
                # spread across scheduled runs; never drop cached research just
                # because this run reached its network-search budget.
                all_candidates.extend(cached.get("candidates", []))
                all_evidence.extend(cached.get("evidence", []))
                for doc in docs:
                    all_sources.append({
                        "company_symbol": symbol, "source_type": "discovered_annual_report_or_BRSR",
                        "source_url": doc["url"], "source_title": doc["title"], "fiscal_year": "",
                        "source_status": "stale_cached_not_refreshed"
                    })
                continue
            try:
                docs = search_documents(session, symbol, name)
            except Exception as exc:
                print(f"[{index}/{len(companies)}] {symbol}: search unavailable: {clean(exc)[:100]}")
                docs = []
            refreshed += 1
            time.sleep(0.05)
        company_candidates, company_evidence = [], []
        for doc in docs[:MAX_PDFS_PER_COMPANY]:
            source = {
                "company_symbol": symbol, "source_type": "discovered_annual_report_or_BRSR",
                "source_url": doc["url"], "source_title": doc["title"], "fiscal_year": "",
                "source_status": "discovered_not_yet_verified"
            }
            all_sources.append(source)
            candidates, evidence, status = extract_pdf(symbol, name, doc, session)
            company_candidates.extend(candidates)
            company_evidence.extend(evidence)
            source["source_status"] = status
        all_candidates.extend(company_candidates)
        all_evidence.extend(company_evidence)
        cache[symbol] = {
            "checked_at": cached_at if fresh else now.isoformat(),
            "documents": docs, "candidates": company_candidates, "evidence": company_evidence
        }
        if index % 25 == 0:
            print(f"Discovery progress: {index}/{len(companies)} companies")
    save_cache(cache)
    # Preserve any manually supplied, previously reviewed relationship rows.
    rel_path = BASE / "relationships.csv"
    manual = pd.read_csv(rel_path).fillna("").to_dict("records") if rel_path.exists() else []
    candidate_columns = ["company_symbol","company_name","counterparty","relationship_type","segment","product_or_service","geography","value","value_currency","share_pct","fiscal_year","source_url","source_title","source_page","evidence_excerpt","confidence","disclosure_status"]
    evidence_columns = ["company_symbol","company_name","document_url","document_title","page_number","evidence_type","relationship_type_hint","evidence_excerpt","review_status"]
    source_columns = ["company_symbol","source_type","source_url","source_title","fiscal_year","source_status"]
    write_csv(BASE / "relationships_candidates.csv", all_candidates, candidate_columns)
    write_csv(BASE / "disclosure_evidence.csv", all_evidence, evidence_columns)
    write_csv(BASE / "discovered_sources.csv", all_sources, source_columns)
    summary = {
        "companies_scanned": len(companies), "companies_refreshed": refreshed, "refresh_limit_per_run": MAX_REFRESH_PER_RUN,
        "documents_discovered": len(all_sources), "candidate_relationships": len(all_candidates),
        "evidence_pages": len(all_evidence), "discovery_cache_symbols": len(cache),
        "generated_at_utc": now.isoformat(),
        "method_note": "Search results and PDF table extraction are discovery aids. Candidate counterparties are unverified until checked against the cited page; no candidate is treated as a confirmed supplier or customer."
    }
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    (Path(output_dir) / "supply_chain_discovery_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("SUPPLY-CHAIN DISCOVERY COMPLETE")
    print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    run(args.output_dir)
