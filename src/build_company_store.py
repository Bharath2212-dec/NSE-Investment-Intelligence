#!/usr/bin/env python3
"""Build a company-partitioned, module-separated static research store.

The public index is a compact issuer directory. Detailed modules are written
under company_store/companies/<SYMBOL>/ and fetched only after a user selects
that issuer. Missing modules are explicit; no values or relationships are
invented.
"""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

MODULES = ("profile", "market_history", "annual_financials", "fundamentals", "quant",
           "corporate_filings", "supply_chain", "derivatives", "annual_reports", "news")

def read_json(path: Path, default: Any):
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default
    except (OSError, ValueError):
        return default

def read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    try:
        return pd.read_csv(path, dtype=str).fillna("").to_dict("records")
    except (OSError, ValueError, pd.errors.ParserError):
        return []

def safe_symbol(value: Any) -> str:
    symbol = str(value or "").strip().upper()
    return symbol if re.fullmatch(r"[A-Z0-9&._-]{1,32}", symbol) else ""

def write_json(path: Path, value: Any):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False,
                               separators=(",", ":")), encoding="utf-8")

def by_symbol(rows: list[dict], key="symbol") -> dict[str, dict]:
    out = {}
    for row in rows:
        symbol = safe_symbol(row.get(key))
        if symbol:
            out[symbol] = row
    return out

def company_rows(coverage: dict) -> list[dict]:
    rows = coverage.get("companies", []) if isinstance(coverage, dict) else []
    if isinstance(rows, dict):
        rows = list(rows.values())
    return [x for x in rows if isinstance(x, dict) and safe_symbol(x.get("symbol"))]

