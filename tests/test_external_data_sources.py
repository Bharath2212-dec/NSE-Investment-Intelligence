import json
import tempfile
import unittest
from pathlib import Path

from src.build_external_data_sources import SOURCE_CATALOGUE, load_tej_validation


class ExternalDataSourceTests(unittest.TestCase):
    def test_catalogue_has_required_source_families(self):
        ids = {item["id"] for item in SOURCE_CATALOGUE}
        self.assertTrue({"nse_official", "bse_official", "kaggle", "screener",
                         "tejhq", "dalalos", "sebi", "mca", "rbi", "mospi",
                         "amfi", "nsdl", "nifty_indices"} <= ids)

    def test_screener_is_not_marked_for_automated_ingestion(self):
        item = next(x for x in SOURCE_CATALOGUE if x["id"] == "screener")
        self.assertEqual(item["role"], "research_reference_only")
        self.assertIn("no automated scraping", item["access"])

    def test_tej_validation_uses_aggregate_report_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tej_validation.json"
            path.write_text(json.dumps({
                "status": "compared", "matched_rows": 12500, "matched_dates": 1250,
                "within_0_5pct": 99.2, "median_abs_difference_pct": 0.01,
                "p95_abs_difference_pct": 0.12, "local_as_of": "2026-12-30",
                "tej_as_of": "2026-12-30", "years_checked": [{"year": 2025}],
                "years_unavailable": [], "note": "NSE remains canonical."
            }), encoding="utf-8")
            report = load_tej_validation(Path(folder))
            self.assertEqual(report["status"], "COMPARED")
            self.assertEqual(report["matched_rows"], 12500)
            self.assertNotIn("rows", report)
            self.assertNotIn("prices", report)

    def test_missing_tej_validation_is_explicit(self):
        with tempfile.TemporaryDirectory() as folder:
            report = load_tej_validation(Path(folder))
            self.assertEqual(report["status"], "NOT_RUN")


if __name__ == "__main__":
    unittest.main()
