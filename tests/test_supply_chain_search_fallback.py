import unittest
from unittest.mock import Mock

from src.discover_supply_chain import search_documents


class SupplyChainSearchFallbackTests(unittest.TestCase):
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
        session.get.side_effect = [ddg, bing]

        docs = search_documents(session, "TESTCO", "Test Company Limited")

        self.assertEqual(session.get.call_count, 2)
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
