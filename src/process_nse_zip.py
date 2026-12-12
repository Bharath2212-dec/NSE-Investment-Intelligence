import argparse
import zipfile
from pathlib import Path

import pandas as pd


REQUIRED = [
    "TradDt", "TckrSymb", "SctySrs", "ISIN",
    "OpnPric", "HghPric", "LwPric", "ClsPric",
    "PrvsClsgPric", "TtlTradgVol", "TtlTrfVal",
    "TtlNbOfTxsExctd"
]

NUMERIC = [
    "OpnPric", "HghPric", "LwPric", "ClsPric",
    "PrvsClsgPric", "TtlTradgVol", "TtlTrfVal",
    "TtlNbOfTxsExctd"
]

RENAME = {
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


def read_archive(zip_path):
    with zipfile.ZipFile(zip_path) as archive:
        csv_files = [name for name in archive.namelist()
                     if name.lower().endswith(".csv")]
        if len(csv_files) != 1:
            raise ValueError(f"{zip_path}: expected one NSE Bhavcopy CSV.")
        with archive.open(csv_files[0]) as file:
            df = pd.read_csv(file)

    missing = [column for column in REQUIRED if column not in df.columns]
    if missing:
        raise ValueError(f"{zip_path}: missing columns {missing}")

    df["TradDt"] = pd.to_datetime(df["TradDt"], errors="coerce")
    for column in NUMERIC:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df[df["SctySrs"].notna() & df["TradDt"].notna()].copy()
    return df.rename(columns=RENAME)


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
        raise SystemExit("No valid NSE UDiFF Bhavcopy archives were processed.")

    data = pd.concat(frames, ignore_index=True)
    data["trading_date"] = pd.to_datetime(data["trading_date"])
    dates = sorted(data["trading_date"].dropna().unique())
    selected_dates = dates[-target_sessions:]
    data = data[data["trading_date"].isin(selected_dates)].copy()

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
    parser.add_argument("--sessions", type=int, default=200)
    args = parser.parse_args()
    process_archives(args.zip_files, args.output_dir, args.sessions)
