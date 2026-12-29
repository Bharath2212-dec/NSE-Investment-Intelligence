import unittest

import pandas as pd

from src.build_market_regime import FACTOR_WEIGHTS, build_regime_frame, classify_regime


class AdaptiveMarketRegimeTests(unittest.TestCase):
    def test_regime_classifier_states(self):
        self.assertEqual(classify_regime(8, 0.68, 16, True), "BULL")
        self.assertEqual(classify_regime(-8, 0.32, 18, False), "BEAR")
        self.assertEqual(classify_regime(1, 0.50, 14, False), "SIDEWAYS")
        self.assertEqual(classify_regime(-1, 0.49, 31, False), "HIGH_VOLATILITY")
        self.assertEqual(classify_regime(None, 0.50, 14, True), "TRANSITION")

    def test_factor_weights_are_normalised(self):
        for regime, weights in FACTOR_WEIGHTS.items():
            self.assertAlmostEqual(sum(weights.values()), 1.0, places=8, msg=regime)

    def test_market_frame_uses_only_eq_series(self):
        dates = pd.bdate_range("2025-01-01", periods=100)
        rows = []
        for symbol, drift in (("AAA", 0.002), ("BBB", 0.001), ("CCC", -0.0005)):
            price = 100.0
            for day in dates:
                price *= 1 + drift
                rows.append({"trading_date": day, "symbol": symbol, "series": "EQ", "close": price})
        rows.append({"trading_date": dates[-1], "symbol": "ETF", "series": "BE", "close": 100})
        frame = build_regime_frame(pd.DataFrame(rows))
        self.assertEqual(len(frame), len(dates))
        self.assertEqual(frame.iloc[-1]["trading_date"], dates[-1].strftime("%Y-%m-%d"))
        self.assertIn(frame.iloc[-1]["regime"], FACTOR_WEIGHTS)


if __name__ == "__main__":
    unittest.main()
