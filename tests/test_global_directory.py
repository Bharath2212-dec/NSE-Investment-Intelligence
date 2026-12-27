import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import json

from src import build_global_directory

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

    def test_missing_contact_does_not_attempt_sec_requests(self):
        with TemporaryDirectory() as tmp, patch.dict("os.environ", {"SEC_CONTACT": ""}):
            with patch("src.build_global_directory.make_session") as make_session:
                build_global_directory.build(tmp)
                make_session.assert_called_once()
            status = json.loads((Path(tmp) / "global_directory_status.json").read_text())
            self.assertEqual(status["status"], "configuration_required")
            self.assertEqual(status["records"], 0)
            self.assertIn("SEC_CONTACT", status["source_errors"][0])

    def test_rejects_unusable_payload(self):
        with self.assertRaises(ValueError):
            normalize({"unexpected": "shape"}, "https://example.invalid/data.json")


if __name__ == "__main__":
    unittest.main()
