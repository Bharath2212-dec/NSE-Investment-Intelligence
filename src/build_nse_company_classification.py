#!/usr/bin/env python3
"""Build a sourced NSE sector/industry master from the official equity quote API."""
from __future__ import annotations
import argparse, json, math, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

NSE_HOME = "https://www.nseindia.com"
QUOTE_URL = "https://www.nseindia.com/api/quote-equity"
MAX_REFRESH_PER_RUN = 300
CACHE_TTL_DAYS = 30
COLUMNS = ["symbol","company_name","isin","macro_sector","sector","industry","basic_industry",
           "face_value","issued_size","last_price","source_url","checked_at","source_status"]

def make_session():
    client=requests.Session()
    retry=Retry(total=3,connect=3,read=2,backoff_factor=1.2,status_forcelist=(429,500,502,503,504),
                allowed_methods=("GET",),respect_retry_after_header=True)
    client.mount("https://",HTTPAdapter(max_retries=retry))
    client.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
                           "Accept":"application/json, text/plain, */*","Referer":"https://www.nseindia.com/","Origin":"https://www.nseindia.com"})
    try:
        response=client.get(NSE_HOME,timeout=15); response.raise_for_status()
        return client,True
    except requests.RequestException as exc:
        print("NSE company-profile session unavailable:",str(exc)[:180]); return client,False

def eligible_companies(path):
    frame=pd.read_csv(path,low_memory=False).fillna("")
    required={"symbol","security_name","instrument_type","asset_class","series"}
    if not required.issubset(frame.columns):
        raise ValueError(f"market_universe.csv missing columns: {sorted(required-set(frame.columns))}")
    frame=frame[frame["instrument_type"].astype(str).str.upper().eq("CASH")
                & frame["asset_class"].astype(str).str.upper().eq("EQUITY")
                & frame["series"].astype(str).str.upper().isin({"EQ","SM","ST","BE","BZ","E1","E2"})].copy()
    frame["symbol"]=frame["symbol"].astype(str).str.strip().str.upper()
    frame["security_name"]=frame["security_name"].astype(str).str.strip()
    frame=frame[frame["symbol"].ne("") & frame["symbol"].ne("NAN")].drop_duplicates("symbol")
    return {r["symbol"]:r["security_name"] for r in frame.to_dict("records")}

def number(value):
    try:
        result=float(str(value).replace(",","")); return result if math.isfinite(result) else None
    except (TypeError,ValueError): return None

def parse_quote(symbol,company_name,payload,checked_at):
    info=payload.get("info") or {}; industry_info=payload.get("industryInfo") or {}
    security=payload.get("securityInfo") or {}; price=payload.get("priceInfo") or {}
    sector=str(industry_info.get("sector") or "").strip()
    industry=str(industry_info.get("industry") or info.get("industry") or "").strip()
    return {"symbol":symbol,"company_name":company_name or str(info.get("companyName") or symbol),
            "isin":str(info.get("isin") or "").strip(),"macro_sector":str(industry_info.get("macro") or "").strip(),
            "sector":sector,"industry":industry,"basic_industry":str(industry_info.get("basicIndustry") or "").strip(),
            "face_value":number(security.get("faceValue")),"issued_size":number(security.get("issuedSize")),
            "last_price":number(price.get("lastPrice")),"source_url":f"{QUOTE_URL}?symbol={symbol}",
            "checked_at":checked_at,"source_status":"available" if sector and industry else "partial_classification"}

def read_cache(path):
    try:
        data=json.loads(path.read_text(encoding="utf-8")); return data if isinstance(data,dict) else {}
    except (OSError,ValueError): return {}

