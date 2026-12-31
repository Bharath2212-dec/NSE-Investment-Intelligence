import unittest
from unittest.mock import Mock, patch

from src.discover_supply_chain import automation_permission_granted, search_documents


class SupplyChainSearchFallbackTests(unittest.TestCase):
    def test_exchange_api_requires_explicit_permission(self):
        with patch.dict("os.environ", {"NSE_DATA_PERMISSION": ""}):
            self.assertFalse(automation_permission_granted())
        self.assertTrue(automation_permission_granted("approved"))
        self.assertFalse(automation_permission_granted("yes"))

    def test_combines_duckduckgo_and_bing_rss_results(self):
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

        # Six targeted filing queries are sent to each of the two providers.
        self.assertEqual(session.get.call_count, 12)
        self.assertIn("annual report", session.get.call_args_list[0].kwargs["params"]["q"].lower())
        self.assertIn("brsr", session.get.call_args_list[1].kwargs["params"]["q"].lower())
        self.assertTrue(all("duckduckgo.com" in call.args[0] for call in session.get.call_args_list[:6]))
        self.assertTrue(all("bing.com" in call.args[0] for call in session.get.call_args_list[6:]))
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
