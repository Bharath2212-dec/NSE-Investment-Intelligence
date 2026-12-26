import importlib.util
import unittest

spec = importlib.util.spec_from_file_location("investment_catalogues", "src/build_investment_catalogues.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class InvestmentCatalogueTests(unittest.TestCase):
    def test_amfi_parser_reads_nav_rows(self):
        raw = """Open Ended Schemes ( Equity Scheme - Large Cap Fund )\nExample Mutual Fund\n12345;INF000000001;INF000000002;Example Direct Growth;123.456;25-Dec-2026\n"""
        rows = module.parse_amfi(raw)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["scheme_code"], "12345")
        self.assertEqual(rows[0]["nav"], 123.456)
        self.assertEqual(rows[0]["fund_house"], "Example Mutual Fund")
        self.assertEqual(rows[0]["source"], "AMFI")

    def test_amfi_parser_keeps_unavailable_nav_null(self):
        rows = module.parse_amfi("Example Mutual Fund\n12345;;;Example Scheme;N.A.;25-Dec-2026\n")
        self.assertIsNone(rows[0]["nav"])

    def test_no_rows_for_non_scheme_lines(self):
        self.assertEqual(module.parse_amfi("header\nblank\n"), [])

if __name__ == "__main__":
    unittest.main()
