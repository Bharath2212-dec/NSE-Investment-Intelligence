#!/usr/bin/env python3
"""Build a filing-linked SEC issuer directory with resilient official-source fallbacks.

Coverage is SEC reporting issuers, not every company worldwide. A failed refresh
preserves a prior successful cache and is reported explicitly.
"""
from pathlib import Path
import json
import os
import re
from datetime import datetime, timezone

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

URLS = [
    "https://www.sec.gov/files/company_tickers_exchange.json",
    "https://www.sec.gov/files/company_tickers.json",
]
CONTACT = os.environ.get("SEC_CONTACT", "").strip()
CONTACT_VALID = bool(re.fullmatch(r"[^\\s@]+@[^\\s@]+\\.[^\\s@]+", CONTACT))
HEADERS = {
    "User-Agent": f"NSE Investment Intelligence research contact {CONTACT}",
    "Accept": "application/json",
    "Accept-Encoding": "gzip, deflate",
}
COLUMNS = ["cik", "company_name", "ticker", "exchange", "coverage", "source", "source_url"]


def make_session():
    session = requests.Session()
    retry = Retry(total=4, connect=4, read=3, backoff_factor=1.5,
                  status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET",), respect_retry_after_header=True)
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update(HEADERS)
    return session


def normalize(payload, url):
    if isinstance(payload, dict) and isinstance(payload.get("data"), list):
        frame = pd.DataFrame(payload["data"], columns=payload.get("fields", []))
    elif isinstance(payload, dict):
        # SEC company_tickers.json is an object keyed by row number.
        frame = pd.DataFrame(list(payload.values()))
    else:
        raise ValueError("Unexpected SEC issuer-directory JSON shape")
    frame = frame.rename(columns={"cik_str": "cik", "name": "company_name", "title": "company_name"})
    for col in ("cik", "company_name", "ticker", "exchange"):
        if col not in frame:
            frame[col] = ""
    frame["cik"] = frame["cik"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(10)
    for col in ("company_name", "ticker", "exchange"):
        frame[col] = frame[col].fillna("").astype(str).str.strip()
    frame = frame[(frame["cik"].str.fullmatch(r"\d{10}")) &
                  (frame["company_name"] != "") & (frame["ticker"] != "")]
    if frame.empty:
        raise ValueError("SEC directory response contained no valid issuer rows")
    frame["coverage"] = "SEC registrant / issuer; exchange listing where supplied"
    frame["source"] = "US SEC official issuer directory"
    frame["source_url"] = url
    return frame[COLUMNS].drop_duplicates(["cik", "ticker", "exchange"]).sort_values(
        ["company_name", "ticker"]
    )


def build(output_dir="output"):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "global_companies.csv"
    checked = datetime.now(timezone.utc).isoformat()
    errors, frame, used_url = [], None, None
    client = make_session()
    if not CONTACT_VALID:
        errors.append("SEC_CONTACT is missing or is not a valid contact email; configure the GitHub Actions secret SEC_CONTACT.")
    for url in (URLS if CONTACT_VALID else []):
        try:
            response = client.get(url, timeout=45)
            response.raise_for_status()
            frame = normalize(response.json(), url)
            used_url = url
            break
        except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
            errors.append(f"{url}: {type(exc).__name__}: {exc}")
    if frame is not None:
        frame.to_csv(csv_path, index=False)
        status = {
            "status": "available", "source": "US Securities and Exchange Commission",
            "source_url": used_url, "records": int(len(frame)),
            "generated_utc": checked, "last_successful_refresh_utc": checked,
            "fallback_used": used_url != URLS[0], "source_errors": errors,
            "coverage_note": "SEC registrants/filers represented by the official SEC ticker directory. This is not a complete worldwide company or exchange master.",
            "worldwide_entity_search": "GLEIF public LEI API is a separate entity-identity source and does not provide financial statements."
        }
        print("GLOBAL ISSUER DIRECTORY:", len(frame), "records; source:", used_url)
    else:
        preserved = csv_path.exists() and csv_path.stat().st_size > 0
        previous_records = 0
        if preserved:
            try:
                previous_records = int(len(pd.read_csv(csv_path, dtype={"cik": str})))
            except Exception:
                preserved = False
        if not preserved:
            pd.DataFrame(columns=COLUMNS).to_csv(csv_path, index=False)
        status = {
            "status": "stale" if preserved else ("configuration_required" if not CONTACT_VALID else "unavailable"),
            "source": "US Securities and Exchange Commission",
            "source_url": URLS[0], "records": previous_records,
            "generated_utc": checked, "last_successful_refresh_utc": None,
            "source_errors": errors,
            "coverage_note": "SEC refresh failed or contact configuration is missing. Cached records are retained when available; otherwise no issuer records are represented as current. This source does not cover every company worldwide.",
            "worldwide_entity_search": "GLEIF public LEI API is a separate entity-identity source and does not provide financial statements."
        }
        print("GLOBAL ISSUER DIRECTORY:", status["status"], "records:", previous_records)
        for error in errors:
            print("SOURCE ERROR:", error)
    (out / "global_directory_status.json").write_text(
        json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    build(parser.parse_args().output_dir)
