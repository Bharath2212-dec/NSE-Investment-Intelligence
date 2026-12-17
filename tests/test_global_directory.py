import unittest

from src.build_global_directory import normalize


class SecDirectoryNormalizationTests(unittest.TestCase):
    def test_company_tickers_exchange_shape(self):
        payload = {
            "fields": ["cik", "name", "ticker", "exchange"],
            "data": [[320193, "Apple Inc.", "AAPL", "Nasdaq"]],
        }
        frame = normalize(payload, "https://www.sec.gov/files/company_tickers_exchange.json")
        self.assertEqual(len(frame), 1)
        self.assertEqual(frame.iloc[0]["cik"], "0000320193")
        self.assertEqual(frame.iloc[0]["company_name"], "Apple Inc.")
        self.assertEqual(frame.iloc[0]["ticker"], "AAPL")

    def test_company_tickers_fallback_title_shape(self):
        payload = {
            "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
            "1": {"cik_str": 789019, "ticker": "MSFT", "title": "Microsoft Corporation"},
        }
        frame = normalize(payload, "https://www.sec.gov/files/company_tickers.json")
        self.assertEqual(len(frame), 2)
        self.assertEqual(set(frame["company_name"]), {"Apple Inc.", "Microsoft Corporation"})
        self.assertTrue(frame["exchange"].eq("").all())

    def test_rejects_unusable_payload(self):
        with self.assertRaises(ValueError):
            normalize({"unexpected": "shape"}, "https://example.invalid/data.json")


if __name__ == "__main__":
    unittest.main()
