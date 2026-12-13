"""Build sector rotation from official NSE daily all-index reports."""
from __future__ import annotations
import argparse, csv, io, json, re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
from pathlib import Path
import requests

URL="https://archives.nseindia.com/content/indices/ind_close_all_{date}.csv"
HEADERS={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept":"text/csv,*/*","Referer":"https://www.nseindia.com/"}
SECTORS=[
("Auto",["nifty auto"]),("Bank",["nifty bank"]),("Financial Services",["nifty financial services"]),
("FMCG",["nifty fmcg"]),("IT",["nifty it"]),("Media",["nifty media"]),("Metal",["nifty metal"]),
("Pharma",["nifty pharma"]),("PSU Bank",["nifty psu bank"]),("Realty",["nifty realty"]),
("Private Bank",["nifty private bank"]),("Healthcare",["nifty healthcare"]),
("Consumer Durables",["nifty consumer durables"]),("Oil & Gas",["nifty oil & gas","nifty oil and gas"]),
("Chemicals",["nifty chemicals"]),("Capital Markets",["nifty capital markets"]),
("Financial Services ex-Bank",["nifty financial services ex-bank"]),("Services",["nifty services sector"]),
]
EXCLUDE=("midsmall","equal weight","total returns","50:50")

def classify(name):
    low=name.lower().strip()
    if not low.startswith("nifty ") or any(x in low for x in EXCLUDE): return None
    matches=[(len(alias),label) for label,aliases in SECTORS for alias in aliases if alias in low]
    return max(matches)[1] if matches else None

def fetch_day(day):
    try:
        r=requests.get(URL.format(date=day.strftime("%d%m%Y")),headers=HEADERS,timeout=18)
        if r.status_code!=200 or not r.text.strip(): return []
        rows=[]
        for row in csv.DictReader(io.StringIO(r.text)):
            clean={re.sub(r"[^a-z0-9]","",str(k).lower()):v for k,v in row.items() if k}
            name=clean.get("indexname","").strip()
            raw=clean.get("closing",clean.get("close",""))
            try: close=float(str(raw).replace(",","").strip())
            except (ValueError,TypeError): continue
            if name and close>0: rows.append((name,close))
        return rows
    except requests.RequestException: return []

def pct(values,sessions):
    if len(values)<=sessions:return None
    old=values[-sessions-1]
    return (values[-1]/old-1)*100 if old else None

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--output-dir",default="output")
    ap.add_argument("--calendar-days",type=int,default=430)
    args=ap.parse_args()
    days=[date.today()-timedelta(days=i) for i in range(args.calendar_days)]
    histories={}
    with ThreadPoolExecutor(max_workers=10) as pool:
        futures={pool.submit(fetch_day,d):d for d in days}
        for future in as_completed(futures):
            day=futures[future]
            for name,close in future.result():
                histories.setdefault(name,[]).append((day.isoformat(),close))
    for values in histories.values(): values.sort()
    benchmark=histories.get("Nifty 50",[])
    bvals=[v for _,v in benchmark]
    # Pick the canonical index name for each sector, not a similarly named sub-index.
    chosen={}
    for name,values in histories.items():
        sector=classify(name)
        if sector and len(values)>=65:
            current=chosen.get(sector)
            if current is None or ("midsmall" in current[0].lower()): chosen[sector]=(name,values)
    out=[]
    for sector,(name,values) in chosen.items():
        vals=[v for _,v in values]
        r1,r3,r6=pct(vals,21),pct(vals,63),pct(vals,126)
        # Align benchmark to the same number of recent observations.
        b1,b3,b6=pct(bvals,21),pct(bvals,63),pct(bvals,126)
        out.append({"sector":sector,"index_name":name,"as_of":values[-1][0],"close":round(vals[-1],2),
          "return_1m_pct":round(r1,2) if r1 is not None else None,
          "return_3m_pct":round(r3,2) if r3 is not None else None,
          "return_6m_pct":round(r6,2) if r6 is not None else None,
          "relative_1m_pct":round(r1-b1,2) if r1 is not None and b1 is not None else None,
          "relative_3m_pct":round(r3-b3,2) if r3 is not None and b3 is not None else None,
          "relative_6m_pct":round(r6-b6,2) if r6 is not None and b6 is not None else None,
          "observations":len(values)})
    out.sort(key=lambda x:x["relative_3m_pct"] if x["relative_3m_pct"] is not None else -999,reverse=True)
    payload={"source":"NSE daily all-index archive","benchmark":"Nifty 50","as_of":max((x["as_of"] for x in out),default=None),
      "calendar_days_requested":args.calendar_days,"sectors":out,
      "methodology":"Official sector index price returns; relative strength = sector index return minus Nifty 50 price-index return. 21/63/126 trading sessions approximate 1M/3M/6M. Not total-return or constituent-breadth data."}
    folder=Path(args.output_dir);folder.mkdir(parents=True,exist_ok=True)
    (folder/"sector_rotation.json").write_text(json.dumps(payload,separators=(",",":")),encoding="utf-8")
    print("NSE sector indices:",len(out),"as of",payload["as_of"])
    for row in out:print(row["sector"],row["return_3m_pct"],row["relative_3m_pct"])
if __name__=="__main__":main()
