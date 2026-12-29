import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location(
    "nse_financial_importer",
    Path(__file__).parents[1] / "src" / "import_nse_annual_report_financials.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class NSEAnnualReportImporterTests(unittest.TestCase):
    def test_consolidated_basis_is_preferred_and_provenance_is_retained(self):
        company = {
            "s": "RELIANCE",
            "name": "Reliance Industries Limited",
            "years": [2024, 2025],
            "b": {
                "consolidated": {
                    "k": {"revenue": [1000, 1200], "profit": [100, 140], "assets": [2000, 2300]},
                    "x": {"cash_and_equivalents": [200, 250]},
                },
                "standalone": {
                    "k": {"revenue": [500, 600], "profit": [50, 60], "assets": [1000, 1100]},
                    "x": {},
                },
            },
        }
        reports = {"20242025": {"report_date": "2025-08-01", "source_url": "https://nse.example/annual-report.pdf", "source_title": "Reliance FY25 Annual Report"}}
        rows = MODULE.facts_for_company("RELIANCE", company, "Reliance Industries Limited", reports)
        revenue_2025 = next(r for r in rows if r["metric"] == "revenue" and r["frame_year"] == 2025)
        self.assertEqual(revenue_2025["value"], 1200)
        self.assertEqual(revenue_2025["company_name"], "Reliance Industries Limited")
        self.assertEqual(revenue_2025["filing_url"], "")
        self.assertEqual(revenue_2025["filed_date"], "")
        self.assertEqual(revenue_2025["related_report_url"], "https://nse.example/annual-report.pdf")
        self.assertEqual(revenue_2025["related_report_date"], "2025-08-01")
        self.assertEqual(revenue_2025["related_report_title"], "Reliance FY25 Annual Report")
        self.assertEqual(revenue_2025["reporting_basis"], "consolidated")
        self.assertEqual(revenue_2025["unit"], "INR crore")
        self.assertIn("PhdSatyam/Phddata", revenue_2025["source"])
        self.assertEqual(revenue_2025["filed_date"], "")
        self.assertEqual(revenue_2025["filing_url"], "")

    def test_standalone_is_used_only_when_consolidated_has_no_values(self):
        company = {
            "s": "ABC",
            "years": [2025],
            "b": {
                "consolidated": {"k": {"revenue": [None]}},
                "standalone": {"k": {"revenue": [75], "profit": [8]}},
            },
        }
        rows = MODULE.facts_for_company("ABC", company)
        self.assertTrue(rows)
        self.assertTrue(all(r["reporting_basis"] == "standalone" for r in rows))
        self.assertEqual(rows[0]["value"], 75)

    def test_fiscal_year_matching_supports_short_and_full_year_labels(self):
        self.assertEqual(MODULE.normalize_fiscal_year("2024-25"), "20242025")
        self.assertEqual(MODULE.normalize_fiscal_year("FY2024-2025"), "20242025")

    def test_missing_company_financials_produce_no_facts(self):
        self.assertEqual(MODULE.facts_for_company("EMPTY", {"years": [], "b": {}}), [])


if __name__ == "__main__":
    unittest.main()