def build(output_dir):
    out=Path(output_dir); out.mkdir(parents=True,exist_ok=True)
    cache_dir=Path("data/company_classification_cache"); cache_dir.mkdir(parents=True,exist_ok=True)
    companies=eligible_companies(out/"market_universe.csv"); now=datetime.now(timezone.utc)
    cache={}; stale=[]
    for symbol,name in companies.items():
        path=cache_dir/f"{symbol}.json"; record=read_cache(path)
        if record.get("source_status")=="available":
            try:
                checked=datetime.fromisoformat(record.get("checked_at","").replace("Z","+00:00"))
                if checked>now-timedelta(days=CACHE_TTL_DAYS): cache[symbol]=record; continue
            except (TypeError,ValueError): pass
        stale.append((symbol,name,path,record))
    stale.sort(key=lambda item:item[3].get("checked_at",""))
    refresh=stale[:MAX_REFRESH_PER_RUN]; client,ready=make_session(); refreshed=0
    for symbol,name,path,old in refresh:
        if not ready: break
        try:
            response=client.get(QUOTE_URL,params={"symbol":symbol},timeout=18); response.raise_for_status()
            record=parse_quote(symbol,name,response.json(),now.isoformat())
            cache[symbol]=record; path.write_text(json.dumps(record,ensure_ascii=False),encoding="utf-8")
            refreshed+=1
            if refreshed%25==0: print(f"NSE classification refresh: {refreshed}/{len(refresh)}")
        except (requests.RequestException,ValueError,TypeError) as exc:
            if old: cache[symbol]=old
            else: cache[symbol]={"symbol":symbol,"company_name":name,"isin":"","macro_sector":"","sector":"",
                                 "industry":"","basic_industry":"","face_value":None,"issued_size":None,"last_price":None,
                                 "source_url":f"{QUOTE_URL}?symbol={symbol}","checked_at":"",
                                 "source_status":f"unavailable: {type(exc).__name__}"}
            print(f"NSE classification {symbol} unavailable: {str(exc)[:120]}")
        time.sleep(0.12)
    for symbol,name,path,old in refresh:
        if symbol not in cache:
            cache[symbol]=old or {"symbol":symbol,"company_name":name,"isin":"","macro_sector":"","sector":"",
                                  "industry":"","basic_industry":"","face_value":None,"issued_size":None,"last_price":None,
                                  "source_url":f"{QUOTE_URL}?symbol={symbol}","checked_at":"","source_status":"pending_refresh"}
    for symbol,name,path,old in stale[len(refresh):]:
        if old: cache[symbol]=old
        else: cache[symbol]={"symbol":symbol,"company_name":name,"isin":"","macro_sector":"","sector":"","industry":"",
                             "basic_industry":"","face_value":None,"issued_size":None,"last_price":None,
                             "source_url":f"{QUOTE_URL}?symbol={symbol}","checked_at":"","source_status":"pending_refresh"}
    rows=[cache.get(symbol) or {"symbol":symbol,"company_name":name,"source_status":"pending_refresh"} for symbol,name in companies.items()]
    frame=pd.DataFrame(rows)
    for col in COLUMNS:
        if col not in frame: frame[col]=""
    frame[COLUMNS].to_csv(out/"company_classification.csv",index=False)
    mapped=frame[frame["sector"].astype(str).str.strip().ne("") & frame["industry"].astype(str).str.strip().ne("")
                 & frame["source_url"].astype(str).str.startswith(("https://","http://"))]
    status={"status":"available" if len(mapped) else "unavailable","source":"Official NSE quote-equity API",
            "source_url":"https://www.nseindia.com/api/quote-equity?symbol={SYMBOL}",
            "eligible_nse_equities":len(companies),"classified_companies":int(len(mapped)),
            "coverage_pct":round(100*len(mapped)/len(companies),2) if companies else 0,
            "refreshed_this_run":refreshed,"pending_or_stale":max(0,len(companies)-len(mapped)),
            "cache_ttl_days":CACHE_TTL_DAYS,"max_refresh_per_run":MAX_REFRESH_PER_RUN}
    (out/"company_classification_status.json").write_text(json.dumps(status,indent=2),encoding="utf-8")
    print("NSE company classification:",json.dumps(status))
    if not companies: raise SystemExit("No eligible NSE cash-equity companies available for classification.")

if __name__=="__main__":
    parser=argparse.ArgumentParser(); parser.add_argument("--output-dir",default="output")
    build(parser.parse_args().output_dir)
