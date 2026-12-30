"""NSE EOD trade-risk primitives.

These functions are research aids, not execution instructions. Monte Carlo paths
bootstrap historical daily close-to-close returns and therefore estimate
close-based barrier outcomes; they do not model intraday order sequencing.
"""
from __future__ import annotations

import math
import random
from collections import Counter
from typing import Iterable


def monte_carlo_trade(
    daily_returns: Iterable[float],
    entry_price: float,
    stop_price: float,
    target_price: float,
    *,
    simulations: int = 10_000,
    max_holding_sessions: int = 20,
    seed: int = 42,
) -> dict:
    """Bootstrap daily returns and estimate target/stop/expiry frequencies."""
    returns = [float(value) for value in daily_returns if math.isfinite(float(value))]
    if len(returns) < 20:
        raise ValueError("At least 20 valid daily returns are required.")
    if entry_price <= 0 or stop_price <= 0 or target_price <= 0:
        raise ValueError("Prices must be positive.")
    if not stop_price < entry_price < target_price:
        raise ValueError("Long-trade levels must satisfy stop < entry < target.")
    if simulations < 1 or max_holding_sessions < 1:
        raise ValueError("Simulation count and holding period must be positive.")

    rng = random.Random(seed)
    outcomes = Counter()
    terminal_returns = []
    for _ in range(simulations):
        price = entry_price
        outcome = "expiry"
        for _session in range(max_holding_sessions):
            price *= max(0.0, 1.0 + rng.choice(returns))
            if price <= stop_price:
                outcome = "stop"
                break
            if price >= target_price:
                outcome = "target"
                break
        outcomes[outcome] += 1
        terminal_returns.append((price / entry_price) - 1.0)

    return {
        "method": "historical_daily_return_bootstrap_close_barriers",
        "simulations": simulations,
        "max_holding_sessions": max_holding_sessions,
        "seed": seed,
        "target_probability": outcomes["target"] / simulations,
        "stop_probability": outcomes["stop"] / simulations,
        "expiry_probability": outcomes["expiry"] / simulations,
        "mean_terminal_return": sum(terminal_returns) / simulations,
        "outcomes": dict(outcomes),
        "limitations": [
            "EOD close-based barriers; intraday high/low ordering is not modelled",
            "bootstrap assumes sampled daily returns are exchangeable",
            "excludes gaps, slippage, taxes, liquidity and market impact",
            "historical outcomes do not predict future returns",
        ],
    }


def position_size(
    capital: float,
    risk_fraction: float,
    entry_price: float,
    stop_price: float,
    *,
    cost_per_share: float = 0.0,
    lot_size: int = 1,
) -> dict:
    """Return whole-share/whole-lot quantity within a defined loss budget."""
    values = (capital, risk_fraction, entry_price, stop_price, cost_per_share)
    if any(not math.isfinite(float(v)) for v in values):
        raise ValueError("Inputs must be finite.")
    if capital <= 0 or not 0 < risk_fraction <= 1:
        raise ValueError("Capital must be positive and risk fraction in (0, 1].")
    if entry_price <= stop_price or stop_price <= 0:
        raise ValueError("For a long trade, entry must exceed a positive stop.")
    if cost_per_share < 0 or lot_size < 1:
        raise ValueError("Costs cannot be negative and lot size must be positive.")

    risk_budget = capital * risk_fraction
    risk_per_share = (entry_price - stop_price) + cost_per_share
    raw_shares = math.floor(risk_budget / risk_per_share)
    shares = (raw_shares // lot_size) * lot_size
    return {
        "risk_budget": round(risk_budget, 2),
        "risk_per_share": round(risk_per_share, 4),
        "quantity": shares,
        "estimated_max_loss": round(shares * risk_per_share, 2),
        "position_value": round(shares * entry_price, 2),
        "lot_size": lot_size,
        "fits_risk_budget": shares * risk_per_share <= risk_budget,
    }
