#!/usr/bin/env python3
"""Build public-source investment catalogues for the web application.

Sources:
- NSE India corporate financial-results listing (filing discovery only).
- AMFI's public NAVAll.txt feed (scheme NAV, not returns or recommendations).
- Existing NSE quantitative and market-universe outputs from this repository.

Unavailable sources produce explicit status records; no sample prices or fund
returns are copied into the published live-data catalogue.
"""
from __future__ import annotations
import argparse, json, math, re, time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

AMFI_URL = "https://www.amfiindia.com/spages/NAVAll.txt"
NSE_PAGE = "https://www.nseindia.com/companies-listing/corporate-filings-financial-results"
NSE_API = "https://www.nseindia.com/api/corporates-financial-results?index=equities&period=Quarterly"

def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-IN,en;q=0.9",
        "Referer": NSE_PAGE,
    })
    retry = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET",))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s

def parse_amfi(text: str) -> list[dict[str, Any]]:
    rows, fund_house, category = [], "", ""
    for raw in text.splitlines():
        line = raw.strip().lstrip("\ufeff")
        if not line:
            continue
        if line.startswith("Open Ended Schemes") or line.startswith("Close Ended Schemes") or line.startswith("Interval Fund Schemes"):
            category = line.strip()
            continue
        if line.endswith(" Mutual Fund") and ";" not in line:
            fund_house = line
            continue
        parts = line.split(";")
        if len(parts) < 6 or not parts[0].strip().isdigit():
            continue
        code, isin_growth, isin_reinvest, name, nav, nav_date = (parts + [""] * 6)[:6]
        nav = nav.strip().replace(",", "")
        try:
            nav_value = float(nav) if nav and nav.upper() not in {"N.A.", "NA", "-"} else None
        except ValueError:
            nav_value = None
        rows.append({
            "scheme_code": code.strip(),
            "isin_growth": isin_growth.strip(),
            "isin_reinvestment": isin_reinvest.strip(),
            "scheme_name": name.strip(),
            "fund_house": fund_house,
            "category_group": category,
            "nav": nav_value,
            "nav_date": nav_date.strip(),
            "source": "AMFI",
            "source_url": AMFI_URL,
        })
    return rows

def fetch_amfi(client: requests.Session) -> tuple[list[dict], dict]:
    try:
        response = client.get(AMFI_URL, headers={"Accept": "text/plain,*/*"}, timeout=45)
        response.raise_for_status()
        rows = parse_amfi(response.text)
        return rows, {"status": "AVAILABLE" if rows else "EMPTY_RESPONSE", "records": len(rows),
                      "source": "AMFI public NAVAll.txt", "url": AMFI_URL,
                      "retrieved_utc": datetime.now(timezone.utc).isoformat()}
    except (requests.RequestException, UnicodeError) as exc:
        return [], {"status": "UNAVAILABLE", "records": 0, "source": "AMFI public NAVAll.txt",
                    "url": AMFI_URL, "error": f"{type(exc).__name__}: {exc}",
                    "retrieved_utc": datetime.now(timezone.utc).isoformat()}

def fetch_nse_filings(client: requests.Session) -> tuple[list[dict], dict]:
    checked = datetime.now(timezone.utc).isoformat()
    try:
        # NSE's web application establishes session cookies before its JSON request.
        client.get("https://www.nseindia.com/", timeout=30).raise_for_status()
        response = client.get(NSE_API, timeout=60)
        response.raise_for_status()
        payload = response.json()
        raw = payload if isinstance(payload, list) else (
            payload.get("data") or payload.get("result") or payload.get("records") or []
        )
        if isinstance(raw, dict):
            raw = raw.get("data") or raw.get("records") or []
        records = []
        for item in raw if isinstance(raw, list) else []:
            if not isinstance(item, dict):
                continue
            row = dict(item)
            row["source"] = "NSE corporate financial-results listing"
            row["source_url"] = NSE_PAGE
            records.append(row)
        return records, {"status": "AVAILABLE" if records else "EMPTY_RESPONSE",
                         "records": len(records), "source": "NSE corporate financial-results listing",
                         "api_url": NSE_API, "page_url": NSE_PAGE, "retrieved_utc": checked}
    except (requests.RequestException, ValueError, TypeError) as exc:
        return [], {"status": "UNAVAILABLE", "records": 0,
                    "source": "NSE corporate financial-results listing",
                    "api_url": NSE_API, "page_url": NSE_PAGE,
                    "error": f"{type(exc).__name__}: {exc}", "retrieved_utc": checked}

