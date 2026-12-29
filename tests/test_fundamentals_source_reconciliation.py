import json
import tempfile
import unittest
from pathlib import Path

from src.build_fundamentals import build


class SourceReconciliationTests(unittest.TestCase):
    def test_nse_xbrl_is_attached_without_overwriting_annual_dataset(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            annual = {
                "source_commit": "fixture-commit",
                "companies": {
                    "ABC": {
                        "symbol": "ABC",
                        "company_name": "ABC Limited",
                        "source": "public annual dataset",
                        "source_url": "https://example.test/abc.json",
                        "dataset_license": "CC BY 4.0",
                        "bases": {
                            "consolidated": {
                                "records": [{
                                    "fiscal_year_end": 2025,
                                    "fiscal_year": "FY24-25",
                                    "reported_unit": "INR crore except EPS as printed",
                                    "reported": {"revenue": 1000, "profit": 100, "assets": 800,
                                                 "equity": 400, "pbt": 130, "cfo": 120, "eps": 10},
                                    "quality": "UNFLAGGED",
                                    "use_for_ratios": True
                                }]
                            }
                        }
                    }
                }
            }
            raw_fact = {
                "symbol": "ABC", "concept": "RevenueFromOperations",
                "taxonomy": "https://example.test/taxonomy", "value": 12500000000,
                "unit": "INR", "context_id": "FY25", "period_end": "2025-03-31",
                "period_type": "duration", "consolidated": "Yes",
                "filing_url": "https://example.test/filing.zip"
            }
            (out / "annual_report_financials.json").write_text(json.dumps(annual), encoding="utf-8")
            (out / "nse_financial_facts.json").write_text(json.dumps([raw_fact]), encoding="utf-8")

            build(out)

            payload = json.loads((out / "fundamentals_data.json").read_text(encoding="utf-8"))
            company = payload["companies"]["ABC"]
            self.assertEqual(company["reported_facts"]["revenue"], 1000)
            self.assertEqual(company["source_reconciliation"]["nse_official_xbrl"]["facts"], [raw_fact])
            self.assertEqual(company["source_reconciliation"]["nse_official_xbrl"]["mapping_status"],
                             "NOT_MAPPED_TO_STANDARD_METRICS")
            status = json.loads((out / "fundamentals_calculation_status.json").read_text(encoding="utf-8"))
            self.assertEqual(status["official_nse_xbrl"]["raw_fact_count"], 1)
            self.assertEqual(status["official_nse_xbrl"]["companies_matched_to_annual_dataset"], 1)
            self.assertEqual(status["official_nse_xbrl"]["matched_raw_facts"], 1)

    def test_empty_or_missing_xbrl_does_not_break_annual_fundamentals(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            annual = {
                "companies": {
                    "ABC": {
                        "symbol": "ABC", "company_name": "ABC Limited",
                        "bases": {"standalone": {"records": [{
                            "fiscal_year_end": 2025, "fiscal_year": "FY24-25",
                            "reported": {"revenue": 100, "profit": 10, "assets": 80, "equity": 40, "eps": 1},
                            "quality": "UNFLAGGED", "use_for_ratios": True
                        }]}}
                    }
                }
            }
            (out / "annual_report_financials.json").write_text(json.dumps(annual), encoding="utf-8")
            (out / "nse_financial_facts.json").write_text("[]", encoding="utf-8")
            build(out)
            payload = json.loads((out / "fundamentals_data.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["companies"]["ABC"]["reported_facts"]["revenue"], 100)
            self.assertEqual(payload["companies"]["ABC"]["source_reconciliation"]["nse_official_xbrl"]["facts_count"], 0)


if __name__ == "__main__":
    unittest.main()
