#!/usr/bin/env python3
"""Auditable valuation, peer-median and DCF calculation primitives.

These functions calculate only from explicit, validated inputs. They do not
fetch prices, forecast cash flows, assign sectors or invent missing financials.
"""
from __future__ import annotations

import math
from statistics import median
from typing import Any, Iterable


def _number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _multiple(name: str, numerator: Any, denominator: Any, formula: str,
              denominator_label: str) -> dict[str, Any]:
    top, bottom = _number(numerator), _number(denominator)
    missing = []
    if top is None:
        missing.append("numerator")
    if bottom is None:
        missing.append(denominator_label)
    if bottom is not None and bottom <= 0:
        return {"name": name, "value": None, "status": "NOT_MEANINGFUL",
                "formula": formula, "missing_inputs": [],
                "reason": f"{denominator_label} must be positive."}
    if missing:
        return {"name": name, "value": None, "status": "MISSING_INPUTS",
                "formula": formula, "missing_inputs": missing}
    return {"name": name, "value": round(top / bottom, 4),
            "status": "CALCULATED", "formula": formula, "missing_inputs": []}


def calculate_multiples(*, share_price: Any = None, eps: Any = None,
                        book_value_per_share: Any = None,
                        sales_per_share: Any = None,
                        enterprise_value: Any = None,
                        ebitda: Any = None) -> dict[str, dict[str, Any]]:
    """Return P/E, P/B, P/S and EV/EBITDA only where denominators are valid."""
    price = _number(share_price)
    ev = _number(enterprise_value)
    return {
        "P/E": _multiple("P/E", price, eps, "Share price / diluted EPS", "EPS"),
        "P/B": _multiple("P/B", price, book_value_per_share,
                         "Share price / book value per share", "book value per share"),
        "P/S": _multiple("P/S", price, sales_per_share,
                         "Share price / sales per share", "sales per share"),
        "EV/EBITDA": _multiple("EV/EBITDA", ev, ebitda,
                               "Enterprise value / EBITDA", "EBITDA"),
    }


def calculate_peer_median(*, company_symbol: str, sector: str, industry: str,
                           fiscal_period: str, metric: str,
                           companies: Iterable[dict[str, Any]],
                           minimum_peers: int = 3) -> dict[str, Any]:
    """Calculate a median only for verified, same-industry, same-period peers."""
    key = lambda value: str(value or "").strip().casefold()
    if not all(key(x) for x in (sector, industry, fiscal_period, metric)):
        return {"status": "CLASSIFICATION_OR_PERIOD_MISSING", "median": None,
                "peer_count": 0, "peer_symbols": []}
    matched = []
    for row in companies:
        symbol = str(row.get("symbol") or "").strip()
        if not symbol or key(symbol) == key(company_symbol):
            continue
        if row.get("classification_verified") is not True:
            continue
        if key(row.get("sector")) != key(sector) or key(row.get("industry")) != key(industry):
            continue
        if key(row.get("fiscal_period")) != key(fiscal_period):
            continue
        value = _number(row.get(metric))
        if value is not None:
            matched.append((symbol, value))
    matched.sort(key=lambda item: item[0])
    if len(matched) < minimum_peers:
        return {"status": "INSUFFICIENT_COMPARABLE_PEERS", "median": None,
                "peer_count": len(matched), "minimum_peers": minimum_peers,
                "peer_symbols": [symbol for symbol, _ in matched]}
    return {"status": "CALCULATED", "median": round(median(v for _, v in matched), 4),
            "peer_count": len(matched), "minimum_peers": minimum_peers,
            "peer_symbols": [symbol for symbol, _ in matched],
            "sector": sector, "industry": industry, "fiscal_period": fiscal_period,
            "metric": metric}


