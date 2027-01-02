import argparse
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup

try:
    # PyMuPDF 2.x enables its ONNX-backed layout analyser by default. The
    # supply-chain extractor uses native text extraction and vector-table
    # detection only; disabling layout avoids loading the ONNX runtime and
    # keeps the GitHub Actions PDF worker stable on CPU-only runners.
    import pymupdf as fitz
    try:
        fitz.use_layout(False)
    except (AttributeError, TypeError):
        pass
except ImportError:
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
MAX_REFRESH_PER_RUN = max(16, int(os.environ.get("SUPPLY_CHAIN_REFRESH_LIMIT", "80")))
MAX_DISCOVERY_SECONDS = max(60, int(os.environ.get("SUPPLY_CHAIN_DISCOVERY_BUDGET_SECONDS", "360")))
MAX_PDFS_PER_COMPANY = max(2, int(os.environ.get("SUPPLY_CHAIN_MAX_PDFS_PER_COMPANY", "3")))
# Cap concurrent public search requests to avoid bursts against providers.
SEARCH_REQUEST_WORKERS = max(1, min(10, int(os.environ.get("SUPPLY_CHAIN_SEARCH_WORKERS", "10"))))
MAX_PDF_BYTES = 50 * 1024 * 1024
EXTRACTOR_VERSION = 8
DOCUMENT_DIR = BASE / "documents"
NSE_HOME = "https://www.nseindia.com"
NSE_ANNUAL_REPORT_API = "https://www.nseindia.com/api/annual-reports"
NSE_BRSR_API = "https://www.nseindia.com/api/corporate-filings-business-sustainability-reports"
NSE_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36", "Accept": "application/json, text/plain, */*", "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-annual-reports", "Origin": "https://www.nseindia.com"}
RELATION_WORDS = {
    "supplier": ("supplier", "suppliers", "vendor", "vendors", "raw material supplier"),
    "customer": ("customer", "customers", "client", "clients"),
    "buyer": ("buyer", "buyers", "purchaser", "purchasers"),
    "distributor": ("dealer", "dealers", "distributor", "distributors", "retailer", "retailers", "reseller", "resellers"),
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
        & frame.get("asset_class", pd.Series("Equity", index=frame.index)).astype(str).str.upper().eq("EQUITY")
        & frame.get("series", pd.Series("", index=frame.index)).astype(str).str.upper().isin({"EQ", "SM", "ST", "BE", "BZ", "E1", "E2"})
    ].copy()
    frame = frame.drop_duplicates("symbol", keep="first")
    metric_path = Path(output_dir) / "quantitative_stock_metrics.csv"
    if metric_path.exists():
        metrics = pd.read_csv(metric_path, low_memory=False)
        if "symbol" in metrics and "median_turnover_20d" in metrics:
            frame = frame.merge(metrics[["symbol", "median_turnover_20d"]], on="symbol", how="left")
            frame["median_turnover_20d"] = pd.to_numeric(frame["median_turnover_20d"], errors="coerce").fillna(0)
            frame = frame.sort_values("median_turnover_20d", ascending=False)
    frame["symbol"] = frame["symbol"].astype(str).str.strip().str.upper()
    frame["security_name"] = frame["security_name"].astype(str).str.strip()
    frame = frame[frame["symbol"].ne("") & frame["symbol"].ne("NAN")]
    return frame.sort_values(["security_name", "symbol"])[["symbol", "security_name"]].to_dict("records")

def unwrap_url(href):
    href = unquote(href or "")
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc:
        target = parse_qs(parsed.query).get("uddg", [])
        if target:
            return target[0]
    return href

def automation_permission_granted(value=None):
    configured = os.environ.get("NSE_DATA_PERMISSION", "") if value is None else value
    return str(configured).strip().lower() == "approved"


def bootstrap_nse_session(session):
    if not automation_permission_granted():
        print("NSE automated filing API disabled: express written permission is not configured.")
        return False
    try:
        response = session.get(NSE_HOME, headers=NSE_HEADERS, timeout=15)
        response.raise_for_status()
        session.headers.update(NSE_HEADERS)
        return True
    except requests.RequestException as exc:
        print("NSE filing session unavailable:", clean(exc)[:140])
        return False

def _records_from_payload(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("data", "records", "result", "results", "rows"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
            if isinstance(value, dict):
                nested = _records_from_payload(value)
                if nested:
                    return nested
    return []

def nse_filing_documents(session, symbol, company_name):
    """Retrieve annual-report and BRSR attachments from official NSE filing APIs."""
    documents = []
    endpoints = (("annual_report", NSE_ANNUAL_REPORT_API, {"index": "equities", "symbol": symbol}),
                 ("brsr", NSE_BRSR_API, {"index": "equities", "symbol": symbol}))
    for source_type, endpoint, params in endpoints:
        try:
            response = session.get(endpoint, params=params, headers=NSE_HEADERS, timeout=4)
            if not response.ok:
                print(f"NSE {source_type} {symbol}: HTTP {response.status_code}")
                continue
            payload = response.json()
            for item in _records_from_payload(payload):
                if not isinstance(item, dict):
                    continue
                url = ""
                for key in ("fileName", "file_name", "attachment", "attachmentUrl", "attachment_url", "url", "fileUrl", "file_url", "documentUrl"):
                    value = item.get(key)
                    if isinstance(value, str) and value.strip().startswith(("http://", "https://", "/")):
                        url = value.strip()
                        break
                if not url:
                    continue
                if url.startswith("/"):
                    url = "https://nsearchives.nseindia.com" + url
                title = clean(item.get("companyName") or item.get("title") or item.get("fileName") or f"{company_name} {source_type}")
                fy1 = clean(item.get("fromYr") or item.get("fromYear") or item.get("from_year"))
                fy2 = clean(item.get("toYr") or item.get("toYear") or item.get("to_year"))
                documents.append({"url": url, "title": title, "host": urlparse(url).netloc.lower(),
                                  "source_type": source_type, "fiscal_year": f"{fy1}-{fy2}" if fy1 or fy2 else ""})
        except (requests.RequestException, ValueError) as exc:
            print(f"NSE {source_type} {symbol}: {clean(exc)[:120]}")
    unique, seen = [], set()
    for doc in documents:
        if doc["url"] not in seen:
            seen.add(doc["url"])
            unique.append(doc)
    unique.sort(key=lambda x: (x.get("fiscal_year", ""), x.get("source_type", "")), reverse=True)
    return unique[:MAX_PDFS_PER_COMPANY]

def search_documents(session, symbol, company_name):
    """Search public indexes concurrently; search hits remain unverified leads."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    queries = [
        f'"{company_name}" "{symbol}" annual report filetype:pdf',
        f'"{company_name}" BRSR sustainability report filetype:pdf',
        f'"{company_name}" investor relations annual report PDF',
        f'site:nsearchives.nseindia.com "{symbol}" annual report OR BRSR',
        f'site:bseindia.com "{company_name}" annual report OR XBRL',
        f'site:mca.gov.in "{company_name}" XBRL financial statements',
    ]
    providers = [
        ("duckduckgo", "https://html.duckduckgo.com/html/", "html"),
        ("bing_rss", "https://www.bing.com/search", "rss"),
        ("google_news_rss", "https://news.google.com/rss/search", "rss"),
    ]

    def fetch_one(provider, endpoint, mode, query):
        params = {"q": query}
        if provider == "bing_rss":
            params["format"] = "rss"
        elif provider == "google_news_rss":
            params.update({"hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
        response = session.get(
            endpoint, params=params, timeout=6,
            headers={**HEADERS, "Accept": "text/html,application/rss+xml,application/xml;q=0.9,*/*;q=0.8"},
        )
        response.raise_for_status()
        results = []
        if mode == "html":
            soup = BeautifulSoup(response.content, "html.parser")
            links = [(link.get("href", ""), link.get_text(" ", strip=True))
                     for link in soup.select("a.result__a")]
        else:
            root = ET.fromstring(response.content)
            links = []
            local_name = lambda tag: tag.rsplit("}", 1)[-1].lower()
            for item in root.iter():
                if local_name(item.tag) not in {"item", "entry"}:
                    continue
                title = next((node for node in item if local_name(node.tag) == "title"), None)
                link = next((node for node in item if local_name(node.tag) == "link"), None)
                href = ((link.text or "").strip() or link.attrib.get("href", "")) if link is not None else ""
                if href:
                    links.append((href, "".join(title.itertext()).strip() if title is not None else ""))
        for href, title in links:
            href = unwrap_url(href)
            if not href.startswith(("http://", "https://")):
                continue
            parsed = urlparse(href)
            host, path = parsed.netloc.lower(), parsed.path.lower()
            if any(x in host for x in ("duckduckgo.", "facebook.", "linkedin.",
                                       "moneycontrol.", "screener.", "trendlyne.", "bing.com", "yahoo.com")) or ("google." in host and host != "news.google.com"):
                continue
            if not (path.endswith(".pdf") or any(k in (path + " " + title.lower()) for k in (
                "annual", "brsr", "sustainability", "investor", "integrated-report", "business-responsibility"
            ))):
                continue
            results.append({"url": href, "title": clean(title) or f"{company_name} disclosure", "host": host})
        return provider, results

    found = []
    tasks = [(provider, endpoint, mode, query)
             for provider, endpoint, mode in providers for query in queries]
    # Run at most ten independent requests at once. Requests are isolated
    # futures with per-request timeouts; the cap avoids provider bursts while
    # keeping discovery concurrent and bounded.
    with ThreadPoolExecutor(max_workers=min(SEARCH_REQUEST_WORKERS, len(tasks))) as pool:
        futures = [pool.submit(fetch_one, *task) for task in tasks]
        provider_counts = {provider: set() for provider, _, _ in providers}
        for future in as_completed(futures):
            try:
                provider, results = future.result()
                for item in results:
                    found.append(item)
                    provider_counts[provider].add(item["url"])
            except Exception as exc:
                print(f"Supply-chain public search unavailable for {symbol}: {clean(exc)[:100]}")

    for provider, urls in provider_counts.items():
        print(f"Supply-chain search {provider} {symbol}: {len(urls)} unique leads")

    official_markers = (".com", ".co.in", ".in", "nseindia.com", "bseindia.com", "annualreports.com", "sebi.gov.in")
    found.sort(key=lambda x: (
        0 if urlparse(x["url"]).path.lower().endswith(".pdf") else 1,
        0 if any(k in x["host"] for k in ("nseindia.com", "bseindia.com", "sebi.gov.in")) else 1,
        0 if any(k in x["host"] for k in official_markers) else 1,
    ))
    unique, seen = [], set()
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

