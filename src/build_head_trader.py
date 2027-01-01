#!/usr/bin/env python3
"""Single Head Trader interface over evidence-bounded NSE research desks.

This is a deterministic coordinator, not an autonomous execution agent. It reads
existing pipeline artifacts, preserves each desk's status, and emits a unified
research brief plus symbol-level summaries for lazy company-store loading.
"""
from __future__ import annotations
import argparse, csv, json
from datetime import datetime, timezone
from pathlib import Path

def load_json(path, default):
    try:
        value=json.loads(Path(path).read_text(encoding="utf-8"))
        return value
    except (OSError, ValueError):
        return default

def load_csv(path):
    try:
        with Path(path).open(newline="",encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))
    except OSError:
        return []

def build(output_dir="output"):
    out=Path(output_dir)
    agents=load_json(out/"trading_research_agents.json",{})
    decisions=load_json(out/"agentic_research.json",{})
    committee=load_json(out/"research_committee.json",{})
    regime=load_json(out/"market_regime.json",{})
    signals=load_csv(out/"strategy_signals.csv")
    metrics=load_csv(out/"quantitative_stock_metrics.csv")
    decision_rows=decisions.get("decisions",[]) if isinstance(decisions,dict) else []
    decision_by_symbol={str(x.get("symbol","")).upper():x for x in decision_rows}
    signal_by_symbol={str(x.get("symbol","")).upper():x for x in signals}
    metric_by_symbol={str(x.get("symbol","")).upper():x for x in metrics}
    strategy_assessments=committee.get("assessments",[]) if isinstance(committee,dict) else []
    strategy_passes=[x for x in strategy_assessments if x.get("research_gate")=="PASS_RESEARCH_ONLY"]
    desk_rows=agents.get("agents",[]) if isinstance(agents,dict) else []
    desk_status={str(x.get("id")):x.get("status","UNKNOWN") for x in desk_rows}
    # The head trader only coordinates and summarises. It cannot override the
    # independent committee or turn screen-only observations into trade orders.
    symbols=sorted(set(decision_by_symbol)|set(signal_by_symbol)|set(metric_by_symbol))
    company_briefs=[]
    for symbol in symbols:
        d=decision_by_symbol.get(symbol,{})
        s=signal_by_symbol.get(symbol,{})
        m=metric_by_symbol.get(symbol,{})
        committee_result=(d.get("committee") or {}).get("committee_result","NOT_ASSESSED")
        breakout=s.get("breakout_state","NOT_AVAILABLE")
        company_briefs.append({
            "symbol":symbol,
            "as_of":d.get("as_of") or s.get("as_of") or m.get("trading_date"),
            "quant_score_0_100":d.get("quant_score_0_100") or m.get("quant_score_0_100"),
            "committee_result":committee_result,
            "breakout_state":breakout,
            "research_status":"RESEARCH_CANDIDATE" if committee_result=="POSITIVE_RESEARCH_CASE" else
                "RISK_VETO" if committee_result=="RISK_VETO" else
                "INCONCLUSIVE_OR_SCREEN_ONLY",
            "evidence_gaps":(d.get("committee") or {}).get("missing_fields",[]),
            "next_step":"Review source-linked financial statements, valuation and strategy-level out-of-sample evidence before any human decision."
        })
    company_briefs.sort(key=lambda x: (x["committee_result"]=="POSITIVE_RESEARCH_CASE",
                                      float(x["quant_score_0_100"] or 0)),reverse=True)
    statuses={
        "market_scanning":"AVAILABLE" if metrics else "MISSING_INPUT",
        "company_research":"AVAILABLE" if decisions.get("universe_decisions",0) else "MISSING_INPUT",
        "structure_and_momentum":"AVAILABLE" if signals else "MISSING_INPUT",
        "news_intelligence":"SOURCE_LIMITED_NOT_CONNECTED",
        "macro_and_cross_asset":"AWAITING_ALIGNED_SOURCE_DATA",
        "strategy_discovery":"AVAILABLE" if desk_status else "MISSING_INPUT",
        "backtesting_and_oos":"AVAILABLE" if load_json(out/"strategy_survival_lab.json",{}).get("strategies") else "MISSING_INPUT",
        "walk_forward_and_cost_stress":"AVAILABLE" if strategy_assessments else "MISSING_INPUT",
        "monte_carlo":"AVAILABLE" if decisions.get("monte_carlo_symbols_run",0) else "MISSING_ELIGIBLE_SETUPS",
        "portfolio_risk":"FRAMEWORK_AVAILABLE_REQUIRES_PORTFOLIO_INPUT",
        "independent_risk_gate":"AVAILABLE" if committee else "MISSING_INPUT",
        "company_store":"CONNECTED_BY_SYMBOL_LAZY_LOAD"
    }
    ready=sum(v=="AVAILABLE" for v in statuses.values())
    payload={
        "schema_version":"1.0",
        "generated_at_utc":datetime.now(timezone.utc).isoformat(),
        "role":"HEAD_TRADER_RESEARCH_COORDINATOR",
        "status":"AVAILABLE" if metrics and desk_rows and committee else "PARTIAL",
        "market_regime":regime.get("current_regime") or regime.get("regime") or "UNAVAILABLE",
        "research_desks":{"functional_count":len(desk_rows),"agents":desk_rows,
                          "desk_status":statuses,"ready_desk_count":ready,"total_desks":len(statuses)},
        "strategy_committee":{"configurations_assessed":len(strategy_assessments),
                              "research_only_passes":len(strategy_passes),
                              "vetoed":max(0,len(strategy_assessments)-len(strategy_passes)),
                              "assessments":strategy_assessments[:100]},
        "universe":{"symbols_with_research":len(company_briefs),
                    "positive_research_cases":sum(x["committee_result"]=="POSITIVE_RESEARCH_CASE" for x in company_briefs),
                    "risk_vetoes":sum(x["committee_result"]=="RISK_VETO" for x in company_briefs),
                    "inconclusive":sum(x["committee_result"]=="INCONCLUSIVE" for x in company_briefs)},
        "company_briefs":company_briefs,
        "investment_style_research":{
            "quality_and_intrinsic_value":"Buffett-inspired research lens: durable economics, balance-sheet strength, cash generation, valuation and margin-of-safety evidence. Not a copied strategy; missing fundamentals remain explicit.",
            "price_structure_and_momentum":"TJR-inspired research lens: observable price structure, breakout/retest and momentum hypotheses. EOD-only data cannot validate intraday liquidity concepts.",
            "rule":"These are research lenses only. No style label is a buy/sell signal or performance claim."
        },
        "governance":{
            "mode":"RESEARCH_ONLY","live_execution_enabled":False,"broker_orders_enabled":False,
            "head_trader_can_override_risk_gate":False,
            "monte_carlo":"10,000 paths per eligible candidate in the existing risk lab; current build is capped at 100 ranked symbols, not every raw screen row.",
            "ten_year_history":"Not asserted. Use only verified symbol-level date coverage from the NSE data artifacts.",
            "missing_evidence_policy":"Fail closed; no fabricated financials, news, suppliers, customers or returns."
        },
        "company_store_path":"company_store/companies/<SYMBOL>/modules/head_trader.json"
    }
    out.mkdir(parents=True,exist_ok=True)
    (out/"head_trader.json").write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(",",":")),encoding="utf-8")
    print("HEAD TRADER:",payload["status"],"desks",ready,"/",len(statuses),
          "symbols",len(company_briefs),"strategy passes",len(strategy_passes))
    return payload

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output-dir",default="output")
    build(p.parse_args().output_dir)