def build(output_dir="output"):
    out = Path(output_dir)
    root = out / "company_store"
    companies_root = root / "companies"

    # Raw source layer: keep market history and issuer financial statements
    # separate from calculated analysis so later engines can re-run models.
    price_rows = read_csv(out / "equities.csv")
    price_fields = ("date", "timestamp", "symbol", "series", "open", "high", "low",
                    "close", "prev_close", "volume", "turnover", "traded_value",
                    "deliverable_qty", "deliverable_pct")
    history_by_symbol: dict[str, list[dict]] = {}
    for item in price_rows:
        sym = safe_symbol(item.get("symbol"))
        if not sym:
            continue
        history_by_symbol.setdefault(sym, []).append(
            {key: item.get(key, "") for key in price_fields if key in item}
        )
    for sym, rows in history_by_symbol.items():
        rows.sort(key=lambda item: str(item.get("date") or item.get("timestamp") or ""))

    annual_payload = read_json(out / "annual_report_financials.json", {})
    annual_by_symbol = annual_payload.get("companies", {}) if isinstance(annual_payload, dict) else {}
    annual_status = read_json(out / "annual_report_financials_status.json", {})
    catalogue_filings = []
    catalogue_corporate_actions = []
    coverage_payload = read_json(out / "company_data_coverage.json", {})
    coverage_rows = company_rows(coverage_payload)
    fundamentals_payload = read_json(out / "fundamentals_data.json", {})
    fundamentals_by_symbol = fundamentals_payload.get("companies", {}) if isinstance(fundamentals_payload, dict) else {}
    quant_payload = read_json(out / "quant_dashboard_data.json", {})
    quant_rows = quant_payload.get("stocks", []) if isinstance(quant_payload, dict) else []
    quant_by_symbol = by_symbol(quant_rows)
    investment = read_json(out / "investment_catalogue.json", {})
    if isinstance(investment, dict):
        catalogue_filings = investment.get("nse_filings", []) or []
        catalogue_corporate_actions = investment.get("corporate_actions", []) or []
    corporate_payload = read_json(out / "corporate_intelligence.json", {})
    corporate_events = corporate_payload.get("events", []) if isinstance(corporate_payload, dict) else []
    stock_by_symbol = by_symbol(investment.get("stocks", []) if isinstance(investment, dict) else [])
    supply = read_json(out / "supply_chain_data.json", {})
    report_payload = read_json(out / "annual_report_documents.json", [])
    report_rows = report_payload if isinstance(report_payload, list) else report_payload.get("documents", []) if isinstance(report_payload, dict) else []

    csv_modules = {
        "derivatives": {
            "futures": read_csv(out / "fo_futures_scan.csv"),
            "options": read_csv(out / "fo_option_chain_eod.csv"),
            "oi": read_csv(out / "fo_option_oi_by_strike.csv"),
        },
        "quant_extra": read_csv(out / "quantitative_stock_metrics.csv"),
    }
    quant_extra = by_symbol(csv_modules["quant_extra"])
    relationships = supply.get("relationships", []) if isinstance(supply, dict) else []
    candidates = supply.get("candidates", []) if isinstance(supply, dict) else []
    evidence = supply.get("evidence", []) if isinstance(supply, dict) else []
    disclosures = supply.get("disclosures", []) if isinstance(supply, dict) else []
    sources = supply.get("sources", []) if isinstance(supply, dict) else []

    directory = []
    module_counts = {name: 0 for name in MODULES}
    for row in sorted(coverage_rows, key=lambda x: safe_symbol(x.get("symbol"))):
        symbol = safe_symbol(row.get("symbol"))
        if not symbol:
            continue
        name = str(row.get("company_name") or symbol)
        company_dir = companies_root / symbol
        profile = {
            "symbol": symbol, "company_name": name, "isin": row.get("isin"),
            "sector": row.get("sector"), "industry": row.get("industry"),
            "market_price": row.get("market_price"), "price_status": row.get("price_status"),
            "financial_status": row.get("company_financial_status"),
        }
        company_history = history_by_symbol.get(symbol, [])
        raw_financials = annual_by_symbol.get(symbol, {}) if isinstance(annual_by_symbol, dict) else {}
        company_filings = [x for x in catalogue_filings + corporate_events
                           if safe_symbol(x.get("symbol") or x.get("company_symbol")) == symbol]
        company_actions = [x for x in catalogue_corporate_actions
                           if safe_symbol(x.get("symbol") or x.get("company_symbol")) == symbol]
        module_payloads = {
            "profile": {"status": "AVAILABLE", "data": profile},
            "market_history": {
                "status": "AVAILABLE" if company_history else "NO_PRICE_HISTORY",
                "source_file": "equities.csv",
                "row_count": len(company_history),
                "fields": list(price_fields),
                "data": company_history,
            },
            "annual_financials": {
                "status": "AVAILABLE" if raw_financials else "NOT_SOURCED",
                "source": annual_payload.get("source", "NSE annual-report financial dataset") if isinstance(annual_payload, dict) else "NSE annual-report financial dataset",
                "source_commit": annual_payload.get("source_commit", "") if isinstance(annual_payload, dict) else "",
                "license": annual_payload.get("license", "") if isinstance(annual_payload, dict) else "",
                "dataset_status": annual_status.get("status", "UNKNOWN"),
                "data": raw_financials,
            },
            "fundamentals": {
                "status": "AVAILABLE" if row.get("company_financial_status") == "AVAILABLE" else "PARTIAL",
                "coverage": row,
                "reported_statements": fundamentals_by_symbol.get(symbol, {}),
            },
            "quant": {
                "status": "AVAILABLE" if symbol in quant_by_symbol or symbol in quant_extra else "NOT_AVAILABLE",
                "market_snapshot": stock_by_symbol.get(symbol, {}),
                "dashboard_metrics": quant_by_symbol.get(symbol, {}),
                "quantitative_metrics": quant_extra.get(symbol, {}),
            },
            "corporate_filings": {
                "status": "AVAILABLE" if company_filings or company_actions else "NO_COMPANY_RECORDS",
                "filings": company_filings,
                "corporate_actions": company_actions,
            },
            "supply_chain": {
                "status": "AVAILABLE" if any(safe_symbol(x.get("company_symbol")) == symbol for x in relationships + candidates + evidence + disclosures + sources) else "NO_COMPANY_RECORDS",
                "relationships": [x for x in relationships if safe_symbol(x.get("company_symbol")) == symbol],
                "unverified_candidates": [x for x in candidates if safe_symbol(x.get("company_symbol")) == symbol],
                "evidence": [x for x in evidence if safe_symbol(x.get("company_symbol")) == symbol],
                "disclosures": [x for x in disclosures if safe_symbol(x.get("company_symbol")) == symbol],
                "sources": [x for x in sources if safe_symbol(x.get("company_symbol")) == symbol],
                "verification_policy": "Only separately reviewed, page-backed relationships are verified. Candidates remain unverified.",
            },
            "derivatives": {
                "status": "AVAILABLE" if any(safe_symbol(x.get("symbol") or x.get("underlying")) == symbol for group in csv_modules["derivatives"].values() for x in group) else "NO_COMPANY_RECORDS",
                **{key: [x for x in rows if safe_symbol(x.get("symbol") or x.get("underlying")) == symbol]
                   for key, rows in csv_modules["derivatives"].items()},
            },
            "annual_reports": {
                "status": "AVAILABLE" if any(safe_symbol(x.get("company_symbol") or x.get("symbol")) == symbol for x in report_rows) else "NOT_INDEXED",
                "documents": [x for x in report_rows if safe_symbol(x.get("company_symbol") or x.get("symbol")) == symbol],
            },
            "news": {"status": "NOT_CONNECTED", "items": [],
                     "note": "A source-backed company news feed is not yet published for this issuer."},
        }
        manifest = {
            "symbol": symbol, "company_name": name,
            "modules": {key: {"path": f"modules/{key}.json", "status": value["status"]}
                        for key, value in module_payloads.items()},
            "schema_version": "1.0",
        }
        write_json(company_dir / "manifest.json", manifest)
        for key, value in module_payloads.items():
            write_json(company_dir / "modules" / f"{key}.json", value)
            if value["status"] not in {"NOT_AVAILABLE", "NO_COMPANY_RECORDS", "NOT_INDEXED", "NOT_CONNECTED"}:
                module_counts[key] += 1
        directory.append({
            "symbol": symbol, "company_name": name,
            "sector": profile["sector"], "industry": profile["industry"],
            "financial_status": profile["financial_status"],
            "financial_coverage_pct": row.get("financial_coverage_pct"),
            "market_price": profile["market_price"],
            "store_path": f"companies/{symbol}/manifest.json",
        })

    index = {
        "schema_version": "1.0",
        "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "company_count": len(directory),
        "module_counts": module_counts,
        "storage_policy": "One issuer directory per NSE symbol; independent JSON module files; details are loaded only after issuer selection.",
        "companies": directory,
    }
    write_json(root / "index.json", index)
    # Split the initial app catalogue from heavier fund and filing records.
    write_json(out / "investment_catalogue_index.json", {
        "generated_utc": investment.get("generated_utc"),
        "stocks": investment.get("stocks", []),
        "sources": {"stock_data": investment.get("sources", {}).get("stock_data", {})},
    })
    write_json(out / "investment_catalogue_products.json", {
        "generated_utc": investment.get("generated_utc"),
        "mutual_funds": investment.get("mutual_funds", []),
        "nse_filings": investment.get("nse_filings", []),
        "sources": {"amfi": investment.get("sources", {}).get("amfi", {}),
                    "nse_filings": investment.get("sources", {}).get("nse_filings", {})},
    })
    summary = {"companies": len(directory), "module_counts": module_counts,
               "store_bytes": sum(p.stat().st_size for p in root.rglob("*.json")),
               "modules_per_company": list(MODULES)}
    write_json(out / "company_store_status.json", summary)
    print("COMPANY STORE:", json.dumps(summary, ensure_ascii=False))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    build(parser.parse_args().output_dir)
