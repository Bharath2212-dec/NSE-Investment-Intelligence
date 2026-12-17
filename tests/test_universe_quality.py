import unittest

from src.build_universe import is_test_instrument


class UniverseQualityTests(unittest.TestCase):
    def test_rejects_nse_test_symbol(self):
        self.assertTrue(is_test_instrument("011NSETEST", "DUMMYSAN005", "011NSETEST"))

    def test_rejects_dummy_isin(self):
        self.assertTrue(is_test_instrument("ABC", "DUMMY12345", "ABC LIMITED"))

    def test_keeps_real_equity(self):
        self.assertFalse(is_test_instrument("RELIANCE", "INE002A01018", "RELIANCE INDUSTRIES LIMITED"))

    def test_keeps_real_etf(self):
        self.assertFalse(is_test_instrument("GOLDBEES", "INF204KB17I5", "NIPPON INDIA ETF GOLD BEES"))


if __name__ == "__main__":
    unittest.main()
