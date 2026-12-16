#!/usr/bin/env python3
"""Build a sharded global company/security reference directory from an open GitHub dataset."""
import json
import re
from collections import defaultdict
from pathlib import Path
import requests
import pandas as pd

SOURCE_URL = "https://raw.githubusercontent.com/adanos-software/free-ticker-database/main/data/core_listings.csv"
SOURCE_REPO = "https://github.com/adanos-software/free-ticker-database"
LICENSE = "MIT"

def build(output_dir):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    response = requests.get(SOURCE_URL, timeout=90, headers={"User-Agent": "NSE-Investment-Intelligence/1.0"})
    response.raise_for_status()
    source = out / "global_core_listings_source.csv"
    source.write_bytes(response.content)
    frame = pd.read_csv(source, dtype=str, keep_default_na=False, low_memory=False)
    aliases = {
        "ticker": ["ticker", "symbol"],
        "name": ["name", "company", "company_name"],
        "exchange": ["exchange", "mic", "venue"],
        "asset_type": ["asset_type", "type", "instrument_type"],
        "stock_sector": ["stock_sector", "sector"],
        "etf_category": ["etf_category", "category"],
        "country": ["country"],
        "country_code": ["country_code", "countrycode"],
        "isin": ["isin"],
        "listing_key": ["listing_key", "listingkey"],
        "aliases": ["aliases", "alias"],
    }
    columns = {str(c).strip().lower(): c for c in frame.columns}
    selected = {}
    for target, options in aliases.items():
        for option in options:
            if option in columns:
                selected[target] = columns[option]
                break
    for required in ("ticker", "name", "exchange", "asset_type"):
        if required not in selected:
            raise SystemExit(f"Global source schema missing required field: {required}; columns={list(frame.columns)}")
    rows = []
    for _, row in frame.iterrows():
        item = {k: str(row[v]).strip() if v in selected else "" for k, v in selected.items()}
        item.setdefault("listing_key", item.get("exchange", "") + "::" + item.get("ticker", ""))
        item.setdefault("stock_sector", "")
        item.setdefault("etf_category", "")
        item.setdefault("country", "")
        item.setdefault("country_code", "")
        item.setdefault("isin", "")
        item.setdefault("aliases", "")
        if not item["ticker"] or not item["name"]:
            continue
        item["asset_type"] = item["asset_type"].title()
        rows.append(item)
    shards = defaultdict(dict)
    for item in rows:
        keys = {
            (item["ticker"][:1].upper() if item["ticker"] else "OTHER"),
            (item["name"][:1].upper() if item["name"] else "OTHER"),
        }
        for key in keys:
            key = key if re.fullmatch(r"[A-Z0-9]", key) else "OTHER"
            shards[key][item["listing_key"]] = item
    for key, values in shards.items():
        path = out / f"global_directory_{key}.json"
        path.write_text(json.dumps(list(values.values()), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    manifest = {
        "source": SOURCE_REPO,
        "source_file": "data/core_listings.csv",
        "license": LICENSE,
        "records": len(rows),
        "shards": sorted(shards),
        "generated_at_utc": pd.Timestamp.utcnow().isoformat(),
        "data_note": "Reference listings only; quotes, financial statements and corporate relationships require separate sources."
    }
    (out / "global_directory_manifest.json").write_text(json.dumps(manifest, separators=(",", ":")), encoding="utf-8")
    source.unlink()
    print("GLOBAL DIRECTORY BUILT:", len(rows), "listings across", len(shards), "on-demand shards")
    print("Asset types:", frame[selected["asset_type"]].value_counts().head(10).to_dict())
    print("Manifest:", manifest)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    build(parser.parse_args().output_dir)
