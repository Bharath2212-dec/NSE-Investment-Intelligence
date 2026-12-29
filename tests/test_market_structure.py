import importlib.util
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

SPEC = importlib.util.spec_from_file_location(
    "build_market_structure", Path(__file__).parents[1] / "src" / "build_market_structure.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class MarketStructureTests(unittest.TestCase):
    def test_confirmed_pivots_are_timestamped_after_right_side_bars(self):
        frame = pd.DataFrame({
            "open": [10, 11, 12, 13, 12, 11, 10, 11, 12, 13, 12, 11],
            "high": [11, 12, 13, 15, 13, 12, 11, 12, 13, 14, 13, 12],
            "low": [9, 10, 11, 12, 11, 10, 9, 10, 11, 12, 11, 10],
            "close": [10, 11, 12, 14, 12, 11, 10, 11, 12, 13, 12, 11],
            "volume": [100] * 12,
        })
        pivots = MODULE.confirmed_swings(frame, left=2, right=2)
        self.assertTrue(pivots)
        for pivot in pivots:
            self.assertEqual(pivot["confirmed_index"], pivot["pivot_index"] + 2)

    def test_analysis_returns_transparent_schema(self):
        rng = np.random.default_rng(7)
        close = 100 + np.cumsum(rng.normal(0.15, 1.0, 160))
        frame = pd.DataFrame({
            "trading_date": pd.date_range("2025-01-01", periods=160, freq="B"),
            "open": close - 0.3, "high": close + 1.0,
            "low": close - 1.0, "close": close,
            "volume": np.full(160, 10000),
        })
        result = MODULE.analyse_frame(frame, "TEST")
        self.assertEqual(result["symbol"], "TEST")
        self.assertIn(result["structure_bias"], {"BULLISH", "BEARISH", "UNCONFIRMED"})
        self.assertLessEqual(len(result["recent_events"]), 5)
        self.assertIn("methodology", result)
        self.assertGreaterEqual(len(result["support_resistance_zones"]), 0)

    def test_short_history_is_not_scored(self):
        frame = pd.DataFrame({
            "open": [10] * 20, "high": [11] * 20, "low": [9] * 20,
            "close": [10] * 20, "volume": [100] * 20,
        })
        self.assertIsNone(MODULE.analyse_frame(frame, "SHORT"))


if __name__ == "__main__":
    unittest.main()
