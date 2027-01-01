import json
import tempfile
import unittest
from pathlib import Path

from src.build_integration_status import build


class IntegrationStatusTests(unittest.TestCase):
    def test_pending_modules_are_published_with_explicit_statuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "fundamentals_data.json").write_text('{"companies":{}}', encoding="utf-8")
            (out / "global_financials_status.json").write_text('{"status":"unavailable","records":0}', encoding="utf-8")
            (out / "nse_financials_status.json").write_text('{"status":"permission_required","numeric_xbrl_facts":0,"issuers_with_facts":0}', encoding="utf-8")
            (out / "global_directory_status.json").write_text('{"status":"configuration_required","records":0}', encoding="utf-8")
            (out / "company_data_coverage.json").write_text('{"companies":[]}', encoding="utf-8")
            (out / "business_dna_graph.json").write_text('{"nodes":[{"id":"issuer:ABC"}],"edges":[],"unverified_candidates":[]}', encoding="utf-8")
            (out / "supply_chain_data.json").write_text('{"sources":[],"evidence_pages":[]}', encoding="utf-8")
            (out / "investment_catalogue.json").write_text('{"sources":{"nse_filings":{"status":"UNAVAILABLE","records":0},"amfi":{"status":"AVAILABLE","records":2}}}', encoding="utf-8")
            report = build(tmp)
            modules = {item["id"]: item for item in report["modules"]}
            self.assertEqual(modules["nse_fundamentals"]["status"], "PERMISSION_REQUIRED")
            self.assertEqual(modules["sec_data"]["status"], "CONFIGURATION_REQUIRED")
            self.assertEqual(modules["bse_filings"]["status"], "PERMISSION_REQUIRED_AND_MAPPING_REQUIRED")
            self.assertEqual(modules["valuation"]["status"], "INPUTS_PENDING")
            self.assertEqual(modules["peer_benchmarks"]["status"], "CLASSIFICATION_PENDING")
            self.assertEqual(modules["dcf"]["status"], "CALCULATOR_READY_INPUTS_PENDING")
            self.assertEqual(modules["business_dna"]["metrics"]["verified_relationships"], 0)
            self.assertEqual(modules["live_market"]["metrics"]["order_execution"], False)
            self.assertEqual(modules["openbb_mcp"]["status"], "LOCAL_READ_ONLY_CONNECTOR_READY")
            self.assertEqual(modules["openbb_mcp"]["metrics"]["paid_credentials_required"], False)
            self.assertEqual(modules["openbb_mcp"]["metrics"]["futures_endpoint"], True)
            saved = json.loads((out / "integration_status.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["release_mode"], "FEATURE_SHELLS_DEPLOYED_CONNECTORS_CAN_BE_ADDED_LATER")


if __name__ == "__main__":
    unittest.main()
