import unittest
from src.valuation_models import (calculate_dcf, calculate_multiples, calculate_peer_median,\n                                  calculate_graham_number, calculate_graham_formula)


class ValuationModelTests(unittest.TestCase):
    def test_multiples_calculate_only_from_positive_inputs(self):
        result = calculate_multiples(share_price=100, eps=5, book_value_per_share=25,
                                     sales_per_share=50, enterprise_value=1200, ebitda=200)
        self.assertEqual(result["P/E"]["value"], 20)
        self.assertEqual(result["P/B"]["value"], 4)
        self.assertEqual(result["P/S"]["value"], 2)
        self.assertEqual(result["EV/EBITDA"]["value"], 6)

    def test_missing_and_negative_denominators_are_not_fabricated(self):
        result = calculate_multiples(share_price=100, eps=None, book_value_per_share=-2)
        self.assertEqual(result["P/E"]["status"], "MISSING_INPUTS")
        self.assertEqual(result["P/B"]["status"], "NOT_MEANINGFUL")
        self.assertIsNone(result["P/S"]["value"])

    def test_peer_median_requires_verified_same_industry_and_period(self):
        companies = [
            {"symbol":"AAA","sector":"Banks","industry":"Private Banks","fiscal_period":"FY26",
             "classification_verified":True,"pe":20},
            {"symbol":"BBB","sector":"Banks","industry":"Private Banks","fiscal_period":"FY26",
             "classification_verified":True,"pe":30},
            {"symbol":"CCC","sector":"Banks","industry":"Private Banks","fiscal_period":"FY26",
             "classification_verified":True,"pe":40},
            {"symbol":"DDD","sector":"Banks","industry":"Public Banks","fiscal_period":"FY26",
             "classification_verified":True,"pe":99},
            {"symbol":"EEE","sector":"Banks","industry":"Private Banks","fiscal_period":"FY26",
             "classification_verified":False,"pe":88},
            {"symbol":"FFF","sector":"Banks","industry":"Private Banks","fiscal_period":"FY25",
             "classification_verified":True,"pe":77},
        ]
        result = calculate_peer_median(company_symbol="SELF",sector="Banks",
            industry="Private Banks",fiscal_period="FY26",metric="pe",
            companies=companies,minimum_peers=3)
        self.assertEqual(result["status"],"CALCULATED")
        self.assertEqual(result["median"],30)
        self.assertEqual(result["peer_count"],3)
        self.assertEqual(result["peer_symbols"],["AAA","BBB","CCC"])

    def test_peer_median_suppressed_when_sample_is_too_small(self):
        rows=[{"symbol":"AAA","sector":"Banks","industry":"Private Banks","fiscal_period":"FY26",
               "classification_verified":True,"pe":20}]
        result=calculate_peer_median(company_symbol="SELF",sector="Banks",
            industry="Private Banks",fiscal_period="FY26",metric="pe",companies=rows)
        self.assertEqual(result["status"],"INSUFFICIENT_COMPARABLE_PEERS")
        self.assertIsNone(result["median"])

    def test_dcf_requires_explicit_inputs_and_returns_per_share_value(self):
        empty=calculate_dcf(current_fcf=None,growth_rates=[],wacc=None,
             terminal_growth=None,net_debt=None,shares_outstanding=None)
        self.assertEqual(empty["status"],"MISSING_INPUTS")
        result=calculate_dcf(current_fcf=100,growth_rates=[.10,.08,.06],wacc=.10,
             terminal_growth=.03,net_debt=50,shares_outstanding=100,market_price=9)
        self.assertEqual(result["status"],"CALCULATED")
        self.assertGreater(result["intrinsic_value_per_share"],0)
        self.assertIsNotNone(result["margin_of_safety_pct"])


    def test_graham_number_uses_positive_eps_and_book_value(self):
        result = calculate_graham_number(eps=10, book_value_per_share=100)
        self.assertEqual(result["status"], "CALCULATED")
        self.assertAlmostEqual(result["intrinsic_value_per_share"], (22500 ** 0.5), places=4)

    def test_graham_number_rejects_negative_inputs(self):
        result = calculate_graham_number(eps=-1, book_value_per_share=100)
        self.assertEqual(result["status"], "NOT_MEANINGFUL")
        self.assertIsNone(result["intrinsic_value_per_share"])

    def test_graham_formula_uses_explicit_growth_and_bond_yield(self):
        result = calculate_graham_formula(eps=10, expected_growth_pct=8,
            aaa_bond_yield_pct=8, market_price=100)
        self.assertEqual(result["status"], "CALCULATED")
        self.assertAlmostEqual(result["intrinsic_value_per_share"], 203.5, places=4)
        self.assertAlmostEqual(result["margin_of_safety_pct"], 103.5, places=4)

    def test_graham_formula_never_invents_growth_or_bond_yield(self):
        result = calculate_graham_formula(eps=10, expected_growth_pct=None,
            aaa_bond_yield_pct=None)
        self.assertEqual(result["status"], "MISSING_INPUTS")
        self.assertIsNone(result["intrinsic_value_per_share"])

    def test_dcf_rejects_invalid_discount_and_terminal_growth(self):
        result=calculate_dcf(current_fcf=100,growth_rates=[.1],wacc=.03,
             terminal_growth=.03,net_debt=0,shares_outstanding=100)
        self.assertEqual(result["status"],"INVALID_INPUTS")


if __name__ == "__main__":
    unittest.main()
