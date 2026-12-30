#!/usr/bin/env python3
"""Build source-aware AI investment intelligence from verified NSE research inputs.

No LLM calls are made in CI. The debate is an evidence brief with a deterministic
judge; Claude can be added by a private server-side service later. Optional
insider and transcript feeds are never inferred from price data.
"""
import csv
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

OUT = Path("output")
PURCHASE_WORDS = ("buy", "purchase", "acquisition", "acquired")
NEGATIVE = {"decline", "weak", "pressure", "uncertain", "challenging", "risk", "loss", "slowdown", "headwind", "difficult"}
POSITIVE = {"growth", "strong", "improve", "improved", "record", "expansion", "resilient", "profit", "opportunity", "demand"}
HEDGE = {"may", "might", "could", "uncertain", "possibly", "perhaps", "challenging", "risk"}

def read_csv(path):
    p = Path(path)
    if not p.exists(): return []
    with p.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def read_json(path, fallback):
    p = Path(path)
    if not p.exists(): return fallback
    try: return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError): return fallback

def number(value):
    try:
        x = float(value)
        return x if x == x and abs(x) != float("inf") else None
    except (TypeError, ValueError): return None

def norm_symbol(row):
    return str(row.get("symbol") or row.get("ticker") or row.get("nse_symbol") or "").strip().upper()

def parse_date(value):
    try: return datetime.fromisoformat(str(value)[:10]).date()
    except (TypeError, ValueError): return None

def build_debates(metrics, fundamentals):
    companies = fundamentals.get("companies", {}) if isinstance(fundamentals, dict) else {}
    debates = []
    for row in metrics:
        symbol = norm_symbol(row)
        if not symbol: continue
        score = number(row.get("quant_score_0_100", row.get("score")))
        ret = number(row.get("return_6m_pct", row.get("return_120d_pct")))
        sharpe = number(row.get("sharpe_60d"))
        drawdown = number(row.get("max_drawdown_full_history_pct", row.get("max_drawdown_200d_pct")))
        rsi = number(row.get("rsi14"))
        bull, bear = [], []
        if score is not None and score >= 60: bull.append(f"Quant screen score is {score:.1f}/100.")
        elif score is not None: bear.append(f"Quant screen score is {score:.1f}/100, below the 60-point research threshold.")
        if ret is not None:
            (bull if ret > 0 else bear).append(f"Six-month / available medium-term return is {ret:.2f}%.")
        if sharpe is not None:
            (bull if sharpe > 1 else bear).append(f"60-session Sharpe ratio is {sharpe:.2f}.")
        if drawdown is not None:
            (bear if drawdown <= -25 else bull).append(f"Maximum drawdown in the supplied window is {drawdown:.2f}%.")
        if rsi is not None and rsi >= 70: bear.append(f"RSI is {rsi:.1f}, indicating an extended momentum reading.")
        elif rsi is not None and 45 <= rsi <= 65: bull.append(f"RSI is {rsi:.1f}, within a neutral-to-positive momentum band.")
        f = companies.get(symbol, {}) if isinstance(companies, dict) else {}
        coverage = f.get("coverage_pct") if isinstance(f, dict) else None
        if coverage is None and isinstance(f, dict): coverage = f.get("financial_coverage_pct")
        if number(coverage) is None: bear.append("Issuer financial-statement coverage is not sufficiently mapped for this symbol.")
        else: bull.append(f"Mapped financial input coverage is {number(coverage):.1f}%; individual facts still require source review.")
        bscore = min(100, max(0, 50 + 8 * len(bull) - 5 * len(bear)))
        rscore = min(100, max(0, 50 + 8 * len(bear) - 5 * len(bull)))
        judge = "BULL CASE" if bscore >= rscore + 10 else "BEAR CASE" if rscore >= bscore + 10 else "INCONCLUSIVE"
        debates.append({"symbol": symbol, "as_of": row.get("trading_date") or row.get("as_of"),
            "bull_case": bull, "bear_case": bear, "judge": judge,
            "bull_evidence_score": round(bscore, 1), "bear_evidence_score": round(rscore, 1),
            "judge_method": "Deterministic evidence-count rubric; not an LLM verdict or investment recommendation.",
            "data_note": "Only supplied NSE quantitative fields and mapped financial coverage are used. Missing evidence is not treated as negative fundamentals."})
    return debates

