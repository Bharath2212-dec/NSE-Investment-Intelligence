import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.dataset_pipeline import audit

class DatasetPipelineTests(unittest.TestCase):
    def test_core_dataset_passes_and_optional_sources_warn(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with (root / "equities.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["trading_date","symbol","series","open","high","low","close","volume"])
                w.writeheader()
                w.writerow({"trading_date":"2026-12-30","symbol":"ABC","series":"EQ","open":"10","high":"12","low":"9","close":"11","volume":"100"})
            result = audit("data", tmp)
            self.assertEqual(result["status"], "PASS")
            self.assertTrue(result["optional_warnings"])
            self.assertTrue((root / "dataset_quality_report.json").is_file())

    def test_missing_required_dataset_fails_precisely(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = audit("data", tmp)
            self.assertEqual(result["status"], "FAIL")
            self.assertTrue(any("equities.csv" in x for x in result["required_errors"]))

    def test_invalid_json_is_fatal_when_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "strategy_survival_lab.json").write_text("{broken", encoding="utf-8")
            result = audit("analysis", tmp)
            self.assertEqual(result["status"], "FAIL")
            self.assertTrue(any("strategy_survival_lab.json" in x for x in result["required_errors"]))

if __name__ == "__main__":
    unittest.main()
