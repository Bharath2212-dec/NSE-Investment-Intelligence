#!/usr/bin/env python3
"""NSE decision and risk lab: deterministic, auditable primitives.

Research-only. No broker adapters, order placement, crypto venues or live credentials.
"""
from __future__ import annotations
import argparse
import csv
import json
import math
import random
from pathlib import Path
from typing import Iterable

DEFAULT_POLICY = {
    "max_risk_per_trade_pct": 1.0,
    "max_portfolio_open_risk_pct": 5.0,
    "max_portfolio_drawdown_pct": 10.0,
    "max_single_position_exposure_pct": 20.0,
    "require_stop_before_sizing": True,
    "require_out_of_sample_validation": True,
    "require_paper_trading_before_live": True,
    "live_execution_enabled": False,
}

def _finite_positive(value, name):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite positive number")
    return value

def position_size(equity: float, entry: float, stop: float, risk_pct: float = 1.0,
                  lot_size: int = 1, cost_per_share: float = 0.0,
                  max_exposure_pct: float = 20.0) -> dict:
    """Whole-share/whole-lot sizing from a fixed rupee risk budget."""
    equity = _finite_positive(equity, "equity")
    entry = _finite_positive(entry, "entry")
    stop = _finite_positive(stop, "stop")
    if entry == stop:
        raise ValueError("entry and stop must differ")
    if not 0 < float(risk_pct) <= 100:
        raise ValueError("risk_pct must be in (0, 100]")
    if not isinstance(lot_size, int) or lot_size < 1:
        raise ValueError("lot_size must be a positive integer")
    if cost_per_share < 0 or not math.isfinite(float(cost_per_share)):
        raise ValueError("cost_per_share must be finite and non-negative")
    if not 0 < float(max_exposure_pct) <= 100:
        raise ValueError("max_exposure_pct must be in (0, 100]")
    risk_budget = equity * float(risk_pct) / 100.0
    per_unit_risk = abs(entry - stop) + float(cost_per_share)
    risk_limited_units = math.floor(risk_budget / per_unit_risk)
    exposure_limited_units = math.floor(equity * float(max_exposure_pct) / 100.0 / entry)
    raw_units = max(0, min(risk_limited_units, exposure_limited_units))
    units = (raw_units // lot_size) * lot_size
    actual_risk = units * per_unit_risk
    return {
        "quantity": units, "lot_size": lot_size,
        "lots": units // lot_size,
        "entry_value": round(units * entry, 2),
        "risk_budget": round(risk_budget, 2),
        "estimated_stop_loss": round(actual_risk, 2),
        "risk_pct_of_equity": round(actual_risk / equity * 100, 4),
        "binding_limit": "risk" if risk_limited_units <= exposure_limited_units else "exposure",
        "status": "within_limits" if units else "no_trade_size_within_limits",
    }

def monte_carlo_trade(close_prices: Iterable[float], entry: float, target: float, stop: float,
                      side: str = "long", simulations: int = 10000, horizon: int = 20,
                      seed: int = 42) -> dict:
    """Bootstrap historical daily log returns; first barrier touched wins."""
    prices = [_finite_positive(x, "close price") for x in close_prices]
    if len(prices) < 31:
        raise ValueError("at least 31 valid daily closes are required")
    entry = _finite_positive(entry, "entry")
    target = _finite_positive(target, "target")
    stop = _finite_positive(stop, "stop")
    if side not in ("long", "short"):
        raise ValueError("side must be long or short")
    if side == "long" and not stop < entry < target:
        raise ValueError("long trade requires stop < entry < target")
    if side == "short" and not target < entry < stop:
        raise ValueError("short trade requires target < entry < stop")
    if not 100 <= simulations <= 100000:
        raise ValueError("simulations must be between 100 and 100000")
    if not 1 <= horizon <= 252:
        raise ValueError("horizon must be between 1 and 252 sessions")
    returns = [math.log(prices[i] / prices[i-1]) for i in range(1, len(prices))]
    if not all(math.isfinite(x) for x in returns):
        raise ValueError("returns contain non-finite values")
    rng = random.Random(seed)
    target_hits = stop_hits = expiry = 0
    terminal = []
    for _ in range(simulations):
        price = entry
        outcome = "expiry"
        for _day in range(horizon):
            price *= math.exp(rng.choice(returns))
            if side == "long":
                if price <= stop:
                    outcome = "stop"; break
                if price >= target:
                    outcome = "target"; break
            else:
                if price >= stop:
                    outcome = "stop"; break
                if price <= target:
                    outcome = "target"; break
        if outcome == "target": target_hits += 1
        elif outcome == "stop": stop_hits += 1
        else: expiry += 1
        terminal.append(price)
    return {
        "simulations": simulations, "horizon_sessions": horizon, "side": side,
        "target_hits": target_hits, "stop_hits": stop_hits, "expiry_without_touch": expiry,
        "target_hit_probability_pct": round(target_hits / simulations * 100, 2),
        "stop_hit_probability_pct": round(stop_hits / simulations * 100, 2),
        "expiry_probability_pct": round(expiry / simulations * 100, 2),
        "terminal_price_median": round(sorted(terminal)[len(terminal)//2], 4),
        "method": "Historical daily log-return bootstrap with replacement; not a forecast or guarantee.",
        "limitations": ["Assumes sampled daily returns are representative and independent.",
                        "Does not model gaps, liquidity, market impact, circuit limits or changing regimes.",
                        "Probabilities are conditional on the supplied history and chosen barriers."],
    }

def committee_review(evidence: dict, policy: dict | None = None) -> dict:
    """Independent rule-based viewpoints; missing evidence stays missing."""
    policy = {**DEFAULT_POLICY, **(policy or {})}
    bull, bear, value, quant, risk = [], [], [], [], []
    def num(key):
        try:
            x = float(evidence[key])
            return x if math.isfinite(x) else None
        except (KeyError, TypeError, ValueError):
            return None
    score, ret, pe, de, dd = (num(k) for k in
        ("quant_score_0_100", "return_6m_pct", "pe", "debt_equity", "max_drawdown_pct"))
    if score is not None:
        (quant if score >= 60 else bear).append(f"Quant score: {score:.1f}/100")
    if ret is not None:
        (bull if ret > 0 else bear).append(f"Six-month return: {ret:.2f}%")
    if pe is not None:
        (value if 0 < pe <= 25 else bear).append(f"P/E: {pe:.2f} (absolute screen only; compare sector and growth)")
    if de is not None:
        (value if de <= 1 else risk).append(f"Debt/equity: {de:.2f}")
    if dd is not None:
        if dd <= -float(policy["max_portfolio_drawdown_pct"]):
            risk.append(f"Drawdown {dd:.2f}% breaches configured drawdown threshold")
    missing = [k for k in ("quant_score_0_100", "return_6m_pct", "pe", "debt_equity", "max_drawdown_pct") if num(k) is None]
    if missing:
        risk.append("Missing evidence: " + ", ".join(missing))
    veto = any("breaches configured" in x for x in risk)
    bull_score = len(bull) + len(quant) + len(value)
    bear_score = len(bear) + len(risk)
    decision = "RISK_VETO" if veto else ("POSITIVE_RESEARCH_CASE" if bull_score >= bear_score + 2 and not missing else "NEGATIVE_RESEARCH_CASE" if bear_score >= bull_score + 2 else "INCONCLUSIVE")
    return {
        "agents": {
            "bull_researcher": {"findings": bull},
            "bear_researcher": {"findings": bear},
            "value_analyst": {"findings": value},
            "quant_analyst": {"findings": quant},
            "risk_manager": {"findings": risk, "veto": veto},
        },
        "missing_fields": missing,
        "committee_result": decision,
        "judge": "Deterministic evidence rubric; no LLM-generated facts.",
        "disclaimer": "Research workflow output, not an investment recommendation. Validate every source and assumption.",
    }

def build_manifest(output_dir: str = "output") -> dict:
    out = Path(output_dir)
    metrics = out / "quantitative_stock_metrics.csv"
    rows = 0
    if metrics.exists():
        with metrics.open(newline="", encoding="utf-8-sig") as handle:
            rows = sum(1 for _ in csv.DictReader(handle))
    return {
        "status": "ready" if rows else "awaiting_quantitative_data",
        "universe_metric_rows": rows,
        "desks": {
            "research": {"status": "connected", "inputs": ["NSE EOD history", "NSE annual-report facts", "existing quant metrics", "source-linked filings/news when available"]},
            "investment_committee": {"status": "framework_ready", "agents": ["bull_researcher", "bear_researcher", "value_analyst", "quant_analyst", "risk_manager", "independent_judge"]},
            "decision_risk": {"status": "framework_ready", "tools": ["10,000-path Monte Carlo", "risk-budget position sizing", "portfolio risk policy", "risk veto"]},
            "execution": {"status": "paper_backtest_only", "live_orders_enabled": False, "crypto_venues_enabled": False},
        },
        "risk_policy": DEFAULT_POLICY,
        "guardrails": ["No live order placement", "No crypto execution", "No invented news or filings",
                       "No future data in backtests", "Record data timestamp and source for each decision"],
        "note": "A ready framework does not imply every optional source is populated or every agent has passed validation.",
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
    payload = build_manifest(args.output_dir)
    (out / "trade_decision_lab.json").write_text(json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8")

if __name__ == "__main__":
    main()
