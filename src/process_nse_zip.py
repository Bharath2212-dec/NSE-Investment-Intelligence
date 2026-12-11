
import argparse
import re
import zipfile
from pathlib import Path

import pandas as pd


def read_nse_csv(archive, filename):
    with archive.open(filename) as file:
        df = pd.read_csv(file, skipinitialspace=True)

    df.columns = df.columns.str.strip()
    return df


def clean_numbers(df, columns):
    for col in columns:
        if col in df.columns:
            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(",", "", regex=False).str.strip(),
                errors="coerce"
            )


def process_nse_zip(zip_path, output_dir):
    zip_path = Path(zip_path)
    output_dir = Path(output_dir)

    if not zipfile.is_zipfile(zip_path):
        raise ValueError("Invalid NSE ZIP file.")

    output_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as archive:
        files = archive.namelist()

        price_files = [
            f for f in files
            if re.fullmatch(r"pr\d{8}\.csv", Path(f).name, re.I)
        ]

        etf_files = [
            f for f in files
            if re.fullmatch(r"etf\d{8}\.csv", Path(f).name, re.I)
        ]

        if len(price_files) != 1:
            raise ValueError("Could not identify one NSE price CSV.")

        if len(etf_files) != 1:
            raise ValueError("Could not identify one NSE ETF CSV.")

        price_file = price_files[0]

        date_code = re.search(
            r"pr(\d{8})",
            Path(price_file).name,
            re.I
        ).group(1)

        trading_date = pd.to_datetime(
            date_code,
            format="%d%m%Y"
        ).strftime("%Y-%m-%d")

        # Process equity and index prices
        prices = read_nse_csv(archive, price_file)

        required = [
            "SECURITY", "OPEN_PRICE", "HIGH_PRICE",
            "LOW_PRICE", "CLOSE_PRICE", "IND_SEC"
        ]

        missing = [c for c in required if c not in prices.columns]

        if missing:
            raise ValueError(f"Missing columns: {missing}")

        prices["trading_date"] = trading_date

        prices = prices.rename(columns={
            "MKT": "market",
            "SECURITY": "security",
            "PREV_CL_PR": "previous_close",
            "OPEN_PRICE": "open",
            "HIGH_PRICE": "high",
            "LOW_PRICE": "low",
            "CLOSE_PRICE": "close",
            "NET_TRDVAL": "traded_value",
            "NET_TRDQTY": "traded_quantity",
            "TRADES": "trades",
            "HI_52_WK": "high_52_week",
            "LO_52_WK": "low_52_week"
        })

        numeric_cols = [
            "previous_close", "open", "high", "low",
            "close", "traded_value", "traded_quantity",
            "trades", "high_52_week", "low_52_week"
        ]

        clean_numbers(prices, numeric_cols)

        prices["IND_SEC"] = (
            prices["IND_SEC"].astype(str).str.strip()
        )

        equities = prices[prices["IND_SEC"] == "N"].copy()
        indices = prices[prices["IND_SEC"] == "Y"].copy()

        equities.to_csv(
            output_dir / "equities.csv", index=False
        )

        indices.to_csv(
            output_dir / "indices.csv", index=False
        )

        # Process ETF prices
        etfs = read_nse_csv(archive, etf_files[0])

        etfs["trading_date"] = trading_date

        etfs = etfs.rename(columns={
            "MARKET": "market",
            "SERIES": "series",
            "SYMBOL": "symbol",
            "SECURITY": "security",
            "PREVIOUS CLOSE PRICE": "previous_close",
            "OPEN PRICE": "open",
            "HIGH PRICE": "high",
            "LOW PRICE": "low",
            "CLOSE PRICE": "close",
            "NET TRADED VALUE": "traded_value",
            "NET TRADED QTY": "traded_quantity",
            "TRADES": "trades",
            "52 WEEK HIGH": "high_52_week",
            "52 WEEK LOW": "low_52_week",
            "UNDERLYING": "underlying"
        })

        clean_numbers(etfs, [
            "previous_close", "open", "high", "low",
            "close", "traded_value", "traded_quantity",
            "trades", "high_52_week", "low_52_week"
        ])

        etfs.to_csv(output_dir / "etfs.csv", index=False)

    print("NSE DATA PROCESSING SUCCESSFUL")
    print("Trading date:", trading_date)
    print("Equity rows:", len(equities))
    print("Index rows:", len(indices))
    print("ETF rows:", len(etfs))
    print("Output folder:", output_dir.resolve())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument("zip_file")
    parser.add_argument("--output-dir", default="output")

    args = parser.parse_args()

    process_nse_zip(args.zip_file, args.output_dir)
