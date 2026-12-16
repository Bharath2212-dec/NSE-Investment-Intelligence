import argparse
import zipfile
from pathlib import Path

import pandas as pd


UDIFF_REQUIRED = [
    "TradDt", "TckrSymb", "SctySrs", "ISIN",
    "OpnPric", "HghPric", "LwPric", "ClsPric",
    "PrvsClsgPric", "TtlTradgVol", "TtlTrfVal",
    "TtlNbOfTxsExctd"
]

UDIFF_RENAME = {
    "TradDt": "trading_date",
    "TckrSymb": "symbol",
    "SctySrs": "series",
    "ISIN": "isin",
    "FinInstrmNm": "security_name",
    "OpnPric": "open",
    "HghPric": "high",
    "LwPric": "low",
    "ClsPric": "close",
    "PrvsClsgPric": "previous_close",
    "TtlTradgVol": "volume",
    "TtlTrfVal": "turnover",
    "TtlNbOfTxsExctd": "trades"
}

LEGACY_RENAME = {
    "SYMBOL": "symbol",
    "SERIES": "series",
    "OPEN": "open",
    "HIGH": "high",
    "LOW": "low",
    "CLOSE": "close",
    "PREVCLOSE": "previous_close",
    "TOTTRDQTY": "volume",
    "TOTTRDVAL": "turnover",
    "TOTALTRADES": "trades",
    "TIMESTAMP": "trading_date",
    "ISIN": "isin"
}

NUMERIC_OUTPUT = [
    "open", "high", "low", "close", "previous_close",
    "volume", "turnover", "trades"
]


def read_archive(zip_path):
    with zipfile.ZipFile(zip_path) as archive:
        csv_files = [name for name in archive.namelist()
                     if name.lower().endswith(".csv")]
        if len(csv_files) != 1:
            raise ValueError(f"{zip_path}: expected one NSE Bhavcopy CSV.")
        with archive.open(csv_files[0]) as file:
            df = pd.read_csv(file)
    df.columns = [str(c).strip() for c in df.columns]

    if all(column in df.columns for column in UDIFF_REQUIRED):
        df["TradDt"] = pd.to_datetime(df["TradDt"], errors="coerce")
        for column in UDIFF_REQUIRED:
            if column in ("TradDt", "TckrSymb", "SctySrs", "ISIN"):
                continue
            df[column] = pd.to_numeric(df[column], errors="coerce")
        df = df[df["SctySrs"].notna() & df["TradDt"].notna()].copy()
        out = df.rename(columns=UDIFF_RENAME)
    else:
        # NSE legacy CM Bhavcopy format, used before the July 2024 UDiFF cutover.
        df.columns = [str(c).strip().upper() for c in df.columns]
        required = list(LEGACY_RENAME)
        missing = [column for column in required if column not in df.columns]
        if missing:
            raise ValueError(f"{zip_path}: neither UDiFF nor legacy schema; missing {missing}")
        df["TIMESTAMP"] = pd.to_datetime(df["TIMESTAMP"], errors="coerce", dayfirst=True)
        for column in required:
            if column not in ("SYMBOL", "SERIES", "TIMESTAMP", "ISIN"):
                df[column] = pd.to_numeric(df[column], errors="coerce")
        df = df[df["SERIES"].notna() & df["TIMESTAMP"].notna()].copy()
        out = df.rename(columns=LEGACY_RENAME)

    if "security_name" not in out.columns:
        out["security_name"] = out["symbol"]
    for column in NUMERIC_OUTPUT:
        if column not in out.columns:
            out[column] = pd.NA
    if "isin" not in out.columns:
        out["isin"] = ""
    return out[[
        "trading_date", "symbol", "series", "isin", "security_name",
        "open", "high", "low", "close", "previous_close",
        "volume", "turnover", "trades"
    ]]


def process_archives(zip_paths, output_dir, target_sessions):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    frames = []
    for zip_path in sorted(zip_paths):
        try:
            frame = read_archive(zip_path)
            frames.append(frame)
            print(f"Read {Path(zip_path).name}: {len(frame)} rows")
        except Exception as error:
            print(f"Skipped {Path(zip_path).name}: {error}")

    if not frames:
        raise SystemExit("No valid NSE legacy or UDiFF Bhavcopy archives were processed.")

    data = pd.concat(frames, ignore_index=True)
    data["trading_date"] = pd.to_datetime(data["trading_date"], errors="coerce")
    dates = sorted(data["trading_date"].dropna().unique())
    selected_dates = dates[-target_sessions:]
    data = data[data["trading_date"].isin(selected_dates)].copy()
    first_date = data["trading_date"].min()
    last_date = data["trading_date"].max()
    five_year_cutoff = pd.Timestamp(last_date) - pd.DateOffset(years=5)
    if pd.Timestamp(first_date) > five_year_cutoff:
        raise SystemExit(
            f"Insufficient genuine NSE history: starts {first_date}, "
            f"but five-year coverage requires {five_year_cutoff.date()} or earlier."
        )

    data = data.drop_duplicates(
        subset=["trading_date", "symbol", "series", "isin"],
        keep="last"
    )
    data["trading_date"] = data["trading_date"].dt.strftime("%Y-%m-%d")
    data = data.sort_values(["trading_date", "symbol", "series"])

    equities = data[data["series"] == "EQ"].copy()
    other = data[data["series"] != "EQ"].copy()

    equities.to_csv(output_dir / "equities.csv", index=False)
    other.to_csv(output_dir / "other_securities.csv", index=False)
    data.to_csv(output_dir / "all_securities.csv", index=False)

    summary = pd.DataFrame([{
        "first_trading_date": data["trading_date"].min(),
        "last_trading_date": data["trading_date"].max(),
        "trading_sessions": data["trading_date"].nunique(),
        "equity_rows": len(equities),
        "unique_equity_symbols": equities["symbol"].nunique(),
        "all_security_rows": len(data)
    }])
    summary.to_csv(output_dir / "data_summary.csv", index=False)

    print("NSE HISTORICAL PROCESSING SUCCESSFUL")
    print("First trading date:", data["trading_date"].min())
    print("Last trading date:", data["trading_date"].max())
    print("Trading sessions:", data["trading_date"].nunique())
    print("EQ rows:", len(equities))
    print("Unique EQ symbols:", equities["symbol"].nunique())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("zip_files", nargs="+")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--sessions", type=int, default=1250)
    args = parser.parse_args()
    process_archives(args.zip_files, args.output_dir, args.sessions)
