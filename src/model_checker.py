#!/usr/bin/env python3
"""Production model health checker. Distinguishes broken artifacts from unavailable data.

This checker never upgrades an empty/unavailable source to PASS. It validates
technical, derivatives, fundamentals, valuation, peer, DCF and supply-chain
outputs and writes a machine-readable report for the dashboard and CI.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path


def read_json(path: Path, default=None):
    if not path.exists() or path.stat().st_size == 0:
        return default
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def read_csv(path: Path):
    if not path.exists() or path.stat().st_size == 0:
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def finite(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def model(status, detail, **metrics):
    return {"status": status, "detail": detail, **metrics}


def check(output_dir="output", minimum_history_sessions=1250):
    out = Path(output_dir)
    report = {"generated_utc": __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc).isoformat(), "models": {}}
    models = report["models"]

    quant = read_json(out / "quant_dashboard_data.json", {})
    qstocks = quant.get("stocks", []) if isinstance(quant, dict) else []
    qmetrics = read_csv(out / "quantitative_stock_metrics.csv")
    scores_ok = sum(1 for row in qmetrics if finite(row.get("quant_score_0_100"))
                    and 0 <= float(row["quant_score_0_100"]) <= 100)
    signals_ok = sum(1 for row in qmetrics if row.get("signal") in {"BUY", "HOLD", "SELL"})
    if not qmetrics or not qstocks:
        models["technical_quant"] = model("FAIL", "Quantitative stock output missing or empty",
                                           rows=len(qmetrics), dashboard_stocks=len(qstocks))
    elif scores_ok != len(qmetrics) or signals_ok != len(qmetrics):
        models["technical_quant"] = model("FAIL", "Invalid score or signal rows",
                                           rows=len(qmetrics), valid_scores=scores_ok,
                                           valid_signals=signals_ok)
    else:
        models["technical_quant"] = model("PASS", "Scores and screening labels structurally valid",
                                           rows=len(qmetrics), valid_scores=scores_ok,
                                           valid_signals=signals_ok)

    history = read_json(out / "quant_history.json", {})
    dates = history.get("history_dates", []) if isinstance(history, dict) else []
    if not dates:
        models["five_year_history"] = model("FAIL", "Historical date axis missing", sessions=0)
    elif len(dates) < minimum_history_sessions:
        models["five_year_history"] = model("WARN", "History is shorter than requested five-year coverage",
                                             sessions=len(dates), target_sessions=minimum_history_sessions)
    else:
        models["five_year_history"] = model("PASS", "Requested trading-session coverage reached",
                                             sessions=len(dates), target_sessions=minimum_history_sessions)

    futures = read_csv(out / "fo_futures_scan.csv")
    options = read_csv(out / "fo_option_chain_eod.csv")
    oi = read_csv(out / "fo_option_oi_by_strike.csv")
    fo_status = read_csv(out / "fo_data_status.csv")
    if not fo_status:
        models["derivatives_data"] = model("FAIL", "F&O source status missing",
                                            futures=len(futures), options=len(options), oi_rows=len(oi))
    else:
        source_states = " ".join(str(v) for row in fo_status for v in row.values()).lower()
        unavailable = any(word in source_states for word in ("unavailable", "failed", "blocked", "not available"))
        if unavailable:
            models["derivatives_data"] = model("WARN", "At least one F&O source is explicitly unavailable; not counted as complete",
                                                futures=len(futures), options=len(options), oi_rows=len(oi))
        elif not futures and not options:
            models["derivatives_data"] = model("WARN", "F&O status exists but no contracts were produced",
                                                futures=0, options=0, oi_rows=len(oi))
        else:
            models["derivatives_data"] = model("PASS", "F&O artifacts and source status present",
                                                futures=len(futures), options=len(options), oi_rows=len(oi))

    fundamentals = read_json(out / "fundamentals_data.json", {})
    companies = fundamentals.get("companies", {}) if isinstance(fundamentals, dict) else {}
    facts_status = read_json(out / "global_financials_status.json", {})
    fact_count = facts_status.get("records", 0) if isinstance(facts_status, dict) else 0

    # The platform also imports an attributed CC BY annual-report dataset. It
    # is a real financial source, but it is not the same as official NSE XBRL
    # and does not carry original PDF/page citations. Report it as partial
    # coverage instead of incorrectly claiming that no financials exist.
    annual_reports = read_json(out / "annual_report_financials.json", {})
    annual_companies = annual_reports.get("companies", {}) if isinstance(annual_reports, dict) else {}
    annual_status = read_json(out / "annual_report_financials_status.json", {})
    annual_records = sum(
        len(basis.get("records", []))
        for company in annual_companies.values() if isinstance(company, dict)
        for basis in (company.get("bases", {}) or {}).values() if isinstance(basis, dict)
    ) if isinstance(annual_companies, dict) else 0
    annual_imported = len(annual_companies) if isinstance(annual_companies, dict) else 0

    if not isinstance(companies, dict):
        models["fundamentals"] = model("FAIL", "Fundamentals company map has invalid schema")
    elif fact_count:
        models["fundamentals"] = model("PASS", "Official filing-linked financial facts and calculations are present",
                                        companies=len(companies), source_facts=fact_count,
                                        annual_report_companies=annual_imported,
                                        annual_report_records=annual_records)
    elif annual_imported and annual_records:
        models["fundamentals"] = model("WARN", "Secondary annual-report financials are available; official NSE XBRL facts and page-level source citations remain incomplete",
                                        companies=len(companies), source_facts=0,
                                        annual_report_companies=annual_imported,
                                        annual_report_records=annual_records,
                                        annual_report_status=annual_status.get("status", "unknown"))
    else:
        models["fundamentals"] = model("WARN", "No usable filing-linked or annual-report financial facts are available",
                                        companies=len(companies), source_facts=fact_count,
                                        annual_report_companies=annual_imported,
                                        annual_report_records=annual_records,
                                        upstream_status=facts_status.get("status", "missing"))

    price_multiples = {"P/E", "EV/EBITDA", "P/B", "P/S"}
    populated_multiples = 0
    checked_companies = 0
    for company in companies.values():
        ratios = company.get("key_ratios", {}).get("data", []) if isinstance(company, dict) else []
        ratio_map = {str(item.get("name", "")).upper(): item for item in ratios}
        checked_companies += 1
        for name in price_multiples:
            item = ratio_map.get(name.upper(), {})
            if item.get("company_value") is not None and finite(item.get("company_value")):
                populated_multiples += 1
    if checked_companies == 0 or populated_multiples == 0:
        models["market_valuation"] = model("WARN", "No verified market multiples are populated; no synthetic values are substituted",
                                             companies=checked_companies, populated_multiples=populated_multiples)
    else:
        models["market_valuation"] = model("PASS", "At least some company market multiples are populated",
                                             companies=checked_companies, populated_multiples=populated_multiples)

    # Peer statistics require populated ratios for at least two real companies.
    peer_values = {}
    for company in companies.values():
        ratios = company.get("key_ratios", {}).get("data", []) if isinstance(company, dict) else []
        for item in ratios:
            value = item.get("company_value")
            if value is not None and finite(value):
                peer_values.setdefault(str(item.get("name", "")).upper(), set()).add(value)
    peer_ready = sum(1 for values in peer_values.values() if len(values) >= 2)
    models["peer_benchmarks"] = model("PASS" if peer_ready else "WARN",
        "Peer metric coverage is available" if peer_ready else "Fewer than two companies have comparable reported ratios",
        comparable_metrics=peer_ready)

    models["dcf_intrinsic_value"] = model("WARN", "DCF model output is not present; intrinsic value and margin of safety are not calculated",
                                           output_present=(out / "dcf_valuation_data.json").exists())

    supply = read_json(out / "supply_chain_data.json", {})
    relationships = supply.get("relationships", []) if isinstance(supply, dict) else []
    candidates = supply.get("candidates", []) if isinstance(supply, dict) else []
    sources = supply.get("sources", []) if isinstance(supply, dict) else []
    if not isinstance(relationships, list) or not isinstance(candidates, list):
        models["supply_chain"] = model("FAIL", "Supply-chain output schema invalid")
    elif not relationships and not candidates:
        models["supply_chain"] = model("WARN", "No named relationships or extracted candidates are available",
                                        verified_relationships=0, candidates=0, sources=len(sources))
    else:
        evidence_rows = [r for r in relationships if r.get("source_url")]
        models["supply_chain"] = model("PASS" if len(evidence_rows) == len(relationships) else "WARN",
            "Verified relationships checked for source links; candidates remain unverified",
            verified_relationships=len(relationships), linked_relationships=len(evidence_rows),
            candidates=len(candidates), sources=len(sources))

    report["summary"] = {
        "pass": sum(1 for item in models.values() if item["status"] == "PASS"),
        "warn": sum(1 for item in models.values() if item["status"] == "WARN"),
        "fail": sum(1 for item in models.values() if item["status"] == "FAIL"),
        "overall": "FAIL" if any(item["status"] == "FAIL" for item in models.values())
                   else "WARN" if any(item["status"] == "WARN" for item in models.values()) else "PASS",
        "note": "WARN means a model or data source is unavailable or under-covered; it is never treated as successful completion."
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "model_health_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    for name, result in models.items():
        print(f'{result["status"]:4} {name}: {result["detail"]}')
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--minimum-history-sessions", type=int, default=1250)
    args = parser.parse_args()
    result = check(args.output_dir, args.minimum_history_sessions)
    raise SystemExit(1 if result["summary"]["fail"] else 0)
