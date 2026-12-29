#!/usr/bin/env python3
"""Build an auditable NSE options put-call parity scan from official EOD option-chain rows.

For European options with continuous rates/dividend yield:
    C - P = S*exp(-qT) - K*exp(-rT)
The implied forward is K + (C-P)*exp(rT). EOD quotes are not executable
simultaneous quotes; this is a screening diagnostic, not an arbitrage guarantee.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


OUTPUT_COLUMNS = [
    "symbol", "expiry", "strike", "CE", "PE", "spot", "days_to_expiry",
    "time_to_expiry_years", "call_minus_put", "parity_theoretical",
    "parity_deviation", "implied_forward", "theoretical_forward",
    "forward_deviation", "forward_deviation_pct", "parity_status",
    "risk_free_rate_assumption", "dividend_yield_assumption",
    "quote_basis", "interpretation", "as_of",
]


def build_parity(chain_path: Path, status_path: Path, output_dir: Path,
                 risk_free_rate: float = 0.06, dividend_yield: float = 0.0,
                 max_quote_age_days: int = 7) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        status_rows = pd.read_csv(status_path) if status_path.exists() else pd.DataFrame()
    except pd.errors.EmptyDataError:
        status_rows = pd.DataFrame()
    trading_date = None
    if not status_rows.empty and "trading_date" in status_rows:
        dates = pd.to_datetime(status_rows["trading_date"], errors="coerce").dropna()
        if not dates.empty:
            trading_date = dates.max().normalize()

    if not chain_path.exists():
        return write_empty(output_dir, "UNAVAILABLE", "NSE option-chain file is missing.", trading_date)
    try:
        raw = pd.read_csv(chain_path)
    except pd.errors.EmptyDataError:
        return write_empty(output_dir, "NO_VALID_QUOTES", "NSE option-chain file is empty.", trading_date)
    required = {"symbol", "expiry", "strike", "option_type", "close", "underlying_price"}
    missing = sorted(required - set(raw.columns))
    if missing:
        return write_empty(output_dir, "INVALID_INPUT", "Missing columns: " + ", ".join(missing), trading_date)

    df = raw.copy()
    df["symbol"] = df["symbol"].astype(str).str.strip().str.upper()
    df["option_type"] = df["option_type"].astype(str).str.strip().str.upper()
    for col in ("strike", "close", "underlying_price"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["expiry"] = pd.to_datetime(df["expiry"], errors="coerce")
    df = df[df["option_type"].isin(["CE", "PE"])].dropna(
        subset=["symbol", "expiry", "strike", "close", "underlying_price"])
    if trading_date is None:
        # Never use today's date to value a historical chain. Without a source
        # trading date the scan cannot calculate time-to-expiry reliably.
        return write_empty(output_dir, "MISSING_AS_OF_DATE",
                           "F&O source trading date is absent; parity was not estimated.", None)
    df["as_of"] = trading_date
    df = df[df["expiry"] >= trading_date]
    if df.empty:
        return write_empty(output_dir, "NO_VALID_QUOTES",
                           "No valid CE/PE quotes on or after the source trading date.", trading_date)

    # Use one quote per side/contract. Duplicate records are resolved by the
    # last source row after stable sorting; no prices are averaged or invented.
    df = df.drop_duplicates(["symbol", "expiry", "strike", "option_type"], keep="last")
    pivot = df.pivot_table(index=["symbol", "expiry", "strike"], columns="option_type",
                           values="close", aggfunc="last").reset_index()
    spot = df.groupby(["symbol", "expiry", "strike"], as_index=False).agg(
        spot=("underlying_price", "last"))
    result = pivot.merge(spot, on=["symbol", "expiry", "strike"], how="inner")
    if not {"CE", "PE"}.issubset(result.columns):
        return write_empty(output_dir, "NO_PAIRED_QUOTES",
                           "No strikes have both call and put EOD prices.", trading_date)
    result = result.dropna(subset=["CE", "PE", "spot"]).copy()
    result = result[(result["CE"] >= 0) & (result["PE"] >= 0) &
                    (result["spot"] > 0) & (result["strike"] > 0)]
    result["days_to_expiry"] = (result["expiry"].dt.normalize() - trading_date).dt.days.clip(lower=0)
    result["time_to_expiry_years"] = result["days_to_expiry"] / 365.0
    t = result["time_to_expiry_years"]
    r, q = float(risk_free_rate), float(dividend_yield)
    discount_spot = result["spot"] * np.exp(-q * t)
    discount_strike = result["strike"] * np.exp(-r * t)
    result["call_minus_put"] = result["CE"] - result["PE"]
    result["parity_theoretical"] = discount_spot - discount_strike
    result["parity_deviation"] = result["call_minus_put"] - result["parity_theoretical"]
    result["implied_forward"] = result["strike"] + result["call_minus_put"] * np.exp(r * t)
    result["theoretical_forward"] = result["spot"] * np.exp((r - q) * t)
    result["forward_deviation"] = result["implied_forward"] - result["theoretical_forward"]
    result["forward_deviation_pct"] = np.where(
        result["theoretical_forward"] != 0,
        result["forward_deviation"] / result["theoretical_forward"] * 100, np.nan)
    result["parity_status"] = np.select(
        [result["days_to_expiry"].eq(0),
         result["parity_deviation"].abs().le(np.maximum(2.0, result["spot"] * 0.0005))],
        ["EXPIRY_IDENTITY_CHECK", "WITHIN_SCREENING_BAND"],
        default="DEVIATION_REVIEW")
    result["risk_free_rate_assumption"] = r
    result["dividend_yield_assumption"] = q
    result["quote_basis"] = "NSE EOD last traded prices; not synchronized bid/ask quotes"
    result["interpretation"] = (
        "Parity deviation is a review flag only. Check bid-ask spreads, stale trades, "
        "corporate actions, dividends, exercise style, taxes, funding and transaction costs."
    )
    result["expiry"] = result["expiry"].dt.strftime("%Y-%m-%d")
    result["as_of"] = trading_date.strftime("%Y-%m-%d")
    result = result.sort_values(["symbol", "expiry", "strike"])
    out_csv = output_dir / "fo_put_call_parity.csv"
    result.to_csv(out_csv, index=False)
    summary = {
        "status": "SUCCESS" if len(result) else "NO_PAIRED_QUOTES",
        "source": "NSE official F&O UDiFF EOD option-chain output",
        "as_of": trading_date.strftime("%Y-%m-%d"),
        "contracts_scanned": int(len(result)),
        "symbols_scanned": int(result["symbol"].nunique()),
        "deviation_review_count": int(result["parity_status"].eq("DEVIATION_REVIEW").sum()),
        "expiry_identity_count": int(result["parity_status"].eq("EXPIRY_IDENTITY_CHECK").sum()),
        "risk_free_rate_assumption": r,
        "dividend_yield_assumption": q,
        "quote_basis": "EOD last traded prices; not synchronized bid/ask quotes",
        "warning": "Screening diagnostic only; not proof of executable arbitrage or an investment recommendation."
    }
    (output_dir / "fo_put_call_parity.json").write_text(
        json.dumps({"summary": summary, "contracts": result.replace({np.nan: None}).to_dict("records")},
                   ensure_ascii=False, allow_nan=False), encoding="utf-8")
    (output_dir / "fo_put_call_parity_status.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return summary


def write_empty(output_dir: Path, status: str, message: str, as_of) -> dict:
    summary = {"status": status, "as_of": as_of.strftime("%Y-%m-%d") if as_of is not None else None,
               "contracts_scanned": 0, "symbols_scanned": 0, "deviation_review_count": 0,
               "message": message,
               "warning": "No parity values were fabricated; source limitations are reported explicitly."}
    pd.DataFrame(columns=OUTPUT_COLUMNS).to_csv(output_dir / "fo_put_call_parity.csv", index=False)
    (output_dir / "fo_put_call_parity.json").write_text(
        json.dumps({"summary": summary, "contracts": []}, indent=2), encoding="utf-8")
    (output_dir / "fo_put_call_parity_status.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--chain", default="output/fo_option_chain_eod.csv")
    parser.add_argument("--status", default="output/fo_data_status.csv")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--risk-free-rate", type=float, default=0.06)
    parser.add_argument("--dividend-yield", type=float, default=0.0)
    args = parser.parse_args()
    build_parity(Path(args.chain), Path(args.status), Path(args.output_dir),
                 args.risk_free_rate, args.dividend_yield)
