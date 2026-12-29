#!/usr/bin/env python3
"""Daily market-structure research for NSE cash equities.

Adapted concepts from Market Lab's MIT-licensed sm/structure.py and sm/smc.py
(repository: https://github.com/heysanjeevv/market-lab). This implementation is
independent, daily-OHLCV-only, and deliberately avoids claims about institutional
orders or actual "smart money" intent. Swing points are usable only after the
right-hand confirmation bars have closed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

PIVOT_LEFT = 3
PIVOT_RIGHT = 3
MAX_BARS = 750


def _finite(value):
    try:
        value = float(value)
        return value if np.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def _atr(frame, period=14):
    prev = frame["close"].shift(1)
    tr = pd.concat([
        frame["high"] - frame["low"],
        (frame["high"] - prev).abs(),
        (frame["low"] - prev).abs(),
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()


def confirmed_swings(frame, left=PIVOT_LEFT, right=PIVOT_RIGHT):
    """Return pivots with the first date on which each pivot was knowable."""
    highs = frame["high"].to_numpy(float)
    lows = frame["low"].to_numpy(float)
    result = []
    for pivot in range(left, len(frame) - right):
        confirm = pivot + right
        if highs[pivot] >= np.max(highs[pivot-left:pivot+right+1]):
            result.append({"pivot_index": pivot, "confirmed_index": confirm,
                           "kind": "HIGH", "price": float(highs[pivot])})
        if lows[pivot] <= np.min(lows[pivot-left:pivot+right+1]):
            result.append({"pivot_index": pivot, "confirmed_index": confirm,
                           "kind": "LOW", "price": float(lows[pivot])})
    return sorted(result, key=lambda x: (x["confirmed_index"], x["pivot_index"], x["kind"]))


def analyse_frame(frame, symbol=""):
    """Summarise confirmed structure, support/resistance and unfilled daily gaps."""
    f = frame.tail(MAX_BARS).copy().reset_index(drop=True)
    if len(f) < 40:
        return None
    for col in ("open", "high", "low", "close", "volume"):
        f[col] = pd.to_numeric(f[col], errors="coerce")
    f = f.dropna(subset=["high", "low", "close"]).reset_index(drop=True)
    if len(f) < 40 or (f["close"] <= 0).any() or (f["high"] < f["low"]).any():
        return None

    f["atr"] = _atr(f)
    pivots = confirmed_swings(f)
    last_high = last_low = None
    trend = 0
    used_high = used_low = None
    events = []
    pivot_cursor = 0
    for i in range(len(f)):
        while pivot_cursor < len(pivots) and pivots[pivot_cursor]["confirmed_index"] <= i:
            p = pivots[pivot_cursor]
            if p["kind"] == "HIGH":
                last_high = p
            else:
                last_low = p
            pivot_cursor += 1
        close = float(f.at[i, "close"])
        day = str(f.at[i, "trading_date"])[:10] if "trading_date" in f else str(i)
        if last_high and close > last_high["price"] and used_high != last_high["pivot_index"]:
            kind = "CHoCH" if trend < 0 else "BOS"
            events.append({"date": day, "direction": "BULLISH", "event": kind,
                           "level": round(last_high["price"], 4)})
            trend, used_high = 1, last_high["pivot_index"]
        elif last_low and close < last_low["price"] and used_low != last_low["pivot_index"]:
            kind = "CHoCH" if trend > 0 else "BOS"
            events.append({"date": day, "direction": "BEARISH", "event": kind,
                           "level": round(last_low["price"], 4)})
            trend, used_low = -1, last_low["pivot_index"]

    atr_now = _finite(f["atr"].iloc[-1])
    last = float(f["close"].iloc[-1])
    # Cluster only confirmed pivots. Zones are descriptive price areas, not orders.
    confirmed = [p for p in pivots if p["confirmed_index"] < len(f)]
    levels = sorted(confirmed, key=lambda x: x["price"])
    zones, cluster = [], []
    tolerance = max((atr_now or last * 0.01) * 0.5, last * 0.001)
    for point in levels:
        if cluster and point["price"] - cluster[0]["price"] > max(tolerance, (atr_now or 0)):
            zones.append(cluster)
            cluster = []
        cluster.append(point)
    if cluster:
        zones.append(cluster)
    sr = []
    for group in zones:
        lo, hi = min(x["price"] for x in group), max(x["price"] for x in group)
        mid = float(np.mean([x["price"] for x in group]))
        sr.append({"low": round(lo, 4), "high": round(hi, 4), "mid": round(mid, 4),
                   "touches": len(group), "type": "RESISTANCE" if mid > last else "SUPPORT",
                   "distance_pct": round((mid / last - 1) * 100, 3)})
    sr = sorted(sr, key=lambda z: abs(z["mid"] - last))[:8]

    gaps = []
    highs, lows = f["high"].to_numpy(float), f["low"].to_numpy(float)
    for i in range(2, len(f)):
        if lows[i] > highs[i - 2]:
            lo, hi, direction = highs[i - 2], lows[i], "BULLISH"
            filled = bool(np.any(lows[i + 1:] <= lo))
        elif highs[i] < lows[i - 2]:
            lo, hi, direction = highs[i], lows[i - 2], "BEARISH"
            filled = bool(np.any(highs[i + 1:] >= hi))
        else:
            continue
        if not filled:
            gaps.append({"date": str(f.at[i, "trading_date"])[:10] if "trading_date" in f else str(i),
                         "direction": direction, "low": round(float(lo), 4),
                         "high": round(float(hi), 4)})
    return {
        "symbol": str(symbol), "as_of": str(f.iloc[-1].get("trading_date", ""))[:10],
        "close": round(last, 4), "atr14": round(atr_now, 4) if atr_now is not None else None,
        "structure_bias": "BULLISH" if trend > 0 else "BEARISH" if trend < 0 else "UNCONFIRMED",
        "last_confirmed_swing_high": _finite(last_high["price"]) if last_high else None,
        "last_confirmed_swing_low": _finite(last_low["price"]) if last_low else None,
        "recent_events": events[-5:], "support_resistance_zones": sr,
        "unfilled_three_candle_gaps": gaps[-5:],
        "methodology": "Daily OHLCV pattern analysis only; pivots require 3 later sessions to confirm. Zones and gaps are not evidence of institutional orders.",
        "bars_used": int(len(f)),
    }


def build(input_csv="output/equities.csv", output_dir="output"):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = Path(input_csv)
    if not path.is_file():
        raise SystemExit(f"Missing NSE EOD input: {path}")
    df = pd.read_csv(path, low_memory=False)
    required = {"trading_date", "symbol", "series", "open", "high", "low", "close", "volume"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise SystemExit("NSE EOD input missing columns: " + ", ".join(missing))
    df = df[df["series"].astype(str).str.upper().eq("EQ")].copy()
    df["symbol"] = df["symbol"].astype(str).str.strip().str.upper()
    df["trading_date"] = pd.to_datetime(df["trading_date"], errors="coerce")
    df = df.dropna(subset=["trading_date"])
    df = df.sort_values(["symbol", "trading_date"]).drop_duplicates(
        ["symbol", "trading_date"], keep="last")
    result = {}
    for symbol, group in df.groupby("symbol", sort=False):
        item = analyse_frame(group, symbol)
        if item:
            result[symbol] = item
    if not result:
        raise SystemExit("No NSE cash-equity symbols had enough valid OHLCV history.")
    payload = {
        "schema_version": "1.0", "status": "calculated",
        "universe": "NSE cash equities, series EQ",
        "symbols_analysed": len(result),
        "as_of": max(x["as_of"] for x in result.values()),
        "methodology": "Market Lab-inspired daily market-structure research; no intraday or broker data required.",
        "companies": result,
    }
    (out / "market_structure_data.json").write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
        encoding="utf-8")
    pd.DataFrame([{
        "symbol": x["symbol"], "as_of": x["as_of"], "close": x["close"],
        "structure_bias": x["structure_bias"],
        "last_confirmed_swing_high": x["last_confirmed_swing_high"],
        "last_confirmed_swing_low": x["last_confirmed_swing_low"],
        "recent_event": x["recent_events"][-1]["event"] if x["recent_events"] else "",
        "recent_event_direction": x["recent_events"][-1]["direction"] if x["recent_events"] else "",
        "zones": len(x["support_resistance_zones"]),
        "unfilled_gaps": len(x["unfilled_three_candle_gaps"]),
    } for x in result.values()]).to_csv(out / "market_structure_summary.csv", index=False)
    print(json.dumps({"status": "calculated", "symbols_analysed": len(result),
                      "as_of": payload["as_of"]}))
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="output/equities.csv")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    build(args.input, args.output_dir)
