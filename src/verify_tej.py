#!/usr/bin/env python3
"""Multi-year, independent NSE close-price reconciliation against TejHQ."""
from __future__ import annotations
import argparse, json
from pathlib import Path
import polars as pl
from huggingface_hub import hf_hub_download

REPO_ID = "tejhq/indian-markets"
REQUIRED_LOCAL = {"trading_date", "symbol", "series", "close"}
REQUIRED_TEJ = {"date", "symbol", "series", "close"}

def normalize_local(frame: pl.DataFrame) -> pl.DataFrame:
    missing = REQUIRED_LOCAL - set(frame.columns)
    if missing: raise ValueError(f"Local NSE file is missing columns: {sorted(missing)}")
    return (frame.filter(pl.col("series").cast(pl.Utf8).str.to_uppercase() == "EQ")
        .with_columns([
            pl.col("trading_date").cast(pl.Utf8).str.to_date("%Y-%m-%d", strict=False).alias("date"),
            pl.col("close").cast(pl.Float64, strict=False),
            pl.col("symbol").cast(pl.Utf8).str.strip_chars().str.to_uppercase()])
        .filter(pl.col("date").is_not_null() & pl.col("close").is_not_null() & (pl.col("close") > 0))
        .select(["date","symbol","close"]).unique(subset=["date","symbol"], keep="last"))

def normalize_tej(frame: pl.DataFrame) -> pl.DataFrame:
    missing = REQUIRED_TEJ - set(frame.columns)
    if missing: raise ValueError(f"TejHQ file is missing columns: {sorted(missing)}")
    date_expr = (pl.col("date").str.to_date("%Y-%m-%d", strict=False)
                 if frame.schema["date"] == pl.String else pl.col("date").cast(pl.Date, strict=False))
    return (frame.filter(pl.col("series").cast(pl.Utf8).str.to_uppercase() == "EQ")
        .with_columns([
            date_expr, pl.col("close").cast(pl.Float64, strict=False),
            pl.col("symbol").cast(pl.Utf8).str.strip_chars().str.to_uppercase()])
        .filter(pl.col("date").is_not_null() & pl.col("close").is_not_null() & (pl.col("close") > 0))
        .select(["date","symbol","close"]).unique(subset=["date","symbol"], keep="last"))

def compare_frames(local: pl.DataFrame, tej: pl.DataFrame) -> tuple[dict, pl.Series]:
    joined = local.join(tej, on=["date","symbol"], how="inner", suffix="_tej")
    if joined.is_empty():
        return {"matched_rows":0,"matched_dates":0,"first_common_date":None,"last_common_date":None,
                "within_0_5pct":None,"median_abs_difference_pct":None,"p95_abs_difference_pct":None}, pl.Series("errors",[],dtype=pl.Float64)
    errors = joined.with_columns(((pl.col("close")-pl.col("close_tej")).abs()/pl.col("close_tej")*100).alias("abs_difference_pct")).get_column("abs_difference_pct")
    return {"matched_rows":joined.height,"matched_dates":joined.select(pl.col("date").n_unique()).item(),
        "first_common_date":str(joined.select(pl.col("date").min()).item()),
        "last_common_date":str(joined.select(pl.col("date").max()).item()),
        "within_0_5pct":round(errors.filter(errors<=0.5).len()/errors.len()*100,2),
        "median_abs_difference_pct":round(errors.median(),4),
        "p95_abs_difference_pct":round(errors.quantile(0.95),4)}, errors

def main(input_csv: str, output_json: str) -> None:
    result = {"provider":"TejHQ public Indian markets dataset","dataset":REPO_ID,"status":"unavailable",
        "method":"All overlapping NSE EQ rows across available yearly Parquet partitions","local_as_of":None,
        "tej_as_of":None,"years_checked":[],"years_unavailable":[],"matched_rows":0,"matched_dates":0,
        "within_0_5pct":None,"median_abs_difference_pct":None,"p95_abs_difference_pct":None,"note":""}
    try:
        local = normalize_local(pl.read_csv(input_csv, infer_schema_length=10000))
        if local.is_empty(): raise ValueError("Local NSE equity dataset is empty after validation.")
        local_min=local.select(pl.col("date").min()).item(); local_max=local.select(pl.col("date").max()).item()
        result["local_as_of"]=str(local_max); yearly=[]; all_errors=[]
        for year in range(local_min.year,local_max.year+1):
            local_year=local.filter(pl.col("date").dt.year()==year)
            if local_year.is_empty(): continue
            try:
                path=hf_hub_download(repo_id=REPO_ID,repo_type="dataset",filename=f"nse/year={year}/nse_{year}.parquet")
                tej_year=normalize_tej(pl.read_parquet(path))
                if not tej_year.is_empty():
                    latest=str(tej_year.select(pl.col("date").max()).item())
                    result["tej_as_of"]=max(filter(None,[result["tej_as_of"],latest]),default=None)
                stats,errors=compare_frames(local_year,tej_year)
                if stats["matched_rows"]: yearly.append({"year":year,**stats}); all_errors.append(errors)
                else: result["years_unavailable"].append({"year":year,"reason":"No overlapping EQ rows"})
            except Exception as exc:
                result["years_unavailable"].append({"year":year,"reason":f"{type(exc).__name__}: {str(exc)[:180]}"})
        result["years_checked"]=yearly
        if not all_errors: raise ValueError("No overlapping yearly NSE EQ records were available from TejHQ.")
        errors=pl.concat(all_errors)
        result["matched_rows"]=errors.len()
        result["matched_dates"]=sum(y["matched_dates"] for y in yearly)
        result["within_0_5pct"]=round(errors.filter(errors<=0.5).len()/errors.len()*100,2)
        result["median_abs_difference_pct"]=round(errors.median(),4)
        result["p95_abs_difference_pct"]=round(errors.quantile(0.95),4)
        result["status"]="compared" if not result["years_unavailable"] else "partial"
        result["note"]=("Compares raw NSE EQ closes for every overlapping date and symbol in available yearly partitions. "
            "Differences can reflect corrections, timing, corporate actions or symbol mapping. This is a data-quality "
            "check, not proof either source is error-free. NSE remains canonical; TejHQ values are never substituted.")
    except Exception as exc:
        result["status"]="unavailable"; result["note"]=f"Secondary-source check could not complete: {type(exc).__name__}: {exc}"
        print(f"::warning::{result['note']}")
    output=Path(output_json); output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2),encoding="utf-8"); print(json.dumps(result,indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser(); parser.add_argument("--input",default="output/equities.csv")
    parser.add_argument("--output",default="output/tej_validation.json"); args=parser.parse_args()
    main(args.input,args.output)
