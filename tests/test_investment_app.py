from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "app/index.html").read_text(encoding="utf-8")
JS = (ROOT / "app/app.js").read_text(encoding="utf-8")
CSS = (ROOT / "app/app.css").read_text(encoding="utf-8")

class InvestmentAppSmokeTests(unittest.TestCase):
    def test_assets_exist_and_are_linked(self):
        self.assertIn('href="app.css"', HTML)
        self.assertIn('src="app.js"', HTML)
        self.assertTrue(CSS.strip())
        self.assertTrue(JS.strip())

    def test_all_navigation_pages_exist(self):
        pages = re.findall(r'data-page="([^"]+)"', HTML)
        for page in pages:
            self.assertIn(f'id="page-{page}"', HTML)

    def test_primary_interaction_targets_exist(self):
        for element_id in (
            "global-search", "search-results", "market-movers",
            "stocks-table", "fund-grid", "etf-grid", "holdings-table",
            "research-company", "research-run", "research-result",
            "assistant-question", "ask-assistant"
        ):
            self.assertIn(f'id="{element_id}"', HTML)

    def test_market_data_is_not_hard_coded_demo_content(self):
        self.assertIn("not live prices", HTML)
        self.assertIn("Trading is disabled", HTML)
        self.assertIn("const marketStocks=[]", JS)
        self.assertNotIn("demoStocks", JS)
        self.assertNotIn("₹1,548.20", JS)
        self.assertNotIn("Sample holding added", JS)

    def test_no_order_submission_controls(self):
        self.assertNotRegex(HTML.lower(), r'<button[^>]*>\s*(buy|sell|place order)')
        
if __name__ == "__main__":
    unittest.main()
