#!/usr/bin/env python3
"""Adaptive NSE market-regime classifier and factor-weight policy.

Uses only the repository's NSE EQ EOD OHLCV archive. Regimes are descriptive
risk states, not predictions. Thresholds and weights are explicit and tested.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

FACTOR_WEIGHTS = {
    "BULL": {"momentum": 0.34, "trend": 0.26, "risk": 0.12, "liquidity": 0.14, "stability": 0.14},
    "BEAR": {"momentum": 0.12, "trend": 0.12, "risk": 0.32, "liquidity": 0.14, "stability": 0.30},
    "SIDEWAYS": {"momentum": 0.14, "trend": 0.10, "risk": 0.25, "liquidity": 0.16, "stability": 0.35},
    "HIGH_VOLATILITY": {"momentum": 0.10, "trend": 0.10, "risk": 0.34, "liquidity": 0.16, "stability": 0.30},
    "TRANSITION": {"momentum": 0.20, "trend": 0.20, "risk": 0.22, "liquidity": 0.16, "stability": 0.22},
}


def classify_regime(return_20d, breadth, volatility_20d, trend_up,
                    volatility_threshold=25.0):
    """Classify a market state from observable breadth, trend and realised risk."""
    values = (return_20d, breadth, volatility_20d)
    if any(v is None or not np.isfinite(float(v)) for v in values) or trend_up is None:
        return "TRANSITION"
    if float(volatility_20d) >= volatility_threshold:
        return "HIGH_VOLATILITY"
    if bool(trend_up) and float(return_20d) > 0 and float(breadth) >= 0.55:
        return "BULL"
    if not bool(trend_up) and float(return_20d) < 0 and float(breadth) <= 0.45:
        return "BEAR"
    if abs(float(return_20d)) <= 3.0 and 0.40 <= float(breadth) <= 0.60:
        return "SIDEWAYS"
    return "TRANSITION"


def build_regime_frame(equities: pd.DataFrame) -> pd.DataFrame:
    required = {"trading_date", "symbol", "series", "close"}
    missing = required - set(equities.columns)
    if missing:
        raise ValueError("Missing required NSE EOD columns: " + ", ".join(sorted(missing)))
    df = equities.loc[equities["series"].astype(str).str.upper().eq("EQ")].copy()
    df["trading_date"] = pd.to_datetime(df["trading_date"], errors="coerce")
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df = df.dropna(subset=["trading_date", "symbol", "close"])
    df = df[df["close"] > 0].sort_values(["symbol", "trading_date"])
    df = df.drop_duplicates(["symbol", "trading_date"], keep="last")
    if df.empty:
        raise ValueError("No valid NSE EQ price observations.")
    prices = df.pivot(index="trading_date", columns="symbol", values="close").sort_index()
    returns = prices.pct_change()
    market_return = returns.mean(axis=1, skipna=True)
    breadth = (returns > 0).sum(axis=1) / returns.notna().sum(axis=1).replace(0, np.nan)
    proxy = (1 + market_return.fillna(0)).cumprod()
    ret20 = proxy.pct_change(20) * 100
    vol20 = market_return.rolling(20, min_periods=15).std() * np.sqrt(252) * 100
    sma20, sma60 = proxy.rolling(20, min_periods=15).mean(), proxy.rolling(60, min_periods=40).mean()
    trend_up = sma20 > sma60
    rows = []
    for day in prices.index:
        r = ret20.loc[day]
        b = breadth.loc[day]
        v = vol20.loc[day]
        t = trend_up.loc[day]
        regime = classify_regime(
            float(r) if pd.notna(r) else None,
            float(b) if pd.notna(b) else None,
            float(v) if pd.notna(v) else None,
            bool(t) if pd.notna(t) else None,
        )
        rows.append({
            "trading_date": day.strftime("%Y-%m-%d"),
            "market_return_20d_pct": float(r) if pd.notna(r) else None,
            "advancing_share": float(b) if pd.notna(b) else None,
            "realised_volatility_20d_pct": float(v) if pd.notna(v) else None,
            "trend_up": bool(t) if pd.notna(t) else None,
            "regime": regime,
        })
    return pd.DataFrame(rows)


def build(input_csv="output/equities.csv", output_dir="output"):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    frame = build_regime_frame(pd.read_csv(input_csv, low_memory=False))
    latest = {
        key: (None if pd.isna(value) else value)
        for key, value in frame.iloc[-1].to_dict().items()
    }
    regime = latest["regime"]
    history = [
        {key: (None if pd.isna(value) else value) for key, value in row.items()}
        for row in frame.tail(260).to_dict("records")
    ]
    payload = {
        "status": "available",
        "as_of": latest["trading_date"],
        "current_regime": regime,
        "market_state": latest,
        "factor_weights": FACTOR_WEIGHTS[regime],
        "regime_history": history,
        "methodology": "Equal-weight NSE EQ return proxy; 20-session return, advancing-stock share, 20-session annualised realised volatility and 20/60-session proxy trend. HIGH_VOLATILITY threshold is 25% annualised. Regime labels are descriptive and not predictive.",
        "limitations": "Equal-weight proxy is not an official NSE index; no corporate-action adjustment is applied here. Weights are research hypotheses requiring walk-forward and transaction-cost validation.",
    }
    (out / "market_regime.json").write_text(
        json.dumps(payload, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    frame.to_csv(out / "market_regime_history.csv", index=False)
    print(f"ADAPTIVE REGIME ENGINE: {regime} as of {latest['trading_date']}")
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="output/equities.csv")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    build(args.input, args.output_dir)
