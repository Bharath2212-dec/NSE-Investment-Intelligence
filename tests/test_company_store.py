import json
import tempfile
import unittest
from pathlib import Path

from src.build_company_store import build

class CompanyStoreTests(unittest.TestCase):
    def test_company_partition_and_module_pipes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "company_data_coverage.json").write_text(json.dumps({
                "companies": [
                    {"symbol": "AAA", "company_name": "Alpha Ltd", "sector": "IT",
                     "industry": "Software", "company_financial_status": "AVAILABLE",
                     "financial_coverage_pct": 50, "financial_facts": {"revenue": {"value": 10}},
                     "valuation": {}},
                    {"symbol": "BBB", "company_name": "Beta Ltd", "company_financial_status": "FILING_DATA_REQUIRED",
                     "financial_coverage_pct": 0, "financial_facts": {}, "valuation": {}}
                ]}), encoding="utf-8")
            (out / "fundamentals_data.json").write_text(json.dumps({
                "companies": {"AAA": {"reported_facts": {"revenue": 10}}}}), encoding="utf-8")
            (out / "quant_dashboard_data.json").write_text(json.dumps({
                "stocks": [{"symbol": "AAA", "close": 100}] }), encoding="utf-8")
            (out / "investment_catalogue.json").write_text(json.dumps({
                "stocks": [{"symbol": "AAA", "company_name": "Alpha Ltd"}]}), encoding="utf-8")
            (out / "supply_chain_data.json").write_text(json.dumps({
                "relationships": [{"company_symbol": "AAA", "counterparty": "Vendor A"}],
                "candidates": [{"company_symbol": "BBB", "counterparty": "Candidate B"}]}), encoding="utf-8")
            build(out)
            index = json.loads((out / "company_store/index.json").read_text())
            self.assertEqual(index["company_count"], 2)
            self.assertTrue((out / "investment_catalogue_index.json").is_file())
            self.assertTrue((out / "investment_catalogue_products.json").is_file())
            alpha = out / "company_store/companies/AAA/modules"
            beta = out / "company_store/companies/BBB/modules"
            self.assertTrue((out / "company_store/companies/AAA/manifest.json").is_file())
            self.assertEqual(json.loads((alpha / "fundamentals.json").read_text())["reported_statements"]["reported_facts"]["revenue"], 10)
            self.assertEqual(len(json.loads((alpha / "supply_chain.json").read_text())["relationships"]), 1)
            self.assertEqual(len(json.loads((beta / "supply_chain.json").read_text())["unverified_candidates"]), 1)
            self.assertEqual(json.loads((beta / "news.json").read_text())["status"], "NOT_CONNECTED")

if __name__ == "__main__":
    unittest.main()