def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default
    except (OSError, ValueError):
        return default

def json_safe(value):
    """Recursively convert pandas/numpy missing values to strict JSON nulls."""
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if value is None:
        return None
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (TypeError, ValueError):
            pass
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def clean_records(items):
    return json_safe(items)

def build(output_dir="output"):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    client = make_session()
    funds, amfi_status = fetch_amfi(client)
    filings, nse_status = fetch_nse_filings(client)

    q = load_json(out / "quant_dashboard_data.json", {})
    stock_rows = q.get("stocks", []) if isinstance(q, dict) else []
    stock_rows = clean_records(stock_rows) if isinstance(stock_rows, list) else []
    universe_path = out / "market_universe.csv"
    universe = pd.read_csv(universe_path, low_memory=False) if universe_path.exists() else pd.DataFrame()
    cash = universe[universe.get("instrument_type", pd.Series(dtype=str)).astype(str).str.upper().eq("CASH")] if not universe.empty else pd.DataFrame()
    equity = cash[cash.get("asset_class", pd.Series(dtype=str)).astype(str).str.lower().eq("equity")] if not cash.empty else pd.DataFrame()
    universe_by_symbol = {}
    for row in equity.to_dict("records"):
        symbol = str(row.get("symbol", "")).upper()
        if symbol:
            universe_by_symbol[symbol] = row
    symbols = {str(x.get("symbol", "")).upper() for x in stock_rows}
    for item in stock_rows:
        symbol = str(item.get("symbol", "")).upper()
        master = universe_by_symbol.get(symbol, {})
        item["company_name"] = master.get("security_name") or item.get("company_name") or symbol
        item["sector"] = master.get("sector") or item.get("sector") or ""
        item["source"] = "NSE EOD quantitative dataset"
        item["data_status"] = "EOD_NOT_LIVE"
    for symbol, row in universe_by_symbol.items():
        if symbol and symbol not in symbols:
            stock_rows.append({
                "symbol": symbol, "company_name": row.get("security_name") or symbol,
                "sector": row.get("sector") or "",
                "close": row.get("close"), "day_change_pct": None,
                "source": "NSE EOD market-universe archive",
                "data_status": "EOD_NOT_LIVE",
            })
    catalogue = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "notice": "Market prices from the repository's NSE EOD dataset are not live. AMFI NAV is the latest published NAV feed. NSE filings are filing-discovery records, not normalized audited statements.",
        "stocks": stock_rows,
        "mutual_funds": funds,
        "nse_filings": filings,
        "sources": {"amfi": amfi_status, "nse_filings": nse_status,
                    "stock_data": {"status": "AVAILABLE" if stock_rows else "UNAVAILABLE",
                                   "records": len(stock_rows),
                                   "source": "Existing NSE EOD quant/universe datasets"}},
    }
    target = out / "investment_catalogue.json"
    target.write_text(json.dumps(json_safe(catalogue), ensure_ascii=False, allow_nan=False,
                                 separators=(",", ":")), encoding="utf-8")
    print(json.dumps({k: catalogue["sources"][k] for k in catalogue["sources"]}, indent=2))
    print("INVESTMENT CATALOGUE:", target, "| stocks:", len(stock_rows),
          "| AMFI schemes:", len(funds), "| NSE filings:", len(filings))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    build(args.output_dir)
