#!/usr/bin/env python3
"""Source-backed NSE corporate transaction intelligence for the investment agent."""
from __future__ import annotations
import argparse, json, os, re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import pandas as pd
import requests

HOME="https://www.nseindia.com"
API=HOME+"/api/corporate-announcements"
HEADERS={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36","Accept":"application/json, text/plain, */*","Referer":HOME+"/"}
RULES=[
("acquisition","capital_deployment",5,r"\b(acquir(?:e|es|ed|ing)|acquisition|takeover)\b"),
("stake_purchase","capital_deployment",5,r"\b(stake|equity shares|share capital)\b.{0,100}\b(purchase|acquir|invest|subscribe)\b"),
("strategic_investment","capital_deployment",4,r"\b(strategic investment|investment in|invested in|invests in|venture investment)\b"),
("divestment","capital_release",4,r"\b(divest|divestment|sale of stake|sold.*stake|disposal of|slump sale)\b"),
("merger_amalgamation","strategic_event",4,r"\b(merger|amalgamation|scheme of arrangement)\b"),
("joint_venture","strategic_event",3,r"\b(joint venture|strategic partnership)\b"),
("subsidiary_expansion","strategic_event",2,r"\b(new subsidiary|wholly owned subsidiary|incorporation of subsidiary)\b"),
("buyback","shareholder_return",3,r"\b(buy.?back|share repurchase)\b"),
("capital_raise","funding",3,r"\b(QIP|qualified institutional placement|preferential allotment|rights issue|FPO)\b"),
("promoter_ownership","ownership_signal",3,r"\b(promoter|promoter group).{0,100}\b(acquir|sell|pledge|release|encumber)\b|\b(pledge|release of pledge|invocation of pledge)\b"),
("institutional_ownership","ownership_signal",3,r"\b(shareholding pattern|mutual fund|foreign portfolio investor|FPI|FII|DII)\b"),
("bulk_block_deal","flow_signal",2,r"\b(bulk deal|block deal)\b"),
]
MONEY=re.compile(r"(?:INR|RS\.?|₹)\s*([0-9][0-9,]*(?:\.\d+)?)\s*(crore|cr|lakh|mn|million|bn|billion)?",re.I)
PCT=re.compile(r"([0-9]+(?:\.\d+)?)\s*%")

def classify(text):
    text=re.sub(r"\s+"," ",str(text or "")).strip()
    for event,direction,weight,pattern in RULES:
        if re.search(pattern,text,re.I): return {"event_type":event,"capital_direction":direction,"base_relevance":weight}
    return None

def normalize(row,fetched):
    symbol=str(row.get("symbol") or row.get("sm_symbol") or "").strip().upper()
    desc=str(row.get("desc") or row.get("subject") or row.get("sm_name") or "").strip()
    if not symbol or not re.fullmatch(r"[A-Z0-9&.-]{1,30}",symbol) or not desc: return None
    kind=classify(desc)
    if not kind: return None
    attachment=str(row.get("attchmntFile") or row.get("attachment") or "").strip()
    source=attachment if attachment.startswith("http") else HOME+attachment if attachment.startswith("/") else HOME+"/companies-listing/corporate-filings-announcements"
    money=MONEY.search(desc); pct=PCT.search(desc)
    return {"symbol":symbol,"company_name":str(row.get("sm_name") or symbol),"announcement_date":str(row.get("an_dt") or row.get("date") or ""),
      **kind,"description":desc[:4000],"amount_text":money.group(0) if money else None,
      "stake_percent_mentioned":float(pct.group(1)) if pct else None,"transaction_status":"announcement_status_unverified",
      "source_exchange":"NSE","source_url":source,"source_title":"NSE corporate announcement",
      "source_record_id":str(row.get("seq_id") or row.get("id") or ""),"fetched_at_utc":fetched,
      "verification":"exchange_announcement; completion_and_economic_terms_require_document_review"}

def fetch(days=180):
    now=date.today(); start=now-timedelta(days=max(1,min(days,365)))
    status={"source":API,"status":"unavailable","http_status":None,"from":start.isoformat(),"to":now.isoformat(),"records_received":0}
    # NSE website terms restrict automated collection. Do not make even a
    # session-bootstrap request unless written permission covers this use.
    if os.environ.get("NSE_DATA_PERMISSION", "").strip().lower() != "approved":
        status.update(status="permission_required", permission_required=True,
                      note="Automated NSE corporate-announcement retrieval is disabled until written NSE permission covers collection, storage and intended publication. No NSE request was made.")
        return [], status
    status["permission_required"] = False
    session=requests.Session()
    try:
        home=session.get(HOME,headers=HEADERS,timeout=20); home.raise_for_status()
        response=session.get(API,params={"index":"equities","from_date":start.strftime("%d-%m-%Y"),"to_date":now.strftime("%d-%m-%Y")},headers=HEADERS,timeout=45)
        status["http_status"]=response.status_code; response.raise_for_status()
        rows=response.json()
        if isinstance(rows,dict): rows=rows.get("data",[])
        if not isinstance(rows,list): raise ValueError("Unexpected NSE response shape")
        status.update(status="available",records_received=len(rows),resolved_url=response.url)
        return rows,status
    except Exception as exc:
        status["error"]=f"{type(exc).__name__}: {str(exc)[:400]}"
        return [],status

def prioritize(event):
    score=int(event["base_relevance"]); reasons=[f"event category relevance +{score}"]
    for key,reason in [("amount_text","amount mentioned +1"),("stake_percent_mentioned","stake percentage mentioned +1"),("source_url","source URL available +1")]:
        if event.get(key): score+=1; reasons.append(reason)
    event["research_priority_score"]=min(score,10); event["priority_reasons"]=reasons
    event["agent_caveat"]="Do not infer completion, accretion or BUY/SELL from the announcement alone. Verify filing, consideration, funding, stake, debt, dilution, governance, valuation and subsequent updates."
    return event

def build(output_dir="output",days=180):
    out=Path(output_dir); out.mkdir(parents=True,exist_ok=True)
    raw,status=fetch(days); stamp=datetime.now(timezone.utc).isoformat()
    events=[]; seen=set()
    for row in raw:
        if not isinstance(row,dict): continue
        event=normalize(row,stamp)
        if not event: continue
        key=(event["symbol"],event["announcement_date"],event["description"])
        if key not in seen: seen.add(key); events.append(prioritize(event))
    events.sort(key=lambda x:(x["research_priority_score"],x["announcement_date"]),reverse=True)
    counts={}
    for e in events: counts[e["event_type"]]=counts.get(e["event_type"],0)+1
    payload={"schema_version":"1.0","generated_at_utc":stamp,"coverage_window_days":days,"source_status":status,
      "coverage":{"classified_events":len(events),"companies":len({e["symbol"] for e in events}),"event_type_counts":counts},
      "events":events,"decision_agent_policy":{"purpose":"Event-context and research-priority features; combine with verified financials, valuation, price history and risk.",
      "never":["assume announcement means completed transaction","assume amount is paid or earnings-accretive","convert promoter/FII/DII activity into automatic BUY/SELL","treat unavailable feed as zero activity"],
      "required_checks":["filing and subsequent updates","transaction status, consideration and funding","stake and consolidation impact","debt, dilution and cash-flow impact","related-party and governance review","valuation and market reaction"]},
      "limitations":["NSE public announcements feed only; BSE-only events need a separate adapter.","Keyword classification discovers candidates; it does not verify completion or economic impact.","Quarterly shareholding deltas and participant-level bulk/block deals need dedicated adapters.","Blocked or empty source produces no synthetic events."]}
    (out/"corporate_intelligence.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
    pd.DataFrame(events).to_csv(out/"corporate_intelligence_events.csv",index=False)
    (out/"corporate_intelligence_status.json").write_text(json.dumps({"source_status":status,"coverage":payload["coverage"],"generated_at_utc":stamp},indent=2),encoding="utf-8")
    print(f"CORPORATE INTELLIGENCE: {len(events)} events; source={status['status']}; companies={payload['coverage']['companies']}")
    return payload

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--output-dir",default="output"); p.add_argument("--days",type=int,default=180); a=p.parse_args(); build(a.output_dir,a.days)