def extract_named_relationship_mentions(page_text):
    """Extract cautious, unverified candidates from explicit named-entity sentences."""
    patterns = (
        ("supplier", r"(?:(?:our|its|their)\s+)?(?:key|major|principal|main)?\s*(?:suppliers|vendors)\s+(?:include|included|are|such as|namely)\s+([^.;\n]{3,220})"),
        ("customer", r"(?:(?:our|its|their)\s+)?(?:key|major|principal|main)?\s*(?:customers|clients)\s+(?:include|included|are|such as|namely)\s+([^.;\n]{3,220})"),
        ("buyer", r"(?:(?:our|its|their)\s+)?(?:key|major|principal|main)?\s*(?:buyers|purchasers)\s+(?:include|included|are|such as|namely)\s+([^.;\n]{3,220})"),
        ("distributor", r"(?:(?:our|its|their)\s+)?(?:key|major|authorised|authorized)?\s*(?:distributors|dealers)\s+(?:include|included|are|such as|namely)\s+([^.;\n]{3,220})"),
    )
    found = []
    for kind, pattern in patterns:
        for match in re.finditer(pattern, page_text or "", flags=re.I):
            phrase = match.group(1)
            phrase = re.split(r"\b(?:across|throughout|including|among others|as well as)\b", phrase, maxsplit=1, flags=re.I)[0]
            names = re.split(r",|;|\band\b", phrase, flags=re.I)
            for raw_name in names:
                name = clean(raw_name).strip(" :-–—")
                if not is_plausible_name(name):
                    continue
                words = name.split()
                if len(words) > 8 or not any(w[:1].isupper() for w in words):
                    continue
                found.append((kind, name, clean(match.group(0))[:500]))
    unique, seen = [], set()
    for item in found:
        key = (item[0], item[1].casefold())
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique

