#!/usr/bin/env python3
"""Fetch NSE Integrated Filing - Financials XBRL for the NSE cash-equity universe.

The adapter is deliberately evidence-first: it stores filing metadata and raw
numeric XBRL facts with context, unit, accession/sequence and source URLs.
It does not guess a company's standardised metric from an unknown taxonomy.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import zipfile
import io
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests

BASE = Path("data/nse_financials")
CACHE = BASE / "cache"
API = "https://www.nseindia.in/api/integrated-filing-results"
PAGE = "https://www.nseindia.in/companies-listing/corporate-integrated-filing"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/134.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": PAGE,
    "Origin": "https://www.nseindia.in",
}
BSE_FILINGS_URL = "https://www.bseindia.com/corporates/Comp_Resultsnew.aspx"
MAX_ISSUERS_PER_RUN = int(os.environ.get("NSE_FINANCIALS_PER_RUN", "100"))
MAX_FILINGS_PER_ISSUER = 8
REQUEST_DELAY = float(os.environ.get("NSE_REQUEST_DELAY", "0.35"))


def automation_permission_granted(value=None) -> bool:
    """NSE terms prohibit automated collection without express written consent."""
    configured = os.environ.get("NSE_DATA_PERMISSION", "") if value is None else value
    return str(configured).strip().lower() == "approved"


def session():
    client = requests.Session()
    client.headers.update(HEADERS)
    # NSE uses session cookies / bot protection. A homepage visit is the
    # supported bootstrap attempt; 403/429 is recorded, never bypassed.
    response = client.get("https://www.nseindia.in/", timeout=20)
    response.raise_for_status()
    return client


def load_universe(path: Path) -> list[dict]:
    frame = pd.read_csv(path, low_memory=False).fillna("")
    required = {"symbol", "asset_class"}
    if not required.issubset(frame.columns):
        raise ValueError(f"market universe missing columns: {sorted(required - set(frame.columns))}")
    if "instrument_type" in frame:
        frame = frame[frame["instrument_type"].astype(str).str.upper().eq("CASH")]
    if "series" in frame:
        frame = frame[frame["series"].astype(str).str.upper().isin({"EQ", "SM", "ST", "BE", "BZ", "E1", "E2"})]
    frame = frame[frame["asset_class"].astype(str).str.contains("equity", case=False)]
    frame = frame.drop_duplicates("symbol")
    name_col = "security_name" if "security_name" in frame else "symbol"
    rows = [{"symbol": str(r["symbol"]).strip().upper(),
             "company_name": str(r.get(name_col) or r["symbol"]).strip()}
            for r in frame.to_dict("records") if str(r["symbol"]).strip()]
    return sorted(rows, key=lambda x: x["symbol"])


def filing_rows(payload) -> list[dict]:
    if not isinstance(payload, dict):
        return []
    rows = payload.get("data", [])
    return rows if isinstance(rows, list) else []


def get_filings(client, issuer: dict) -> tuple[list[dict], int | None]:
    params = {
        "index": "equities", "symbol": issuer["symbol"],
        "issuer": issuer["company_name"], "period_ended": "all",
        "type": "Integrated Filing- Financials", "page": 1, "size": 50,
    }
    response = client.get(API, params=params, timeout=30)
    response.raise_for_status()
    payload = response.json()
    return filing_rows(payload), payload.get("totalCount")


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].split(":")[-1]


def parse_xbrl(xml_bytes: bytes, filing: dict, issuer: dict) -> list[dict]:
    # NSE may publish the XBRL instance directly or inside a ZIP attachment.
    if xml_bytes[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(xml_bytes)) as archive:
            candidates = [n for n in archive.namelist() if n.lower().endswith((".xml", ".xbrl"))]
            if not candidates:
                raise ValueError("XBRL ZIP contains no XML instance")
            xml_bytes = archive.read(candidates[0])
    root = ET.fromstring(xml_bytes)
    contexts = {}
    for element in root.iter():
        if local_name(element.tag) == "context":
            context_id = element.attrib.get("id", "")
            start = end = instant = ""
            for child in element.iter():
                name = local_name(child.tag)
                if name == "startDate":
                    start = (child.text or "").strip()
                elif name == "endDate":
                    end = (child.text or "").strip()
                elif name == "instant":
                    instant = (child.text or "").strip()
            contexts[context_id] = {"period_start": start, "period_end": end or instant,
                                    "period_type": "instant" if instant and not end else "duration"}
    units = {}
    for element in root.iter():
        if local_name(element.tag) == "unit":
            unit_id = element.attrib.get("id", "")
            measure = next((x.text for x in element.iter() if local_name(x.tag) == "measure"), "")
            units[unit_id] = (measure or "").strip()
    output = []
    for element in root.iter():
        context_ref = element.attrib.get("contextRef")
        if not context_ref or context_ref not in contexts or list(element):
            continue
        raw = (element.text or "").strip().replace(",", "")
        if not re.fullmatch(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?", raw):
            continue
        context = contexts[context_ref]
        output.append({
            "symbol": issuer["symbol"], "company_name": issuer["company_name"],
            "concept": local_name(element.tag), "taxonomy": element.tag.split("}")[0].lstrip("{") if "}" in element.tag else "",
            "value": float(raw), "unit": units.get(element.attrib.get("unitRef", ""), ""),
            "decimals": element.attrib.get("decimals"), "scale": element.attrib.get("scale"),
            "sign": element.attrib.get("sign"), "context_id": context_ref,
            **context, "filed_date": filing.get("broadcast_Date") or filing.get("broadcast_dttm") or "",
            "quarter_end": filing.get("qe_Date") or filing.get("period_ended") or context["period_end"],
            "audited": filing.get("audited", ""), "consolidated": filing.get("consolidated", ""),
            "filing_type": filing.get("type_Sub") or filing.get("type") or "",
            "filing_url": filing.get("xbrl") or filing.get("ixbrl") or "",
            "filing_sequence": str(filing.get("seq_Id") or filing.get("seq_id") or ""),
            "source": "NSE Integrated Filing - Financials XBRL",
        })
    return output


def build(output_dir="output", per_run=MAX_ISSUERS_PER_RUN):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    universe = load_universe(out / "market_universe.csv")
    state_path = CACHE / "cursor.json"
    try:
        cursor = int(json.loads(state_path.read_text()).get("cursor", 0))
    except Exception:
        cursor = 0
    selected = universe[cursor:cursor + per_run]
    if len(selected) < per_run and cursor:
        selected += universe[:per_run - len(selected)]
    permission_ok = automation_permission_granted()
    if not permission_ok:
        # Do not make requests, advance the rotation cursor, or republish cached
        # exchange data when the current permission grant is absent.
        selected = []
    client = None
    bootstrap_error = ""
    if not automation_permission_granted():
        bootstrap_error = "NSE_DATA_PERMISSION is not approved. NSE website terms prohibit systematic/automated data collection without express written permission; obtain permission before enabling this connector."
    else:
        try:
            client = session()
        except requests.RequestException as exc:
            bootstrap_error = f"NSE session bootstrap failed: {exc}"
    all_facts, filings_index, issuer_status = [], [], []
    fetched, failed, cached = 0, 0, 0
    for issuer in selected:
        cache_path = CACHE / f"{issuer['symbol']}.json"
        if cache_path.exists():
            try:
                cached_payload = json.loads(cache_path.read_text(encoding="utf-8"))
                refreshed = datetime.fromisoformat(str(cached_payload.get("retrieved_utc", "")))
                if datetime.now(timezone.utc) - refreshed < timedelta(days=7):
                    facts = cached_payload.get("facts", [])
                    all_facts.extend(facts)
                    filings_index.extend(cached_payload.get("filings", []))
                    issuer_status.append({"symbol": issuer["symbol"], "status": "CACHED_FRESH",
                                          "facts": len(facts), "filings": len(cached_payload.get("filings", []))})
                    cached += 1
                    continue
            except Exception:
                pass
        try:
            if client is None:
                raise requests.RequestException(bootstrap_error or "NSE session unavailable")
            rows, total = get_filings(client, issuer)
            issuer_filings, facts = [], []
            for filing in rows[:MAX_FILINGS_PER_ISSUER]:
                url = filing.get("xbrl") or filing.get("ixbrl") or filing.get("attachmentFile")
                if not url:
                    continue
                url = urljoin("https://www.nseindia.in", str(url))
                try:
                    doc = client.get(url, timeout=45)
                    doc.raise_for_status()
                    parsed = parse_xbrl(doc.content, {**filing, "xbrl": url}, issuer)
                    facts.extend(parsed)
                    issuer_filings.append({
                        "symbol": issuer["symbol"], "company_name": issuer["company_name"],
                        "filing_url": url, "quarter_end": filing.get("qe_Date", ""),
                        "broadcast_date": filing.get("broadcast_Date", ""),
                        "audited": filing.get("audited", ""),
                        "consolidated": filing.get("consolidated", ""),
                        "filing_sequence": str(filing.get("seq_Id") or ""),
                        "facts_extracted": len(parsed),
                        "source": "NSE Integrated Filing - Financials",
                    })
                except (requests.RequestException, ET.ParseError, ValueError) as exc:
                    issuer_filings.append({"symbol": issuer["symbol"], "filing_url": url,
                                           "status": "DOCUMENT_UNAVAILABLE", "error": str(exc)[:240]})
                time.sleep(REQUEST_DELAY)
            payload = {"symbol": issuer["symbol"], "company_name": issuer["company_name"],
                       "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                       "total_filings_reported": total, "filings": issuer_filings, "facts": facts}
            cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            all_facts.extend(facts)
            filings_index.extend(issuer_filings)
            issuer_status.append({"symbol": issuer["symbol"], "status": "FETCHED",
                                  "facts": len(facts), "filings": len(issuer_filings),
                                  "total_filings_reported": total})
            fetched += 1
        except (requests.RequestException, ValueError, TypeError) as exc:
            failed += 1
            issuer_status.append({"symbol": issuer["symbol"], "status": "SOURCE_BLOCKED_OR_ERROR",
                                  "error": str(exc)[:240]})
        time.sleep(REQUEST_DELAY)
    next_cursor = (cursor + len(selected)) % max(len(universe), 1) if permission_ok else cursor
    state_path.write_text(json.dumps({"cursor": next_cursor, "universe_size": len(universe)}))
    # Publish the accumulated cache, not just this run's slice.
    all_facts, filings_index = [], []
    for cache_path in (sorted(CACHE.glob("*.json")) if permission_ok else []):
        if cache_path.name == "cursor.json":
            continue
        try:
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
            all_facts.extend(payload.get("facts", []))
            filings_index.extend(payload.get("filings", []))
        except Exception:
            continue
    unique = {}
    for fact in all_facts:
        key = (fact.get("symbol"), fact.get("concept"), fact.get("context_id"),
               fact.get("filing_sequence"), fact.get("filing_url"))
        unique[key] = fact
    facts = list(unique.values())
    (out / "nse_financial_facts.json").write_text(
        json.dumps(facts, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    (out / "nse_financial_filings.json").write_text(
        json.dumps(filings_index, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    status = {
        "status": "available" if facts else "permission_required" if not permission_ok else "source_unavailable" if failed else "awaiting_first_batch",
        "source": "NSE India official Integrated Filing - Financials",
        "source_url": PAGE, "api_endpoint": API, "generated_utc": datetime.now(timezone.utc).isoformat(),
        "nse_equity_universe": len(universe), "cursor_next": next_cursor,
        "issuers_attempted_this_run": len(selected), "issuers_fetched_this_run": fetched,
        "issuers_cached_this_run": cached, "issuers_failed_this_run": failed,
        "issuers_with_facts": len({x.get("symbol") for x in facts}),
        "filing_records": len(filings_index), "numeric_xbrl_facts": len(facts),
        "facts_are_raw": True, "automated_access_permitted": permission_ok,
        "coverage_note": "Raw numeric XBRL facts retain concept, context, unit, period, filing URL and audit/consolidation metadata. Standardised ratios are not calculated until concepts and statement contexts are mapped and validated.",
        "bse_secondary_source": {"status": "LINK_CATALOGUE_ONLY", "url": BSE_FILINGS_URL,
                                 "note": "BSE official results page registered as a secondary source; no undocumented BSE endpoint is called."},
        "errors": ([{"status": "SESSION_BOOTSTRAP", "error": bootstrap_error}] if bootstrap_error else []) + [x for x in issuer_status if x["status"] == "SOURCE_BLOCKED_OR_ERROR"][:20],
    }
    (out / "nse_financials_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    pd.DataFrame(issuer_status).to_csv(out / "nse_financials_batch_status.csv", index=False)
    print("NSE FINANCIALS:", json.dumps({k: status[k] for k in (
        "status", "nse_equity_universe", "issuers_attempted_this_run",
        "issuers_with_facts", "numeric_xbrl_facts", "issuers_failed_this_run")}))
    return status


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--per-run", type=int, default=MAX_ISSUERS_PER_RUN)
    args = parser.parse_args()
    build(args.output_dir, args.per_run)
