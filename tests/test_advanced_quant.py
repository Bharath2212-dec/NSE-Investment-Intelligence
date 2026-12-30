import numpy as np
import pytest
from src.advanced_quant.engines import *
def test_bsm_put_call_parity():
 c=black_scholes(100,100,1,.05,.2,"call");p=black_scholes(100,100,1,.05,.2,"put");assert c-p==pytest.approx(100-100*np.exp(-.05),abs=1e-8)
def test_svi_fit():
 k=np.linspace(-.3,.3,21);y=svi_total_variance(k,.02,.12,-.25,0,.15);assert fit_svi(k,y,120)["rmse"]<.03
def test_kalman_pairs_costs():
 b=np.linspace(80,120,100);a=1.2*b+np.sin(np.arange(100)/5);r=kalman_pairs_signal(a,b,fee_bps=12,slippage_bps=8);assert len(r["spread_history"])==100;assert r["estimated_round_trip_cost_fraction"]==pytest.approx(.002)
 with pytest.raises(ValueError):kalman_pairs_signal(a,b[:-1])
def test_as_quotes():
 q=avellaneda_stoikov_quotes(100,.2,.1,5,.5,1.5);assert q["bid"]<q["ask"] and q["mode"]=="SIMULATION_ONLY"
def test_purged_cv_and_dsr_trials():
 f=purged_walk_forward_splits(500,4,purge=5,embargo=3);assert all(x["train"][-1]<x["test"][0] and len(x["purged"])==5 for x in f);r=np.random.default_rng(7).normal(.001,.01,500);a=deflated_sharpe_ratio(r,1);b=deflated_sharpe_ratio(r,100);assert b["selection_bias_benchmark"]>a["selection_bias_benchmark"]
