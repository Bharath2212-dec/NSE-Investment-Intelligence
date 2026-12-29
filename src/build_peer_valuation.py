#!/usr/bin/env python3
"""Calculate NSE peer valuation multiples from same-period reported facts and NSE data."""
from __future__ import annotations
import argparse, json, math
from collections import defaultdict
from pathlib import Path
from statistics import median
import pandas as pd

def num(value):
    try:
        result=float(value)
        return result if math.isfinite(result) else None
    except (TypeError,ValueError):
        return None

def load_json(path, default):
    try: return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError,ValueError): return default

def build(output_dir):
    out=Path(output_dir)
    fundamentals=load_json(out/"fundamentals_data.json",{})
    companies=fundamentals.get("companies",{}) if isinstance(fundamentals,dict) else {}
    classification_path=out/"company_classification.csv"
    universe_path=out/"market_universe.csv"
    if not classification_path.is_file() or not universe_path.is_file():
        raise SystemExit("Company classification and market universe are required for peer valuation.")
    classification=pd.read_csv(classification_path,dtype=str).fillna("")
    universe=pd.read_csv(universe_path,low_memory=False).fillna("")
    universe=universe[
        universe["instrument_type"].astype(str).str.upper().eq("CASH")
        & universe["asset_class"].astype(str).str.upper().eq("EQUITY")
        & universe["series"].astype(str).str.upper().isin({"EQ","SM","ST","BE","BZ","E1","E2"})
    ].copy()
    universe["series_priority"]=universe["series"].astype(str).str.upper().map({"EQ":0,"SM":1,"ST":2,"BE":3,"BZ":4,"E1":5,"E2":6}).fillna(99)
    universe=universe.sort_values(["series_priority","symbol"]).drop_duplicates("symbol",keep="first")
    prices={str(r["symbol"]).strip().upper():num(r.get("close")) for r in universe.to_dict("records")}
    classes={str(r["symbol"]).strip().upper():r for r in classification.to_dict("records")}
    grouped=defaultdict(list)
    company_metrics={}
    for symbol,company in companies.items():
        symbol=str(symbol).strip().upper()
        cls=classes.get(symbol,{})
        sector=str(cls.get("sector","")).strip()
        industry=str(cls.get("industry","")).strip()
        if not sector or not industry or not str(cls.get("source_url","")).startswith(("https://","http://")):
            continue
        facts=company.get("reported_facts") or {}
        close=prices.get(symbol)
        shares=num(cls.get("issued_size"))
        equity=num(facts.get("shareholders_equity"))
        revenue=num(facts.get("revenue"))
        eps=num(facts.get("diluted_eps"))
        if eps is None: eps=num(facts.get("basic_eps"))
        market_cap=(close*shares/10_000_000) if close is not None and shares is not None and shares>0 else None
        metrics={
            "P/E": close/eps if close is not None and eps is not None and eps>0 else None,
            "P/B": market_cap/equity if market_cap is not None and equity is not None and equity>0 else None,
            "P/S": market_cap/revenue if market_cap is not None and revenue is not None and revenue>0 else None,
        }
        metrics={k:round(v,4) if v is not None and math.isfinite(v) else None for k,v in metrics.items()}
        period=str(company.get("fiscal_year") or "").strip()
        basis=str(company.get("reporting_basis") or "").strip()
        if not period or not basis or not any(v is not None for v in metrics.values()):
            continue
        row={"symbol":symbol,"company_name":str(company.get("company_name") or symbol),
             "sector":sector,"industry":industry,"fiscal_year":period,"reporting_basis":basis,
             "close_eod":close,"issued_size_shares":shares,"market_cap_inr_crore":round(market_cap,4) if market_cap is not None else None,
             "metrics":metrics,"financial_source_url":company.get("source_url",""),
             "related_report_url":next((p.get("related_report_url","") for p in (company.get("reported_fact_provenance") or {}).values() if p.get("related_report_url")),""),
             "classification_source_url":cls.get("source_url","")}
        company_metrics[symbol]=row
        grouped[(sector,industry,period,basis)].append(row)
    peer_groups=[]
    for (sector,industry,period,basis),members in sorted(grouped.items()):
        median_metrics={}; metric_counts={}
        for metric in ("P/E","P/B","P/S"):
            values=[m["metrics"][metric] for m in members if m["metrics"].get(metric) is not None]
            metric_counts[metric]=len(values)
            if len(values)>=3: median_metrics[metric]=round(median(values),4)
        if len(members)>=3 and median_metrics:
            peer_groups.append({"sector":sector,"industry":industry,"fiscal_year":period,
                                "reporting_basis":basis,"peer_count":len(members),
                                "members":[m["symbol"] for m in members],
                                "median_metrics":median_metrics,"metric_counts":metric_counts,
                                "methodology":"Median of positive, available multiples only; same NSE industry, fiscal year and reporting basis. P/E=EOD close/EPS; P/B=market cap/reported equity; P/S=market cap/reported revenue. EV/EBITDA is omitted until EBITDA and full enterprise-value inputs are directly supported."})
    payload={"status":"available" if peer_groups else "partial_or_unavailable",
             "source":"NSE EOD market close + official NSE quote-equity issued shares + annual-report extracted financial facts",
             "peer_groups":peer_groups,"company_valuations":company_metrics,
             "coverage":{"companies_with_valuation_inputs":len(company_metrics),"peer_groups":len(peer_groups)},
             "limitations":["Market cap is derived from NSE EOD close multiplied by NSE issued shares.","Financial statements are from the attributed public annual-report extraction dataset and require issuer-report spot checks.","EV/EBITDA is not calculated without a defensible EBITDA and enterprise-value bridge.","Missing or non-positive denominators suppress a multiple; no values are imputed."]}
    (out/"peer_valuation_data.json").write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False),encoding="utf-8")
    status={"status":payload["status"],"companies_with_valuation_inputs":len(company_metrics),
            "peer_groups":len(peer_groups),"companies_in_peer_groups":sum(g["peer_count"] for g in peer_groups),
            "valuation_multiples":["P/E","P/B","P/S"],"not_calculated":["EV/EBITDA"]}
    (out/"peer_valuation_status.json").write_text(json.dumps(status,indent=2),encoding="utf-8")
    print("NSE peer valuation:",json.dumps(status))

if __name__=="__main__":
    parser=argparse.ArgumentParser(); parser.add_argument("--output-dir",default="output")
    build(parser.parse_args().output_dir)
