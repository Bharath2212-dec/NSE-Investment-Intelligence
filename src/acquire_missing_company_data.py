#!/usr/bin/env python3
"""Find and collect public online research documents for NSE issuers with missing facts.

Search results are leads, not facts. Downloaded documents retain issuer, URL,
retrieval time, checksum and page-level text evidence. Numeric statement rows
remain review candidates until their reporting period, basis and units are
verified; they are never silently promoted into fundamentals.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse, unquote, parse_qs

import pandas as pd
import requests
from bs4 import BeautifulSoup

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

BASE = Path("data/company_online_research")
CACHE = Path(os.environ.get("COMPANY_RESEARCH_CACHE_PATH", str(BASE / "cache" / "issuer_research.json")))
DOC_DIR = Path(os.environ.get("COMPANY_RESEARCH_DOCUMENT_DIR", str(BASE / "documents")))
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; NSEInvestmentIntelligence/1.0; public-company-research)",
    "Accept": "text/html,application/pdf,application/rss+xml,application/xml,*/*",
}
VERSION = 2
MAX_REFRESH = max(20, int(os.environ.get("COMPANY_RESEARCH_REFRESH_LIMIT", "300")))
MAX_SECONDS = max(120, int(os.environ.get("COMPANY_RESEARCH_BUDGET_SECONDS", "900")))
MAX_DOCS = max(2, int(os.environ.get("COMPANY_RESEARCH_MAX_DOCS", "4")))
SEARCH_WORKERS = max(1, min(8, int(os.environ.get("COMPANY_RESEARCH_SEARCH_WORKERS", "6"))))
CACHE_SUCCESS_DAYS = max(1, int(os.environ.get("COMPANY_RESEARCH_CACHE_SUCCESS_DAYS", "30")))
CACHE_EMPTY_DAYS = max(1, int(os.environ.get("COMPANY_RESEARCH_CACHE_EMPTY_DAYS", "7")))
CACHE_ERROR_HOURS = max(1, int(os.environ.get("COMPANY_RESEARCH_CACHE_ERROR_HOURS", "24")))
MAX_BYTES = 35 * 1024 * 1024
FINANCIAL_LABELS = {
    "revenue": ("revenue from operations", "total income", "income from operations", "turnover"),
    "profit_after_tax": ("profit for the year", "profit after tax", "net profit", "profit attributable"),
    "total_assets": ("total assets",),
    "total_liabilities": ("total liabilities",),
    "equity": ("total equity", "equity share capital", "total shareholders' funds", "shareholders' equity"),
    "operating_cash_flow": ("net cash from operating activities", "cash flow from operating activities"),
    "borrowings": ("total borrowings", "long term borrowings", "short term borrowings"),
}

def clean(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()

def safe_symbol(value):
    value = clean(value).upper()
    return value if re.fullmatch(r"[A-Z0-9&._-]{1,32}", value) else ""

def load_cache():
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def save_cache(cache):
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    tmp.replace(CACHE)

def load_missing_companies(output_dir):
    path = Path(output_dir) / "company_data_coverage.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("companies", [])
    if isinstance(rows, dict):
        rows = list(rows.values())
    result = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        symbol = safe_symbol(row.get("symbol"))
        if not symbol:
            continue
        facts = row.get("financial_facts", {})
        missing = [key for key, item in facts.items()
                   if not isinstance(item, dict) or item.get("value") is None]
        # Include partially covered issuers first, then companies with no facts.
        if missing or row.get("company_financial_status") != "AVAILABLE":
            result.append({
                "symbol": symbol,
                "company_name": clean(row.get("company_name")) or symbol,
                "isin": clean(row.get("isin")),
                "sector": clean(row.get("sector")),
                "industry": clean(row.get("industry")),
                "missing_fields": missing or ["financial_statements"],
                "coverage_pct": row.get("financial_coverage_pct", 0),
            })
    return result

def unwrap_url(url):
    url = unquote(url or "")
    parsed = urlparse(url)
    if "duckduckgo.com" in parsed.netloc:
        target = parse_qs(parsed.query).get("uddg", [])
        if target:
            return target[0]
    return url

SEARCH_PROVIDERS = (
    ("ddg", "https://html.duckduckgo.com/html/", "html"),
    ("bing", "https://www.bing.com/search", "rss"),
    ("google_news_rss", "https://news.google.com/rss/search", "rss"),
)


def search_issuer(session, company):
    """Search the open web for issuer-owned investor pages and public filings."""
    symbol, name = company["symbol"], company["company_name"]
    queries = [
        f'"{name}" "{symbol}" investor relations',
        f'"{name}" annual report 2025 OR 2026 filetype:pdf',
        f'"{name}" quarterly financial results investor presentation',
        f'"{name}" annual report financial statements balance sheet cash flow BRSR',
    ]
    providers = SEARCH_PROVIDERS
    def one(provider, endpoint, mode, query):
        params = {"q": query}
        if mode == "rss" and provider == "bing":
            params["format"] = "rss"
        if provider == "google_news_rss":
            params.update({"hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
        response = session.get(endpoint, params=params, timeout=7,
            headers={**HEADERS, "Accept": "text/html,application/rss+xml,application/xml;q=0.9,*/*;q=0.8"})
        response.raise_for_status()
        links = []
        if mode == "html":
            soup = BeautifulSoup(response.content, "html.parser")
            links = [(a.get("href", ""), a.get_text(" ", strip=True)) for a in soup.select("a.result__a")]
        else:
            root = ET.fromstring(response.content)
            for item in root.iter():
                if item.tag.rsplit("}", 1)[-1].lower() not in {"item", "entry"}:
                    continue
                title = next((n for n in item if n.tag.rsplit("}", 1)[-1].lower() == "title"), None)
                link = next((n for n in item if n.tag.rsplit("}", 1)[-1].lower() == "link"), None)
                href = ((link.text or "").strip() or link.attrib.get("href", "")) if link is not None else ""
                if href:
                    links.append((href, "".join(title.itertext()).strip() if title is not None else ""))
        found = []
        for href, title in links:
            href = unwrap_url(href)
            if not href.startswith(("https://", "http://")):
                continue
            host = urlparse(href).netloc.lower()
            if any(x in host for x in ("duckduckgo.", "bing.com", "facebook.", "linkedin.")) or ("google." in host and host != "news.google.com"):
                continue
            marker = (href + " " + title).lower()
            if not any(x in marker for x in ("annual", "investor", "financial", "result", "report", "brsr", "sustainability", ".pdf", "quarter", "integrated filing")):
                continue
            # Require issuer identity in the result itself; query context alone
            # is not enough because search providers can return unrelated pages.
            identity_text = re.sub(r"[^a-z0-9]+", " ", (title + " " + href + " " + host).lower())
            name_tokens = [t for t in re.findall(r"[a-z0-9]{3,}", name.lower())
                           if t not in {"limited", "ltd", "india", "company", "corporation", "services"}]
            matched_tokens = sum(1 for token in set(name_tokens)
                                 if re.search(r"\b" + re.escape(token) + r"\b", identity_text))
            symbol_match = bool(re.search(r"(?<![A-Z0-9])" + re.escape(symbol) + r"(?![A-Z0-9])",
                                           (title + " " + href).upper()))
            official_exchange = any(x in host for x in ("nseindia.com", "bseindia.com", "sebi.gov.in"))
            issuer_identity = symbol_match or matched_tokens >= min(2, max(1, len(set(name_tokens))))
            if not issuer_identity:
                continue
            found.append({"url": href, "title": clean(title) or name, "host": host,
                          "search_provider": provider, "query": query,
                          "issuer_identity_match": "symbol" if symbol_match else "company_name"})
        return found
    found = []
    with ThreadPoolExecutor(max_workers=SEARCH_WORKERS) as pool:
        futures = [pool.submit(one, p, e, m, q) for p, e, m in providers for q in queries]
        for future in as_completed(futures):
            try:
                found.extend(future.result())
            except Exception:
                pass
    def rank(item):
        host = item["host"]
        official = any(x in host for x in ("nseindia.com", "bseindia.com", "sebi.gov.in"))
        pdf = urlparse(item["url"]).path.lower().endswith(".pdf")
        issuer_host = any(token in host for token in re.findall(r"[a-z0-9]{4,}", name.lower())[:3])
        return (0 if official else 1 if issuer_host else 2, 0 if pdf else 1)
    unique = {}
    for item in sorted(found, key=rank):
        unique.setdefault(item["url"], item)
    return list(unique.values())[:MAX_DOCS]

def extract_pdf_evidence(content, company):
    """Return page-backed line evidence; do not assert unverified numeric facts."""
    if fitz is None:
        return [], "PDF_LIBRARY_UNAVAILABLE"
    evidence = []
    try:
        doc = fitz.open(stream=content, filetype="pdf")
        for page_index in range(min(len(doc), 500)):
            text = doc[page_index].get_text("text") or ""
            for raw_line in text.splitlines():
                line = clean(raw_line)
                low = line.lower()
                for metric, labels in FINANCIAL_LABELS.items():
                    if any(label in low for label in labels):
                        nums = re.findall(r"(?<![A-Za-z])[-+]?\(?\d[\d,]*(?:\.\d+)?\)?", line)
                        if nums:
                            evidence.append({
                                "metric_candidate": metric,
                                "raw_line": line[:500],
                                "numeric_tokens": nums[:6],
                                "page": page_index + 1,
                                "review_status": "needs_period_basis_and_unit_validation",
                            })
        doc.close()
        return evidence, "TEXT_EXTRACTED"
    except Exception as exc:
        return [], "PDF_PARSE_ERROR:" + clean(exc)[:120]

def collect_document(session, company, item, retrieved_at):
    url = item["url"]
    record = {**item, "company_symbol": company["symbol"], "company_name": company["company_name"],
              "retrieved_at_utc": retrieved_at, "document_status": "LINK_DISCOVERED",
              "sha256": "", "local_path": "", "pages": 0, "financial_evidence": []}
    try:
        response = session.get(url, timeout=18, headers=HEADERS, stream=True)
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "").lower()
        chunks, size = [], 0
        for chunk in response.iter_content(1024 * 256):
            if not chunk:
                continue
            size += len(chunk)
            if size > MAX_BYTES:
                record["document_status"] = "SKIPPED_SIZE_LIMIT"
                return record
            chunks.append(chunk)
        body = b"".join(chunks)
        if not body:
            record["document_status"] = "EMPTY_RESPONSE"
            return record
        record["sha256"] = hashlib.sha256(body).hexdigest()
        is_pdf = body[:4] == b"%PDF" or "pdf" in content_type or urlparse(url).path.lower().endswith(".pdf")
        if is_pdf:
            evidence, status = extract_pdf_evidence(body, company)
            record["financial_evidence"] = evidence
            record["document_status"] = status
            record["pages"] = max((x["page"] for x in evidence), default=0)
            suffix = ".pdf"
        else:
            soup = BeautifulSoup(body[:2_000_000], "html.parser")
            record["page_title"] = clean(soup.title.get_text(" ", strip=True)) if soup.title else ""
            record["page_text_excerpt"] = clean(soup.get_text(" ", strip=True))[:1800]
            record["document_status"] = "HTML_PAGE_CAPTURED"
            suffix = ".html"
        folder = DOC_DIR / company["symbol"]
        folder.mkdir(parents=True, exist_ok=True)
        filename = record["sha256"][:20] + suffix
        path = folder / filename
        path.write_bytes(body)
        record["local_path"] = str(path)
        return record
    except Exception as exc:
        record["document_status"] = "FETCH_ERROR:" + clean(exc)[:140]
        return record

def run(output_dir, shard_index=0, shard_count=1):
    if shard_count < 1 or not 0 <= shard_index < shard_count:
        raise SystemExit("Invalid company-research shard index/count.")
    companies = load_missing_companies(output_dir)
    cache = load_cache()
    now = datetime.now(timezone.utc)
    companies.sort(key=lambda x: (
        cache.get(x["symbol"], {}).get("checked_at", ""),
        float(x.get("coverage_pct") or 0),
        x["company_name"].casefold(),
    ))
    if shard_count > 1:
        companies = [item for item in companies
                     if int(hashlib.sha256(item["symbol"].encode("utf-8")).hexdigest()[:8], 16) % shard_count == shard_index]
    started = time.monotonic()
    refreshed = 0
    cache_hits = 0
    all_records = {}
    for company in companies:
        symbol = company["symbol"]
        cached = cache.get(symbol, {})
        try:
            checked = datetime.fromisoformat(cached.get("checked_at", "").replace("Z", "+00:00"))
            status = cached.get("search_status", "")
            if status == "NO_PUBLIC_RESULTS_FOUND":
                fresh = checked > now - timedelta(days=CACHE_EMPTY_DAYS)
            elif status == "RESULTS_FOUND":
                docs = cached.get("documents", [])
                has_fetch_error = bool(docs) and all(str(d.get("document_status", "")).startswith(("FETCH_ERROR", "EMPTY_RESPONSE")) for d in docs)
                fresh = checked > now - (timedelta(hours=CACHE_ERROR_HOURS) if has_fetch_error else timedelta(days=CACHE_SUCCESS_DAYS))
            else:
                fresh = checked > now - timedelta(hours=CACHE_ERROR_HOURS)
            fresh = bool(fresh and cached.get("version") == VERSION)
        except Exception:
            fresh = False
        if fresh:
            all_records[symbol] = cached
            cache_hits += 1
            continue
        if refreshed >= MAX_REFRESH or time.monotonic() - started >= MAX_SECONDS:
            if cached:
                all_records[symbol] = cached
            continue
        session = requests.Session()
        session.headers.update(HEADERS)
        leads = search_issuer(session, company)
        retrieved_at = now.isoformat()
        # Fetch independent documents concurrently; a slow report must not hold
        # up every other report for the same issuer.
        with ThreadPoolExecutor(max_workers=min(4, max(1, len(leads)))) as doc_pool:
            doc_futures = [doc_pool.submit(collect_document, session, company, item, retrieved_at)
                           for item in leads]
            documents = [future.result() for future in doc_futures]
        record = {
            "version": VERSION, "checked_at": retrieved_at,
            "company": company, "search_status": "RESULTS_FOUND" if leads else "NO_PUBLIC_RESULTS_FOUND",
            "documents": documents,
            "financial_evidence": [e for d in documents for e in d.get("financial_evidence", [])],
            "collection_policy": "Public online discovery; source links and page evidence retained; no unverified numbers promoted to reported facts.",
        }
        cache[symbol] = record
        all_records[symbol] = record
        save_cache(cache)
        refreshed += 1
        if refreshed % 10 == 0:
            print(f"Online company research: refreshed {refreshed}/{min(len(companies), MAX_REFRESH)}; latest {symbol}; docs={len(documents)}")
    save_cache(cache)
    # Include all cached issuer results so the output remains cumulative.
    for symbol, record in cache.items():
        all_records.setdefault(symbol, record)
    payload = {
        "schema_version": "1.0",
        "generated_at_utc": now.isoformat(),
        "universe_missing_company_count": len(companies),
        "refreshed_this_run": refreshed,
        "refresh_limit": MAX_REFRESH,
        "shard_index": shard_index,
        "shard_count": shard_count,
        "time_budget_seconds": MAX_SECONDS,
        "elapsed_seconds": round(time.monotonic() - started, 1),
        "companies_with_online_records": sum(bool(x.get("documents")) for x in all_records.values()),
        "documents_found": sum(len(x.get("documents", [])) for x in all_records.values()),
        "financial_evidence_rows": sum(len(x.get("financial_evidence", [])) for x in all_records.values()),
        "companies": all_records,
        "source_policy": "Prefer issuer-owned investor relations pages and official exchange/regulator disclosures. Search results are leads; every document stores its original URL and retrieval status. Financial line candidates remain unverified until period, statement basis, unit and page are reviewed.",
    }
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "company_online_research.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    summary = {k: v for k, v in payload.items() if k != "companies"}
    (out / "company_online_research_status.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("COMPANY ONLINE RESEARCH:", json.dumps(summary, ensure_ascii=False))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--shard-count", type=int, default=1)
    args = parser.parse_args()
    run(args.output_dir, args.shard_index, args.shard_count)
