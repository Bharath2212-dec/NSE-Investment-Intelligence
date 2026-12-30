import math
import unittest
import numpy as np
from src.advanced_quant.engines import (kalman_pairs_signal, black_scholes, svi_total_variance, fit_svi,
    avellaneda_stoikov_quotes, purged_walk_forward_splits, deflated_sharpe_ratio)

class AdvancedQuantTests(unittest.TestCase):
    def test_bsm_put_call_parity(self):
        c=black_scholes(100,100,1,.05,.2,"call"); p=black_scholes(100,100,1,.05,.2,"put")
        self.assertTrue(math.isclose(c-p,100-100*np.exp(-.05),abs_tol=1e-8))
    def test_svi_fit(self):
        k=np.linspace(-.3,.3,21); y=svi_total_variance(k,.02,.12,-.25,0,.15)
        self.assertLess(fit_svi(k,y,120)["rmse"],.03)
    def test_kalman_pairs_costs(self):
        b=np.linspace(80,120,100); a=1.2*b+np.sin(np.arange(100)/5); r=kalman_pairs_signal(a,b,fee_bps=12,slippage_bps=8)
        self.assertEqual(len(r["spread_history"]),100); self.assertTrue(math.isclose(r["estimated_round_trip_cost_fraction"],.002))
        with self.assertRaises(ValueError): kalman_pairs_signal(a,b[:-1])
    def test_as_quotes(self):
        q=avellaneda_stoikov_quotes(100,.2,.1,5,.5,1.5)
        self.assertLess(q["bid"],q["ask"]); self.assertEqual(q["mode"],"SIMULATION_ONLY")
    def test_purged_cv_and_dsr_trials(self):
        folds=purged_walk_forward_splits(500,4,purge=5,embargo=3)
        self.assertTrue(all(x["train"][-1]<x["test"][0] and len(x["purged"])==5 for x in folds))
        r=np.random.default_rng(7).normal(.001,.01,500); one=deflated_sharpe_ratio(r,1); many=deflated_sharpe_ratio(r,100)
        self.assertGreater(many["selection_bias_benchmark"],one["selection_bias_benchmark"])

if __name__ == "__main__": unittest.main()
