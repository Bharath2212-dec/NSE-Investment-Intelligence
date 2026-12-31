#!/usr/bin/env python3
"""Seven evidence-bounded NSE trading research specialists.

Uses only datasets already produced by the NSE pipeline. EOD-only inputs cannot
support intraday session or execution claims; journal and external macro inputs
are optional and remain explicitly pending when absent.
"""
from __future__ import annotations
import argparse, csv, json
from datetime import datetime, timezone
from pathlib import Path

def read_json(path, default):
    try: return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError): return default

def read_rows(path):
    try:
        with Path(path).open(newline="", encoding="utf-8-sig") as f: return list(csv.DictReader(f))
    except OSError: return []

def number(v):
    try:
        x=float(v)
        return x if x==x and abs(x)!=float("inf") else None
    except (TypeError,ValueError): return None

def build(output_dir="output", journal_path=None, macro_path=None):
    out=Path(output_dir)
    signals=read_rows(out/"strategy_signals.csv")
    metrics=read_rows(out/"quantitative_stock_metrics.csv")
    regime=read_json(out/"market_regime.json",{})
    journal=read_rows(journal_path) if journal_path else []
    macro=read_rows(macro_path) if macro_path else []
    by_symbol={str(r.get("symbol","")).upper():r for r in metrics if r.get("symbol")}
    valid=[r for r in signals if r.get("symbol")]
    as_of=max((str(r.get("as_of","")) for r in valid),default=None)

    edge=[]
    for r in valid:
        state=r.get("breakout_state")
        if state in ("UPSIDE_CONFIRMED","DOWNSIDE_CONFIRMED"):
            edge.append({"symbol":r["symbol"],"observation":state,
              "volume_ratio_20d":number(r.get("volume_ratio_20d")),
              "reference_level":number(r.get("breakout_reference_high_55d") if state=="UPSIDE_CONFIRMED" else r.get("breakout_reference_low_55d")),
              "hypothesis":"A 55-session closing-range break with elevated volume may show continuation; test net of costs against matched non-breakout controls.",
              "test":"Point-in-time universe; next-session executable entry; 1/5/20-session outcomes; costs, gaps and walk-forward holdout.",
              "status":"SCREEN_ONLY_NOT_VALIDATED"})
    edge.sort(key=lambda x:abs(x["volume_ratio_20d"] or 0),reverse=True)

    current=str(regime.get("current_regime") or regime.get("regime") or "UNAVAILABLE").upper()
    regime_rules=[
      {"regime":"TRENDING","rule":"Require aligned 20/50/200-session trend and positive directional strength; compare trend/momentum systems."},
      {"regime":"RANGING","rule":"Require bounded volatility and repeated mean-reversion behaviour; disable trend entries without confirmation."},
      {"regime":"HIGH_VOLATILITY","rule":"Reduce risk budget, widen volatility-scaled stops and test gap/slippage sensitivity."},
      {"regime":"LOW_VOLATILITY","rule":"Avoid assuming breakouts; require expansion confirmation and test transaction-cost dominance."}]
    regime_agent={"current_regime":current,"source":"market_regime.json","rules":regime_rules,
      "strategy_assessment":"CONTEXT_ONLY_REQUIRES_STRATEGY_LEVEL_WALK_FORWARD",
      "limitations":["Regime labels inherit the existing NSE EOD regime model.","No profitability or suitability claim is made without strategy-specific out-of-sample results."]}

    failed=[]
    for r in valid:
        if r.get("breakout_state")=="NO_CONFIRMED_BREAKOUT" and number(r.get("volume_ratio_20d")) is not None and number(r.get("volume_ratio_20d"))>=1.5:
            failed.append({"symbol":r["symbol"],"observation":"Elevated volume without a 55-session closing break",
              "investigation":"Test intraday rejection, close location, gap reversal and subsequent 1/5/20-session returns.",
              "status":"CANDIDATE_FAILURE_PATTERN_NOT_PROVEN"})
    entry=[]
    for r in valid:
        if r.get("breakout_state")=="UPSIDE_CONFIRMED":
            entry.append({"symbol":r["symbol"],"setup":"55-session upside close breakout",
              "entry_variants":["Next-session open (gap-sensitive baseline)","Breakout-level retest plus close confirmation","One-session follow-through confirmation"],
              "comparison":"Compare fill rate, adverse excursion, missed moves, costs and net expectancy on identical walk-forward folds.",
              "status":"HYPOTHESIS_ONLY"})
    correlations={"status":"available" if macro else "awaiting_aligned_macro_data",
      "nse_symbols_available":len(by_symbol),"external_macro_rows":len(macro),
      "analysis":"No DXY or cross-asset correlation is asserted without dated, aligned source series.",
      "required_fields":["date","instrument","close","source","currency","timezone"],
      "status_note":"Supply aligned DXY, relevant FX pairs and macro-asset history to activate this analyst."}
    sessions={"status":"blocked_intraday_data_required","available_data":"NSE daily OHLCV",
      "sessions":["Asia","London","New York"],"analysis":"Daily bars cannot attribute volatility, liquidity or breakouts to intraday sessions.",
      "required_fields":["timestamp_utc","instrument","bid","ask","trade_price","trade_volume","source"]}
    journal_agent={"status":"available" if journal else "awaiting_user_journal_data",
      "records":len(journal),"required_fields":["date","symbol","setup","direction","entry","stop","exit","quantity","fees","slippage","rule_followed","notes"],
      "analysis":"No personal trading history was supplied; no mistakes, win rates or best hours are inferred."}
    agents=[
      {"id":"trading_edge_finder","status":"screen_available" if edge else "no_current_candidates","observations":edge[:250]},
      {"id":"market_regime_specialist","status":"context_available","result":regime_agent},
      {"id":"trading_session_analyst","status":sessions["status"],"result":sessions},
      {"id":"failed_setup_investigator","status":"screen_available" if failed else "no_current_candidates","observations":failed[:250]},
      {"id":"entry_precision_researcher","status":"hypotheses_available" if entry else "no_current_candidates","observations":entry[:250]},
      {"id":"correlation_analyst","status":correlations["status"],"result":correlations},
      {"id":"trading_journal_intelligence","status":journal_agent["status"],"result":journal_agent}]
    payload={"schema_version":"1.0","generated_at_utc":datetime.now(timezone.utc).isoformat(),
      "as_of":as_of,"universe_symbols":len(valid),"agent_count":7,"agents":agents,
      "governance":{"mode":"RESEARCH_ONLY","orders_enabled":False,"recommendations_enabled":False,
        "promotion_gate":["point-in-time data","corporate-action checks","fees and slippage","purged walk-forward","untouched out-of-sample","Monte Carlo and regime robustness","independent risk review"],
        "rule":"No candidate becomes a trade signal or investment recommendation from this screening layer."}}
    out.mkdir(parents=True,exist_ok=True)
    (out/"trading_research_agents.json").write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(",",":")),encoding="utf-8")
    print("TRADING RESEARCH AGENTS:",len(agents),"agents;",len(edge),"edge candidates;",len(failed),"failed-setup candidates;",len(entry),"entry hypotheses")
    return payload

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output-dir",default="output");p.add_argument("--journal");p.add_argument("--macro")
    a=p.parse_args();build(a.output_dir,a.journal,a.macro)
