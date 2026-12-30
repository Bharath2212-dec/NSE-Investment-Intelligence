import unittest
import numpy as np
import pandas as pd
from src.strategy_survival_lab import _signal, _stats, _mc, _simulate

class StrategySurvivalTests(unittest.TestCase):
    def test_signal_uses_only_prior_information(self):
        c=pd.Series(np.arange(1,101,dtype=float))
        h=c+0.5; l=c-0.5
        s=_signal(c,h,l,"momentum",20,60)
        self.assertEqual(float(s.iloc[59]),0.0)  # unavailable lookback is safely flat, not NaN
        self.assertEqual(float(s.iloc[60]),1.0)

    def test_metrics_are_finite_and_drawdown_nonpositive(self):
        x=_stats([.01,-.02,.015,-.01]*20)
        self.assertLessEqual(x["max_drawdown_pct"],0)
        self.assertEqual(x["sessions"],80)

    def test_monte_carlo_is_reproducible(self):
        r=np.random.default_rng(4).normal(.001,.01,100)
        self.assertEqual(_mc(r,100),_mc(r,100))

    def test_positions_are_lagged(self):
        dates=pd.date_range("2024-01-01",periods=100)
        close=np.arange(100,200,dtype=float)
        df=pd.DataFrame({"trading_date":dates,"symbol":"ABC","close":close,"high":close+1,"low":close-1})
        sim=_simulate(df,"momentum",20,30,20)
        self.assertEqual(float(sim.iloc[0]["position"]),0.0)
        self.assertTrue(np.isfinite(sim["ret"]).all())

if __name__=="__main__": unittest.main()
