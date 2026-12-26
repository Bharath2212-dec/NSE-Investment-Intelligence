import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.build_data_coverage import build, json_safe


class CompanyCoverageTests(unittest.TestCase):
    def test_json_safe_converts_pandas_and_numpy_missing_values(self):
        value = {
            "nan": float("nan"),
            "numpy_nan": np.float64(np.nan),
            "pd_na": pd.NA,
            "nested": [1, np.int64(2), None],
        }
        cleaned = json_safe(value)
        encoded = json.dumps(cleaned, allow_nan=False)
        decoded = json.loads(encoded)
        self.assertIsNone(decoded["nan"])
        self.assertIsNone(decoded["numpy_nan"])
        self.assertIsNone(decoded["pd_na"])
        self.assertEqual(decoded["nested"], [1, 2, None])

    def test_build_keeps_equity_and_null_price_without_json_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            pd.DataFrame([{
                "asset_class": "Equity",
                "symbol": "TESTCO",
                "security_name": "Test Company",
                "isin": "INE000000000",
                "sector": "Industrials",
                "industry": "Manufacturing",
                "close": np.nan,
            }]).to_csv(out / "market_universe.csv", index=False)
            (out / "fundamentals_data.json").write_text(
                json.dumps({"companies": {}}), encoding="utf-8"
            )

            build(out)

            data = json.loads((out / "company_data_coverage.json").read_text(encoding="utf-8"))
            self.assertEqual(data["summary"]["companies"], 1)
            company = data["companies"][0]
            self.assertEqual(company["symbol"], "TESTCO")
            self.assertIsNone(company["market_price"])
            self.assertEqual(company["price_status"], "AWAITING_LIVE_PRICE")
            self.assertEqual(company["company_financial_status"], "FILING_DATA_REQUIRED")


if __name__ == "__main__":
    unittest.main()
