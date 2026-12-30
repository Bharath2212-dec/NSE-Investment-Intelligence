import os
import unittest
from unittest.mock import patch
from src.build_corporate_intelligence import classify, normalize, prioritize, fetch

class CorporateIntelligenceTests(unittest.TestCase):
    def test_acquisition(self):
        self.assertEqual(classify("Acquisition of 51% stake in XYZ")["event_type"],"acquisition")
    def test_divestment(self):
        self.assertEqual(classify("Sale of stake in subsidiary")["capital_direction"],"capital_release")
    def test_unrelated_ignored(self):
        self.assertIsNone(classify("Board meeting to consider quarterly results"))
    def test_source_and_stake(self):
        row={"symbol":"ABC","desc":"ABC acquired 26% stake in XYZ for INR 250 crore","an_dt":"29-Dec-2026","attchmntFile":"https://nsearchives.nseindia.com/test.pdf"}
        event=normalize(row,"2026-12-29T00:00:00+00:00")
        self.assertEqual(event["stake_percent_mentioned"],26.0)
        self.assertTrue(event["source_url"].startswith("https://"))

    def test_nse_fetch_is_disabled_without_written_permission(self):
        with patch.dict(os.environ, {"NSE_DATA_PERMISSION": ""}, clear=False), \
             patch("src.build_corporate_intelligence.requests.Session") as session:
            rows, status = fetch(days=30)
        self.assertEqual(rows, [])
        self.assertEqual(status["status"], "permission_required")
        session.assert_not_called()

    def test_priority_reasons(self):
        event=prioritize({"base_relevance":5,"amount_text":"INR 250 crore","stake_percent_mentioned":26,"source_url":"https://example.com"})
        self.assertEqual(event["research_priority_score"],8)
        self.assertEqual(len(event["priority_reasons"]),4)

if __name__=="__main__": unittest.main()
