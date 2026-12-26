import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("investment_catalogues", "src/build_investment_catalogues.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class InvestmentCatalogueTests(unittest.TestCase):
    def test_amfi_parser_reads_nav_rows(self):
        raw = """Open Ended Schemes ( Equity Scheme - Large Cap Fund )\nExample Mutual Fund\n12345;INF000000001;INF000000002;Example Direct Growth;123.456;25-Dec-2026\n"""
        rows = module.parse_amfi(raw)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["scheme_code"], "12345")
        self.assertEqual(rows[0]["nav"], 123.456)
        self.assertEqual(rows[0]["fund_house"], "Example Mutual Fund")
        self.assertEqual(rows[0]["source"], "AMFI")

    def test_amfi_parser_keeps_unavailable_nav_null(self):
        rows = module.parse_amfi("Example Mutual Fund\n12345;;;Example Scheme;N.A.;25-Dec-2026\n")
        self.assertIsNone(rows[0]["nav"])

    def test_no_rows_for_non_scheme_lines(self):
        self.assertEqual(module.parse_amfi("header\nblank\n"), [])

    def test_json_safe_normalizes_nested_nan_and_pandas_missing_values(self):
        value = {
            "price": float("nan"),
            "numpy_value": np.float64(np.nan),
            "missing": pd.NA,
            "nested": [{"turnover": np.float64(np.inf)}],
        }
        cleaned = module.json_safe(value)
        encoded = json.dumps(cleaned, allow_nan=False)
        decoded = json.loads(encoded)
        self.assertIsNone(decoded["price"])
        self.assertIsNone(decoded["numpy_value"])
        self.assertIsNone(decoded["missing"])
        self.assertIsNone(decoded["nested"][0]["turnover"])

    def test_catalogue_build_converts_missing_market_values_to_json_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            pd.DataFrame([{
                "symbol": "TESTCO",
                "security_name": "Test Company",
                "instrument_type": "CASH",
                "asset_class": "Equity",
                "category": "Main-board equity",
                "close": np.nan,
                "sector": np.nan,
            }]).to_csv(output / "market_universe.csv", index=False)
            (output / "quant_dashboard_data.json").write_text(
                json.dumps({"stocks": [{
                    "symbol": "TESTCO",
                    "close": 12.5,
                    "volatility": float("nan"),
                    "details": {"missing": float("nan")},
                }]}),
                encoding="utf-8",
            )

            with patch.object(module, "make_session", return_value=object()), \
                 patch.object(module, "fetch_amfi", return_value=([], {
                     "status": "AVAILABLE", "records": 0, "source": "AMFI"
                 })), \
                 patch.object(module, "fetch_nse_filings", return_value=([], {
                     "status": "UNAVAILABLE", "records": 0, "source": "NSE filings"
                 })):
                module.build(output)

            payload = json.loads((output / "investment_catalogue.json").read_text(encoding="utf-8"))
            json.dumps(payload, allow_nan=False)
            self.assertEqual(len(payload["stocks"]), 1)
            self.assertIsNone(payload["stocks"][0]["sector"])
            self.assertIsNone(payload["stocks"][0]["volatility"])
            self.assertIsNone(payload["stocks"][0]["details"]["missing"])

    def test_json_safe_normalizes_nested_nan_and_pandas_missing_values(self):
        value = {
            "price": float("nan"),
            "numpy_value": np.float64(np.nan),
            "missing": pd.NA,
            "nested": [{"turnover": np.float64(np.inf)}],
        }
        cleaned = module.json_safe(value)
        encoded = json.dumps(cleaned, allow_nan=False)
        decoded = json.loads(encoded)
        self.assertIsNone(decoded["price"])
        self.assertIsNone(decoded["numpy_value"])
        self.assertIsNone(decoded["missing"])
        self.assertIsNone(decoded["nested"][0]["turnover"])

    def test_catalogue_build_converts_missing_market_values_to_json_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            pd.DataFrame([{
                "symbol": "TESTCO",
                "security_name": "Test Company",
                "instrument_type": "CASH",
                "asset_class": "Equity",
                "category": "Main-board equity",
                "close": np.nan,
                "sector": np.nan,
            }]).to_csv(output / "market_universe.csv", index=False)
            (output / "quant_dashboard_data.json").write_text(
                json.dumps({"stocks": [{
                    "symbol": "TESTCO",
                    "close": 12.5,
                    "volatility": float("nan"),
                    "details": {"missing": float("nan")},
                }]}),
                encoding="utf-8",
            )

            with patch.object(module, "make_session", return_value=object()), \
                 patch.object(module, "fetch_amfi", return_value=([], {
                     "status": "AVAILABLE", "records": 0, "source": "AMFI"
                 })), \
                 patch.object(module, "fetch_nse_filings", return_value=([], {
                     "status": "UNAVAILABLE", "records": 0, "source": "NSE filings"
                 })):
                module.build(output)

            payload = json.loads((output / "investment_catalogue.json").read_text(encoding="utf-8"))
            json.dumps(payload, allow_nan=False)
            self.assertEqual(len(payload["stocks"]), 1)
            self.assertIsNone(payload["stocks"][0]["sector"])
            self.assertIsNone(payload["stocks"][0]["volatility"])
            self.assertIsNone(payload["stocks"][0]["details"]["missing"])

if __name__ == "__main__":
    unittest.main()
