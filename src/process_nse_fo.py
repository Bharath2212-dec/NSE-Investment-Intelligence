import argparse
import io
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

BASE = "https://nsearchives.nseindia.com/content/fo"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Accept": "*/*",
    "Referer": "https://www.nseindia.com/",
}
RENAME = {
    "TradDt": "trading_date", "TckrSymb": "symbol",
    "FinInstrmTp": "instrument_type", "FinInstrmNm": "instrument_name",
    "OpnPric": "open", "HghPric": "high", "LwPric": "low",
    "ClsPric": "close", "SttlmPric": "settlement_price",
    "OpnIntrst": "open_interest", "ChngInOpnIntrst": "change_in_oi",
    "TtlTradgVol": "volume", "TtlTrfVal": "turnover",
    "XpryDt": "expiry", "OptnTp": "option_type",
    "StrkPric": "strike", "UndrlygPric": "underlying_price",
    "FinInstrmId": "instrument_id",
}
NUMERIC = ["open", "high", "low", "close", "settlement_price",
           "open_interest", "change_in_oi", "volume", "turnover",
           "strike", "underlying_price"]

def download_latest(folder: Path, lookback: int = 15) -> Path:
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    session = requests.Session()
    session.headers.update(HEADERS)
    # NSE archive endpoints often require a fresh homepage session/cookie.
    for landing in ("https://www.nseindia.com/", "https://www.nseindia.com/market-data/live-equity-market"):
        try:
            session.get(landing, timeout=25)
        except requests.RequestException as exc:
            print(f"NSE session bootstrap warning: {exc}")
    for offset in range(lookback):
        day = today - timedelta(days=offset)
        name = f"BhavCopy_NSE_FO_0_0_0_{day:%Y%m%d}_F_0000.csv.zip"
        target = folder / name
        if target.exists() and zipfile.is_zipfile(target):
            return target
        try:
            response = session.get(f"{BASE}/{name}", timeout=30)
            if response.status_code == 200 and zipfile.is_zipfile(io.BytesIO(response.content)):
                target.write_bytes(response.content)
                print(f"Downloaded NSE F&O archive: {name}")
                return target
            print(f"Not available: {name} (HTTP {response.status_code})")
        except requests.RequestException as exc:
            print(f"Download warning for {name}: {exc}")
    raise RuntimeError(f"No valid NSE F&O UDiFF Bhavcopy found in the last {lookback} calendar days.")

def read_fo(path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(path) as archive:
        files = [n for n in archive.namelist() if n.lower().endswith(".csv")]
        if len(files) != 1:
            raise ValueError(f"Expected one CSV inside {path.name}, found {len(files)}")
        with archive.open(files[0]) as stream:
            raw = pd.read_csv(stream, low_memory=False)
    required = ["TradDt", "TckrSymb", "FinInstrmTp", "ClsPric", "OpnIntrst"]
    missing = [c for c in required if c not in raw.columns]
    if missing:
        raise ValueError(f"F&O UDiFF schema changed; missing columns: {missing}. Found: {list(raw.columns)}")
    df = raw.rename(columns=RENAME)
    for col in NUMERIC:
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in ["trading_date", "expiry"]:
        if col in df:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    df["symbol"] = df["symbol"].astype(str).str.strip()
    return df

def build(path: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    df = read_fo(path)
    df.to_csv(out / "fo_bhavcopy.csv", index=False)
    # NSE UDiFF uses ISO instrument codes: IDF/STF = index/stock futures.
    # IDO/STO = index/stock options (not legacy FUTIDX/OPTIDX labels).
    futures = df[df["instrument_type"].astype(str).str.upper().isin(["IDF", "STF"])].copy()
    if futures.empty:
        raise RuntimeError("No futures rows found in NSE F&O UDiFF archive.")
    # Preserve EVERY listed stock/index futures contract and expiry.
    # Do not collapse to the nearest expiry: the terminal needs the full contract universe.
    futures = futures.sort_values(
        ["instrument_type", "symbol", "expiry"] if "expiry" in futures else ["instrument_type", "symbol"]
    ).copy()
    futures["price_change_pct"] = np.where(
        futures.get("open", pd.Series(index=futures.index, dtype=float)).gt(0),
        (futures["close"] / futures["open"] - 1) * 100, np.nan)
    futures["oi_change_pct"] = np.where(
        (futures["open_interest"] - futures["change_in_oi"]).gt(0),
        futures["change_in_oi"] / (futures["open_interest"] - futures["change_in_oi"]) * 100,
        np.nan)
    def label(row):
        p, oi = row["price_change_pct"], row["change_in_oi"]
        if pd.isna(p) or pd.isna(oi): return "INSUFFICIENT DATA"
        if p > 0 and oi > 0: return "LONG BUILD-UP"
        if p < 0 and oi > 0: return "SHORT BUILD-UP"
        if p > 0 and oi < 0: return "SHORT COVERING"
        if p < 0 and oi < 0: return "LONG UNWINDING"
        return "NEUTRAL"
    futures["futures_positioning"] = futures.apply(label, axis=1)
    futures["contract_class"] = futures["instrument_type"].map(
        {"IDF": "INDEX FUTURE", "STF": "STOCK FUTURE"}
    ).fillna("FUTURE")
    futures["data_as_of"] = futures["trading_date"].dt.strftime("%Y-%m-%d")
    futures.to_csv(out / "fo_futures_scan.csv", index=False)

    options = df[df["instrument_type"].astype(str).str.upper().isin(["IDO", "STO"])].copy()
    if not options.empty and {"option_type", "strike", "expiry"}.issubset(options.columns):
        chain = options.groupby(["symbol", "expiry", "strike", "option_type"], dropna=False).agg(
            open_interest=("open_interest", "sum"),
            change_in_oi=("change_in_oi", "sum"),
            volume=("volume", "sum"),
            close=("close", "last"),
            underlying_price=("underlying_price", "last")
        ).reset_index()
        chain.to_csv(out / "fo_option_chain_eod.csv", index=False)
        summary = chain.pivot_table(index=["symbol", "expiry", "strike"],
            columns="option_type", values="open_interest", aggfunc="sum").reset_index()
        summary.columns.name = None
        summary.to_csv(out / "fo_option_oi_by_strike.csv", index=False)

    report = pd.DataFrame([{
        "source": "NSE official F&O UDiFF Common Bhavcopy Final",
        "archive": path.name,
        "trading_date": str(df["trading_date"].dropna().max().date()),
        "rows": int(len(df)),
        "futures_rows": int(len(futures)),
        "options_rows": int(len(options)),
        "status": "SUCCESS",
        "interpretation": "End-of-day positioning proxy; not live order flow or a guaranteed signal."
    }])
    report.to_csv(out / "fo_data_status.csv", index=False)
    print(report.to_string(index=False))
    print("NSE F&O EOD scan built successfully.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--lookback-days", type=int, default=15)
    args = parser.parse_args()
    output = Path(args.output_dir)
    incoming = Path("data/incoming")
    incoming.mkdir(parents=True, exist_ok=True)
    archive = download_latest(incoming, args.lookback_days)
    build(archive, output)
