import unittest

from src.build_fundamentals import annual_dataset_company, cagr_percent
from src.import_annual_report_dataset import transform_company


class CoreStockMetricTests(unittest.TestCase):
    def sample(self):
        return {
            "s": "TESTCO", "name": "Test Company", "kind": "core",
            "years": [2022, 2023, 2024, 2025, 2026, 2027],
            "b": {"consolidated": {
                "k": {
                    "revenue": [800, 900, 1000, 1100, 1200, 1400],
                    "profit": [80, 90, 100, 110, 120, 140],
                    "pbt": [110, 120, 130, 140, 150, 170],
                    "assets": [1600, 1700, 1800, 1900, 2000, 2200],
                    "equity": [700, 750, 800, 850, 900, 1000],
                    "cfo": [100, 110, 120, 130, 140, 160],
                    "eps": [8, 9, 10, 11, 12, 14],
                },
                "x": {"finance_costs": [10, 11, 12, 13, 14, 16],
                      "depreciation_amortisation": [20, 22, 24, 26, 28, 32],
                      "total_current_assets": [500, 520, 540, 560, 580, 600],
                      "total_current_liabilities": [300, 310, 320, 330, 340, 350],
                      "current_borrowings": [50, 50, 50, 50, 50, 50],
                      "non_current_borrowings": [100, 100, 100, 100, 100, 100],
                      "capex": [40, 45, 50, 55, 60, 70]},
                "o": [], "cal": []
            }, "standalone": {"k": {}, "x": {}, "o": [], "cal": []}}
        }

    def test_cagr_requires_positive_endpoints(self):
        self.assertAlmostEqual(cagr_percent(140, 80, 5), ((140 / 80) ** .2 - 1) * 100)
        self.assertIsNone(cagr_percent(140, 0, 5))
        self.assertIsNone(cagr_percent(-140, 80, 5))

    def test_roce_proxy_and_five_year_cagr_are_emitted(self):
        company = transform_company("TESTCO", self.sample(), {"security_name": "Test Co Ltd"})
        result = annual_dataset_company(company)
        ratios = {x["name"]: x for x in result["key_ratios"]["data"]}
        self.assertIn("ROCE (EBIT PROXY)", ratios)
        self.assertIsNotNone(ratios["ROCE (EBIT PROXY)"]["company_value"])
        self.assertAlmostEqual(ratios["REVENUE CAGR (5Y)"]["company_value"],
                               ((1400 / 800) ** .2 - 1) * 100, places=3)
        self.assertAlmostEqual(ratios["EPS CAGR (5Y)"]["company_value"],
                               ((14 / 8) ** .2 - 1) * 100, places=3)

    def test_missing_debt_component_does_not_understate_debt(self):
        company = transform_company("TESTCO", self.sample(), {"security_name": "Test Co Ltd"})
        record = company["bases"]["consolidated"]["records"][-1]
        record["reported"].pop("current_borrowings", None)
        result = annual_dataset_company(company)
        ratios = {x["name"]: x for x in result["key_ratios"]["data"]}
        self.assertIsNone(ratios["DEBT / EQUITY"]["company_value"])


if __name__ == "__main__":
    unittest.main()