def classify_relationship_table(header):
    """Identify explicit counterparty columns across common annual-report header variants."""
    cleaned = [clean(cell).lower() for cell in header]
    matches = []
    name_markers = ("name", "entity", "company", "counterparty", "party")
    for index, cell in enumerate(cleaned):
        for kind, words in RELATION_WORDS.items():
            has_relation = any(re.search(r"\b" + re.escape(word) + r"\b", cell) for word in words)
            has_identity = any(marker in cell for marker in name_markers)
            standalone = any(re.fullmatch(r"(?:key |major |principal |top |main )?" + re.escape(word), cell) for word in words)
            if has_relation and (has_identity or standalone):
                matches.append((kind, index))
    kinds = {kind for kind, _ in matches}
    if len(kinds) != 1 or not matches:
        return "", None
    if len({index for _, index in matches}) != 1:
        return "", None
    return matches[0]

def is_plausible_name(value):
    value = clean(value)
    if len(value) < 3 or len(value) > 140 or not re.search(r"[A-Za-z]", value):
        return False
    low = value.lower()
    normalized = re.sub(r"[^a-z]+", " ", low).strip()
    generic_labels = {
        "national", "international", "national no of states", "international no of countries",
        "employees", "workers", "differently abled employees", "differently abled workers",
        "investors", "shareholders", "customers", "customer", "suppliers", "supplier",
        "vendors", "vendor", "dealers", "dealer", "distributors", "distributor",
        "retailers", "retailer", "other", "others", "other please specify",
        "group", "industry", "banking and capital market", "insurance", "emerging industries",
        "r d", "capex", "wages", "data privacy", "advertising", "cyber security",
        "delivery of essential services", "safe and responsible usage",
        "recycling and or safe disposal", "voluntary recalls",
        "discrimination at workplace", "policy and management processes",
    }
    blocked = ("supplier name", "customer name", "vendor name", "dealer name", "particulars", "description",
               "amount", "percentage", "share of", "not applicable", "not available",
               "confidential", "name of the", "relationship", "counterparty", "contact us",
               "queries", "feedback", "policy", "principle", "management process")
    # Reject geography, boilerplate and governance prose that regex extraction
    # can mistake for a named counterparty (e.g. "located in India only").
    blocked_prefixes = (
        "located in ", "are located ", "based in ", "founded on ",
        "stewardship of ", "operating in ", "present in ", "only in ",
        "across india", "within india", "in india only",
    )
    if (normalized in generic_labels
            or any(re.search(r"\b" + re.escape(x) + r"\b", low) for x in blocked)
            or any(normalized.startswith(re.sub(r"[^a-z]+", " ", x).strip()) for x in blocked_prefixes)):
        return False
    if re.fullmatch(r"[\d\s.,%()/\-]+", value):
        return False
    if re.match(r"^(national|international)(?:\s|$)", normalized):
        return False
    return True

