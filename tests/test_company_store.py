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
                "stocks": [{"symbol": "AAA", "close": 100}]}), encoding="utf-8")
            (out / "equities.csv").write_text(
                "trading_date,symbol,series,open,high,low,close,volume,turnover,trades\n"
                "2026-12-30,AAA,EQ,90,105,89,100,1200,120000,45\n"
                "2026-12-31,AAA,EQ,100,110,98,108,1500,162000,51\n"
                "2026-12-31,BBB,EQ,20,22,19,21,300,6300,10\n",
                encoding="utf-8")
            (out / "corporate_intelligence_events.csv").write_text(
                "symbol,event_type,event_date,source_url\nAAA,board_meeting,2026-12-31,https://example.com/filing\n",
                encoding="utf-8")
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
            market = json.loads((alpha / "market_data.json").read_text())
            self.assertEqual(market["row_count"], 2)
            self.assertEqual(market["fields"]["close"], [100.0, 108.0])
            self.assertEqual(market["first_date"], "2026-12-30")
            self.assertEqual(json.loads((alpha / "corporate_events.json").read_text())["events"][0]["event_type"], "board_meeting")
            self.assertEqual(json.loads((beta / "market_data.json").read_text())["status"], "AVAILABLE")
            self.assertEqual(json.loads((beta / "market_data.json").read_text())["row_count"], 1)


if __name__ == "__main__":
    unittest.main()
