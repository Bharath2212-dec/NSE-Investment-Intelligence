import unittest
from unittest.mock import Mock, patch

from src.discover_supply_chain import automation_permission_granted, search_documents


class SupplyChainSearchFallbackTests(unittest.TestCase):
    def test_exchange_api_requires_explicit_permission(self):
        with patch.dict("os.environ", {"NSE_DATA_PERMISSION": ""}):
            self.assertFalse(automation_permission_granted())
        self.assertTrue(automation_permission_granted("approved"))
        self.assertFalse(automation_permission_granted("yes"))

    def test_combines_duckduckgo_bing_and_google_news_rss_results(self):
        ddg = Mock()
        ddg.raise_for_status.return_value = None
        ddg.content = b"""
        <html><a class="result__a" href="https://issuer.example.com/investors/annual-report-2025.pdf">Annual Report 2025</a></html>
        """
        bing = Mock()
        bing.raise_for_status.return_value = None
        bing.content = b"""
        <rss><channel><item>
        <title>Issuer Sustainability Report 2025</title>
        <link>https://issuer.example.com/reports/brsr-2025.pdf</link>
        </item></channel></rss>
        """
        session = Mock()
        def response_for_url(url, **kwargs):
            return ddg if "duckduckgo.com" in url else bing
        session.get.side_effect = response_for_url

        docs = search_documents(session, "TESTCO", "Test Company Limited")

        # Six targeted filing queries are sent to each of the three public providers.
        self.assertEqual(session.get.call_count, 18)
        calls = session.get.call_args_list
        ddg_calls = [call for call in calls if "duckduckgo.com" in call.args[0]]
        bing_calls = [call for call in calls if "bing.com" in call.args[0]]
        google_news_calls = [call for call in calls if "news.google.com" in call.args[0]]
        self.assertEqual(len(ddg_calls), 6)
        self.assertEqual(len(bing_calls), 6)
        self.assertEqual(len(google_news_calls), 6)
        queries = {call.kwargs["params"]["q"].lower() for call in calls}
        self.assertTrue(any("annual report" in query for query in queries))
        self.assertTrue(any("brsr" in query for query in queries))
        self.assertEqual(
            {doc["url"] for doc in docs},
            {
                "https://issuer.example.com/investors/annual-report-2025.pdf",
                "https://issuer.example.com/reports/brsr-2025.pdf",
            },
        )
        self.assertTrue(all(doc["host"] == "issuer.example.com" for doc in docs))


if __name__ == "__main__":
    unittest.main()
