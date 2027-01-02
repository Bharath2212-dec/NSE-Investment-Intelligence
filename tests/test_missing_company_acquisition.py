import json
import tempfile
import unittest
from pathlib import Path

from src.acquire_missing_company_data import load_missing_companies, safe_symbol, extract_pdf_evidence, SEARCH_PROVIDERS


class MissingCompanyAcquisitionTests(unittest.TestCase):
    def test_search_provider_list_has_no_duplicate_providers(self):
        names = [provider[0] for provider in SEARCH_PROVIDERS]
        self.assertEqual(names, ["ddg", "bing", "google_news_rss"])
        self.assertEqual(len(names), len(set(names)))

    def test_safe_symbol_rejects_path_input(self):
        self.assertEqual(safe_symbol("RELIANCE"), "RELIANCE")
        self.assertEqual(safe_symbol("../RELIANCE"), "")

    def test_only_missing_or_partial_companies_are_queued(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "company_data_coverage.json"
            path.write_text(json.dumps({"companies": [
                {"symbol": "FULL", "company_name": "Full Ltd", "company_financial_status": "AVAILABLE",
                 "financial_coverage_pct": 100, "financial_facts": {"revenue": {"value": 10}}},
                {"symbol": "PART", "company_name": "Part Ltd", "company_financial_status": "AVAILABLE",
                 "financial_coverage_pct": 50, "financial_facts": {"revenue": {"value": 10}, "assets": {"value": None}}},
                {"symbol": "NONE", "company_name": "None Ltd", "company_financial_status": "FILING_DATA_REQUIRED",
                 "financial_coverage_pct": 0, "financial_facts": {"revenue": {"value": None}}}
            ]}), encoding="utf-8")
            rows = load_missing_companies(tmp)
            self.assertEqual({x["symbol"] for x in rows}, {"PART", "NONE"})
            self.assertIn("assets", next(x for x in rows if x["symbol"] == "PART")["missing_fields"])

    def test_missing_financial_fact_is_not_zero_filled(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "company_data_coverage.json"
            path.write_text(json.dumps({"companies": [
                {"symbol": "ABC", "company_name": "ABC Ltd", "company_financial_status": "FILING_DATA_REQUIRED",
                 "financial_coverage_pct": 0, "financial_facts": {"revenue": {"value": None}}}
            ]}), encoding="utf-8")
            row = load_missing_companies(tmp)[0]
            self.assertEqual(row["missing_fields"], ["revenue"])
            self.assertEqual(row["coverage_pct"], 0)


if __name__ == "__main__":
    unittest.main()
