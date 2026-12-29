#!/usr/bin/env python3
"""Import NSE annual-report financial statement data from the CC BY 4.0 Phddata project.

The upstream project extracts reported figures from issuer annual reports. This
adapter preserves its source URL, revision, fiscal year, reporting basis and INR
crore units. It does not pretend that the dataset itself supplies a filing date
or page reference when those fields are not present in its company JSON.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

UPSTREAM = "https://raw.githubusercontent.com/PhdSatyam/Phddata"
REVISION = "51a6909436220536e7aedf91bcf1d3624b80776c"
LICENSE = "CC BY 4.0"
METRICS = {
    "revenue": ("k", "revenue"),
    "net_income": ("k", "profit"),
    "profit_before_tax": ("k", "pbt"),
    "total_assets": ("k", "assets"),
    "shareholders_equity": ("k", "equity"),
    "operating_cash_flow": ("k", "cfo"),
    "basic_eps": ("k", "eps"),
    "gross_sales": ("x", "gross_sales"),
    "finance_costs": ("x", "finance_costs"),
    "depreciation_amortization": ("x", "depreciation_amortisation"),
    "cash_and_equivalents": ("x", "cash_and_equivalents"),
    "inventory": ("x", "inventories"),
    "current_assets": ("x", "total_current_assets"),
    "current_liabilities": ("x", "total_current_liabilities"),
    "short_term_debt": ("x", "current_borrowings"),
    "long_term_debt": ("x", "non_current_borrowings"),
    "capital_expenditure": ("x", "capex"),
    "diluted_eps": ("x", "eps_diluted"),
}
SERIES = {"EQ", "SM", "ST", "BE", "BZ", "E1", "E2"}


def session():
    s = requests.Session()
    retry = Retry(total=4, connect=4, read=3, backoff_factor=1,
                  status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET",), respect_retry_after_header=True)
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers.update({"User-Agent": "NSE-Investment-Intelligence/1.0 (public research data adapter)"})
    return s


def eligible_symbols(universe_path):
    frame = pd.read_csv(universe_path, low_memory=False).fillna("")
    required = {"symbol", "security_name", "instrument_type", "asset_class", "series"}
    if not required.issubset(frame.columns):
        raise ValueError(f"market_universe.csv missing columns: {sorted(required-set(frame.columns))}")
    frame = frame[
        frame["instrument_type"].astype(str).str.upper().eq("CASH")
        & frame["asset_class"].astype(str).str.upper().eq("EQUITY")
        & frame["series"].astype(str).str.upper().isin(SERIES)
    ]
    frame["symbol"] = frame["symbol"].astype(str).str.strip().str.upper()
    frame["security_name"] = frame["security_name"].astype(str).str.strip()
    frame = frame[frame["symbol"].ne("") & frame["symbol"].ne("NAN")]
    return {row["symbol"]: row["security_name"] for row in frame.drop_duplicates("symbol").to_dict("records")}


def fetch_company(symbol, cache_dir):
    cache_path = cache_dir / f"{symbol}.json"
    if cache_path.is_file():
        try:
            data = json.loads(cache_path.read_text(encoding="utf-8"))
            if data.get("s", "").upper() == symbol and isinstance(data.get("years"), list) and isinstance(data.get("b"), dict):
                return symbol, data, "cache"
        except (OSError, ValueError, AttributeError):
            pass
    url = f"{UPSTREAM}/{REVISION}/data/f/{symbol}.json"
    response = session().get(url, timeout=35)
    if response.status_code == 404:
        return symbol, None, "not_in_dataset"
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or str(data.get("s", "")).upper() != symbol:
        raise ValueError(f"Unexpected or mismatched upstream record for {symbol}")
    if not isinstance(data.get("years"), list) or not isinstance(data.get("b"), dict):
        raise ValueError(f"Invalid annual-report data schema for {symbol}")
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return symbol, data, "downloaded"


def numeric(value):
    try:
        value = float(value)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def normalize_fiscal_year(value):
    text = str(value or "").strip()
    match = re.search(r"(20\d{2})\D+(20\d{2}|\d{2})(?!\d)", text)
    if match:
        start, end = match.groups()
        return start + (end if len(end) == 4 else "20" + end)
    digits = re.sub(r"[^0-9]", "", text)
    return digits[-8:] if len(digits) >= 8 else digits


def facts_for_company(symbol, data, exchange_company_name="", report_sources=None):
    years = data.get("years", [])
    bases = data.get("b", {})
    # Prefer consolidated statements; use standalone only if consolidated has
    # no usable financial observations. Never mix the two bases within a ticker.
    selected_basis = None
    for basis in ("consolidated", "standalone"):
        block = bases.get(basis, {})
        if any(numeric(v) is not None for section, key in METRICS.values()
               for v in (block.get(section, {}).get(key, []) or [])):
            selected_basis = basis
            break
    if selected_basis is None:
        return []
    block = bases[selected_basis]
    records = []
    report_sources = report_sources or {}
    for index, year in enumerate(years):
        try:
            fy_end = int(year)
        except (TypeError, ValueError):
            continue
        fiscal_year = f"FY{fy_end-1}-{fy_end}"
        report = report_sources.get(normalize_fiscal_year(fiscal_year), {})
        for metric, (section, key) in METRICS.items():
            values = block.get(section, {}).get(key, []) or []
            if index >= len(values):
                continue
            value = numeric(values[index])
            if value is None:
                continue
            records.append({
                "ticker": symbol, "company_name": str(exchange_company_name or data.get("name") or symbol),
                "exchange": "NSE", "metric": metric, "value": value,
                "unit": "INR crore" if metric not in {"basic_eps", "diluted_eps"} else "INR per share",
                "frame_year": fy_end, "fiscal_year": fiscal_year,
                "fiscal_period": "FY", "period_start": f"{fy_end-1}-04-01",
                "period_end": f"{fy_end}-03-31", "filed_date": "",
                "form": "Annual report extraction", "filing_url": "",
                "related_report_url": str(report.get("source_url") or ""),
                "related_report_date": str(report.get("report_date") or ""),
                "related_report_title": str(report.get("source_title") or ""),
                "source_api_url": f"{UPSTREAM}/{REVISION}/data/f/{symbol}.json",
                "source": f"PhdSatyam/Phddata annual-report extraction dataset ({LICENSE})",
                "reporting_basis": selected_basis,
                "extraction_provenance": f"Upstream company JSON at revision {REVISION}; source project states figures are extracted from public issuer annual reports. Original filing date/page is not supplied in this JSON."
            })
    return records


def build(output_dir):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    cache_dir = Path("data/annual_report_cache")
    company_names = eligible_symbols(out / "market_universe.csv")
    symbols = sorted(company_names)
    records, failures, missing, cache_hits, downloaded = [], [], [], 0, 0
    report_sources = {}
    discovered_path = Path("data/supply_chain/discovered_sources.csv")
    if discovered_path.is_file():
        try:
            discovered = pd.read_csv(discovered_path, dtype=str).fillna("")
            for row in discovered.to_dict("records"):
                symbol = str(row.get("company_symbol", "")).strip().upper()
                key = normalize_fiscal_year(row.get("fiscal_year", ""))
                if symbol and key and row.get("source_url", "").startswith(("https://", "http://")):
                    report_sources.setdefault(symbol, {})[key] = row
        except Exception as exc:
            failures.append({"symbol": "*", "error": f"discovered source register: {type(exc).__name__}: {str(exc)[:200]}"})
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(fetch_company, symbol, cache_dir): symbol for symbol in symbols}
        for future in as_completed(futures):
            symbol = futures[future]
            try:
                _, data, status = future.result()
                if status == "cache":
                    cache_hits += 1
                elif status == "downloaded":
                    downloaded += 1
                if data is None:
                    missing.append(symbol)
                    continue
                rows = facts_for_company(symbol, data, company_names.get(symbol, ""), report_sources.get(symbol, {}))
                if rows:
                    records.extend(rows)
                else:
                    failures.append({"symbol": symbol, "error": "No usable annual statement values"})
            except Exception as exc:
                failures.append({"symbol": symbol, "error": f"{type(exc).__name__}: {str(exc)[:240]}"})
    records.sort(key=lambda row: (row["ticker"], row["reporting_basis"], row["frame_year"], row["metric"]))
    (out / "nse_annual_report_financials.json").write_text(
        json.dumps(records, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    covered = sorted({row["ticker"] for row in records})
    related_report_companies = sorted({row["ticker"] for row in records if row.get("related_report_url") and row.get("related_report_date")})
    status = {
        "status": "available" if records else "unavailable",
        "source": "PhdSatyam/Phddata public NSE annual-report extraction dataset",
        "source_url": f"https://github.com/PhdSatyam/Phddata/tree/{REVISION}",
        "license": LICENSE, "upstream_revision": REVISION,
        "eligible_nse_equities": len(symbols), "companies_with_financial_facts": len(covered),
        "facts": len(records), "cache_hits": cache_hits, "downloaded_this_run": downloaded,
        "companies_with_primary_filing_url_and_date": len(primary_filing_companies),\n        "primary_filing_companies": primary_filing_companies,
        "not_in_upstream_dataset": missing, "company_errors": failures[:100],
        "coverage_pct": round(100 * len(covered) / len(symbols), 2) if symbols else 0,
        "units": "INR crore except EPS (INR per share)",
        "limitations": [
            "Upstream values are automatically extracted from public annual reports and are not audited.",
            "The upstream project reports approximately 7% of company-year financial records fail plausibility checks.",
            "Company JSON files do not provide per-fact filing dates or PDF page references; these are left blank, not invented.",
            "Original issuer annual reports should be checked before relying on material figures."
        ]
    }
    (out / "nse_annual_report_financials_status.json").write_text(
        json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"NSE annual-report facts: {len(records)} across {len(covered)}/{len(symbols)} eligible companies")
    print(f"Cache hits: {cache_hits}; downloaded: {downloaded}; absent upstream: {len(missing)}; errors: {len(failures)}")
    if not records:
        raise SystemExit("No NSE annual-report financial facts were imported.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    build(parser.parse_args().output_dir)
