import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import pandas as pd

from src.build_supply_chain import build


class BusinessDnaGraphTests(unittest.TestCase):
    def test_verified_edges_are_page_cited_and_candidates_stay_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data" / "supply_chain"
            data.mkdir(parents=True)
            out = root / "output"
            out.mkdir()

            pd.DataFrame([{
                "company_symbol": "TESTCO",
                "counterparty": "Example Supplier Ltd",
                "relationship_type": "supplier",
                "segment": "Manufacturing",
                "product_or_service": "Raw material",
                "geography": "India",
                "fiscal_year": "2025",
                "source_url": "https://example.com/annual-report.pdf",
                "source_title": "FY25 Annual Report",
                "source_page": 42,
                "evidence_excerpt": "The company purchased material from Example Supplier Ltd.",
                "confidence": "high",
                "disclosure_status": "verified",
            }]).to_csv(data / "relationships.csv", index=False)
            pd.DataFrame(columns=[
                "company_symbol", "fiscal_year", "purchases_from_trading_houses_pct",
                "trading_house_count", "top10_purchase_concentration_pct",
                "sales_to_dealers_pct", "dealer_count", "top10_sales_concentration_pct",
                "related_party_purchase_pct", "related_party_sales_pct", "source_url", "source_title"
            ]).to_csv(data / "disclosure_metrics.csv", index=False)
            pd.DataFrame(columns=[
                "company_symbol", "source_type", "source_url", "source_title", "fiscal_year"
            ]).to_csv(data / "company_sources.csv", index=False)
            pd.DataFrame(columns=[
                "company_symbol", "source_type", "source_url", "source_title", "fiscal_year"
            ]).to_csv(data / "discovered_sources.csv", index=False)
            pd.DataFrame([{
                "company_symbol": "TESTCO",
                "company_name": "Test Company",
                "counterparty": "Unreviewed Candidate Ltd",
                "relationship_type": "supplier",
                "source_url": "https://example.com/candidate.pdf",
                "source_page": 7,
                "evidence_excerpt": "candidate text",
                "confidence": "medium",
                "disclosure_status": "candidate",
            }]).to_csv(data / "relationships_candidates.csv", index=False)
            pd.DataFrame(columns=[
                "company_symbol", "company_name", "document_url", "document_title",
                "page_number", "evidence_type", "relationship_type_hint",
                "evidence_excerpt", "review_status"
            ]).to_csv(data / "disclosure_evidence.csv", index=False)

            pd.DataFrame([
                {"symbol":"TESTCO","security_name":"Test Company","isin":"INE000000001","instrument_type":"CASH","asset_class":"Equity","series":"EQ"},
                {"symbol":"EMPTYCO","security_name":"No Disclosure Company","isin":"INE000000002","instrument_type":"CASH","asset_class":"Equity","series":"EQ"},
            ]).to_csv(out / "market_universe.csv", index=False)

            with patch("src.build_supply_chain.BASE", data):
                build(out)

            graph = json.loads((out / "business_dna_graph.json").read_text(encoding="utf-8"))
            self.assertEqual(len(graph["edges"]), 1)
            edge = graph["edges"][0]
            self.assertEqual(edge["from"], "nse:TESTCO")
            self.assertEqual(edge["relationship_type"], "supplier")
            self.assertEqual(edge["source_page"], 42)
            self.assertEqual(edge["verification_status"], "verified_disclosed")
            self.assertEqual(len(graph["unverified_candidates"]), 1)
            self.assertEqual(graph["unverified_candidates"][0]["counterparty"], "Unreviewed Candidate Ltd")
            self.assertNotIn("Unreviewed Candidate Ltd", [node["label"] for node in graph["nodes"]])
            issuer_nodes = {node["symbol"]: node for node in graph["nodes"] if node["entity_type"] == "listed_company"}
            self.assertEqual(set(issuer_nodes), {"TESTCO", "EMPTYCO"})
            self.assertEqual(issuer_nodes["EMPTYCO"]["relationship_status"], "NO_VERIFIED_DISCLOSURE_FOUND")
            self.assertEqual(issuer_nodes["EMPTYCO"]["verified_relationship_count"], 0)
            self.assertEqual(graph["coverage"]["listed_companies"], 2)
            self.assertEqual(graph["coverage"]["companies_with_verified_edges"], 1)
            self.assertEqual(graph["coverage"]["companies_without_verified_edges"], 1)
            self.assertEqual(graph["coverage"]["relationship_coverage_pct"], 50.0)


if __name__ == "__main__":
    unittest.main()
