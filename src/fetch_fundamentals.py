import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

BASE_URL = "https://api.upstox.com/v2/fundamentals"
HEADERS_BASE = {"Accept": "application/json", "User-Agent": "NSE-Investment-Intelligence/1.0"}

def request_json(session, url, token, params=None):
    response = session.get(
        url, params=params,
        headers={**HEADERS_BASE, "Authorization": f"Bearer {token}"},
        timeout=25,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != "success":
        raise RuntimeError(str(payload.get("errors") or payload.get("message") or "provider returned non-success"))
    return payload

def main(output_dir, max_companies, delay):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    token = os.getenv("UPSTOX_ACCESS_TOKEN", "").strip()
    generated = datetime.now(timezone.utc).isoformat()
    if not token:
        payload = {
            "provider": "Upstox Company Fundamentals API",
            "status": "not_configured",
            "generated_at_utc": generated,
            "companies": {},
            "coverage": {"requested": 0, "successful": 0, "failed": 0},
            "message": "Set the UPSTOX_ACCESS_TOKEN GitHub Actions secret to enable profile, key ratios, income statement, balance sheet and cash-flow retrieval. No credentials are embedded in the public website.",
        }
        (out / "fundamentals_data.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print("Fundamentals provider not configured; wrote explicit coverage status.")
        return

    universe_path = out / "market_universe.csv"
    if not universe_path.exists():
        raise SystemExit("Missing market_universe.csv; build the exchange universe first.")
    frame = pd.read_csv(universe_path, low_memory=False).fillna("")
    frame = frame[
        frame.get("instrument_type", pd.Series("", index=frame.index)).astype(str).str.upper().eq("CASH")
        & frame.get("series", pd.Series("", index=frame.index)).astype(str).str.upper().eq("EQ")
        & frame.get("asset_class", pd.Series("", index=frame.index)).astype(str).str.upper().eq("EQUITY")
    ].copy()
    frame["turnover"] = pd.to_numeric(frame.get("turnover", 0), errors="coerce").fillna(0)
    frame = frame[frame["isin"].astype(str).str.fullmatch(r"IN[A-Z0-9]{9,10}", na=False)]
    frame = frame.sort_values("turnover", ascending=False).drop_duplicates("symbol").head(max_companies)

    session = requests.Session()
    companies = {}
    failed = 0
    for index, row in enumerate(frame.to_dict("records"), 1):
        symbol, isin = str(row["symbol"]), str(row["isin"])
        item = {"symbol": symbol, "isin": isin, "company_name": str(row.get("security_name", "")), "source": "Upstox Company Fundamentals API"}
        endpoints = {
            "profile": (f"{BASE_URL}/{isin}/profile", None),
            "key_ratios": (f"{BASE_URL}/{isin}/key-ratios", None),
            "income_statement": (f"{BASE_URL}/{isin}/income-statement", {"type": "consolidated", "time_period": "yearly", "fs": "true"}),
            "balance_sheet": (f"{BASE_URL}/{isin}/balance-sheet", {"type": "consolidated", "fs": "true"}),
            "cash_flow": (f"{BASE_URL}/{isin}/cash-flow", {"type": "consolidated", "fs": "true"}),
        }
        errors = {}
        for name, (url, params) in endpoints.items():
            try:
                item[name] = request_json(session, url, token, params)
            except requests.HTTPError as exc:
                status = exc.response.status_code if exc.response is not None else "HTTP"
                errors[name] = f"HTTP {status}: {str(exc)[:180]}"
            except (requests.RequestException, ValueError, RuntimeError) as exc:
                errors[name] = str(exc)[:220]
            time.sleep(delay)
        item["errors"] = errors
        item["retrieved_at_utc"] = generated
        item["status"] = "complete" if not errors else ("partial" if len(errors) < len(endpoints) else "unavailable")
        if errors:
            failed += 1
        companies[symbol] = item
        if index % 10 == 0:
            print(f"Fundamentals progress: {index}/{len(frame)} companies")

    payload = {
        "provider": "Upstox Company Fundamentals API",
        "status": "connected" if companies and failed < len(companies) else "partial_or_unavailable",
        "generated_at_utc": generated,
        "statement_basis": "Consolidated",
        "financial_units": "INR crore where stated by provider",
        "companies": companies,
        "coverage": {"requested": len(frame), "successful": sum(x["status"] == "complete" for x in companies.values()), "partial_or_unavailable": failed},
        "message": "Provider-supplied ratios and statements are shown with retrieval status. Missing fields are not estimated.",
    }
    (out / "fundamentals_data.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("FUNDAMENTALS API SYNC COMPLETE")
    print(json.dumps(payload["coverage"], indent=2))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--max-companies", type=int, default=150)
    parser.add_argument("--delay", type=float, default=0.15)
    args = parser.parse_args()
    main(args.output_dir, max(1, args.max_companies), max(0.05, args.delay))
