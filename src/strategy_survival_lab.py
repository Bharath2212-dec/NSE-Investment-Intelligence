#!/usr/bin/env python3
"""NSE strategy survival lab: chronological OOS, walk-forward, robustness and portfolio checks.

This is a research gate, not an execution engine. Uses NSE EQ EOD OHLCV only.
No look-ahead in signals: positions are shifted one session before returns.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd

COSTS_BPS = (10, 20, 40, 60)  # round-trip all-in scenario assumptions; not broker quotes
MIN_TRADES = 20
SEED = 271828

def _max_dd(r):
    if len(r) == 0: return 0.0
    curve = (1 + pd.Series(r).fillna(0)).cumprod()
    return float((curve / curve.cummax() - 1).min())

def _stats(r, periods=252):
    x = pd.Series(r).replace([np.inf, -np.inf], np.nan).dropna()
    if len(x) < 2: return {"sessions": int(len(x)), "total_return_pct": None, "cagr_pct": None, "sharpe": None, "max_drawdown_pct": None, "trades": 0}
    eq = (1+x).cumprod()
    years = len(x)/periods
    cagr = (eq.iloc[-1] ** (1/years)-1)*100 if years > 0 and eq.iloc[-1] > 0 else None
    vol = x.std(ddof=1)*np.sqrt(periods)
    sharpe = float(x.mean()*periods/vol) if vol > 0 else None
    return {"sessions": int(len(x)), "total_return_pct": round(float((eq.iloc[-1]-1)*100),3),
            "cagr_pct": round(float(cagr),3) if cagr is not None else None,
            "sharpe": round(sharpe,3) if sharpe is not None else None,
            "max_drawdown_pct": round(_max_dd(x)*100,3),
            "trades": int((x.diff().abs().fillna(0)>0).sum())}

def _signal(close, high, low, kind, fast=20, slow=60):
    c=close.astype(float)
    if kind=="momentum":
        raw=(c/c.shift(slow)-1)
        return (raw>0).astype(float)
    if kind=="trend":
        return (c.rolling(fast).mean()>c.rolling(slow).mean()).astype(float)
    if kind=="breakout":
        prior=high.shift(1).rolling(slow).max()
        return (c>prior).astype(float)
    if kind=="mean_reversion":
        ma=c.rolling(slow).mean()
        sd=c.rolling(slow).std()
        z=(c-ma)/sd.replace(0,np.nan)
        # Long-only contrarian entry at <= -1.5 SD; exit near mean.
        pos=pd.Series(np.nan,index=c.index,dtype=float)
        pos[z<=-1.5]=1.0
        pos[z>=0]=0.0
        return pos.ffill().fillna(0.0)
    raise ValueError(kind)

def _simulate(panel, kind, fast, slow, cost_bps):
    by_symbol=[]
    for symbol,g in panel.groupby("symbol",sort=False):
        g=g.sort_values("trading_date")
        c=g.close.reset_index(drop=True); h=g.high.reset_index(drop=True); l=g.low.reset_index(drop=True)
        raw=_signal(c,h,l,kind,fast,slow)
        pos=raw.shift(1).fillna(0.0)
        ret=c.pct_change().fillna(0.0)
        turnover=pos.diff().abs().fillna(pos.abs())
        gross=pos*ret
        net=gross-turnover*(cost_bps/10000.0)
        by_symbol.append(pd.DataFrame({"date":g.trading_date.to_numpy(),"symbol":symbol,"ret":net.to_numpy(),"gross":gross.to_numpy(),"position":pos.to_numpy(),"turnover":turnover.to_numpy()}))
    if not by_symbol: return pd.DataFrame(columns=["date","symbol","ret","position","turnover"])
    return pd.concat(by_symbol,ignore_index=True)

def _aggregate(sim):
    if sim.empty: return pd.Series(dtype=float)
    # Equal weight across available symbols each session; no leverage.
    return sim.groupby("date").ret.mean().sort_index()

def _mc(r, n=2000):
    x=np.asarray(pd.Series(r).dropna(),dtype=float)
    if len(x)<30: return {"status":"insufficient_history","paths":0}
    rng=np.random.default_rng(SEED)
    # Trade/session return shuffle preserves the return distribution but destroys sequence.
    idx=rng.integers(0,len(x),size=(n,len(x)))
    paths=x[idx]
    equity=np.cumprod(1+paths,axis=1)
    peaks=np.maximum.accumulate(equity,axis=1)
    dd=np.min(equity/peaks-1,axis=1)
    return {"status":"available","paths":int(n),"median_max_drawdown_pct":round(float(np.median(dd)*100),3),
            "p95_worst_max_drawdown_pct":round(float(np.quantile(dd,.05)*100),3),
            "probability_drawdown_below_minus_20_pct":round(float(np.mean(dd<-.20)*100),2)}

def run(input_csv="output/equities.csv", output_dir="output", mc_paths=2000):
    out=Path(output_dir); out.mkdir(parents=True,exist_ok=True)
    df=pd.read_csv(input_csv,low_memory=False)
    need={"trading_date","symbol","series","close","high","low"}
    miss=need-set(df.columns)
    if miss: raise ValueError("Missing fields: "+", ".join(sorted(miss)))
    df=df[df.series.astype(str).str.upper().eq("EQ")].copy()
    df["trading_date"]=pd.to_datetime(df.trading_date,errors="coerce")
    for k in ["close","high","low"]: df[k]=pd.to_numeric(df[k],errors="coerce")
    df=df.dropna(subset=["trading_date","symbol","close","high","low"])
    df=df[(df.close>0)&(df.high>=df.low)].sort_values(["symbol","trading_date"])
    df=df.drop_duplicates(["symbol","trading_date"],keep="last")
    if df.empty: raise ValueError("No valid NSE EQ history.")
    # Require enough bars for the longest lookback. No future data used in indicators.
    counts=df.groupby("symbol").size()
    keep=counts[counts>=160].index
    panel=df[df.symbol.isin(keep)].copy()
    if panel.empty: raise ValueError("No symbols have >=160 valid sessions.")
    dates=np.array(sorted(panel.trading_date.unique()))
    split=int(len(dates)*.70)
    if split<100 or len(dates)-split<40: raise ValueError("Need >=140 common calendar sessions for chronological OOS split.")
    cutoff=pd.Timestamp(dates[split])
    configs=[]
    for kind,base in [("momentum",(20,60)),("trend",(20,50)),("breakout",(0,55)),("mean_reversion",(0,20))]:
        f,s=base
        configs.append((kind,f,s,"base"))
        for delta in (-5,5):
            nf=max(5,f+delta) if f else 0
            ns=max(10,s+delta)
            if nf and nf>=ns: continue
            configs.append((kind,nf,ns,"neighbor"))
    results=[]; daily_returns={}
    for kind,fast,slow,variant in configs:
        sim=_simulate(panel,kind,fast,slow,20)
        r=_aggregate(sim)
        train=r[r.index<cutoff]; test=r[r.index>=cutoff]
        # Sequential forward validation: each evaluation block follows >=80 prior sessions.
        # Parameters are fixed; this is not an expanding re-optimisation procedure.
        wf=[]
        all_dates=r.index
        for fold in range(5):
            start=int(len(all_dates)*(.50+fold*.10))
            end=int(len(all_dates)*(.60+fold*.10)) if fold<4 else len(all_dates)
            if end<=start or start<80: continue
            wf.append({"history_sessions":int(start),"validation_start":str(all_dates[start].date()),
                       "validation_end":str(all_dates[end-1].date()),"metrics":_stats(r.iloc[start:end])})
        # Transaction-cost stress is measured on untouched OOS dates only.
        test_sim=sim[sim.date>=cutoff]
        coststress={}
        for bps in COSTS_BPS:
            stressed=test_sim.assign(ret=test_sim.gross-test_sim.turnover*(bps/10000.0))
            coststress[str(bps)]=_stats(_aggregate(stressed))
        base_stats=_stats(r)
        test_stats=_stats(test)
        mc=_mc(test,mc_paths)
        row={"strategy":kind,"fast":fast,"slow":slow,"variant":variant,
             "train":_stats(train),"out_of_sample":test_stats,"full_sample_diagnostic":base_stats,
             "walk_forward_folds":wf,"cost_stress_oos_round_trip_bps":coststress,
             "monte_carlo_oos":mc,"oos_pass":False}
        results.append(row)
        if variant=="base": daily_returns[kind]=r
    # Candidate gate includes OOS costs and neighbouring-parameter stability.
    for row in results:
        if row["variant"] != "base":
            continue
        neighbors=[x for x in results if x["strategy"]==row["strategy"] and x["variant"]=="neighbor"]
        neighbor_ok=bool(neighbors) and all((x["out_of_sample"].get("sharpe") or -99)>0 for x in neighbors)
        cost40=row["cost_stress_oos_round_trip_bps"]["40"]
        cost60=row["cost_stress_oos_round_trip_bps"]["60"]
        row["neighbor_robustness_pass"]=neighbor_ok
        row["cost_stress_pass"]=bool((cost40.get("sharpe") or -99)>0 and (cost60.get("sharpe") or -99)>0)
        row["oos_pass"]=bool(row["out_of_sample"].get("sessions",0)>=40
            and (row["out_of_sample"].get("sharpe") or -99)>0
            and (row["out_of_sample"].get("max_drawdown_pct") or -999)>-35
            and row["out_of_sample"].get("trades",0)>=MIN_TRADES
            and row["neighbor_robustness_pass"] and row["cost_stress_pass"])
    # Pairwise correlation of strategy return streams, aligned on common dates.
    corr=pd.DataFrame(daily_returns).corr().round(4).replace({np.nan:None}).to_dict()
    # Portfolio check: equal-weight only OOS-passing distinct strategies, then compare to each strategy.
    passing=[x["strategy"] for x in results if x["variant"]=="base" and x["oos_pass"]]
    port_status="no_strategy_passed_oos_gate"
    portfolio={}
    if passing:
        mat=pd.DataFrame({k:daily_returns[k] for k in passing}).loc[lambda x:x.index>=cutoff]
        port=mat.mean(axis=1)
        portfolio={"selected_strategies":passing,"oos":_stats(port),"strategy_correlation":corr,
                   "diversification_note":"Equal-weight research blend; compare drawdown, Sharpe and correlation before accepting. No live portfolio holdings are connected."}
        port_status="research_portfolio_candidate"
    payload={"status":"completed","as_of":str(panel.trading_date.max().date()),
      "universe_symbols":int(panel.symbol.nunique()),"calendar_sessions":int(len(dates)),
      "chronological_split":{"train_end_exclusive":str(cutoff.date()),"train_fraction":0.70,"oos_fraction":0.30},
      "methodology":{"signals":"lagged one session; long/flat; equal-weight symbols; no leverage",
        "costs":"round-trip scenario costs 10/20/40/60 bps per unit turnover; assumptions, not broker fee quotes",
        "walk_forward":"five sequential forward validation blocks, each preceded by historical data; parameters remain fixed and are not re-optimised",
        "monte_carlo":"bootstrap OOS daily session returns with replacement; this is not a trade-level shuffle or path forecast",
        "robustness":"base strategy must retain positive OOS Sharpe in both neighbouring parameter variants and at 40/60 bps OOS cost stress",
        "corporate_actions":"input adjustment status not verified by this script",
        "survivorship_bias":"current EQ universe may contain survivorship bias; point-in-time constituents not yet wired",
        "market_impact":"not modelled; turnover costs are simple bps scenarios"},
      "strategies":results,"strategy_return_correlation":corr,
      "portfolio_gate":{"status":port_status,**portfolio},
      "mt5_handoff":{"status":"not_executed","reason":"MetaTrader 5 terminal/API is Windows-terminal dependent and not available in this Linux GitHub Actions runner. Candidate parameter manifests can be exported for a separate MT5 validation stage; this is not an MT5 test."},
      "decision_policy":"No strategy is approved for live use by this lab. OOS, walk-forward, cost, parameter-neighbour and portfolio gates are research filters only; human review and paper trading remain required."}
    (out/"strategy_survival_lab.json").write_text(json.dumps(payload,allow_nan=False,separators=(",",":")),encoding="utf-8")
    pd.DataFrame([{"strategy":x["strategy"],"fast":x["fast"],"slow":x["slow"],"variant":x["variant"],
      "oos_sharpe":x["out_of_sample"].get("sharpe"),"oos_cagr_pct":x["out_of_sample"].get("cagr_pct"),
      "oos_max_drawdown_pct":x["out_of_sample"].get("max_drawdown_pct"),"oos_trades":x["out_of_sample"].get("trades"),
      "neighbor_robustness_pass":x.get("neighbor_robustness_pass"),
      "cost_stress_pass":x.get("cost_stress_pass"),"oos_pass":x["oos_pass"]} for x in results]).to_csv(out/"strategy_survival_candidates.csv",index=False)
    print("STRATEGY SURVIVAL LAB:",len(results),"candidate configurations;",panel.symbol.nunique(),"symbols;",len(dates),"sessions; OOS cutoff",cutoff.date())
    print("OOS-passing base strategies:",passing or "none")
    print("MT5:",payload["mt5_handoff"]["status"])
    return payload

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--input",default="output/equities.csv"); p.add_argument("--output-dir",default="output")
    p.add_argument("--mc-paths",type=int,default=2000)
    a=p.parse_args(); run(a.input,a.output_dir,a.mc_paths)
