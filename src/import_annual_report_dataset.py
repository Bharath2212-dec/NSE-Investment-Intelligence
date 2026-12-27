#!/usr/bin/env python3
"""Import CC BY 4.0 annual-report financial extractions for NSE issuers.

This is a secondary, already-extracted research dataset, not an exchange API and
not the original PDF archive. Values retain fiscal year, statement basis,
currency/unit, source record, and quality flags. Flagged company-years are kept
for audit but are excluded from calculated ratios.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests

DATASET_REPO = "PhdSatyam/Phddata"
DATASET_COMMIT = "51a6909436220536e7aedf91bcf1d3624b80776c"
RAW_BASE = f"https://raw.githubusercontent.com/{DATASET_REPO}/{DATASET_COMMIT}"
INDEX_URL = f"{RAW_BASE}/data/companies.json"
LICENSE_URL = f"https://github.com/{DATASET_REPO}/blob/{DATASET_COMMIT}/LICENSE"
ABOUT_URL = f"https://github.com/{DATASET_REPO}/blob/{DATASET_COMMIT}/about.html"
CACHE = Path("data/annual_report_dataset/cache")
TIMEOUT = 30
MAX_WORKERS = 8


def get_json(url: str):
    response = requests.get(url, headers={"User-Agent": "NSE-Investment-Intelligence/annual-report-import"}, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def load_universe(path: Path) -> dict[str, dict]:
    frame = pd.read_csv(path, low_memory=False).fillna("")
    required = {"symbol", "asset_class"}
    if not required.issubset(frame.columns):
        raise ValueError(f"market_universe.csv missing {sorted(required - set(frame.columns))}")
    if "instrument_type" in frame:
        frame = frame[frame["instrument_type"].astype(str).str.upper().eq("CASH")]
    frame = frame[frame["asset_class"].astype(str).str.contains("equity", case=False)]
    return {str(r["symbol"]).strip().upper(): r for r in frame.to_dict("records") if str(r["symbol"]).strip()}


def fetch_company(symbol: str, refresh: bool = False) -> tuple[str, dict | None, str]:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{symbol}.json"
    if path.exists() and not refresh:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if payload.get("_dataset_commit") == DATASET_COMMIT:
                return symbol, payload, "CACHE"
        except (OSError, ValueError):
            pass
    url = f"{RAW_BASE}/data/f/{quote(symbol)}.json"
    try:
        payload = get_json(url)
        if not isinstance(payload, dict) or str(payload.get("s", "")).upper() != symbol:
            return symbol, None, "SYMBOL_MISMATCH"
        payload["_dataset_commit"] = DATASET_COMMIT
        payload["_dataset_file_url"] = url
        path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        return symbol, payload, "FETCHED"
    except (requests.RequestException, ValueError, OSError) as exc:
        return symbol, None, f"ERROR:{type(exc).__name__}:{str(exc)[:180]}"


def clean_number(value):
    if value is None:
        return None
    try:
        number = float(value)
        return number if pd.notna(number) and abs(number) != float("inf") else None
    except (TypeError, ValueError):
        return None


def transform_company(symbol: str, payload: dict, master: dict) -> dict:
    years = payload.get("years") or []
    bases = {}
    for basis, statements in (payload.get("b") or {}).items():
        if not isinstance(statements, dict):
            continue
        key_metrics = statements.get("k") or {}
        all_fields = statements.get("x") or {}
        flagged_years = set(statements.get("o") or [])
        calendar_years = set(statements.get("cal") or [])
        records = []
        for index, year in enumerate(years):
            reported = {}
            for field, values in key_metrics.items():
                if isinstance(values, list) and index < len(values):
                    reported[field] = clean_number(values[index])
            for field, values in all_fields.items():
                if isinstance(values, list) and index < len(values):
                    reported[field] = clean_number(values[index])
            if not any(v is not None for v in reported.values()):
                continue
            records.append({
                "fiscal_year_end": int(year),
                "fiscal_year": f"FY{int(year)-1}-{str(year)[-2:]}",
                "period_type": "calendar_year" if year in calendar_years else "fiscal_year",
                "reported_unit": "INR crore except EPS as printed",
                "currency": "INR",
                "reported": reported,
                "quality": "FLAGGED_SCALE_OUTLIER" if year in flagged_years else "UNFLAGGED",
                "use_for_ratios": year not in flagged_years,
            })
        bases[basis] = {"years": [x["fiscal_year_end"] for x in records], "records": records}
    return {
        "symbol": symbol,
        "company_name": str(master.get("security_name") or symbol),
        "sector": str(master.get("sector") or ""),
        "industry": str(master.get("industry") or ""),
        "dataset_company_name": str(payload.get("name") or ""),
        "dataset_kind": str(payload.get("kind") or "core"),
        "bases": bases,
        "source": "Phddata NSE Annual Report Data (secondary extracted dataset)",
        "source_url": payload.get("_dataset_file_url") or f"{RAW_BASE}/data/f/{symbol}.json",
        "dataset_url": f"https://github.com/{DATASET_REPO}",
        "dataset_commit": DATASET_COMMIT,
        "dataset_license": "CC BY 4.0",
        "license_url": LICENSE_URL,
        "methodology_url": ABOUT_URL,
        "original_pdf_url": None,
        "note": "Values are extracted from issuer annual reports by the dataset maintainer. This per-company JSON does not include the original PDF URL or page-level citation; verify important values against the issuer's report. Flagged scale-outlier years are retained but excluded from ratios.",
    }


def build(output_dir="output", refresh=False, workers=MAX_WORKERS):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    universe = load_universe(out / "market_universe.csv")
    index = get_json(INDEX_URL)
    index_symbols = {str(row.get("s", "")).upper() for row in index if isinstance(row, dict)}
    targets = sorted(set(universe).intersection(index_symbols))
    results, errors = {}, []
    counts = {"FETCHED": 0, "CACHE": 0}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(int(workers), 12))) as pool:
        futures = {pool.submit(fetch_company, symbol, refresh): symbol for symbol in targets}
        for future in concurrent.futures.as_completed(futures):
            symbol, payload, status = future.result()
            if payload:
                results[symbol] = transform_company(symbol, payload, universe[symbol])
                counts[status] = counts.get(status, 0) + 1
            else:
                errors.append({"symbol": symbol, "status": status})
    payload = {
        "schema_version": "1.0",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source": "PhdSatyam/Phddata",
        "source_commit": DATASET_COMMIT,
        "dataset_index_url": INDEX_URL,
        "license": "CC BY 4.0",
        "license_url": LICENSE_URL,
        "methodology_url": ABOUT_URL,
        "attribution": "NSE Annual Report Data by PhdSatyam, CC BY 4.0. Derived values are attributed to the dataset; underlying issuer annual reports remain the property of their respective issuers.",
        "companies": results,
    }
    (out / "annual_report_financials.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    total_records = sum(len(b.get("records", [])) for c in results.values() for b in c.get("bases", {}).values())
    flagged_records = sum(1 for c in results.values() for b in c.get("bases", {}).values()
                          for r in b.get("records", []) if r.get("quality") != "UNFLAGGED")
    status = {
        "status": "AVAILABLE" if results else "UNAVAILABLE",
        "dataset_companies": len(index),
        "nse_equity_universe": len(universe),
        "matched_issuers": len(targets),
        "companies_imported": len(results),
        "company_year_basis_records": total_records,
        "flagged_scale_outlier_records": flagged_records,
        "fetched_this_run": counts.get("FETCHED", 0),
        "cache_hits": counts.get("CACHE", 0),
        "failed_issuers": len(errors),
        "source": "PhdSatyam/Phddata",
        "source_commit": DATASET_COMMIT,
        "license": "CC BY 4.0",
        "license_url": LICENSE_URL,
        "methodology_url": ABOUT_URL,
        "generated_utc": payload["generated_utc"],
        "coverage_note": "Coverage is the intersection of the current NSE cash-equity universe and the source dataset's 1,270 company index. This is not every NSE issuer. The dataset contains automatic extraction errors; flagged scale outliers are excluded from ratios. Per-company JSON does not carry original PDF page-level citations.",
        "errors": errors[:100],
    }
    (out / "annual_report_financials_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    print("ANNUAL REPORT DATASET:", json.dumps({k: status[k] for k in (
        "status", "dataset_companies", "nse_equity_universe", "matched_issuers",
        "companies_imported", "company_year_basis_records", "flagged_scale_outlier_records",
        "failed_issuers")}))
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--workers", type=int, default=MAX_WORKERS)
    args = parser.parse_args()
    build(args.output_dir, args.refresh, args.workers)
