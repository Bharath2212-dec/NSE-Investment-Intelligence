
import argparse
import zipfile
from pathlib import Path

import pandas as pd


def process_nse_zip(zip_path, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as archive:
        csv_files = [
            f for f in archive.namelist()
            if f.lower().endswith(".csv")
        ]

        if len(csv_files) != 1:
            raise ValueError("Expected one NSE Bhavcopy CSV.")

        with archive.open(csv_files[0]) as file:
            df = pd.read_csv(file)

    required = [
        "TradDt", "TckrSymb", "SctySrs",
        "ISIN", "OpnPric", "HghPric",
        "LwPric", "ClsPric", "PrvsClsgPric",
        "TtlTradgVol", "TtlTrfVal",
        "TtlNbOfTxsExctd"
    ]

    missing = [c for c in required if c not in df.columns]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    df["TradDt"] = pd.to_datetime(df["TradDt"])

    numeric = [
        "OpnPric", "HghPric", "LwPric",
        "ClsPric", "PrvsClsgPric",
        "TtlTradgVol", "TtlTrfVal",
        "TtlNbOfTxsExctd"
    ]

    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df[df["SctySrs"].notna()].copy()

    df = df.rename(columns={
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
    })

    df["trading_date"] = df["trading_date"].dt.strftime("%Y-%m-%d")

    # Main equity universe: NSE EQ series
    equities = df[df["series"] == "EQ"].copy()

    # Other securities are retained separately
    other_securities = df[df["series"] != "EQ"].copy()

    equities.to_csv(output_dir / "equities.csv", index=False)
    other_securities.to_csv(
        output_dir / "other_securities.csv", index=False
    )

    # Preserve the complete source dataset
    df.to_csv(output_dir / "all_securities.csv", index=False)

    print("NSE UDiFF PROCESSING SUCCESSFUL")
    print("Trading date:", df["trading_date"].iloc[0])
    print("Total records:", len(df))
    print("EQ securities:", len(equities))
    print("Other securities:", len(other_securities))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("zip_file")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()

    process_nse_zip(args.zip_file, args.output_dir)
