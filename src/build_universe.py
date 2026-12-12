import argparse
from pathlib import Path
import re
import pandas as pd

ETF_PATTERN = re.compile(r"\bETF\b|EXCHANGE TRADED|BEES|GOLDBEES|SILVERBEES|LIQUIDBEES|NIFTYBEES|BANKBEES|JUNIORBEES|CPSEETF|BHARAT.?22", re.I)
REIT_PATTERN = re.compile(r"\bREIT\b|REAL ESTATE INVESTMENT TRUST", re.I)
INVIT_PATTERN = re.compile(r"\bINVIT\b|INFRASTRUCTURE INVESTMENT TRUST", re.I)
GOLD_PATTERN = re.compile(r"GOLD", re.I)
SILVER_PATTERN = re.compile(r"SILVER", re.I)

def classify_cash(row):
    symbol = str(row.get("symbol", "") or "")
    name = str(row.get("security_name", "") or "")
    series = str(row.get("series", "") or "").upper()
    label = name + " " + symbol
    if ETF_PATTERN.search(label):
        if GOLD_PATTERN.search(label): return "ETF", "Gold ETF"
        if SILVER_PATTERN.search(label): return "ETF", "Silver ETF"
        return "ETF", "Other / Index / Sector ETF"
    if REIT_PATTERN.search(label): return "REIT", "Listed REIT"
    if INVIT_PATTERN.search(label): return "InvIT", "Listed InvIT"
    if series in {"SM", "ST", "SZ", "BE", "BZ", "E2", "E1"}:
        return "Equity", "SME / Special-series equity"
    if series == "EQ": return "Equity", "Main-board equity"
    return "Other cash", "Other listed series"

def build(output_dir):
    out = Path(output_dir)
    cash_path = out / "all_securities.csv"
    if not cash_path.exists():
        raise SystemExit("Missing all_securities.csv; run process_nse_zip.py first.")
    cash = pd.read_csv(cash_path, low_memory=False)
    if cash.empty: raise SystemExit("No cash-market securities found.")
    cash["trading_date"] = pd.to_datetime(cash["trading_date"], errors="coerce")
    latest = cash["trading_date"].max()
    cash = cash[cash["trading_date"] == latest].copy()
    cash[["asset_class", "category"]] = cash.apply(
        lambda r: pd.Series(classify_cash(r)), axis=1
    )
    cash["instrument_type"] = "CASH"
    cash["expiry"] = None
    cash["open_interest"] = None
    cash["contract_name"] = None
    cash_rows = cash[[
        "symbol", "security_name", "isin", "asset_class", "category", "series",
        "instrument_type", "expiry", "open", "high", "low", "close", "volume",
        "turnover", "open_interest", "contract_name", "trading_date"
    ]].copy()

    fo_path = out / "fo_bhavcopy.csv"
    fo_rows = pd.DataFrame()
    if fo_path.exists():
        fo = pd.read_csv(fo_path, low_memory=False)
        if not fo.empty:
            fo["trading_date"] = pd.to_datetime(fo["trading_date"], errors="coerce")
            fo = fo[fo["trading_date"] == fo["trading_date"].max()].copy()
            typ = fo["instrument_type"].astype(str).str.upper()
            fo = fo[typ.isin(["IDF", "STF"])].copy()
            if not fo.empty:
                fo["asset_class"] = "Futures"
                fo["category"] = fo["instrument_type"].map({"IDF": "Index futures", "STF": "Stock futures"}).fillna("Other futures")
                fo["series"] = fo["instrument_type"]
                fo["security_name"] = fo.get("instrument_name", "")
                fo["contract_name"] = fo.get("instrument_name", "")
                fo["isin"] = None
                keep = ["symbol", "security_name", "isin", "asset_class", "category", "series",
                        "instrument_type", "expiry", "open", "high", "low", "close", "volume",
                        "turnover", "open_interest", "contract_name", "trading_date"]
                for col in keep:
                    if col not in fo: fo[col] = None
                fo_rows = fo[keep].copy()

    universe = pd.concat([cash_rows, fo_rows], ignore_index=True)
    universe = universe.replace([float("inf"), float("-inf")], pd.NA)
    universe["trading_date"] = pd.to_datetime(universe["trading_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    universe = universe.sort_values(["asset_class", "category", "symbol", "expiry"], na_position="last")
    universe.to_csv(out / "market_universe.csv", index=False)
    summary = universe.groupby(["asset_class", "category"], dropna=False).size().reset_index(name="instruments")
    summary.to_csv(out / "market_universe_summary.csv", index=False)
    print("MASTER MARKET UNIVERSE BUILT")
    print("Cash instruments:", len(cash_rows))
    print("All stock/index futures contracts:", len(fo_rows))
    print(summary.to_string(index=False))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    build(args.output_dir)
