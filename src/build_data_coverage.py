#!/usr/bin/env python3
"""Build a complete NSE equity financial-data coverage catalogue.

Every equity in market_universe.csv is retained, including issuers without
filing data. Missing fields carry a reason, required inputs and official
source endpoints; no missing value is converted to zero or estimated.
"""
import argparse, json, math
from pathlib import Path
import pandas as pd

def json_safe(value):
    """Recursively convert pandas/numpy missing or scalar values for strict JSON."""
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if value is None:
        return None
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (TypeError, ValueError):
            pass
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value

METRICS = {
 "revenue": ("Revenue", ["NSE/BSE annual and quarterly results", "Annual report income statement"]),
 "gross_profit": ("Gross profit", ["Annual report income statement"]),
 "operating_income": ("Operating profit / EBIT", ["Annual report income statement"]),
 "net_income": ("Profit after tax", ["NSE/BSE results", "Annual report"]),
 "total_assets": ("Total assets", ["Annual report balance sheet"]),
 "total_liabilities": ("Total liabilities", ["Annual report balance sheet"]),
 "shareholders_equity": ("Shareholders equity", ["Annual report balance sheet"]),
 "operating_cash_flow": ("Operating cash flow", ["Annual report cash-flow statement"]),
 "capital_expenditure": ("Capital expenditure", ["Annual report cash-flow statement"]),
 "cash_and_equivalents": ("Cash and equivalents", ["Annual report balance sheet"]),
 "short_term_debt": ("Short-term debt", ["Annual report balance sheet"]),
 "long_term_debt": ("Long-term debt", ["Annual report balance sheet"]),
}
VALUATIONS = {
 "P/E": ["latest traded price", "diluted EPS / trailing twelve-month PAT", "weighted average diluted shares"],
 "P/B": ["latest traded price", "paid-up shares", "latest reported shareholders equity"],
 "P/S": ["market capitalisation", "trailing twelve-month revenue"],
 "EV/EBITDA": ["market capitalisation", "total debt", "cash and equivalents", "TTM EBITDA"],
}
OFFICIAL_SOURCES = [
 {"name":"NSE corporate filings", "url":"https://www.nseindia.com/companies-listing/corporate-filings-financial-results"},
 {"name":"BSE corporate announcements", "url":"https://www.bseindia.com/corporates/ann.html"},
 {"name":"NSE security master", "url":"https://www.nseindia.com/"},
 {"name":"Company annual reports", "url":"https://www.nseindia.com/companies-listing/corporate-filings-annual-reports"},
]

def text_value(value, fallback=""):
    if value is None:
        return fallback
    try:
        if pd.isna(value):
            return fallback
    except (TypeError, ValueError):
        pass
    cleaned = str(value).strip()
    return cleaned if cleaned and cleaned.lower() != "nan" else fallback


def finite_number(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def build(output_dir="output"):
 out=Path(output_dir)
 universe=pd.read_csv(out/"market_universe.csv",low_memory=False)
 if "symbol" not in universe.columns:
  raise ValueError("market_universe.csv is missing the required symbol column")
 if "asset_class" not in universe.columns:
  raise ValueError("market_universe.csv is missing the required asset_class column")
 universe["asset_class"]=universe["asset_class"].fillna("").astype(str)
 equities=universe[universe.asset_class.str.contains("equity",case=False)].drop_duplicates("symbol")
 fp=out/"fundamentals_data.json"
 payload=json.loads(fp.read_text(encoding="utf-8")) if fp.exists() else {}
 companies=payload.get("companies",{}) if isinstance(payload,dict) else {}
 records=[]
 for row in equities.to_dict("records"):
  symbol=text_value(row.get("symbol")).upper()
  if not symbol: continue
  fund=companies.get(symbol) or {}
  reported=fund.get("reported_facts",{}) if isinstance(fund,dict) else {}
  ratios_data=fund.get("key_ratios",{}) if isinstance(fund,dict) else {}
  ratio_rows=ratios_data.get("data",[]) if isinstance(ratios_data,dict) else []
  ratios={str(x.get("name","")).upper():x for x in ratio_rows if isinstance(x,dict)}
  facts={}
  for key,(label,sources) in METRICS.items():
   value=reported.get(key)
   facts[key]={"label":label,"value":value,"status":"AVAILABLE" if value is not None else "NOT_SOURCED",
               "required_sources":sources}
  valuation={}
  for key,required in VALUATIONS.items():
   item=ratios.get(key.upper(),{})
   value=item.get("company_value")
   valuation[key]={"value":value,"unit":"x","status":"AVAILABLE" if value is not None else "AWAITING_INPUTS",
                   "missing_inputs":required if value is None else [],"formula":item.get("formula","")}
  available=sum(1 for x in facts.values() if x["value"] is not None)
  market_price=finite_number(row.get("close"))
  records.append({
   "symbol":symbol,"company_name":text_value(row.get("security_name"),symbol),
   "isin":text_value(row.get("isin")),"sector":text_value(row.get("sector")),
   "industry":text_value(row.get("industry")),"market_price":market_price,
   "price_status":"AVAILABLE" if market_price is not None else "AWAITING_LIVE_PRICE",
   "financial_facts":facts,"valuation":valuation,
   "financial_coverage_pct":round(100*available/len(facts),1),
   "company_financial_status":"AVAILABLE" if available else "FILING_DATA_REQUIRED",
   "filing_source":text_value(fund.get("source_url")) if isinstance(fund,dict) else "",
   "last_filed_date":text_value(fund.get("filed_date")) if isinstance(fund,dict) else "",
  })
 summary={"companies":len(records),
          "companies_with_financial_facts":sum(1 for x in records if x["company_financial_status"]=="AVAILABLE"),
          "companies_without_financial_facts":sum(1 for x in records if x["company_financial_status"]!="AVAILABLE"),
          "companies_with_price":sum(1 for x in records if x["price_status"]=="AVAILABLE"),
          "valuation_multiples_populated":sum(1 for x in records for v in x["valuation"].values() if v["value"] is not None),
          "valuation_multiples_expected":len(records)*len(VALUATIONS),
          "policy":"All listed equity rows are retained. NOT_SOURCED and AWAITING_INPUTS are explicit statuses, never zero values.",
          "official_sources":OFFICIAL_SOURCES}
 (out/"company_data_coverage.json").write_text(json.dumps(json_safe({"summary":summary,"companies":records}),ensure_ascii=False,allow_nan=False),encoding="utf-8")
 pd.DataFrame([{"symbol":x["symbol"],"company_name":x["company_name"],"company_financial_status":x["company_financial_status"],"financial_coverage_pct":x["financial_coverage_pct"],"valuation_available":sum(v["value"] is not None for v in x["valuation"].values()),"valuation_expected":len(VALUATIONS),"filing_source":x["filing_source"]} for x in records]).to_csv(out/"company_data_coverage.csv",index=False)
 print("COMPANY DATA COVERAGE:",json.dumps(summary))
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--output-dir",default="output");a=p.parse_args();build(a.output_dir)
