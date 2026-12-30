#!/usr/bin/env python3
"""Run vendored, NSE-adapted decision and risk tools on existing project data.

No network access, broker connection, order placement or US-market provider.
Monte Carlo uses existing NSE daily closes and clearly disclosed assumptions.
"""
from __future__ import annotations
import argparse
import csv
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path

try:
    # Direct workflow execution: `python src/build_agentic_research.py` puts src/ on sys.path.
    from trade_decision_lab import committee_review
    from trade_risk_lab import monte_carlo_trade, position_size
except ModuleNotFoundError:
    # Package-style execution and test imports.
    from src.trade_decision_lab import committee_review
    from src.trade_risk_lab import monte_carlo_trade, position_size


def read_csv(path: Path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def read_json(path: Path, fallback):
    if not path.exists():
        return fallback
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fallback


def num(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def ratio_map(company):
    values = {}
    for item in (company or {}).get("key_ratios", {}).get("data", []):
        name = str(item.get("name", "")).strip().upper()
        value = num(item.get("company_value"))
        if name and value is not None:
            values[name] = value
    return values


def build(output_dir="output", simulations=10000, mc_limit=100,
          reference_capital=100000.0, risk_fraction=0.01):
    out = Path(output_dir)
    metrics = read_csv(out / "quantitative_stock_metrics.csv")
    fundamentals = read_json(out / "fundamentals_data.json", {})
    history = read_json(out / "quant_history.json", {})
    companies = fundamentals.get("companies", {}) if isinstance(fundamentals, dict) else {}
    closes = history.get("history_close", {}) if isinstance(history, dict) else {}
    dates = history.get("history_dates", []) if isinstance(history, dict) else []

    decisions = []
    for row in metrics:
        symbol = str(row.get("symbol") or "").strip().upper()
        if not symbol:
            continue
        ratios = ratio_map(companies.get(symbol, {}))
        evidence = {
            "quant_score_0_100": num(row.get("quant_score_0_100")),
            "return_6m_pct": num(row.get("return_6m_pct")),
            "pe": ratios.get("P/E"),
            "debt_equity": ratios.get("DEBT / EQUITY"),
            "max_drawdown_pct": num(row.get("max_drawdown_full_history_pct") or row.get("max_drawdown_200d_pct")),
        }
        review = committee_review(evidence)
        decisions.append({
            "symbol": symbol,
            "as_of": row.get("as_of") or row.get("trading_date") or (dates[-1] if dates else None),
            "close": num(row.get("close")),
            "quant_score_0_100": evidence["quant_score_0_100"],
            "return_6m_pct": evidence["return_6m_pct"],
            "sharpe_60d": num(row.get("sharpe_60d")),
            "max_drawdown_pct": evidence["max_drawdown_pct"],
            "rsi14": num(row.get("rsi14")),
            "pe_annual_eps": evidence["pe"],
            "debt_equity": evidence["debt_equity"],
            "committee": review,
            "financial_evidence_status": "mapped_annual_report_ratios" if ratios else "no_mapped_company_ratios",
        })

    ranked = sorted(
        (x for x in decisions if x.get("quant_score_0_100") is not None),
        key=lambda x: x["quant_score_0_100"], reverse=True
    )
    monte_carlo = []
    for item in ranked[:max(0, mc_limit)]:
        symbol = item["symbol"]
        prices = [num(x) for x in closes.get(symbol, [])]
        prices = [x for x in prices if x is not None and x > 0]
        if len(prices) < 31:
            continue
        returns = [prices[i] / prices[i-1] - 1 for i in range(1, len(prices))]
        recent = returns[-60:]
        if len(recent) < 20:
            continue
        daily_vol = statistics.stdev(recent)
        entry = prices[-1]
        # Scenario convention: 2 daily standard deviations to stop, 4 to target (2R).
        # These are transparent research assumptions, not fitted trade signals.
        stop_distance = entry * max(2.0 * daily_vol, 0.005)
        stop, target = entry - stop_distance, entry + 2.0 * stop_distance
        if stop <= 0:
            continue
        mc = monte_carlo_trade(
            returns, entry, stop, target,
            simulations=simulations, max_holding_sessions=20, seed=42
        )
        sizing = position_size(
            reference_capital, risk_fraction, entry, stop,
            cost_per_share=0.0, lot_size=1
        )
        monte_carlo.append({
            "symbol": symbol, "as_of": item.get("as_of"),
            "entry_reference": round(entry, 4),
            "stop_scenario": round(stop, 4),
            "target_scenario": round(target, 4),
            "daily_volatility_60d_pct": round(daily_vol * 100, 4),
            "monte_carlo": mc,
            "illustrative_position_size": sizing,
        })

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "available" if decisions else "awaiting_quantitative_data",
        "universe_decisions": len(decisions),
        "committee_results": {
            key: sum(1 for x in decisions if x["committee"]["committee_result"] == key)
            for key in ("POSITIVE_RESEARCH_CASE", "NEGATIVE_RESEARCH_CASE", "INCONCLUSIVE", "RISK_VETO")
        },
        "monte_carlo_symbols_run": len(monte_carlo),
        "monte_carlo_simulations_per_symbol": simulations,
        "monte_carlo_horizon_sessions": 20,
        "reference_capital_inr": reference_capital,
        "risk_fraction": risk_fraction,
        "scenario_methodology": "Existing NSE daily close history; 60-session sample volatility; stop distance 2 daily standard deviations (minimum 0.5%); target 2R; 20-session horizon; bootstrap with replacement.",
        "limitations": [
            "Historical bootstrap scenarios are not forecasts or investment recommendations.",
            "Daily close barriers do not model intraday high/low ordering or gap execution.",
            "Brokerage, STT, GST, stamp duty, slippage, liquidity and market impact are excluded.",
            "₹100,000 is an illustrative reference capital by default, not the user's account balance.",
            "Committee is a deterministic evidence rubric, not an LLM or independent human analysts.",
            "Only mapped annual-report ratios are included; missing inputs remain missing."
        ],
        "decisions": decisions,
        "monte_carlo": monte_carlo,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "agentic_research.json").write_text(
        json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")),
        encoding="utf-8"
    )
    with (out / "agentic_research_decisions.csv").open("w", newline="", encoding="utf-8") as f:
        fields = ["symbol", "as_of", "close", "quant_score_0_100", "return_6m_pct",
                  "sharpe_60d", "max_drawdown_pct", "rsi14", "pe_annual_eps",
                  "debt_equity", "committee_result", "missing_fields"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for item in decisions:
            writer.writerow({
                **{k: item.get(k) for k in fields[:10]},
                "committee_result": item["committee"]["committee_result"],
                "missing_fields": "|".join(item["committee"]["missing_fields"]),
            })
    print(
        "NSE AGENTIC RESEARCH:",
        f"decisions={len(decisions)}",
        f"MC symbols={len(monte_carlo)}",
        f"paths={simulations} per symbol",
        f"capital_reference=INR {reference_capital:,.0f}",
    )
    return payload


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--simulations", type=int, default=10000)
    parser.add_argument("--mc-limit", type=int, default=100)
    parser.add_argument("--reference-capital", type=float, default=100000.0)
    parser.add_argument("--risk-fraction", type=float, default=0.01)
    args = parser.parse_args()
    build(args.output_dir, args.simulations, args.mc_limit,
          args.reference_capital, args.risk_fraction)


if __name__ == "__main__":
    main()
