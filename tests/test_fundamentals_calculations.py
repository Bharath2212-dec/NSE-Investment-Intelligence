import unittest

from src.build_fundamentals import annual_dataset_company, calculate_market_multiples, safe_div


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
                                         "assets": 800, "equity": 400, "cfo": 120, "eps": 10,
                                         "total_current_assets": 300, "total_current_liabilities": 150,
                                         "inventories": 60, "current_borrowings": 40,
                                         "non_current_borrowings": 80, "cash_and_equivalents": 20,
                                         "capex": -30, "finance_costs": 10,
                                         "depreciation_amortisation": 20},
                        },
                        {
                            "fiscal_year_end": 2024, "fiscal_year": "FY2023-24",
                            "reported_unit": "INR crore except EPS as printed",
                            "use_for_ratios": True, "quality": "UNFLAGGED",
                            "reported": {"revenue": 1200, "profit": 144, "pbt": 180,
                                         "assets": 1000, "equity": 500, "cfo": 190, "eps": 14.4,
                                         "total_current_assets": 400, "total_current_liabilities": 200,
                                         "inventories": 100, "current_borrowings": 50,
                                         "non_current_borrowings": 150, "cash_and_equivalents": 25,
                                         "capex": -40, "finance_costs": 20,
                                         "depreciation_amortisation": 30},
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
        self.assertAlmostEqual(ratios["CURRENT RATIO"]["company_value"], 2.0)
        self.assertAlmostEqual(ratios["QUICK RATIO"]["company_value"], 1.5)
        self.assertAlmostEqual(ratios["DEBT / EQUITY"]["company_value"], 0.4)
        self.assertAlmostEqual(ratios["NET DEBT"]["company_value"], 175.0)
        self.assertAlmostEqual(ratios["FREE CASH FLOW"]["company_value"], 150.0)
        self.assertAlmostEqual(ratios["FCF MARGIN"]["company_value"], 12.5)
        self.assertAlmostEqual(ratios["ASSET TURNOVER"]["company_value"], 1.2)
        self.assertAlmostEqual(ratios["EBITDA MARGIN (PROXY)"]["company_value"], 19.1667, places=3)
        self.assertEqual(result["dataset_license"], "CC BY 4.0")


    def test_market_multiples_require_real_price_and_capital_inputs(self):
        result = calculate_market_multiples(
            price=100, face_value=10, equity_share_capital=50,
            book_equity=250, revenue=100,
            current_debt=20, noncurrent_debt=30, cash=10,
            ebitda_proxy=54,
        )
        self.assertAlmostEqual(result["shares_outstanding_crore"], 5.0)
        self.assertAlmostEqual(result["market_cap_crore"], 500.0)
        self.assertAlmostEqual(result["pb"], 2.0)
        self.assertAlmostEqual(result["ps"], 5.0)
        self.assertAlmostEqual(result["enterprise_value_crore"], 540.0)
        self.assertAlmostEqual(result["ev_ebitda_pbt_proxy"], 10.0)

    def test_market_multiples_do_not_invent_missing_inputs(self):
        result = calculate_market_multiples(
            price=100, face_value=None, equity_share_capital=50,
            book_equity=250, revenue=100,
            current_debt=20, noncurrent_debt=30, cash=10,
            ebitda_proxy=54,
        )
        self.assertIsNone(result["market_cap_crore"])
        self.assertIsNone(result["pb"])
        self.assertIsNone(result["ps"])
        self.assertIsNone(result["ev_ebitda_pbt_proxy"])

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
