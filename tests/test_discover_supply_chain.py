import unittest
from pathlib import Path

from src.discover_supply_chain import (
    extract_named_relationship_mentions,
    is_plausible_name,
    issuer_document_matches,
)


class SupplyChainCandidateQualityTests(unittest.TestCase):
    def test_geography_and_boilerplate_are_not_counterparties(self):
        text = "Customers are located in India only. Key customers include Tata Motors."
        mentions = extract_named_relationship_mentions(text)
        self.assertEqual([(kind, name) for kind, name, _ in mentions],
                         [("customer", "Tata Motors")])

    def test_governance_phrase_is_not_a_counterparty(self):
        self.assertFalse(is_plausible_name("founded on stewardship of Safety"))
        self.assertFalse(is_plausible_name("located in India only"))

    def test_named_counterparty_is_retained(self):
        self.assertTrue(is_plausible_name("Tata Motors Limited"))

    def test_unrelated_issuer_document_is_rejected(self):
        doc = {
            "title": "Annual Securities Report",
            "url": "https://www.modec.com/ir/library/annual-report.pdf",
        }
        self.assertFalse(issuer_document_matches(
            "CHEMOXSEC", "CHEMOX SECURITIES LIMITED", doc,
            "MODEC annual securities report. ExxonMobil Guyana Limited is listed here."
        ))

    def test_pdf_discovery_disables_onnx_layout_runtime(self):
        source = Path("src/discover_supply_chain.py").read_text(encoding="utf-8")
        self.assertIn("fitz.use_layout(False)", source)
        self.assertIn("page.find_tables(use_layout=False)", source)
        self.assertIn("except TypeError:", source)
        self.assertIn("finder = page.find_tables()", source)


    def test_matching_issuer_document_is_accepted(self):
        doc = {
            "title": "Chemox Securities Limited Annual Report",
            "url": "https://issuer.example/annual-report.pdf",
        }
        self.assertTrue(issuer_document_matches(
            "CHEMOXSEC", "CHEMOX SECURITIES LIMITED", doc,
            "Chemox Securities Limited annual report for the year."
        ))


if __name__ == "__main__":
    unittest.main()
