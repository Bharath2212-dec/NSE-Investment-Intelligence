import tempfile
import unittest
from pathlib import Path

from src.import_annual_report_dataset import transform_company
from src.build_fundamentals import annual_dataset_company


class AnnualReportDatasetTests(unittest.TestCase):
    def sample(self):
        return {
            "s": "TESTCO", "name": "Test Company", "kind": "core",
            "years": [2023, 2024, 2025],
            "b": {
                "consolidated": {
                    "k": {
                        "revenue": [1000, 1200, 1500],
                        "profit": [100, 120, 150],
                        "pbt": [140, 160, 200],
                        "assets": [2000, 2200, 2500],
                        "equity": [900, 1000, 1100],
                        "cfo": [130, 140, 160],
                        "eps": [10, 12, 15]
                    },
                    "x": {"other_income": [10, 20, 30]},
                    "o": [2024],
                    "cal": []
                },
                "standalone": {
                    "k": {"revenue": [500, 600, 700], "profit": [50, 60, 70],
                          "pbt": [70, 80, 90], "assets": [1000, 1100, 1200],
                          "equity": [450, 500, 550], "cfo": [65, 70, 80],
                          "eps": [5, 6, 7]},
                    "x": {}, "o": [], "cal": []
                }
            }
        }

    def test_transform_preserves_years_basis_units_and_source(self):
        result = transform_company("TESTCO", self.sample(),
                                   {"security_name": "Test Co Ltd", "sector": "Industrials"})
        self.assertEqual(result["company_name"], "Test Co Ltd")
        self.assertEqual(result["bases"]["consolidated"]["records"][0]["fiscal_year"], "FY2022-23")
        self.assertEqual(result["bases"]["consolidated"]["records"][0]["reported_unit"],
                         "INR crore except EPS as printed")
        self.assertEqual(result["bases"]["consolidated"]["records"][1]["quality"], "FLAGGED_SCALE_OUTLIER")
        self.assertEqual(result["dataset_commit"], "51a6909436220536e7aedf91bcf1d3624b80776c")

    def test_flagged_years_not_used_for_ratios_but_retained(self):
        company = transform_company("TESTCO", self.sample(), {"security_name": "Test Co Ltd"})
        result = annual_dataset_company(company)
        self.assertEqual(result["selected_statement_basis"], "consolidated")
        self.assertEqual(len(result["annual_history"]), 3)
        flagged = result["annual_history"][1]
        self.assertEqual(flagged["quality"], "FLAGGED_SCALE_OUTLIER")
        self.assertTrue(all(x["company_value"] is None for x in flagged["ratios"]))
        self.assertEqual(result["fiscal_year"], "2025")
        self.assertEqual(result["reported_facts"]["revenue"], 1500)
        self.assertEqual(result["key_ratios"]["data"][0]["name"], "NET MARGIN")
        self.assertAlmostEqual(result["key_ratios"]["data"][0]["company_value"], 10.0)

    def test_falls_back_to_standalone_when_consolidated_has_no_valid_records(self):
        payload = self.sample()
        payload["b"]["consolidated"]["o"] = [2023, 2024, 2025]
        company = transform_company("TESTCO", payload, {"security_name": "Test Co Ltd"})
        result = annual_dataset_company(company)
        self.assertEqual(result["selected_statement_basis"], "standalone")
        self.assertEqual(result["reported_facts"]["revenue"], 700)


if __name__ == "__main__":
    unittest.main()
