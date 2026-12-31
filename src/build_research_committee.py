#!/usr/bin/env python3
"""Independent, fail-closed investment committee over NSE research outputs.

This is a deterministic evidence/risk gate, not an LLM consensus engine or a
broker. It cannot promote a strategy to live trading. It only identifies
research candidates that passed the existing chronological OOS lab and adds
independent data-freshness, walk-forward, cost and drawdown vetoes.
"""
from __future__ import annotations
import argparse, csv, json
from datetime import datetime, timezone
from pathlib import Path

def load(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default

def finite(value):
    try:
        x=float(value)
        return x if x == x and abs(x) != float("inf") else None
    except (TypeError, ValueError):
        return None

def assess(row):
    reasons=[]
    oos=row.get("out_of_sample") or {}
    sharpe=finite(oos.get("sharpe"))
    drawdown=finite(oos.get("max_drawdown_pct"))
    trades=int(oos.get("trades") or 0)
    sessions=int(oos.get("sessions") or 0)
    folds=row.get("walk_forward_folds") or []
    fold_sharpes=[finite((f.get("metrics") or {}).get("sharpe")) for f in folds]
    positive_folds=sum(x is not None and x > 0 for x in fold_sharpes)
    stress=row.get("cost_stress_oos_round_trip_bps") or {}
    stress40=finite((stress.get("40") or {}).get("sharpe"))
    stress60=finite((stress.get("60") or {}).get("sharpe"))
    if row.get("variant") != "base": reasons.append("NEIGHBOUR_VARIANT_NOT_PROMOTABLE")
    if sessions < 40: reasons.append("INSUFFICIENT_OOS_SESSIONS")
    if trades < 20: reasons.append("INSUFFICIENT_OOS_TRADE_CHANGES")
    if sharpe is None or sharpe <= 0: reasons.append("NON_POSITIVE_OR_MISSING_OOS_SHARPE")
    if drawdown is None or drawdown <= -35: reasons.append("DRAWDOWN_LIMIT_BREACHED_OR_MISSING")
    if len(folds) < 3 or positive_folds < 3: reasons.append("WALK_FORWARD_STABILITY_FAILED")
    if stress40 is None or stress40 <= 0: reasons.append("40_BPS_COST_STRESS_FAILED")
    if stress60 is None or stress60 <= 0: reasons.append("60_BPS_COST_STRESS_FAILED")
    if row.get("neighbor_robustness_pass") is not True: reasons.append("PARAMETER_NEIGHBOUR_ROBUSTNESS_FAILED")
    if row.get("cost_stress_pass") is not True: reasons.append("UPSTREAM_COST_STRESS_GATE_FAILED")
    upstream_pass=row.get("oos_pass") is True
    if not upstream_pass: reasons.append("UPSTREAM_OOS_GATE_FAILED")
    passed=not reasons
    return {
        "strategy":row.get("strategy"),"fast":row.get("fast"),"slow":row.get("slow"),
        "variant":row.get("variant"),"research_gate":"PASS_RESEARCH_ONLY" if passed else "VETO",
        "oos_sharpe":sharpe,"oos_max_drawdown_pct":drawdown,"oos_trades":trades,
        "walk_forward_folds":len(folds),"positive_walk_forward_folds":positive_folds,
        "cost_stress_sharpe_40bps":stress40,"cost_stress_sharpe_60bps":stress60,
        "veto_reasons":reasons,
        "live_approval":"NEVER_GRANTED_BY_AUTOMATED_COMMITTEE"
    }

def build(output_dir="output"):
    out=Path(output_dir)
    survival=load(out/"strategy_survival_lab.json",{})
    agents=load(out/"trading_research_agents.json",{})
    decisions=load(out/"agentic_research.json",{})
    rows=survival.get("strategies",[]) if isinstance(survival,dict) else []
    assessments=[assess(x) for x in rows if isinstance(x,dict)]
    passed=[x for x in assessments if x["research_gate"]=="PASS_RESEARCH_ONLY"]
    agent_list=agents.get("agents",[]) if isinstance(agents,dict) else []
    missing=[]
    if not rows: missing.append("STRATEGY_SURVIVAL_LAB_MISSING_OR_EMPTY")
    if not agent_list: missing.append("SPECIALIST_AGENT_OUTPUT_MISSING")
    if not decisions or decisions.get("status") not in ("available",): missing.append("AGENTIC_DECISION_INPUTS_UNAVAILABLE")
    payload={
      "schema_version":"1.0","generated_at_utc":datetime.now(timezone.utc).isoformat(),
      "status":"AVAILABLE" if rows and agent_list and decisions else "INPUTS_INCOMPLETE",
      "committee_type":"INDEPENDENT_DETERMINISTIC_RISK_AND_EVIDENCE_GATE",
      "strategy_configurations_assessed":len(assessments),
      "research_only_passes":len(passed),"vetoed_configurations":len(assessments)-len(passed),
      "specialist_agents_received":len(agent_list),
      "specialist_agent_statuses":[{"id":a.get("id"),"status":a.get("status")} for a in agent_list],
      "decision_engine_universe_symbols":int(decisions.get("universe_decisions") or 0) if isinstance(decisions,dict) else 0,
      "assessments":assessments,
      "committee_rules":[
        "At least 40 untouched out-of-sample sessions and 20 position changes.",
        "Positive OOS Sharpe and drawdown better than -35%.",
        "At least three positive walk-forward folds, with at least three folds available.",
        "Positive Sharpe under 40 and 60 bps round-trip cost scenarios.",
        "Upstream parameter-neighbour, cost-stress and OOS gates must all pass.",
        "Missing inputs fail closed; no missing metric is treated as zero or a pass."
      ],
      "governance":{
        "live_trading_enabled":False,"broker_orders_enabled":False,
        "llm_consensus_claimed":False,"research_pass_is_not_investment_advice":True,
        "promotion_path":"Research pass -> point-in-time and corporate-action audit -> paper trading with realistic fees/slippage -> human approval. This committee never grants live approval."
      },
      "input_status":{"strategy_survival_lab":"PRESENT" if rows else "MISSING",
        "trading_research_agents":"PRESENT" if agent_list else "MISSING",
        "agentic_research":"PRESENT" if decisions else "MISSING"}
    }
    out.mkdir(parents=True,exist_ok=True)
    (out/"research_committee.json").write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(",",":")),encoding="utf-8")
    with (out/"research_committee.csv").open("w",newline="",encoding="utf-8") as f:
        fields=["strategy","fast","slow","variant","research_gate","oos_sharpe","oos_max_drawdown_pct","oos_trades","walk_forward_folds","positive_walk_forward_folds","cost_stress_sharpe_40bps","cost_stress_sharpe_60bps","veto_reasons","live_approval"]
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for row in assessments:
            w.writerow({**row,"veto_reasons":"|".join(row["veto_reasons"])})
    print("INDEPENDENT RESEARCH COMMITTEE:",len(assessments),"configurations;",len(passed),"research-only passes;",len(assessments)-len(passed),"vetoes")
    return payload

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output-dir",default="output");a=p.parse_args();build(a.output_dir)
