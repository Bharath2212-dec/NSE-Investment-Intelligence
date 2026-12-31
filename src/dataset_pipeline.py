#!/usr/bin/env python3
"""Dataset quality gate for the NSE research pipeline.

Hard-fails only on broken/missing stage-critical datasets. Optional source outages,
empty optional tables and incomplete coverage are recorded as warnings so the
pipeline can publish an honest partial-data report instead of cascading failures.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CONTRACTS = {
    "data": {
        "required": {
            "equities.csv": ["trading_date", "symbol", "series", "open", "high", "low", "close", "volume"],
        },
        "optional": ["all_securities.csv", "other_securities.csv", "data_summary.csv",
                     "fo_bhavcopy.csv", "fo_data_status.csv", "nse_security_master.csv",
                     "tej_validation.json"],
    },
    "analysis": {
        "required": {
            "quantitative_stock_metrics.csv": [],
            "quant_dashboard_data.json": [],
            "quant_history.json": [],
            "market_universe.csv": ["symbol", "asset_class"],
            "market_structure_data.json": [],
            "market_regime.json": [],
            "strategy_research.json": [],
            "strategy_survival_lab.json": [],
            "strategy_survival_candidates.csv": [],
            "fundamentals_data.json": [],
            "company_data_coverage.json": [],
            "investment_catalogue.json": [],
            "ai_investment_intelligence.json": [],
            "agentic_research.json": [],
            "corporate_intelligence.json": [],
        },
        "optional": ["nse_financial_facts.json", "nse_financial_filings.json",
                     "annual_report_financials.json", "fo_put_call_parity.json",
                     "fo_put_call_parity.csv", "fo_put_call_parity_status.json",
                     "corporate_intelligence_events.csv", "supply_chain_data.json",
                     "external_data_sources.json", "external_data_sources_status.json", "tejhq_eod_validation.csv"],
    },
    "supply-chain": {
        "required": {
            "supply_chain.html": [],
            "supply_chain_data.json": [],
            "business_dna_graph.json": [],
            "annual_report_documents.json": [],
            "supply_chain_discovery_summary.json": [],
        },
        "optional": [],
    },
    "release": {
        "required": {
            "index.html": [],
            "terminal_universe.json": [],
            "terminal_derivatives.json": [],
            "terminal_research.json": [],
            "terminal_global.json": [],
            "quant_dashboard_data.json": [],
            "quant_history.json": [],
            "supply_chain.html": [],
            "supply_chain_data.json": [],
            "business_dna_graph.json": [],
            "company_data_coverage.json": [],
            "investment_catalogue.json": [],
            "model_health_report.json": [],
            "integration_status.json": [],
            "ai_investment_intelligence.json": [],
        },
        "optional": [],
    },
}

def _json_check(path: Path) -> tuple[bool, str]:
    try:
        with path.open(encoding="utf-8") as handle:
            json.load(handle)
        return True, "valid JSON"
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return False, f"invalid JSON: {exc}"

def _csv_check(path: Path, required_columns: list[str]) -> tuple[bool, dict[str, Any], str]:
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            headers = reader.fieldnames or []
            missing = sorted(set(required_columns) - set(headers))
            if missing:
                return False, {"columns": headers, "missing_columns": missing, "rows": 0}, "required columns missing"
            rows = 0
            valid_dates = 0
            invalid_prices = 0
            symbols = set()
            first_date = last_date = None
            for row in reader:
                rows += 1
                symbol = (row.get("symbol") or "").strip()
                if symbol:
                    symbols.add(symbol)
                raw_date = (row.get("trading_date") or "").strip()
                if raw_date:
                    try:
                        parsed = datetime.fromisoformat(raw_date[:10])
                        value = parsed.date().isoformat()
                        valid_dates += 1
                        first_date = value if first_date is None or value < first_date else first_date
                        last_date = value if last_date is None or value > last_date else last_date
                    except ValueError:
                        pass
                if "close" in required_columns:
                    try:
                        close = float(row.get("close", ""))
                        high = float(row.get("high", ""))
                        low = float(row.get("low", ""))
                        if not all(math.isfinite(x) for x in (close, high, low)) or close <= 0 or high < low:
                            invalid_prices += 1
                    except (TypeError, ValueError):
                        invalid_prices += 1
            details = {"columns": headers, "rows": rows, "symbols": len(symbols),
                       "valid_date_rows": valid_dates, "first_date": first_date,
                       "last_date": last_date, "invalid_price_rows": invalid_prices}
            if rows == 0:
                return False, details, "CSV has a header but no data rows"
            if "trading_date" in required_columns and valid_dates == 0:
                return False, details, "no valid trading dates"
            if "close" in required_columns and invalid_prices == rows:
                return False, details, "all rows have invalid OHLC prices"
            return True, details, "CSV schema and content readable"
    except (OSError, UnicodeError, csv.Error) as exc:
        return False, {}, f"CSV read failed: {exc}"

def audit(stage: str, output_dir: str = "output") -> dict[str, Any]:
    if stage not in CONTRACTS:
        raise ValueError(f"Unknown stage: {stage}")
    root = Path(output_dir)
    contract = CONTRACTS[stage]
    checks: list[dict[str, Any]] = []
    errors: list[str] = []
    warnings: list[str] = []

    def inspect(name: str, columns: list[str], required: bool) -> None:
        path = root / name
        level = "required" if required else "optional"
        if not path.is_file() or path.stat().st_size == 0:
            message = "missing or empty"
            item = {"file": name, "level": level, "status": "FAIL" if required else "WARN",
                    "bytes": path.stat().st_size if path.exists() else 0, "message": message}
            (errors if required else warnings).append(f"{name}: {message}")
            checks.append(item)
            return
        if path.suffix.lower() == ".json":
            ok, message = _json_check(path)
            details = {}
        elif path.suffix.lower() == ".csv":
            ok, details, message = _csv_check(path, columns)
        else:
            ok, details, message = True, {}, "non-empty file"
        # A malformed optional source is a warning; a malformed required dataset is fatal.
        passed = ok or not required
        status = "PASS" if ok else ("FAIL" if required else "WARN")
        if not ok:
            (errors if required else warnings).append(f"{name}: {message}")
        checks.append({"file": name, "level": level, "status": status,
                       "bytes": path.stat().st_size, "message": message, **details})

    for name, columns in contract["required"].items():
        inspect(name, columns, True)
    for name in contract["optional"]:
        inspect(name, [], False)

    # Dataset-specific semantic checks: zero optional F&O/supply-chain rows are valid
    # if their status/provenance explicitly records source availability.
    if stage == "supply-chain" and (root / "business_dna_graph.json").is_file():
        try:
            graph = json.loads((root / "business_dna_graph.json").read_text(encoding="utf-8"))
            if graph.get("schema_version") != "1.0":
                errors.append("business_dna_graph.json: unsupported schema_version")
            node_ids = {node.get("id") for node in graph.get("nodes", []) if isinstance(node, dict)}
            for index, edge in enumerate(graph.get("edges", [])):
                if edge.get("from") not in node_ids or edge.get("to") not in node_ids:
                    errors.append(f"business_dna_graph.json: edge {index} references unknown node")
                if edge.get("verification_status") != "verified_disclosed":
                    errors.append(f"business_dna_graph.json: edge {index} is not verified_disclosed")
                if not str(edge.get("source_url", "")).startswith(("https://", "http://")):
                    errors.append(f"business_dna_graph.json: edge {index} has no source URL")
                if int(edge.get("source_page") or 0) < 1:
                    errors.append(f"business_dna_graph.json: edge {index} has no source page")
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            errors.append(f"business_dna_graph.json: semantic validation failed: {exc}")

    report = {
        "schema_version": "1.0",
        "stage": stage,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if not errors else "FAIL",
        "publishable_with_warnings": not errors,
        "required_errors": errors,
        "optional_warnings": warnings,
        "checks": checks,
        "policy": {
            "missing_optional_source": "WARN; continue and preserve unavailable status",
            "missing_or_corrupt_required_dataset": "FAIL this stage with a precise file-level reason",
            "empty_verified_supply_chain_edges": "valid; never fabricate relationships",
            "missing_financial_facts": "preserve null/unavailable; do not convert to zero",
            "no_strategy_pass": "valid research result; do not weaken OOS gates",
        },
    }
    root.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    target = root / f"dataset_quality_report_{stage}.json"
    target.write_text(serialized, encoding="utf-8")
    (root / "dataset_quality_report.json").write_text(serialized, encoding="utf-8")
    print(f"DATASET QUALITY [{stage}]: {report['status']}; "
          f"{len(checks)} files checked; {len(errors)} required errors; {len(warnings)} optional warnings")
    for issue in errors:
        print("ERROR:", issue)
    for issue in warnings:
        print("WARNING:", issue)
    return report

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=sorted(CONTRACTS), required=True)
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    return 0 if audit(args.stage, args.output_dir)["status"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