def build_insider_clusters(rows):
    valid, rejected = [], 0
    for row in rows:
        symbol = norm_symbol(row)
        dt = parse_date(row.get("transaction_date") or row.get("date") or row.get("transactionDate"))
        kind = str(row.get("transaction_type") or row.get("type") or "").lower()
        person = str(row.get("person") or row.get("insider_name") or row.get("name") or "").strip()
        if not symbol or not dt or not person or not any(w in kind for w in PURCHASE_WORDS):
            rejected += 1; continue
        valid.append({"symbol":symbol,"date":dt,"person":person,"transaction_type":kind,
                      "value":number(row.get("value") or row.get("transaction_value"))})
    clusters=[]
    by_symbol=defaultdict(list)
    for row in valid: by_symbol[row["symbol"]].append(row)
    for symbol, items in by_symbol.items():
        items.sort(key=lambda x:x["date"])
        for anchor in items:
            window=[x for x in items if anchor["date"] <= x["date"] <= anchor["date"]+timedelta(days=30)]
            people=sorted({x["person"] for x in window})
            if len(people)>=2:
                clusters.append({"symbol":symbol,"window_start":anchor["date"].isoformat(),
                    "window_end":(anchor["date"]+timedelta(days=30)).isoformat(),
                    "distinct_buyers":len(people),"buyers":people,
                    "transactions":len(window),"total_reported_value":round(sum(x["value"] or 0 for x in window),2) if all(x["value"] is not None for x in window) else None})
                break
    return {"status":"available" if rows else "awaiting_authorised_source",
            "source_file":"insider_transactions.csv","input_rows":len(rows),
            "valid_purchase_records":len(valid),"rejected_or_non_purchase_records":rejected,
            "clusters":clusters,"note":"Only supplied transaction disclosures are analysed. No cluster is inferred from price or volume."}

def build_earnings(rows):
    results=[]
    for row in rows:
        symbol=norm_symbol(row)
        transcript=str(row.get("transcript_text") or row.get("transcript") or "").strip()
        if not symbol or not transcript: continue
        words=re.findall(r"[a-zA-Z']+",transcript.lower())
        if len(words)<80: continue
        pos=sum(w in POSITIVE for w in words); neg=sum(w in NEGATIVE for w in words); hedge=sum(w in HEDGE for w in words)
        denom=max(1,len(words))
        audio=number(row.get("audio_stress_score"))
        results.append({"symbol":symbol,"call_date":row.get("call_date") or row.get("date"),
            "word_count":len(words),"positive_language_per_100_words":round(pos/denom*100,2),
            "negative_language_per_100_words":round(neg/denom*100,2),
            "hedging_language_per_100_words":round(hedge/denom*100,2),
            "audio_stress_score":audio,
            "method":"Experimental dictionary-based transcript language features; not FinBERT, acoustic emotion recognition, or a validated stress measure."})
    return {"status":"available" if rows else "awaiting_authorised_source",
        "source_file":"earnings_call_transcripts.csv","input_rows":len(rows),
        "analysed_calls":len(results),"calls":results,
        "note":"Audio stress requires lawfully obtained audio, consent/rights review and a validated acoustic model. Transcript wording alone cannot establish a speaker's emotional state."}

def main():
    metrics=read_csv(OUT/"quantitative_stock_metrics.csv")
    fundamentals=read_json(OUT/"fundamentals_data.json",{})
    insider_rows=read_csv(OUT/"insider_transactions.csv")
    transcript_rows=read_csv(OUT/"earnings_call_transcripts.csv")
    payload={"generated_utc":datetime.utcnow().replace(microsecond=0).isoformat()+"Z",
        "status":"available" if metrics else "awaiting_quant_data",
        "bull_bear":{"status":"available" if metrics else "awaiting_quant_data",
            "debates":build_debates(metrics,fundamentals),
            "note":"Evidence-led deterministic debate scaffolding. Claude API integration requires a private server-side key; no API key is embedded in the public Pages site."},
        "insider_cluster_radar":build_insider_clusters(insider_rows),
        "earnings_call_language":build_earnings(transcript_rows),
        "guardrails":["No fabricated insider trades or earnings transcripts.",
            "No public client-side Claude API key.",
            "No automatic buy/sell orders.",
            "Judge scores are research heuristics, not validated forecasts."]}
    OUT.mkdir(exist_ok=True)
    (OUT/"ai_investment_intelligence.json").write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False),encoding="utf-8")
    print("AI investment intelligence:",payload["status"],
          "debates",len(payload["bull_bear"]["debates"]),
          "insider clusters",len(payload["insider_cluster_radar"]["clusters"]),
          "earnings calls",payload["earnings_call_language"]["analysed_calls"])
if __name__=="__main__": main()
