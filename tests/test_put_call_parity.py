import importlib.util
import tempfile
import unittest
from pathlib import Path

import pandas as pd

SPEC = importlib.util.spec_from_file_location(
    "build_put_call_parity", Path(__file__).parents[1] / "src" / "build_put_call_parity.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class PutCallParityTests(unittest.TestCase):
    def test_at_expiry_synthetic_forward_equals_spot(self):
        # At expiry C-P=S-K. The implied forward K+(C-P) must equal S.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pd.DataFrame([
                {"symbol": "NIFTY", "expiry": "2026-12-29", "strike": 25250,
                 "option_type": "CE", "close": 100, "underlying_price": 25300},
                {"symbol": "NIFTY", "expiry": "2026-12-29", "strike": 25250,
                 "option_type": "PE", "close": 50, "underlying_price": 25300},
            ]).to_csv(root / "chain.csv", index=False)
            pd.DataFrame([{"trading_date": "2026-12-29"}]).to_csv(root / "status.csv", index=False)
            result = MODULE.build_parity(root / "chain.csv", root / "status.csv", root)
            row = pd.read_csv(root / "fo_put_call_parity.csv").iloc[0]
            self.assertEqual(result["status"], "SUCCESS")
            self.assertAlmostEqual(row["implied_forward"], 25300, places=6)
            self.assertEqual(row["parity_status"], "EXPIRY_IDENTITY_CHECK")

    def test_missing_source_date_does_not_guess(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pd.DataFrame([{"symbol":"NIFTY","expiry":"2027-01-05","strike":25000,
                           "option_type":"CE","close":100,"underlying_price":25000},
                          {"symbol":"NIFTY","expiry":"2027-01-05","strike":25000,
                           "option_type":"PE","close":100,"underlying_price":25000}]).to_csv(
                               root / "chain.csv", index=False)
            result = MODULE.build_parity(root / "chain.csv", root / "missing.csv", root)
            self.assertEqual(result["status"], "MISSING_AS_OF_DATE")
            self.assertEqual(result["contracts_scanned"], 0)

    def test_unpaired_call_is_not_scored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pd.DataFrame([{"symbol":"NIFTY","expiry":"2027-01-05","strike":25000,
                           "option_type":"CE","close":100,"underlying_price":25000}]).to_csv(
                               root / "chain.csv", index=False)
            pd.DataFrame([{"trading_date":"2026-12-29"}]).to_csv(root / "status.csv", index=False)
            result = MODULE.build_parity(root / "chain.csv", root / "status.csv", root)
            self.assertEqual(result["status"], "NO_PAIRED_QUOTES")
            self.assertEqual(result["contracts_scanned"], 0)
            # Empty-state CSV must remain readable by the dashboard builder.
            empty = pd.read_csv(root / "fo_put_call_parity.csv")
            self.assertIn("symbol", empty.columns)
            self.assertIn("implied_forward", empty.columns)

    def test_empty_chain_file_is_reported_without_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "chain.csv").write_text("", encoding="utf-8")
            pd.DataFrame([{"trading_date": "2026-12-29"}]).to_csv(root / "status.csv", index=False)
            result = MODULE.build_parity(root / "chain.csv", root / "status.csv", root)
            self.assertEqual(result["status"], "NO_VALID_QUOTES")
            empty = pd.read_csv(root / "fo_put_call_parity.csv")
            self.assertIn("symbol", empty.columns)


if __name__ == "__main__":
    unittest.main()
