import json
import tempfile
import unittest
from pathlib import Path

from src.audit_supply_chain_coverage import audit


class SupplyChainCoverageAuditTests(unittest.TestCase):
    def test_zero_verified_edges_is_blocked_not_complete(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            (out / "business_dna_graph.json").write_text(json.dumps({
                "coverage": {"listed_companies": 4849, "verified_edges": 0,
                             "companies_with_verified_edges": 0}
            }))
            (out / "supply_chain_data.json").write_text(json.dumps({
                "relationships": [], "candidates": [], "evidence": [], "sources": []
            }))
            (out / "supply_chain_discovery_summary.json").write_text(json.dumps({
                "companies_scanned": 4849, "discovery_cache_symbols": 960,
                "companies_refreshed": 156, "documents_discovered": 191,
                "time_budget_exhausted": True
            }))
            result = audit(out)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertFalse(result["publishable_as_complete"])
            self.assertEqual(result["coverage"]["verified_relationships"], 0)
            self.assertEqual(result["coverage"]["issuers_not_yet_cached"], 3889)

    def test_verified_edges_with_full_discovery_can_be_ready(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            (out / "business_dna_graph.json").write_text(json.dumps({
                "coverage": {"listed_companies": 1, "verified_edges": 1,
                             "companies_with_verified_edges": 1}
            }))
            (out / "supply_chain_data.json").write_text(json.dumps({
                "relationships": [{}], "candidates": [{}], "evidence": [{}], "sources": [{}]
            }))
            (out / "supply_chain_discovery_summary.json").write_text(json.dumps({
                "companies_scanned": 1, "discovery_cache_symbols": 1,
                "companies_refreshed": 1, "documents_discovered": 1,
                "time_budget_exhausted": False
            }))
            result = audit(out)
            self.assertEqual(result["status"], "READY")
            self.assertTrue(result["publishable_as_complete"])


if __name__ == "__main__":
    unittest.main()
