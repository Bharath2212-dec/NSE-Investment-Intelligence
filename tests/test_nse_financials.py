import unittest
from unittest.mock import patch
from src.build_nse_financials import automation_permission_granted, filing_rows, local_name, parse_xbrl


class NSEFinancialXbrlTests(unittest.TestCase):
    def test_automated_nse_access_requires_explicit_permission(self):
        with patch.dict("os.environ", {"NSE_DATA_PERMISSION": ""}):
            self.assertFalse(automation_permission_granted())
        self.assertTrue(automation_permission_granted("approved"))
        self.assertFalse(automation_permission_granted("yes"))

    def test_filing_rows_extracts_data(self):
        self.assertEqual(filing_rows({"data": [{"symbol": "ABC"}], "totalCount": 1}),
                         [{"symbol": "ABC"}])
        self.assertEqual(filing_rows({"data": None}), [])

    def test_local_name_strips_xml_namespace(self):
        self.assertEqual(local_name("{http://example.com/taxonomy}RevenueFromOperations"),
                         "RevenueFromOperations")

    def test_parse_xbrl_keeps_context_unit_and_source(self):
        xml = b'''<?xml version="1.0"?>
        <xbrl xmlns="http://www.xbrl.org/2003/instance"
              xmlns:ex="http://example.com/taxonomy">
          <context id="duration1"><entity><identifier scheme="x">123</identifier></entity>
            <period><startDate>2025-04-01</startDate><endDate>2025-09-30</endDate></period>
          </context>
          <unit id="INR"><measure>INR</measure></unit>
          <ex:RevenueFromOperations contextRef="duration1" unitRef="INR" decimals="-3">123456</ex:RevenueFromOperations>
        </xbrl>'''
        issuer = {"symbol": "TEST", "company_name": "Test Limited"}
        facts = parse_xbrl(xml, {"xbrl": "https://example.com/result.xml",
                                 "broadcast_Date": "2025-11-10"}, issuer)
        self.assertEqual(len(facts), 1)
        self.assertEqual(facts[0]["concept"], "RevenueFromOperations")
        self.assertEqual(facts[0]["value"], 123456.0)
        self.assertEqual(facts[0]["unit"], "INR")
        self.assertEqual(facts[0]["period_start"], "2025-04-01")
        self.assertEqual(facts[0]["period_end"], "2025-09-30")
        self.assertEqual(facts[0]["filing_url"], "https://example.com/result.xml")


if __name__ == "__main__":
    unittest.main()
