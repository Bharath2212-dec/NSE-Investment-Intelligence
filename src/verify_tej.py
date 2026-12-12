import argparse
import json
from datetime import date
from pathlib import Path

import polars as pl
from huggingface_hub import hf_hub_download


REPO_ID = "tejhq/indian-markets"


def main(input_csv: str, output_json: str) -> None:
    result = {
        "provider": "TejHQ public Indian markets dataset",
        "dataset": REPO_ID,
        "status": "unavailable",
        "note": "",
        "local_as_of": None,
        "tej_as_of": None,
        "common_date": None,
        "matched_symbols": 0,
        "within_0_5pct": None,
        "median_abs_difference_pct": None,
        "p95_abs_difference_pct": None,
    }

    try:
        local = pl.read_csv(input_csv, infer_schema_length=10000)
        required = {"trading_date", "symbol", "series", "close"}
        missing = required - set(local.columns)
        if missing:
            raise ValueError(f"Local NSE file is missing columns: {sorted(missing)}")

        local = (
            local.filter(pl.col("series") == "EQ")
            .with_columns([
                pl.col("trading_date").cast(pl.Utf8).str.to_date("%Y-%m-%d", strict=False).alias("date"),
                pl.col("close").cast(pl.Float64, strict=False),
                pl.col("symbol").cast(pl.Utf8),
            ])
            .filter(pl.col("date").is_not_null() & pl.col("close").is_not_null() & (pl.col("close") > 0))
            .select(["date", "symbol", "close"])
            .unique(subset=["date", "symbol"], keep="last")
        )
        if local.is_empty():
            raise ValueError("Local NSE equity dataset is empty after validation.")

        latest_year = local.select(pl.col("date").max().dt.year()).item()
        result["local_as_of"] = str(local.select(pl.col("date").max()).item())
        filename = f"nse/year={latest_year}/nse_{latest_year}.parquet"
        parquet_path = hf_hub_download(
            repo_id=REPO_ID,
            repo_type="dataset",
            filename=filename,
        )
        tej = pl.read_parquet(parquet_path)
        required_tej = {"date", "symbol", "series", "close"}
        missing_tej = required_tej - set(tej.columns)
        if missing_tej:
            raise ValueError(f"TejHQ file is missing columns: {sorted(missing_tej)}")

        tej = (
            tej.filter(pl.col("series") == "EQ")
            .with_columns([
                pl.col("date").cast(pl.Date, strict=False),
                pl.col("close").cast(pl.Float64, strict=False),
                pl.col("symbol").cast(pl.Utf8),
            ])
            .filter(pl.col("date").is_not_null() & pl.col("close").is_not_null() & (pl.col("close") > 0))
            .select(["date", "symbol", "close"])
            .unique(subset=["date", "symbol"], keep="last")
        )
        if tej.is_empty():
            raise ValueError("TejHQ NSE equity dataset is empty.")

        result["tej_as_of"] = str(tej.select(pl.col("date").max()).item())
        common_dates = local.select("date").unique().join(
            tej.select("date").unique(), on="date", how="inner"
        )
        if common_dates.is_empty():
            raise ValueError("No common trading date found between NSE and TejHQ.")

        common_date = common_dates.select(pl.col("date").max()).item()
        result["common_date"] = str(common_date)
        joined = local.filter(pl.col("date") == common_date).join(
            tej.filter(pl.col("date") == common_date),
            on=["date", "symbol"],
            how="inner",
            suffix="_tej",
        ).with_columns(
            ((pl.col("close") - pl.col("close_tej")).abs() / pl.col("close_tej") * 100)
            .alias("abs_difference_pct")
        )
        if joined.is_empty():
            raise ValueError("No matching EQ symbols on the latest common date.")

        result["matched_symbols"] = joined.height
        result["within_0_5pct"] = round(
            joined.filter(pl.col("abs_difference_pct") <= 0.5).height / joined.height * 100, 2
        )
        result["median_abs_difference_pct"] = round(
            joined.select(pl.col("abs_difference_pct").median()).item(), 4
        )
        result["p95_abs_difference_pct"] = round(
            joined.select(pl.col("abs_difference_pct").quantile(0.95)).item(), 4
        )
        result["status"] = "compared"
        result["note"] = (
            "Raw closing-price comparison on the latest common date. "
            "Differences may reflect source timing, corrections or symbol mapping; "
            "this is a data-quality check, not proof that either source is error-free."
        )
    except Exception as exc:
        result["status"] = "unavailable"
        result["note"] = f"Secondary-source check could not complete: {type(exc).__name__}: {exc}"
        print(f"::warning::{result['note']}")

    output = Path(output_json)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="output/equities.csv")
    parser.add_argument("--output", default="output/tej_validation.json")
    args = parser.parse_args()
    main(args.input, args.output)
