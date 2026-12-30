import unittest
from src.trade_decision_lab import position_size, monte_carlo_trade, committee_review

class TradeDecisionLabTests(unittest.TestCase):
    def test_position_size_respects_risk_and_whole_lots(self):
        result = position_size(100000, 100, 95, risk_pct=1, lot_size=10, max_exposure_pct=20)
        self.assertEqual(result["quantity"] % 10, 0)
        self.assertLessEqual(result["estimated_stop_loss"], 1000)
        self.assertLessEqual(result["entry_value"], 20000)

    def test_position_size_rejects_missing_stop(self):
        with self.assertRaises(ValueError):
            position_size(100000, 100, 100)

    def test_monte_carlo_is_reproducible_and_probabilities_sum(self):
        closes = [100 * (1.001 ** i) for i in range(40)]
        a = monte_carlo_trade(closes, 140, 150, 130, simulations=1000, seed=7)
        b = monte_carlo_trade(closes, 140, 150, 130, simulations=1000, seed=7)
        self.assertEqual(a, b)
        self.assertAlmostEqual(a["target_hit_probability_pct"] + a["stop_hit_probability_pct"] + a["expiry_probability_pct"], 100, places=2)

    def test_short_trade_barriers(self):
        closes = [200 * (0.999 ** i) for i in range(40)]
        result = monte_carlo_trade(closes, 192, 180, 205, side="short", simulations=100)
        self.assertEqual(result["side"], "short")

    def test_risk_manager_veto(self):
        result = committee_review({"quant_score_0_100":80,"return_6m_pct":12,"pe":18,"debt_equity":0.4,"max_drawdown_pct":-14})
        self.assertEqual(result["committee_result"], "RISK_VETO")
        self.assertTrue(result["agents"]["risk_manager"]["veto"])

    def test_missing_data_is_not_fabricated(self):
        result = committee_review({"quant_score_0_100":80})
        self.assertIn("pe", result["missing_fields"])
        self.assertEqual(result["committee_result"], "INCONCLUSIVE")

if __name__ == "__main__":
    unittest.main()
