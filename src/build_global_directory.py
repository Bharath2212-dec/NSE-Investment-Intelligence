#!/usr/bin/env python3
"""Build a public issuer directory from the SEC's official ticker/exchange file.

SEC access is an optional enrichment source: temporary blocks (including HTTP 403)
must not stop the core NSE analysis and dashboard deployment. Existing directory
data is preserved when a refresh cannot be completed.
"""
from pathlib import Path
import json
import os
from datetime import datetime, timezone

import pandas as pd
import requests

URL = "https://www.sec.gov/files/company_tickers_exchange.json"
# SEC asks automated clients to identify themselves with a descriptive User-Agent.
# GitHub Actions egress may still be blocked; the source is therefore non-fatal.
CONTACT = os.environ.get("SEC_CONTACT", "maintainer contact not configured")
HEADERS = {
    "User-Agent": f"NSE-Investment-Intelligence research demo contact: {CONTACT}",
    "Accept": "application/json",
}


def write_status(out: Path, status: dict) -> None:
    (out / "global_directory_status.json").write_text(
        json.dumps(status, indent=2), encoding="utf-8"
    )


def build(output_dir="output"):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "global_companies.csv"
    checked = datetime.now(timezone.utc).isoformat()

    try:
        response = requests.get(URL, headers=HEADERS, timeout=45)
        response.raise_for_status()
        payload = response.json()
        frame = pd.DataFrame(payload.get("data", []), columns=payload.get("fields", []))
        frame = frame.rename(columns={
            "cik": "cik", "name": "company_name",
            "ticker": "ticker", "exchange": "exchange"
        })
        for col in ["cik", "company_name", "ticker", "exchange"]:
            if col not in frame:
                frame[col] = ""
        for col in ["company_name", "ticker", "exchange"]:
            frame[col] = frame[col].fillna("").astype(str).str.strip()
        frame = frame[(frame.ticker != "") & (frame.company_name != "")]
        frame["coverage"] = "SEC registrant / issuer with US exchange listing"
        frame["source"] = "US SEC company_tickers_exchange.json"
        frame["source_url"] = URL
        frame = frame.drop_duplicates(["ticker", "exchange", "cik"]).sort_values(
            ["company_name", "ticker"]
        )
        frame.to_csv(csv_path, index=False)
        status = {
            "status": "available",
            "source": "US Securities and Exchange Commission",
            "source_url": URL,
            "records": int(len(frame)),
            "generated_utc": checked,
            "last_successful_refresh_utc": checked,
            "coverage_note": (
                "SEC registrants and issuers with US exchange listings; "
                "not a complete global exchange master."
            ),
            "worldwide_entity_search": (
                "GLEIF public LEI API queried on demand by the website."
            ),
        }
        write_status(out, status)
        print("GLOBAL ISSUER DIRECTORY:", len(frame), "records")
        print("STATUS: available")
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        # Never overwrite a previously good directory with an empty result.
        preserved = csv_path.exists() and csv_path.stat().st_size > 0
        previous_records = None
        if preserved:
            try:
                previous_records = int(len(pd.read_csv(csv_path)))
            except Exception:
                previous_records = None
        else:
            # A schema-correct empty file lets downstream dashboard code run safely.
            pd.DataFrame(columns=[
                "cik", "company_name", "ticker", "exchange",
                "coverage", "source", "source_url"
            ]).to_csv(csv_path, index=False)

        status = {
            "status": "stale" if preserved else "unavailable",
            "source": "US Securities and Exchange Commission",
            "source_url": URL,
            "records": previous_records if preserved else 0,
            "generated_utc": checked,
            "last_successful_refresh_utc": None,
            "reason": f"{type(exc).__name__}: {exc}",
            "coverage_note": (
                "SEC refresh failed; previously downloaded records were preserved. "
                "They may be stale and are not a complete global exchange master."
                if preserved else
                "SEC refresh failed and no cached directory was available. "
                "No issuer records are being represented as current."
            ),
            "worldwide_entity_search": (
                "GLEIF public LEI API queried on demand by the website."
            ),
        }
        write_status(out, status)
        print("GLOBAL ISSUER DIRECTORY: refresh unavailable; continuing safely.")
        print("PRESERVED CACHED RECORDS:", previous_records if preserved else 0)
        print("REASON:", status["reason"])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    build(parser.parse_args().output_dir)
