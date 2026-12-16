#!/usr/bin/env python3
"""Build a public issuer directory from the SEC's official ticker/exchange file."""
from pathlib import Path
import json
import requests
import pandas as pd

URL = "https://www.sec.gov/files/company_tickers_exchange.json"
HEADERS = {"User-Agent": "NSE-Investment-Intelligence research project (GitHub Pages public demo)", "Accept": "application/json"}

def build(output_dir="output"):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    response = requests.get(URL, headers=HEADERS, timeout=45)
    response.raise_for_status()
    payload = response.json()
    frame = pd.DataFrame(payload.get("data", []), columns=payload.get("fields", []))
    frame = frame.rename(columns={"cik":"cik", "name":"company_name", "ticker":"ticker", "exchange":"exchange"})
    for col in ["cik", "company_name", "ticker", "exchange"]:
        if col not in frame: frame[col] = ""
    for col in ["company_name", "ticker", "exchange"]:
        frame[col] = frame[col].fillna("").astype(str).str.strip()
    frame = frame[(frame.ticker != "") & (frame.company_name != "")]
    frame["coverage"] = "SEC registrant / issuer with US exchange listing"
    frame["source"] = "US SEC company_tickers_exchange.json"
    frame["source_url"] = URL
    frame = frame.drop_duplicates(["ticker", "exchange", "cik"]).sort_values(["company_name", "ticker"])
    frame.to_csv(out / "global_companies.csv", index=False)
    status = {"source":"US Securities and Exchange Commission", "source_url":URL,
              "records":int(len(frame)), "generated_utc":pd.Timestamp.now(tz="UTC").isoformat(),
              "coverage_note":"SEC registrants and issuers with US exchange listings; not a complete global exchange master.",
              "worldwide_entity_search":"GLEIF public LEI API queried on demand by the website."}
    (out / "global_directory_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    print("GLOBAL ISSUER DIRECTORY:", len(frame), "records")
    print("COVERAGE:", status["coverage_note"])

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    build(parser.parse_args().output_dir)
