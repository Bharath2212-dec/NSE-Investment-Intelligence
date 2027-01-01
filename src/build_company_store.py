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

MODULES = ("profile", "market_data", "fundamentals", "quant", "supply_chain",
           "derivatives", "corporate_events", "annual_reports", "online_research", "head_trader", "news")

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

def compact_market_history(path: Path) -> dict[str, dict]:
    """Read NSE EOD rows in chunks and retain compact per-symbol OHLCV arrays."""
    if not path.is_file():
        return {}
    wanted = ["trading_date", "symbol", "open", "high", "low", "close",
              "volume", "turnover", "trades"]
    try:
        columns = pd.read_csv(path, nrows=0).columns.tolist()
        usecols = [name for name in wanted if name in columns]
        if not {"trading_date", "symbol", "close"}.issubset(usecols):
            return {}
        histories: dict[str, dict] = {}
        for chunk in pd.read_csv(path, usecols=usecols, dtype=str, chunksize=200_000):
            chunk = chunk.fillna("")
            for symbol, group in chunk.groupby("symbol", sort=False):
                symbol = safe_symbol(symbol)
                if not symbol:
                    continue
                item = histories.setdefault(symbol, {key: [] for key in usecols if key != "symbol"})
                for key in item:
                    if key == "trading_date":
                        item[key].extend(group[key].astype(str).tolist())
                    else:
                        values = pd.to_numeric(group[key], errors="coerce")
                        item[key].extend([None if pd.isna(v) else float(v) for v in values])
        return histories
    except (OSError, ValueError, pd.errors.ParserError):
        return {}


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

    coverage_payload = read_json(out / "company_data_coverage.json", {})
    coverage_rows = company_rows(coverage_payload)
    fundamentals_payload = read_json(out / "fundamentals_data.json", {})
    fundamentals_by_symbol = fundamentals_payload.get("companies", {}) if isinstance(fundamentals_payload, dict) else {}
    quant_payload = read_json(out / "quant_dashboard_data.json", {})
    quant_rows = quant_payload.get("stocks", []) if isinstance(quant_payload, dict) else []
    quant_by_symbol = by_symbol(quant_rows)
    investment = read_json(out / "investment_catalogue.json", {})
    stock_by_symbol = by_symbol(investment.get("stocks", []) if isinstance(investment, dict) else [])
    supply = read_json(out / "supply_chain_data.json", {})
    report_payload = read_json(out / "annual_report_documents.json", [])
    online_payload = read_json(out / "company_online_research.json", {})
    online_by_symbol = online_payload.get("companies", {}) if isinstance(online_payload, dict) else {}
    head_trader_payload = read_json(out / "head_trader.json", {})
    head_trader_rows = head_trader_payload.get("company_briefs", []) if isinstance(head_trader_payload, dict) else []
    head_trader_by_symbol = by_symbol(head_trader_rows)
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
    market_history = compact_market_history(out / "equities.csv")
    corporate_events = read_csv(out / "corporate_intelligence_events.csv")
    corporate_events_by_symbol: dict[str, list[dict]] = {}
    for event in corporate_events:
        event_symbol = safe_symbol(event.get("symbol") or event.get("company_symbol"))
        if event_symbol:
            corporate_events_by_symbol.setdefault(event_symbol, []).append(event)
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
            "market_snapshot": stock_by_symbol.get(symbol, {}),
        }
        history = market_history.get(symbol, {})
        history_rows = len(history.get("trading_date", []))
        module_payloads = {
            "profile": {"status": "AVAILABLE", "data": profile},
            "market_data": {
                "status": "AVAILABLE" if history_rows else "NO_HISTORY",
                "source": "NSE historical equity Bhavcopy (EOD; not live)",
                "symbol": symbol,
                "row_count": history_rows,
                "first_date": history.get("trading_date", [None])[0] if history_rows else None,
                "last_date": history.get("trading_date", [None])[-1] if history_rows else None,
                "fields": history,
                "market_snapshot": stock_by_symbol.get(symbol, {}),
                "format": "Columnar arrays; each field array uses the same row index.",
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
            "corporate_events": {
                "status": "AVAILABLE" if corporate_events_by_symbol.get(symbol) else "NO_COMPANY_RECORDS",
                "events": corporate_events_by_symbol.get(symbol, []),
                "source_note": "Only records present in the generated corporate-intelligence event dataset are included.",
            },
            "annual_reports": {
                "status": "AVAILABLE" if any(safe_symbol(x.get("company_symbol") or x.get("symbol")) == symbol for x in report_rows) else "NOT_INDEXED",
                "documents": [x for x in report_rows if safe_symbol(x.get("company_symbol") or x.get("symbol")) == symbol],
            },
            "online_research": {
                "status": ("AVAILABLE" if online_by_symbol.get(symbol, {}).get("documents") else
                           online_by_symbol.get(symbol, {}).get("search_status", "NOT_SEARCHED")),
                "search_status": online_by_symbol.get(symbol, {}).get("search_status", "NOT_SEARCHED"),
                "checked_at": online_by_symbol.get(symbol, {}).get("checked_at"),
                "missing_fields_at_search": online_by_symbol.get(symbol, {}).get("company", {}).get("missing_fields", []),
                "documents": online_by_symbol.get(symbol, {}).get("documents", []),
                "financial_evidence": online_by_symbol.get(symbol, {}).get("financial_evidence", []),
                "policy": "Online discoveries are source leads. Financial line candidates are not reported facts until period, basis, units and page are validated.",
            },
            "head_trader": {
                "status": "AVAILABLE" if symbol in head_trader_by_symbol else "NOT_ASSESSED",
                "research": head_trader_by_symbol.get(symbol, {}),
                "coordinator": "Deterministic Head Trader research summary; cannot override independent risk gate or place orders.",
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
            if value["status"] not in {"NOT_AVAILABLE", "NO_COMPANY_RECORDS", "NOT_INDEXED", "NOT_CONNECTED", "NO_HISTORY", "NO_PUBLIC_RESULTS_FOUND", "NOT_SEARCHED"}:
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
