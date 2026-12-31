#!/usr/bin/env python3
"""Collect permitted external validation and research datasets for the NSE terminal.

Primary market data remains NSE exchange archives. Third-party sources are
secondary cross-checks or research-only inputs and never silently overwrite
official observations.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

SOURCE_CATALOGUE = [
    {"id":"nse_official","name":"NSE India","role":"primary","domains":["nseindia.com","nsearchives.nseindia.com","archives.nseindia.com"],"datasets":["bhavcopy OHLCV","corporate actions","financial filings","shareholding","bulk/block deals","F&O files","index data"],"access":"official public archives; respect endpoint terms and access restrictions","url":"https://www.nseindia.com/"},
    {"id":"bse_official","name":"BSE India","role":"primary_cross_exchange","domains":["bseindia.com"],"datasets":["corporate announcements","XBRL financial results","annual reports","shareholding","corporate actions"],"access":"public filings; rate-limit and respect terms","url":"https://www.bseindia.com/"},
    {"id":"sebi","name":"SEBI corporate filings","role":"regulatory","datasets":["governance","shareholding","BRSR","takeover/open-offer disclosures","orders and enforcement"],"access":"public regulatory pages","url":"https://www.sebi.gov.in/curation/corporate_filings.html"},
    {"id":"mca","name":"Ministry of Corporate Affairs","role":"regulatory","datasets":["company master data","public XBRL/company filings where openly accessible"],"access":"public/open datasets only; restricted MCA-21 records excluded","url":"https://www.mca.gov.in/"},
    {"id":"tejhq","name":"TejHQ / tej-bazaar","role":"secondary_market_validation","datasets":["NSE EOD OHLCV since 2010","corporate actions","adjusted prices and delivery data subject to free-key tier"],"access":"public EOD API; free key optional; not live ticks","url":"https://github.com/tejhq/tej-bazaar"},
    {"id":"kaggle","name":"Kaggle datasets","role":"research_only","datasets":["historical OHLCV","intraday samples","factor/indicator datasets","backtest research datasets"],"access":"download only explicitly configured datasets after checking dataset licence, date range, symbol coverage and provenance","url":"https://www.kaggle.com/datasets"},
    {"id":"screener","name":"Screener.in","role":"research_reference_only","datasets":["financial statements","ratios","peer screens","company pages"],"access":"no automated scraping or public mirroring; terms currently restrict copying and public display. Use links or separately licensed/user-authorised exports only","url":"https://www.screener.in/"},
    {"id":"dalalos","name":"DalalOS","role":"optional_secondary_provider","datasets":["financials","shareholding","pledge","insider/block deals","filings","F&O","FII/DII","macro","screening"],"access":"optional API key; free tier quota applies; never make required pipeline dependency","url":"https://dalalos.in/"},
    {"id":"rbi","name":"Reserve Bank of India","role":"macro","datasets":["policy rates","liquidity","banking","credit","FX reference and financial stability"],"access":"official public releases and data","url":"https://www.rbi.org.in/"},
    {"id":"mospi","name":"MoSPI","role":"macro","datasets":["CPI inflation","IIP","GDP","national accounts"],"access":"official public releases","url":"https://www.mospi.gov.in/"},
    {"id":"ppac","name":"PPAC","role":"macro","datasets":["Indian crude basket","petroleum consumption","energy imports"],"access":"official public releases","url":"https://ppac.gov.in/"},
    {"id":"amfi","name":"AMFI","role":"funds","datasets":["mutual fund NAV","industry AUM and flows"],"access":"public NAV files and reports","url":"https://www.amfiindia.com/"},
    {"id":"nsdl","name":"NSDL","role":"flows","datasets":["FPI investment and flows"],"access":"public reports","url":"https://www.nsdl.co.in/"},
    {"id":"nifty_indices","name":"NSE Indices","role":"benchmark","datasets":["index constituents","methodologies","factsheets","TRI"],"access":"public factsheets and historical data","url":"https://www.niftyindices.com/"},
    {"id":"fred_worldbank","name":"FRED / World Bank","role":"global_macro","datasets":["rates","inflation","FX","commodity and macro series"],"access":"public APIs; observe provider terms","url":"https://fred.stlouisfed.org/"},
    {"id":"company_ir","name":"Issuer investor relations","role":"primary_disclosure","datasets":["annual reports","investor presentations","earnings-call transcripts","ESG/BRSR","order book and operating metrics"],"access":"public issuer disclosures; preserve original links and page evidence","url":"https://www.nseindia.com/"},
]

def load_universe(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, low_memory=False).fillna("")
    if "symbol" not in frame:
        raise ValueError("market_universe.csv has no symbol column")
    if "asset_class" in frame:
        frame = frame[frame["asset_class"].astype(str).str.contains("equity", case=False)]
    if "instrument_type" in frame:
        frame = frame[frame["instrument_type"].astype(str).str.upper().eq("CASH")]
    if "series" in frame:
        frame = frame[frame["series"].astype(str).str.upper().isin({"EQ","BE","BZ","SM","ST","E1","E2"})]
    frame["symbol"] = frame["symbol"].astype(str).str.strip().str.upper()
    frame = frame[frame["symbol"].ne("")].drop_duplicates("symbol")
    return frame

def collect_tejhq(universe: pd.DataFrame, output: Path, limit: int) -> dict:
    status = {"provider":"TejHQ","status":"NOT_CONFIGURED","rows":0,"symbols_requested":0,"errors":[]}
    try:
        from tej import Client
    except ImportError:
        status["status"] = "SDK_NOT_INSTALLED"
        return status
    key = os.environ.get("TEJHQ_API_KEY", "").strip()
    client = Client(api_key=key) if key else Client()
    symbols = universe["symbol"].head(max(1, min(limit, 450))).tolist()
    status["symbols_requested"] = len(symbols)
    rows = []
    for symbol in symbols:
        try:
            records = client.ohlcv(symbol, "nse")
            if not isinstance(records, list):
                raise ValueError("Unexpected response type")
            for row in records:
                if not isinstance(row, dict) or not row.get("date"):
                    continue
                rows.append({"symbol":symbol,"date":row.get("date"),"open":row.get("open"),"high":row.get("high"),"low":row.get("low"),"close":row.get("close"),"volume":row.get("volume"),"source":"TejHQ secondary EOD","source_url":"https://github.com/tejhq/tej-bazaar"})
        except Exception as exc:
            status["errors"].append({"symbol":symbol,"error":str(exc)[:180]})
    if rows:
        df = pd.DataFrame(rows).drop_duplicates(["symbol","date"], keep="last")
        df.to_csv(output / "tejhq_eod_validation.csv", index=False)
        status.update({"status":"AVAILABLE","rows":len(df),"symbols_returned":int(df["symbol"].nunique()),"first_date":str(df["date"].min()),"last_date":str(df["date"].max()),"file":"tejhq_eod_validation.csv"})
    else:
        status["status"] = "NO_DATA"
    return status

def inspect_kaggle_datasets(output: Path) -> dict:
    """Optional Kaggle ingestion. Dataset slugs must be explicitly allowlisted by env."""
    raw = os.environ.get("KAGGLE_DATASET_SLUGS", "").strip()
    if not raw:
        return {"provider":"Kaggle","status":"NOT_CONFIGURED","datasets":[],"note":"Set KAGGLE_DATASET_SLUGS to an explicit comma-separated allowlist; credentials are required."}
    if not (os.environ.get("KAGGLE_API_TOKEN") or (os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY"))):
        return {"provider":"Kaggle","status":"CREDENTIALS_MISSING","datasets":[]}
    root = Path("data/external/kaggle")
    root.mkdir(parents=True, exist_ok=True)
    entries = []
    for slug in [x.strip() for x in raw.split(",") if x.strip()]:
        if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+", slug):
            entries.append({"slug":slug,"status":"INVALID_SLUG"}); continue
        target = root / slug.replace("/", "__")
        target.mkdir(parents=True, exist_ok=True)
        try:
            meta = subprocess.run(["kaggle","datasets","metadata",slug,"-p",str(target)],capture_output=True,text=True,timeout=90)
            if meta.returncode:
                entries.append({"slug":slug,"status":"METADATA_FAILED","error":meta.stderr[-500:]}); continue
            metadata_path = target / "dataset-metadata.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
            licenses = metadata.get("licenses") or []
            license_name = str(metadata.get("licenseName") or (licenses[0].get("name", "") if isinstance(licenses, list) and licenses and isinstance(licenses[0], dict) else ""))
            if not any(x in license_name.lower() for x in ("cc0","cc by 4.0","creativecommons attribution 4.0")):
                entries.append({"slug":slug,"status":"BLOCKED_LICENSE_REVIEW","license":license_name,"metadata":metadata,"note":"Not downloaded: explicit permissive licence not established."}); continue
            dl = subprocess.run(["kaggle","datasets","download","-d",slug,"-p",str(target),"--unzip"],capture_output=True,text=True,timeout=300)
            entries.append({"slug":slug,"status":"DOWNLOADED" if dl.returncode == 0 else "DOWNLOAD_FAILED","license":license_name,"metadata":metadata,"error":dl.stderr[-500:] if dl.returncode else ""})
        except Exception as exc:
            entries.append({"slug":slug,"status":"ERROR","error":str(exc)[:300]})
    return {"provider":"Kaggle","status":"REVIEWED" if entries else "NOT_CONFIGURED","datasets":entries,"storage":"data/external/kaggle (not published to public site)"}

def build(output_dir="output", tej_limit=250):
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    universe_path = out / "market_universe.csv"
    universe = load_universe(universe_path) if universe_path.exists() else pd.DataFrame(columns=["symbol"])
    tej = collect_tejhq(universe, out, tej_limit) if len(universe) else {"provider":"TejHQ","status":"UNIVERSE_MISSING","rows":0}
    kaggle = inspect_kaggle_datasets(out)
    catalogue = {
        "schema_version":"1.0",
        "generated_utc":datetime.now(timezone.utc).isoformat(),
        "primary_data_policy":"NSE/BSE issuer and exchange disclosures remain source-of-record; third-party feeds are secondary validation or research-only.",
        "sources":SOURCE_CATALOGUE,
        "connectors":{"tejhq":tej,"kaggle":kaggle,
            "screener":{"status":"REFERENCE_ONLY","note":"No automated scraping/public mirroring. Use official filings or separately licensed data."},
            "dalalos":{"status":"OPTIONAL_NOT_CONFIGURED","note":"API key and quota not supplied; keep optional."}},
        "research_controls":["dataset licence and redistribution rights","symbol/ISIN mapping","point-in-time availability","corporate-action adjustment","revision history","timestamp and source URL","unit/currency normalization","survivorship-bias checks","duplicate and stale-record checks"],
    }
    (out/"external_data_sources.json").write_text(json.dumps(catalogue,ensure_ascii=False,indent=2),encoding="utf-8")
    status={"status":"BUILT","source_count":len(SOURCE_CATALOGUE),"tejhq":tej,"kaggle":{k:v for k,v in kaggle.items() if k!="datasets"},"generated_utc":catalogue["generated_utc"]}
    (out/"external_data_sources_status.json").write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(status,ensure_ascii=False))
    return status

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output-dir",default="output")
    parser.add_argument("--tej-limit",type=int,default=int(os.environ.get("TEJHQ_VALIDATION_LIMIT","250")))
    args=parser.parse_args()
    build(args.output_dir,args.tej_limit)
