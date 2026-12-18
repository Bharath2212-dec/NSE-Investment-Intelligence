import unittest
import tempfile
from pathlib import Path
import pandas as pd

from src.discover_supply_chain import classify_relationship_table, is_plausible_name, extract_named_relationship_mentions, get_company_universe
from src.build_supply_chain import is_verified_relationship


class SupplyChainCandidateQualityTests(unittest.TestCase):
    def test_company_universe_is_complete_equity_only_and_a_to_z(self):
        with tempfile.TemporaryDirectory() as temp:
            frame = pd.DataFrame([
                {"symbol": "ZED", "security_name": "Zed Limited", "instrument_type": "CASH", "series": "EQ", "asset_class": "Equity"},
                {"symbol": "ETF", "security_name": "Index ETF", "instrument_type": "CASH", "series": "EQ", "asset_class": "ETF"},
                {"symbol": "ALP", "security_name": "Alpha Limited", "instrument_type": "CASH", "series": "EQ", "asset_class": "Equity"},
                {"symbol": "FUT", "security_name": "Alpha Futures", "instrument_type": "FUTURE", "series": "EQ", "asset_class": "Equity"},
            ])
            frame.to_csv(Path(temp) / "market_universe.csv", index=False)
            companies = get_company_universe(temp)
            self.assertEqual([x["symbol"] for x in companies], ["ALP", "ZED"])

    def test_requires_explicit_supplier_name_header(self):
        self.assertEqual(
            classify_relationship_table(["Supplier Name", "Material"]),
            ("supplier", 0),
        )

    def test_buyer_is_separate_from_customer(self):
        self.assertEqual(classify_relationship_table(["Buyer Name", "Annual Spend"]), ("buyer", 0))

    def test_distributor_name_header(self):
        self.assertEqual(classify_relationship_table(["Distributor Name", "Region"]), ("distributor", 0))

    def test_verified_relationship_requires_page_level_evidence(self):
        valid = {"disclosure_status": "verified", "source_url": "https://example.com/report.pdf",
                 "source_page": "12", "evidence_excerpt": "Supplier name: ABC Components"}
        self.assertTrue(is_verified_relationship(valid))
        for field in ("source_url", "source_page", "evidence_excerpt"):
            invalid = dict(valid)
            invalid[field] = ""
            self.assertFalse(is_verified_relationship(invalid))
        candidate = dict(valid, disclosure_status="candidate_needs_review")
        self.assertFalse(is_verified_relationship(candidate))

    def test_requires_explicit_customer_name_header(self):
        self.assertEqual(
            classify_relationship_table(["Customer Name", "Revenue"]),
            ("customer", 0),
        )

    def test_rejects_unrelated_table_even_when_page_mentions_suppliers(self):
        self.assertEqual(
            classify_relationship_table(["Employee Category", "Number of Employees"]),
            ("", None),
        )

    def test_rejects_ambiguous_supplier_customer_header(self):
        self.assertEqual(
            classify_relationship_table(["Name of Suppliers / Customers"]),
            ("", None),
        )

    def test_rejects_generic_brsr_labels(self):
        for label in (
            "National", "International", "Employees", "Workers",
            "Differently Abled Employees", "Banking and Capital Market",
            "Data privacy", "Wages", "Other",
        ):
            with self.subTest(label=label):
                self.assertFalse(is_plausible_name(label))

    def test_extracts_named_relationship_mentions_as_candidates(self):
        text = "Our key suppliers include Tata Steel Limited, ABC Components Pvt Ltd and Reliance Industries Limited."
        found = extract_named_relationship_mentions(text)
        self.assertEqual([x[1] for x in found], ["Tata Steel Limited", "ABC Components Pvt Ltd", "Reliance Industries Limited"])
        self.assertTrue(all(x[0] == "supplier" for x in found))

    def test_ignores_generic_supplier_language_without_named_entities(self):
        self.assertEqual(extract_named_relationship_mentions("Our suppliers include various domestic vendors."), [])

    def test_accepts_named_business_counterparties(self):
        for name in ("Tata Steel Limited", "Hindustan Unilever Limited", "ABC Components Pvt Ltd"):
            with self.subTest(name=name):
                self.assertTrue(is_plausible_name(name))


if __name__ == "__main__":
    unittest.main()
