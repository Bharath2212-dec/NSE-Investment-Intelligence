import argparse
from pathlib import Path
import re
import pandas as pd

ETF_PATTERN = re.compile(r"\bETF\b|EXCHANGE TRADED|BEES|GOLDBEES|SILVERBEES|LIQUIDBEES|NIFTYBEES|BANKBEES|JUNIORBEES|CPSEETF|BHARAT.?22", re.I)
REIT_PATTERN = re.compile(r"\bREIT\b|REAL ESTATE INVESTMENT TRUST", re.I)
INVIT_PATTERN = re.compile(r"\bINVIT\b|INFRASTRUCTURE INVESTMENT TRUST", re.I)
GOLD_PATTERN = re.compile(r"GOLD", re.I)
SILVER_PATTERN = re.compile(r"SILVER", re.I)

def is_test_instrument(symbol, isin="", security_name=""):
    """Identify obvious exchange test/dummy records without excluding real listings."""
    symbol = str(symbol or "").strip().upper()
    isin = str(isin or "").strip().upper()
    security_name = str(security_name or "").strip().upper()
    return (
        "NSETEST" in symbol
        or "NSETEST" in security_name
        or isin.startswith("DUMMY")
    )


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
    if "security_name" not in cash: cash["security_name"] = ""
    if "isin" not in cash: cash["isin"] = ""
    if "face_value" not in cash: cash["face_value"] = pd.NA
    if cash.empty: raise SystemExit("No cash-market securities found.")
    # Reduce the full five-year archive to the latest session before any
    # per-row classification. The input can contain millions of historical rows.
    cash["trading_date"] = pd.to_datetime(cash["trading_date"], errors="coerce")
    latest = cash["trading_date"].max()
    cash = cash[cash["trading_date"] == latest].copy()

    # Vectorised test-record exclusion avoids DataFrame.apply over thousands
    # of issuers (or, previously, millions of historical daily rows).
    symbol_text = cash["symbol"].fillna("").astype(str).str.upper()
    name_text = cash["security_name"].fillna("").astype(str).str.upper()
    isin_text = cash["isin"].fillna("").astype(str).str.upper()
    cash_test = (
        symbol_text.str.contains("NSETEST", regex=False)
        | name_text.str.contains("NSETEST", regex=False)
        | isin_text.str.startswith("DUMMY")
    )
    cash = cash[~cash_test].copy()
    cash[["asset_class", "category"]] = cash.apply(
        lambda r: pd.Series(classify_cash(r)), axis=1
    )
    cash["instrument_type"] = "CASH"
    cash["expiry"] = None
    cash["open_interest"] = None
    cash["contract_name"] = None
    cash_rows = cash[[
        "symbol", "security_name", "isin", "face_value", "asset_class", "category", "series",
        "instrument_type", "expiry", "open", "high", "low", "close", "volume",
        "turnover", "open_interest", "contract_name", "trading_date"
    ]].copy()

    # Prefer the official NSE daily CM security master so listed instruments
    # that did not trade on the latest session are still discoverable.
    master_path = out / "nse_security_master.csv"
    if master_path.exists():
        try:
            master = pd.read_csv(master_path, low_memory=False)
            def find_col(frame, aliases):
                normalized = {re.sub(r"[^a-z0-9]", "", str(c).lower()): c for c in frame.columns}
                for alias in aliases:
                    key = re.sub(r"[^a-z0-9]", "", alias.lower())
                    if key in normalized: return normalized[key]
                return None
            sym_col = find_col(master, ["TckrSymb", "symbol", "trading_symbol"])
            if sym_col:
                ser_col = find_col(master, ["SctySrs", "series"])
                isin_col = find_col(master, ["ISIN", "isin_code"])
                name_col = find_col(master, ["FinInstrmNm", "security_name", "securityname", "SctyNm"])
                type_col = find_col(master, ["FinInstrmTp", "instrument_type"])
                cat_col = find_col(master, ["SctyCtgy", "security_category", "SctySubTyp", "security_sub_type"])
                status_col = find_col(master, ["SctySts", "security_status", "status"])
                face_col = find_col(master, ["ParVal", "FaceVal", "face_value", "face value"])
                m = pd.DataFrame()
                m["symbol"] = master[sym_col].astype(str).str.strip()
                m["series"] = master[ser_col].astype(str).str.strip() if ser_col else "EQ"
                m["isin"] = master[isin_col].astype(str).str.strip() if isin_col else ""
                m["face_value"] = pd.to_numeric(master[face_col], errors="coerce") if face_col else pd.NA
                m["security_name"] = master[name_col].astype(str).str.strip() if name_col else ""
                m["master_type"] = master[type_col].astype(str).str.strip() if type_col else ""
                m["master_category"] = master[cat_col].astype(str).str.strip() if cat_col else ""
                # NSE's security master can contain explicit dummy/test instruments.
                # Keep real inactive listings, but never publish exchange test records.
                test_rows = m.apply(
                    lambda r: is_test_instrument(r["symbol"], r["isin"], r["security_name"]),
                    axis=1,
                )
                m = m[~test_rows].copy()
                if status_col:
                    active = master[status_col].astype(str).str.strip().str.upper()
                    active_values = {"ACTIVE", "ACT", "A", "Y", "1"}
                    if active.isin(active_values).any():
                        m = m[active.isin(active_values)].copy()
                m = m[m["symbol"].ne("") & m["symbol"].ne("NAN")].drop_duplicates(["symbol", "series", "isin"])
                prices = cash.drop_duplicates(["symbol", "series", "isin"], keep="last")
                m = m.merge(prices[["symbol", "series", "isin", "open", "high", "low", "close", "volume", "turnover", "trading_date"]],
                            on=["symbol", "series", "isin"], how="left", suffixes=("", "_price"))
                if "trading_date" not in m: m["trading_date"] = None
                def classify_master(row):
                    text = " ".join([str(row.get("security_name", "")), str(row.get("symbol", "")),
                                     str(row.get("master_type", "")), str(row.get("master_category", ""))])
                    if ETF_PATTERN.search(text):
                        if GOLD_PATTERN.search(text): return "ETF", "Gold ETF"
                        if SILVER_PATTERN.search(text): return "ETF", "Silver ETF"
                        return "ETF", "Other / Index / Sector ETF"
                    if REIT_PATTERN.search(text): return "REIT", "Listed REIT"
                    if INVIT_PATTERN.search(text): return "InvIT", "Listed InvIT"
                    return classify_cash(row)
                labels = m.apply(lambda r: pd.Series(classify_master(r)), axis=1)
                m["asset_class"], m["category"] = labels[0], labels[1]
                m["instrument_type"] = "CASH"
                m["expiry"] = None
                m["open_interest"] = None
                m["contract_name"] = None
                cash_rows = m[["symbol", "security_name", "isin", "face_value", "asset_class", "category", "series",
                               "instrument_type", "expiry", "open", "high", "low", "close", "volume",
                               "turnover", "open_interest", "contract_name", "trading_date"]].copy()
                print("Official NSE master instruments:", len(cash_rows))
            else:
                print("WARNING: Security master has no recognized symbol column; using Bhavcopy universe.")
        except Exception as exc:
            print("WARNING: Could not parse official NSE security master:", exc)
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
                fo["face_value"] = None
                keep = ["symbol", "security_name", "isin", "face_value", "asset_class", "category", "series",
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
