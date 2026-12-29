#!/usr/bin/env python3
"""Release gate for populated, provenance-backed NSE fundamentals and supply-chain data.

This validator deliberately fails closed: file existence, empty schemas, HTTP 403,
skipped sources and unreviewed candidates are not feature completion.
"""
from __future__ import annotations
import argparse, csv, json, sys
from pathlib import Path

def read_json(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size == 0:
        return None
    try: return json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError): return None

def read_csv(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size == 0: return []
    try:
        with p.open(encoding="utf-8-sig", newline="") as f: return list(csv.DictReader(f))
    except (OSError, csv.Error): return []

def nonempty(v): return str(v or "").strip() not in {"", "nan", "None", "null"}

def main(output_dir: str) -> int:
    out=Path(output_dir); checks=[]
    universe=read_csv(out/"market_universe.csv")
    eligible=[r for r in universe if str(r.get("instrument_type","")).upper()=="CASH"
              and str(r.get("asset_class","")).upper()=="EQUITY"
              and str(r.get("series","")).upper() in {"EQ","SM","ST","BE","BZ","E1","E2"}
              and nonempty(r.get("symbol"))]
    symbols={str(r["symbol"]).strip().upper() for r in eligible}

    fundamentals=read_json(out/"fundamentals_data.json") or {}
    companies=fundamentals.get("companies",{}) if isinstance(fundamentals,dict) else {}
    populated=[]
    for symbol, company in companies.items():
        ratios=(company.get("key_ratios") or {}).get("data",[])
        facts=company.get("reported_facts") or {}
        if any(r.get("company_value") is not None for r in ratios) and facts:
            populated.append((symbol,company))
    checks.append(("NSE company fundamentals", len(populated)>=3,
                   f"{len(populated)} companies with calculated ratios and reported facts; minimum 3"))

    primary_linked = []
    for symbol, company in companies.items():
        provenance = company.get("reported_fact_provenance") or {}
        linked = [
            fact for fact in provenance.values()
            if nonempty(fact.get("filing_url")) and nonempty(fact.get("filed_date"))
            and nonempty(fact.get("unit")) and nonempty(fact.get("extraction_provenance"))
        ]
        if len(linked) >= 3 and nonempty(company.get("fiscal_year")):
            primary_linked.append(symbol)
    checks.append(("Primary annual-report provenance", len(primary_linked) >= 3,
                   f"{len(primary_linked)} companies have >=3 facts linked to a filing URL, filing date, fiscal year, units and extraction provenance; minimum 3"))

    classifications=read_csv(out/"company_classification.csv")
    mapped={str(r.get("symbol","")).strip().upper() for r in classifications
            if nonempty(r.get("sector")) and nonempty(r.get("industry")) and nonempty(r.get("source_url"))}
    coverage=(len(mapped & symbols)/len(symbols)) if symbols else 0.0
    checks.append(("Sector + industry classification", bool(symbols) and coverage>=0.90,
                   f"{len(mapped & symbols)}/{len(symbols)} eligible NSE equities mapped ({coverage:.1%}); minimum 90%, sourced"))

    peers=read_json(out/"peer_valuation_data.json") or {}
    groups=peers.get("peer_groups",[]) if isinstance(peers,dict) else []
    company_valuations=peers.get("company_valuations",{}) if isinstance(peers,dict) else {}
    valid_groups=[]
    for group in groups:
        members=group.get("members",[])
        median=group.get("median_metrics") or {}
        counts=group.get("metric_counts") or {}
        member_sources=all(
            symbol in company_valuations
            and nonempty(company_valuations[symbol].get("financial_source_url"))
            and nonempty(company_valuations[symbol].get("classification_source_url"))
            for symbol in members
        )
        comparable=(len(members)>=3 and nonempty(group.get("sector")) and nonempty(group.get("industry"))
                    and nonempty(group.get("fiscal_year")) and nonempty(group.get("reporting_basis"))
                    and any(v is not None for v in median.values())
                    and any(int(v or 0)>=3 for v in counts.values()))
        if comparable and member_sources:
            valid_groups.append(group)
    checks.append(("Comparable-company peer medians", len(valid_groups)>0,
                   f"{len(valid_groups)} peer groups with >=3 actual members and calculated medians"))

    supply=read_json(out/"supply_chain_data.json") or {}
    relationships=supply.get("relationships",[]) if isinstance(supply,dict) else []
    verified=[]
    for row in relationships:
        if (nonempty(row.get("company_symbol")) and nonempty(row.get("counterparty"))
            and nonempty(row.get("source_url")) and nonempty(row.get("source_page"))
            and nonempty(row.get("evidence_excerpt"))):
            verified.append(row)
    candidates=supply.get("candidates",[]) if isinstance(supply,dict) else []
    candidate_evidence=[r for r in candidates if nonempty(r.get("source_url"))
                        and nonempty(r.get("source_page")) and nonempty(r.get("evidence_excerpt"))
                        and nonempty(r.get("counterparty"))]
    checks.append(("Evidence-backed supply-chain search", bool(verified or candidate_evidence),
                   f"{len(verified)} verified relationships; {len(candidate_evidence)} sourced candidates (candidates are not verified)"))
    checks.append(("Verified relationship source integrity", len(verified)==len(relationships) and len(verified)>0,
                   f"{len(verified)}/{len(relationships)} published relationships have URL, page and excerpt; requires at least one"))

    discovery=read_json(out/"supply_chain_discovery_summary.json") or {}
    cached=int(discovery.get("discovery_cache_symbols",0) or 0)
    scanned=int(discovery.get("companies_scanned",0) or 0)
    refreshed=int(discovery.get("companies_refreshed",0) or 0)
    checks.append(("A-Z discovery queue coverage", bool(symbols) and scanned==len(symbols) and cached>=len(symbols),
                   f"{scanned}/{len(symbols)} eligible NSE equities traversed; {cached} cached; {refreshed} refreshed this run"))

    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'BLOCK'} | {name} | {detail}")
    report={"status":"passed" if all(x[1] for x in checks) else "blocked",
            "checks":[{"name":n,"passed":ok,"detail":d} for n,ok,d in checks],
            "eligible_nse_equities":len(symbols),"fundamental_companies":len(populated),
            "classified_companies":len(mapped & symbols),"verified_relationships":len(verified),
            "sourced_candidates":len(candidate_evidence),"discovery_cache_symbols":cached,"companies_scanned":scanned,
            "companies_refreshed_this_run":refreshed,
            "policy":"Missing, empty, stale, unavailable or unproven data never counts as a passed feature."}
    (out/"feature_coverage_status.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    if not all(x[1] for x in checks):
        print("::error::Feature coverage gate blocked release. See output/feature_coverage_status.json")
        return 1
    print("All mandatory data coverage gates passed.")
    return 0

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output-dir",default="output")
    raise SystemExit(main(parser.parse_args().output_dir))