def calculate_dcf(*, current_fcf: Any, growth_rates: Iterable[Any],
                  wacc: Any, terminal_growth: Any, net_debt: Any,
                  shares_outstanding: Any, market_price: Any = None) -> dict[str, Any]:
    """Calculate a user-input DCF; all rates are decimals (10% = 0.10).

    Forecast growth, discount rate, terminal growth, net debt, shares and current
    FCF must be supplied. No default forecast assumptions are inserted.
    """
    fcf = _number(current_fcf)
    discount_rate = _number(wacc)
    terminal = _number(terminal_growth)
    debt = _number(net_debt)
    shares = _number(shares_outstanding)
    price = _number(market_price)
    try:
        growth = [_number(x) for x in growth_rates]
    except TypeError:
        growth = None
    missing = []
    for label, value in (("current_fcf", fcf), ("wacc", discount_rate),
                         ("terminal_growth", terminal), ("net_debt", debt),
                         ("shares_outstanding", shares)):
        if value is None:
            missing.append(label)
    if growth is None or not growth:
        missing.append("growth_rates")
    elif any(x is None for x in growth):
        missing.append("valid_growth_rates")
    if missing:
        return {"status": "MISSING_INPUTS", "missing_inputs": missing}
    assert fcf is not None and discount_rate is not None and terminal is not None
    assert debt is not None and shares is not None and growth is not None
    if shares <= 0:
        return {"status": "INVALID_INPUTS", "reason": "shares_outstanding must be positive."}
    if discount_rate <= terminal:
        return {"status": "INVALID_INPUTS",
                "reason": "WACC must be greater than terminal growth."}
    if discount_rate <= -1 or terminal <= -1 or any(x <= -1 for x in growth if x is not None):
        return {"status": "INVALID_INPUTS", "reason": "Growth and discount rates must exceed -100%."}
    forecast_fcf = []
    value = fcf
    pv_sum = 0.0
    for year, rate in enumerate(growth, start=1):
        assert rate is not None
        value *= 1 + rate
        forecast_fcf.append(value)
        pv_sum += value / ((1 + discount_rate) ** year)
    terminal_value = forecast_fcf[-1] * (1 + terminal) / (discount_rate - terminal)
    terminal_pv = terminal_value / ((1 + discount_rate) ** len(growth))
    enterprise_value_result = pv_sum + terminal_pv
    equity_value = enterprise_value_result - debt
    fair_value_per_share = equity_value / shares
    result = {
        "status": "CALCULATED", "forecast_years": len(growth),
        "forecast_fcf": [round(x, 4) for x in forecast_fcf],
        "pv_explicit_forecast": round(pv_sum, 4),
        "terminal_value": round(terminal_value, 4),
        "pv_terminal_value": round(terminal_pv, 4),
        "enterprise_value": round(enterprise_value_result, 4),
        "net_debt": debt, "equity_value": round(equity_value, 4),
        "shares_outstanding": shares,
        "intrinsic_value_per_share": round(fair_value_per_share, 4),
        "wacc": discount_rate, "terminal_growth": terminal,
        "growth_rates": growth,
        "market_price": price,
        "margin_of_safety_pct": (round((fair_value_per_share / price - 1) * 100, 4)
                                 if price is not None and price > 0 else None),
    }
    return result


def calculate_graham_number(*, eps: Any, book_value_per_share: Any) -> dict[str, Any]:
    """Calculate Graham Number: sqrt(22.5 × positive EPS × positive BVPS).

    This is a conservative asset-and-earnings screen, not a full intrinsic
    value model. Negative or missing inputs are never coerced to zero.
    """
    earnings, book = _number(eps), _number(book_value_per_share)
    missing = [name for name, value in (("eps", earnings), ("book_value_per_share", book))
               if value is None]
    if missing:
        return {"status": "MISSING_INPUTS", "missing_inputs": missing,
                "formula": "sqrt(22.5 × EPS × book value per share)",
                "intrinsic_value_per_share": None}
    if earnings <= 0 or book <= 0:
        return {"status": "NOT_MEANINGFUL", "missing_inputs": [],
                "reason": "Graham Number requires positive EPS and positive book value per share.",
                "formula": "sqrt(22.5 × EPS × book value per share)",
                "intrinsic_value_per_share": None}
    value = math.sqrt(22.5 * earnings * book)
    return {"status": "CALCULATED", "formula": "sqrt(22.5 × EPS × book value per share)",
            "eps": earnings, "book_value_per_share": book,
            "intrinsic_value_per_share": round(value, 4)}


def calculate_graham_formula(*, eps: Any, expected_growth_pct: Any,
                             aaa_bond_yield_pct: Any,
                             market_price: Any = None) -> dict[str, Any]:
    """Calculate Graham's revised intrinsic-value formula.

    V = EPS × (8.5 + 2g) × 4.4 / Y, where g and Y are percentages
    (e.g. 8 for 8%, not 0.08). The 4.4 constant is Graham's historical
    reference AAA bond yield. Supply a dated, sourced current AAA yield;
    never silently substitute 4.4 for the live yield.
    """
    earnings = _number(eps)
    growth = _number(expected_growth_pct)
    bond_yield = _number(aaa_bond_yield_pct)
    price = _number(market_price)
    missing = [name for name, value in (("eps", earnings),
               ("expected_growth_pct", growth), ("aaa_bond_yield_pct", bond_yield))
               if value is None]
    if missing:
        return {"status": "MISSING_INPUTS", "missing_inputs": missing,
                "formula": "EPS × (8.5 + 2g) × 4.4 / Y",
                "intrinsic_value_per_share": None}
    if earnings <= 0 or growth < 0 or bond_yield <= 0:
        return {"status": "NOT_MEANINGFUL", "missing_inputs": [],
                "reason": "EPS and AAA bond yield must be positive; expected growth cannot be negative.",
                "formula": "EPS × (8.5 + 2g) × 4.4 / Y",
                "intrinsic_value_per_share": None}
    value = earnings * (8.5 + 2 * growth) * 4.4 / bond_yield
    return {"status": "CALCULATED", "formula": "EPS × (8.5 + 2g) × 4.4 / Y",
            "eps": earnings, "expected_growth_pct": growth,
            "aaa_bond_yield_pct": bond_yield,
            "intrinsic_value_per_share": round(value, 4),
            "market_price": price,
            "margin_of_safety_pct": (round((value / price - 1) * 100, 4)
                                     if price is not None and price > 0 else None),
            "assumption_note": "Growth is an explicit analyst input; AAA yield must be dated and sourced. Graham's formula is a screening estimate, not a guaranteed fair value."}