def issuer_document_matches(symbol, company_name, doc, opening_text):
    """Fail closed when a search result points to another issuer's report."""
    title_url = clean(str(doc.get("title", "")) + " " + str(doc.get("url", ""))).lower()
    symbol = clean(symbol).lower()
    if symbol and re.search(r"(?<![a-z0-9])" + re.escape(symbol) + r"(?![a-z0-9])", title_url):
        return True
    stop = {"limited", "ltd", "company", "co", "corporation", "corp", "industries",
            "industry", "holdings", "holding", "services", "service", "india", "the",
            "and", "of", "private", "public", "inc"}
    tokens = [t for t in re.findall(r"[a-z0-9]+", clean(company_name).lower())
              if len(t) > 2 and t not in stop]
    if not tokens:
        return False
    searchable = (title_url + " " + clean(opening_text).lower())
    matches = {t for t in tokens if re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", searchable)}
    if len(tokens) >= 2:
        return len(matches) >= 2
    token = tokens[0]
    in_title = bool(re.search(r"(?<![a-z0-9])" + re.escape(token) + r"(?![a-z0-9])", title_url))
    occurrences = len(re.findall(r"(?<![a-z0-9])" + re.escape(token) + r"(?![a-z0-9])", clean(opening_text).lower()))
    return in_title or occurrences >= 2


def extract_pdf(symbol, company_name, doc, session):
    records = []
    evidence = []
    try:
        response = session.get(doc["url"], timeout=5, stream=True)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").lower()
        raw = response.raw.read(MAX_PDF_BYTES + 1, decode_content=True)
        if len(raw) > MAX_PDF_BYTES or not (raw.startswith(b"%PDF") or "pdf" in content_type):
            return records, evidence, "not a supported PDF or exceeds size limit"
        # Retain the original disclosure with a stable URL-derived filename.
        import hashlib
        DOCUMENT_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(doc["url"].encode("utf-8")).hexdigest()[:20]
        safe_symbol = re.sub(r"[^A-Z0-9_-]+", "_", symbol.upper())
        document_path = DOCUMENT_DIR / f"{safe_symbol}_{digest}.pdf"
        if not document_path.exists():
            document_path.write_bytes(raw)
        if fitz is None:
            return records, evidence, "PyMuPDF unavailable"
        pdf = fitz.open(stream=raw, filetype="pdf")
        opening_text = " ".join(
            pdf.load_page(i).get_text("text") or ""
            for i in range(min(3, len(pdf)))
        )
        if not issuer_document_matches(symbol, company_name, doc, opening_text):
            pdf.close()
            return records, evidence, "issuer identity mismatch; document excluded"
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
            # Narrative disclosures are candidates only; retain the exact sentence as evidence.
            for mention_kind, mention_name, mention_excerpt in extract_named_relationship_mentions(text):
                if mention_name.lower() == company_name.lower():
                    continue
                records.append({
                    "company_symbol": symbol, "company_name": company_name,
                    "counterparty": mention_name, "relationship_type": mention_kind,
                    "segment": "", "product_or_service": "", "geography": "",
                    "value": "", "value_currency": "", "share_pct": "", "fiscal_year": "",
                    "source_url": doc["url"], "source_title": doc["title"],
                    "source_page": page_index + 1, "evidence_excerpt": mention_excerpt,
                    "confidence": "low_candidate", "disclosure_status": "candidate_needs_review"
                })
            # Only propose names from tables whose page context and column headers identify a relationship.
            try:
                try:
                    # PyMuPDF 2.x supports disabling its optional layout model.
                    finder = page.find_tables(use_layout=False)
                except TypeError:
                    # PyMuPDF 1.x has no layout model or use_layout argument.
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
                # Never infer a relationship from keywords elsewhere on the page:
                # BRSR pages often mention customers/suppliers while containing
                # unrelated tables (employees, policies, geographies, etc.).
                page_kind, name_col = classify_relationship_table(header)
                if not page_kind or name_col is None:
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
                        "source_page": page_index + 1, "evidence_excerpt": clean(" | ".join(clean(cell) for cell in row if clean(cell)))[:700],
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
    # Oldest / never-checked issuers are processed first. This prevents a
    # repeatedly empty search result near the start of the alphabet from
    # consuming every daily batch and starving later NSE companies.
    companies.sort(key=lambda company: (
        cache.get(clean(company.get("symbol")).upper(), {}).get("checked_at", ""),
        clean(company.get("security_name")).casefold(),
        clean(company.get("symbol")).upper(),
    ))
    session = requests.Session()
    session.headers.update(HEADERS)
    nse_ready = bootstrap_nse_session(session)
    if nse_ready:
        print("Official NSE corporate-filings endpoints enabled.")
    all_sources, all_candidates, all_evidence = [], [], []
    now = datetime.now(timezone.utc)
    refreshed = 0
    started = time.monotonic()
    refresh_budget_exhausted = False
    for index, company in enumerate(companies, start=1):
        symbol = clean(company.get("symbol")).upper()
        name = clean(company.get("security_name")) or symbol
        if not symbol:
            continue
        cached = cache.get(symbol, {})
        if not refresh_budget_exhausted and time.monotonic() - started >= MAX_DISCOVERY_SECONDS:
            refresh_budget_exhausted = True
            print(f"Discovery refresh time budget reached after {refreshed} companies; remaining issuers will use saved cache.")
        cached_at = cached.get("checked_at", "")
        cache_version = cached.get("extractor_version", 0)
        fresh = False
        docs = cached.get("documents", [])
        # Empty search results must not be cached for 30 days. Retry them daily;
        # only successful document discovery receives the longer 30-day cache.
        try:
            checked = datetime.fromisoformat(cached_at.replace("Z", "+00:00"))
            cache_days = 30 if docs else 1
            fresh = checked > now - timedelta(days=cache_days) and cache_version == EXTRACTOR_VERSION
        except Exception:
            pass
        if fresh:
            if "candidates" in cached and "evidence" in cached:
                all_candidates.extend(cached.get("candidates", []))
                all_evidence.extend(cached.get("evidence", []))
                for doc in docs:
                    all_sources.append({
                        "company_symbol": symbol, "source_type": doc.get("source_type", "discovered_annual_report_or_BRSR"),
                        "source_url": doc["url"], "source_title": doc["title"], "fiscal_year": doc.get("fiscal_year", ""),
                        "source_status": "cached_extraction"
                    })
                if index % 25 == 0:
                    print(f"Discovery progress: {index}/{len(companies)} companies")
                continue
        else:
            # Spread uncached / expired lookups over successive daily runs instead of
            # letting slow search providers hold the entire dashboard deployment.
            if refreshed >= MAX_REFRESH_PER_RUN or refresh_budget_exhausted:
                # Keep previously collected evidence visible while refresh work is
                # spread across scheduled runs; never drop cached research just
                # because this run reached its network-search budget.
                if cache_version == EXTRACTOR_VERSION:
                    all_candidates.extend(cached.get("candidates", []))
                all_evidence.extend(cached.get("evidence", []))
                for doc in docs:
                    all_sources.append({
                        "company_symbol": symbol, "source_type": "discovered_annual_report_or_BRSR",
                        "source_url": doc["url"], "source_title": doc["title"], "fiscal_year": "",
                        "source_status": "stale_cache_candidates_suppressed" if cache_version != EXTRACTOR_VERSION else "stale_cached_not_refreshed"
                    })
                continue
            if not docs and nse_ready:
                docs = nse_filing_documents(session, symbol, name)
            if not docs:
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
                "company_symbol": symbol, "source_type": doc.get("source_type", "discovered_annual_report_or_BRSR"),
                "source_url": doc["url"], "source_title": doc["title"], "fiscal_year": doc.get("fiscal_year", ""),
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
            "extractor_version": EXTRACTOR_VERSION,
            "checked_at": now.isoformat(),
            "documents": docs, "candidates": company_candidates, "evidence": company_evidence
        }
        # Persist after each issuer so a runner timeout or cancellation cannot
        # discard all discovery work completed earlier in this batch.
        save_cache(cache)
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
    report_documents = []
    for row in all_sources:
        title = clean(row.get("source_title", ""))
        source_type = clean(row.get("source_type", ""))
        marker = (source_type + " " + title + " " + clean(row.get("source_url", ""))).lower()
        if "annual" in marker or "annual_report" in marker:
            report_documents.append({**row, "document_type": "annual_report"})
    report_documents = list({(x.get("company_symbol"), x.get("source_url")): x for x in report_documents}.values())
    (Path(output_dir) / "annual_report_documents.json").write_text(
        json.dumps({"generated_at_utc": now.isoformat(), "documents": report_documents}, ensure_ascii=False),
        encoding="utf-8")
    summary = {
        "companies_scanned": len(companies), "companies_refreshed": refreshed, "refresh_limit_per_run": MAX_REFRESH_PER_RUN,
        "time_budget_seconds": MAX_DISCOVERY_SECONDS,
        "time_budget_exhausted": refresh_budget_exhausted,
        "elapsed_seconds": round(time.monotonic() - started, 1),
        "documents_discovered": len(all_sources), "annual_report_documents": len(report_documents),
        "nse_automated_access_permitted": automation_permission_granted(), "candidate_relationships": len(all_candidates),
        "evidence_pages": len(all_evidence), "discovery_cache_symbols": len(cache),
        "generated_at_utc": now.isoformat(),
        "universe_method": "All distinct active NSE cash-market company symbols in eligible equity series are included, ordered A-Z; ETFs and derivatives are excluded from issuer-company coverage.",
        "source_method": "Official NSE annual-report and BRSR filing APIs are used only after the NSE_DATA_PERMISSION secret confirms express written permission; otherwise issuer-report discovery uses public search fallbacks. Retrieved PDFs are parsed and every candidate retains page-level evidence.",
        "method_note": "The discovery queue covers the full NSE company universe in batches. Annual reports and BRSR documents are extracted into evidence-linked candidates. A candidate is not a verified relationship until its cited disclosure is reviewed; aggregate concentration metrics are not converted into invented counterparty names."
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
