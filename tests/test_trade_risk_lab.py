import unittest

from src.trade_risk_lab import monte_carlo_trade, position_size


class TradeRiskLabTests(unittest.TestCase):
    def test_position_size_respects_budget_and_lots(self):
        result = position_size(100000, 0.01, 250, 240, cost_per_share=0.2, lot_size=25)
        self.assertEqual(result["quantity"] % 25, 0)
        self.assertLessEqual(result["estimated_max_loss"], result["risk_budget"])

    def test_monte_carlo_is_reproducible_and_sums(self):
        returns = [0.01, -0.008, 0.004, -0.003, 0.006] * 8
        a = monte_carlo_trade(returns, 100, 95, 110, simulations=10000, seed=7)
        b = monte_carlo_trade(returns, 100, 95, 110, simulations=10000, seed=7)
        self.assertEqual(a, b)
        total = a["target_probability"] + a["stop_probability"] + a["expiry_probability"]
        self.assertAlmostEqual(total, 1.0)


if __name__ == "__main__":
    unittest.main()
