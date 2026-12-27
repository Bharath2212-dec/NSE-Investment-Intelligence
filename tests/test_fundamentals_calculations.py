import unittest

from src.build_fundamentals import annual_dataset_company, safe_div


class NSEFundamentalsCalculationTests(unittest.TestCase):
    def test_safe_division_rejects_zero_and_missing(self):
        self.assertIsNone(safe_div(10, 0))
        self.assertIsNone(safe_div(None, 2))
        self.assertEqual(safe_div(10, 2), 5)

    def test_calculates_ratios_from_nse_annual_report_records(self):
        company = {
            "symbol": "TEST",
            "company_name": "Test NSE Limited",
            "source": "NSE annual-report dataset",
            "source_url": "https://example.com/annual-report-data",
            "dataset_license": "CC BY 4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "methodology_url": "https://example.com/methodology",
            "bases": {
                "consolidated": {
                    "records": [
                        {
                            "fiscal_year_end": 2023, "fiscal_year": "FY2022-23",
                            "reported_unit": "INR crore except EPS as printed",
                            "use_for_ratios": True, "quality": "UNFLAGGED",
                            "reported": {"revenue": 1000, "profit": 100, "pbt": 130,
                                         "assets": 800, "equity": 400, "cfo": 120, "eps": 10},
                        },
                        {
                            "fiscal_year_end": 2024, "fiscal_year": "FY2023-24",
                            "reported_unit": "INR crore except EPS as printed",
                            "use_for_ratios": True, "quality": "UNFLAGGED",
                            "reported": {"revenue": 1200, "profit": 144, "pbt": 180,
                                         "assets": 1000, "equity": 500, "cfo": 190, "eps": 14.4},
                        },
                    ]
                }
            },
        }
        result = annual_dataset_company(company)
        self.assertEqual(result["status"], "calculated")
        self.assertEqual(result["symbol"], "TEST")
        self.assertEqual(result["selected_statement_basis"], "consolidated")
        ratios = {r["name"]: r for r in result["key_ratios"]["data"]}
        self.assertAlmostEqual(ratios["NET MARGIN"]["company_value"], 12.0)
        self.assertAlmostEqual(ratios["ROA"]["company_value"], 14.4)
        self.assertAlmostEqual(ratios["ROE"]["company_value"], 28.8)
        self.assertAlmostEqual(ratios["REVENUE GROWTH"]["company_value"], 20.0)
        self.assertEqual(result["dataset_license"], "CC BY 4.0")

    def test_flagged_latest_year_is_not_used_for_ratios(self):
        company = {
            "symbol": "TEST",
            "company_name": "Test NSE Limited",
            "bases": {
                "consolidated": {
                    "records": [
                        {
                            "fiscal_year_end": 2023, "fiscal_year": "FY2022-23",
                            "use_for_ratios": True, "quality": "UNFLAGGED",
                            "reported": {"revenue": 1000, "profit": 100, "assets": 800, "equity": 400},
                        },
                        {
                            "fiscal_year_end": 2024, "fiscal_year": "FY2023-24",
                            "use_for_ratios": False, "quality": "FLAGGED_SCALE_OUTLIER",
                            "reported": {"revenue": 1200000, "profit": 144000, "assets": 1000000, "equity": 500000},
                        },
                    ]
                }
            },
        }
        result = annual_dataset_company(company)
        self.assertEqual(result["fiscal_year"], "2023")
        self.assertEqual(result["latest_source_record_quality"], "UNFLAGGED")


if __name__ == "__main__":
    unittest.main()
