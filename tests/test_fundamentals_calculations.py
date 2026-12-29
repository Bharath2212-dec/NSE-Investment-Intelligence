import unittest

from src.build_fundamentals import calculate_company, safe_div


class FundamentalsCalculationTests(unittest.TestCase):
    def setUp(self):
        self.facts = []
        rows = {
            "2023": {
                "revenue": 1000, "gross_profit": 400, "operating_income": 180,
                "net_income": 100, "total_assets": 800, "shareholders_equity": 400,
                "current_assets": 300, "current_liabilities": 150,
                "cash_and_equivalents": 50, "inventory": 60,
                "short_term_debt": 40, "long_term_debt": 160,
                "interest_expense": 20, "operating_cash_flow": 130,
                "capital_expenditure": -30,
            },
            "2024": {
                "revenue": 1200, "gross_profit": 480, "operating_income": 240,
                "net_income": 144, "total_assets": 1000, "shareholders_equity": 500,
                "current_assets": 360, "current_liabilities": 180,
                "cash_and_equivalents": 70, "inventory": 80,
                "short_term_debt": 50, "long_term_debt": 150,
                "interest_expense": 24, "operating_cash_flow": 190,
                "capital_expenditure": -40,
            },
        }
        for year, metrics in rows.items():
            for metric, value in metrics.items():
                self.facts.append({
                    "metric": metric, "value": value, "fiscal_year": year,
                    "frame_year": int(year), "filed_date": year + "-03-01",
                    "ticker": "TEST", "unit": "USD", "filing_url": "https://example.com/filing",
                })

    def test_safe_division_rejects_zero_and_missing(self):
        self.assertIsNone(safe_div(10, 0))
        self.assertIsNone(safe_div(None, 2))
        self.assertEqual(safe_div(10, 2), 5)

    def test_calculates_reported_financial_ratios(self):
        result = calculate_company(self.facts)
        self.assertEqual(result["status"], "calculated")
        ratios = {r["name"]: r for r in result["key_ratios"]["data"]}
        self.assertAlmostEqual(ratios["GROSS MARGIN"]["company_value"], 40.0)
        self.assertAlmostEqual(ratios["OPERATING MARGIN"]["company_value"], 20.0)
        self.assertAlmostEqual(ratios["NET MARGIN"]["company_value"], 12.0)
        self.assertAlmostEqual(ratios["ROE"]["company_value"], 144 / 450 * 100)
        self.assertAlmostEqual(ratios["CURRENT RATIO"]["company_value"], 2.0)
        self.assertAlmostEqual(ratios["DEBT / EQUITY"]["company_value"], 0.4)
        self.assertAlmostEqual(ratios["FREE CASH FLOW"]["company_value"], 150)
        self.assertAlmostEqual(ratios["FCF MARGIN"]["company_value"], 12.5)

    def test_missing_debt_component_is_not_assumed_to_be_zero(self):
        facts = [
            {"metric": "short_term_debt", "value": 20, "fiscal_year": "2024", "ticker": "DEBT"},
            {"metric": "shareholders_equity", "value": 100, "fiscal_year": "2024", "ticker": "DEBT"},
            {"metric": "cash_and_equivalents", "value": 10, "fiscal_year": "2024", "ticker": "DEBT"},
        ]
        result = calculate_company(facts)
        ratios = {r["name"]: r for r in result["key_ratios"]["data"]}
        self.assertIsNone(ratios["DEBT / EQUITY"]["company_value"])
        self.assertIsNone(ratios["NET DEBT"]["company_value"])

    def test_market_valuation_is_not_fabricated(self):
        result = calculate_company(self.facts)
        ratios = {r["name"]: r for r in result["key_ratios"]["data"]}
        for name in ("P/E", "EV/EBITDA", "P/B", "P/S"):
            self.assertIsNone(ratios[name]["company_value"])
            self.assertEqual(ratios[name]["calculation_status"], "insufficient_reported_inputs")

    def test_missing_prior_year_does_not_invent_average_balance_ratios(self):
        result = calculate_company(self.facts[-15:])
        ratios = {r["name"]: r for r in result["key_ratios"]["data"]}
        self.assertIsNone(ratios["ROE"]["company_value"])
        self.assertIsNone(ratios["ROA"]["company_value"])


if __name__ == "__main__":
    unittest.main()
