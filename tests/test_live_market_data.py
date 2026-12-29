import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, Mock

from src.live_market_data import build_report, fetch_quote, market_is_open


class LiveMarketDataTests(unittest.TestCase):
    def test_no_publication_without_redistribution_permission(self):
        with patch.dict(os.environ, {"NSE_MARKET_DATA_PUBLIC_DISPLAY_ALLOWED": "false", "TWELVE_DATA_API_KEY": "test"}, clear=False):
            with patch("src.live_market_data.requests.get") as get:
                report = build_report()
        self.assertEqual(report["status"], "awaiting_redistribution_permission")
        self.assertEqual(report["quotes"], [])
        get.assert_not_called()

    def test_missing_credentials_is_explicit(self):
        env = {"NSE_MARKET_DATA_PUBLIC_DISPLAY_ALLOWED": "true"}
        with patch.dict(os.environ, env, clear=True):
            report = build_report()
        if report["market_open"]:
            self.assertEqual(report["status"], "awaiting_credentials")
        self.assertEqual(report["quotes"], [])

    def test_quote_normalization(self):
        response = Mock()
        response.json.return_value = {
            "symbol": "RELIANCE", "name": "Reliance Industries", "exchange": "NSE",
            "currency": "INR", "close": "1250.50", "previous_close": "1240",
            "change": "10.5", "percent_change": "0.8468", "volume": "10000",
            "datetime": "2026-12-29 10:15:00", "timestamp": "1798539300"
        }
        response.raise_for_status.return_value = None
        with patch("src.live_market_data.requests.get", return_value=response):
            quote = fetch_quote("RELIANCE", "secret")
        self.assertEqual(quote["price"], 1250.5)
        self.assertEqual(quote["change_pct"], 0.8468)
        self.assertEqual(quote["symbol"], "RELIANCE")

    def test_history_is_retained_and_bounded(self):
        from src.live_market_data import _history
        previous = {"quotes": [{"symbol": "RELIANCE", "history": [{"timestamp": str(i), "price": i + 1} for i in range(210)]}]}
        quotes = [{"symbol": "RELIANCE", "price": 222.0, "provider_datetime": "new"}]
        _history(previous, quotes, "generated")
        self.assertEqual(len(quotes[0]["history"]), 200)
        self.assertEqual(quotes[0]["history"][-1]["price"], 222.0)

    def test_finnhub_nse_quote_normalization(self):
        response = Mock()
        response.json.return_value = {"c": 1250.5, "pc": 1240, "d": 10.5, "dp": 0.8468, "o": 1242, "h": 1255, "l": 1238, "t": 1798539300}
        response.raise_for_status.return_value = None
        with patch("src.live_market_data.requests.get", return_value=response) as get:
            from src.live_market_data import fetch_finnhub_quote
            quote = fetch_finnhub_quote("RELIANCE", "secret")
        self.assertEqual(quote["price"], 1250.5)
        self.assertEqual(quote["provider"], "Finnhub")
        self.assertEqual(quote["change_pct"], 0.8468)
        self.assertIn("RELIANCE.NS", get.call_args.kwargs["params"]["symbol"])


if __name__ == "__main__":
    unittest.main()
