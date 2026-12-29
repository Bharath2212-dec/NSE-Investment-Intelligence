#!/usr/bin/env python3
"""Six-strategy NSE research lab built only from the repository's EQ EOD data.

Momentum/trend are aligned with the existing quant factor definitions. Mean
reversion, breakout and pairs candidates are descriptive screens, not validated
trading systems. Market making is explicitly gated on genuine order-book data.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def _num(x):
    return None if pd.isna(x) or not np.isfinite(float(x)) else float(x)


def _zscore(series, window=20):
    mean = series.rolling(window, min_periods=window).mean()
    std = series.rolling(window, min_periods=window).std(ddof=1).replace(0, np.nan)
    return (series - mean) / std


def build_strategy_research(input_csv="output/equities.csv", output_dir="output",
                            max_pair_symbols=80):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(input_csv, low_memory=False)
    required = {"trading_date", "symbol", "series", "close", "high", "low", "volume", "turnover"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError("Missing NSE EOD fields: " + ", ".join(sorted(missing)))
    df = df[df["series"].astype(str).str.upper().eq("EQ")].copy()
    df["trading_date"] = pd.to_datetime(df["trading_date"], errors="coerce")
    for c in ("close", "high", "low", "volume", "turnover"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["trading_date", "symbol", "close"])
    df = df[(df.close > 0) & (df.high >= df.low)].sort_values(["symbol", "trading_date"])
    df = df.drop_duplicates(["symbol", "trading_date"], keep="last")
    if df.empty:
        raise SystemExit("No valid NSE EQ EOD data for strategy research.")

    rows, price_series, liquidity = [], {}, {}
    for symbol, g in df.groupby("symbol", sort=False):
        g = g.sort_values("trading_date").tail(300).copy()
        if len(g) < 60:
            continue
        close = g.close.astype(float).reset_index(drop=True)
        high = g.high.astype(float).reset_index(drop=True)
        low = g.low.astype(float).reset_index(drop=True)
        volume = g.volume.astype(float).reset_index(drop=True)
        turnover = g.turnover.astype(float).reset_index(drop=True)
        ret = close.pct_change()
        r21 = (close.iloc[-1] / close.iloc[-22] - 1) * 100 if len(close) >= 22 else np.nan
        r63 = (close.iloc[-1] / close.iloc[-64] - 1) * 100 if len(close) >= 64 else np.nan
        r126 = (close.iloc[-1] / close.iloc[-127] - 1) * 100 if len(close) >= 127 else np.nan
        sma20, sma50, sma200 = close.rolling(20).mean().iloc[-1], close.rolling(50).mean().iloc[-1], close.rolling(200).mean().iloc[-1]
        z = _zscore(close).iloc[-1]
        upper = close.rolling(20).mean().iloc[-1] + 2 * close.rolling(20).std().iloc[-1]
        lower = close.rolling(20).mean().iloc[-1] - 2 * close.rolling(20).std().iloc[-1]
        prior_high = high.shift(1).rolling(55).max().iloc[-1]
        prior_low = low.shift(1).rolling(55).min().iloc[-1]
        vol_med = volume.tail(20).median()
        vol_ratio = volume.iloc[-1] / vol_med if pd.notna(vol_med) and vol_med > 0 else np.nan
        liquid = turnover.tail(20).median()
        trend_up = bool(close.iloc[-1] > sma50 and sma20 > sma50) if pd.notna(sma50) else False
        trend_down = bool(close.iloc[-1] < sma50 and sma20 < sma50) if pd.notna(sma50) else False
        breakout_up = bool(pd.notna(prior_high) and close.iloc[-1] > prior_high and pd.notna(vol_ratio) and vol_ratio >= 1.5)
        breakout_down = bool(pd.notna(prior_low) and close.iloc[-1] < prior_low and pd.notna(vol_ratio) and vol_ratio >= 1.5)
        mean_state = "LOWER_BAND_EXTREME" if pd.notna(z) and z <= -2 else "UPPER_BAND_EXTREME" if pd.notna(z) and z >= 2 else "NEUTRAL"
        rows.append({
            "symbol": str(symbol), "as_of": str(g.trading_date.iloc[-1])[:10],
            "close": _num(close.iloc[-1]), "return_1m_pct": _num(r21),
            "return_3m_pct": _num(r63), "return_6m_pct": _num(r126),
            "median_turnover_20d": _num(liquid), "volume_ratio_20d": _num(vol_ratio),
            "momentum_state": "POSITIVE" if pd.notna(r126) and r126 > 0 and pd.notna(r63) and r63 > 0 else "NEGATIVE" if pd.notna(r126) and r126 < 0 and pd.notna(r63) and r63 < 0 else "MIXED",
            "trend_state": "UPTREND" if trend_up else "DOWNTREND" if trend_down else "UNCONFIRMED",
            "mean_reversion_zscore_20d": _num(z), "mean_reversion_state": mean_state,
            "breakout_state": "UPSIDE_CONFIRMED" if breakout_up else "DOWNSIDE_CONFIRMED" if breakout_down else "NO_CONFIRMED_BREAKOUT",
            "breakout_reference_high_55d": _num(prior_high),
            "breakout_reference_low_55d": _num(prior_low),
            "bollinger_upper_20d": _num(upper), "bollinger_lower_20d": _num(lower),
            "history_sessions": int(len(g)),
        })
        price_series[str(symbol)] = pd.Series(close.to_numpy(), index=pd.to_datetime(g.trading_date).to_numpy())
        liquidity[str(symbol)] = liquid if pd.notna(liquid) else 0.0

    if not rows:
        raise SystemExit("Insufficient history for strategy research.")
    metrics = pd.DataFrame(rows).sort_values("median_turnover_20d", ascending=False)
    metrics.to_csv(out / "strategy_signals.csv", index=False)

    # Screen liquid names first; pairs are candidates based on correlation and
    # spread z-score only. A production pair requires cointegration/stability tests.
    selected = metrics.head(max_pair_symbols).symbol.astype(str).tolist()
    prices = pd.DataFrame({s: price_series[s] for s in selected if s in price_series}).sort_index()
    returns = prices.pct_change()
    pairs = []
    cols = list(prices.columns)
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            aligned = pd.concat([prices[a], prices[b]], axis=1).dropna().tail(126)
            if len(aligned) < 100:
                continue
            corr = aligned.pct_change().dropna().iloc[:, 0].corr(aligned.pct_change().dropna().iloc[:, 1])
            if not np.isfinite(corr) or corr < 0.80:
                continue
            x, y = np.log(aligned.iloc[:, 1].to_numpy()), np.log(aligned.iloc[:, 0].to_numpy())
            var = np.var(x)
            if var <= 0:
                continue
            beta = float(np.cov(x, y, ddof=1)[0, 1] / var)
            spread = y - beta * x
            sd = float(np.std(spread, ddof=1))
            z = float((spread[-1] - np.mean(spread)) / sd) if sd > 0 else np.nan
            if np.isfinite(z):
                pairs.append({"symbol_a": a, "symbol_b": b, "return_correlation_126d": round(float(corr), 4),
                              "log_price_hedge_ratio": round(beta, 5), "spread_zscore_126d": round(z, 4),
                              "observations": int(len(aligned)),
                              "status": "CANDIDATE_ONLY_COINTEGRATION_NOT_TESTED"})
    pairs.sort(key=lambda x: abs(x["spread_zscore_126d"]), reverse=True)
    pairs = pairs[:200]

    latest = metrics.iloc[0].as_of
    clean_records = [
        {k: (None if isinstance(v, (float, np.floating)) and not np.isfinite(v) else v)
         for k, v in row.items()}
        for row in metrics.to_dict("records")
    ]
    payload = {
        "status": "available",
        "as_of": latest,
        "data_basis": "NSE EQ end-of-day OHLCV archive already present in this project",
        "strategies": {
            "momentum": {"status": "screen_available", "description": "1M/3M/6M cross-sectional momentum; consistent with existing quant momentum factor.", "signals": int((metrics.momentum_state == "POSITIVE").sum())},
            "trend_following": {"status": "screen_available", "description": "20/50-session moving-average trend alignment; existing quant engine also includes 100/200-day alignment and ADX.", "signals": int((metrics.trend_state == "UPTREND").sum())},
            "mean_reversion": {"status": "screen_available", "description": "20-session Bollinger z-score extremes; not an entry/exit recommendation.", "signals": int((metrics.mean_reversion_state != "NEUTRAL").sum())},
            "pairs_trading": {"status": "candidate_screen_only", "description": "126-session return-correlation and log-price spread candidates. Cointegration, hedge stability, borrow, costs and out-of-sample tests are not yet validated.", "candidate_pairs": len(pairs), "pairs": pairs},
            "breakout": {"status": "screen_available", "description": "55-session prior-high/low close break with at least 1.5x median volume confirmation.", "signals": int(metrics.breakout_state.isin(["UPSIDE_CONFIRMED", "DOWNSIDE_CONFIRMED"]).sum())},
            "market_making": {"status": "blocked_missing_order_book_data", "description": "Requires timestamped bid/ask quotes, depth, queue position, trades, fees and latency. EOD OHLCV cannot support market-making signals or a credible simulation.", "signals": 0},
        },
        "research_universe": clean_records,
        "validation": {"historical_backtest": "not_run", "walk_forward": "not_run", "transaction_cost_model": "not_run", "corporate_action_adjustment": "not_confirmed", "survivorship_bias_control": "not_confirmed", "pairs_cointegration": "not_run"},
        "guardrails": "These are research screens, not validated profitable strategies, investment advice or orders. Apply point-in-time universe controls, corporate actions, realistic costs and out-of-sample testing before interpreting performance.",
    }
    (out / "strategy_research.json").write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    print("STRATEGY RESEARCH LAB: 6 strategy modules reported")
    print("Market-making gated: genuine order-book data is required.")
    print("Pairs candidates:", len(pairs))
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="output/equities.csv")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    build_strategy_research(args.input, args.output_dir)
