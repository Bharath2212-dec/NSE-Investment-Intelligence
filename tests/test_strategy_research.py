import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.build_strategy_research import build_strategy_research


class StrategyResearchTests(unittest.TestCase):
    def test_build_emits_six_strategy_modules_and_valid_json(self):
        dates = pd.bdate_range("2024-01-01", periods=280)
        rows = []
        for n, symbol in enumerate(("AAA", "BBB", "CCC", "DDD", "EEE", "FFF")):
            rng = np.random.default_rng(100 + n)
            returns = rng.normal(0.0005, 0.012, len(dates))
            close = 100 * np.cumprod(1 + returns)
            for i, day in enumerate(dates):
                rows.append({
                    "trading_date": day, "symbol": symbol, "series": "EQ",
                    "close": close[i], "high": close[i] * 1.01,
                    "low": close[i] * 0.99, "volume": 100000 + i * 10,
                    "turnover": 10000000 + i * 1000,
                })
        rows.append({"trading_date": dates[-1], "symbol": "NOT_EQ", "series": "BE",
                     "close": 100, "high": 101, "low": 99, "volume": 10, "turnover": 10})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "equities.csv"
            pd.DataFrame(rows).to_csv(source, index=False)
            result = build_strategy_research(source, root / "out", max_pair_symbols=6)
            saved = json.loads((root / "out" / "strategy_research.json").read_text(encoding="utf-8"))
            self.assertEqual(set(saved["strategies"]), {
                "momentum", "mean_reversion", "trend_following",
                "pairs_trading", "breakout", "market_making"
            })
            self.assertEqual(saved["strategies"]["market_making"]["status"], "blocked_missing_order_book_data")
            self.assertEqual(len(saved["research_universe"]), 6)
            self.assertTrue((root / "out" / "strategy_signals.csv").is_file())
            self.assertEqual(saved["status"], "available")


if __name__ == "__main__":
    unittest.main()
