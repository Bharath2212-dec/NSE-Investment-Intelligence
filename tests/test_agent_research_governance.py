import json, tempfile, unittest
from pathlib import Path
from src.agent_research_governance import authorize, chronological_holdout_indices, append_hash_chained_audit, verify_audit_chain

class AgentResearchGovernanceTests(unittest.TestCase):
    def test_researcher_cannot_read_backtest_results(self):
        self.assertFalse(authorize("researcher", "read_backtest_results").allowed)
    def test_recipe_writer_cannot_read_locked_holdout(self):
        self.assertFalse(authorize("recipe_writer", "read_research_data", "locked_holdout").allowed)
    def test_developer_writes_code_but_cannot_read_results_or_holdout(self):
        self.assertTrue(authorize("developer", "write_strategy_code").allowed)
        self.assertFalse(authorize("developer", "read_backtest_results").allowed)
        self.assertFalse(authorize("developer", "read", "locked_holdout").allowed)
    def test_tester_runs_read_only_and_cannot_access_holdout(self):
        self.assertTrue(authorize("tester", "execute_validation_backtest").allowed)
        self.assertFalse(authorize("tester", "write_file").allowed)
        self.assertFalse(authorize("tester", "read", "locked_holdout").allowed)
    def test_only_risk_manager_reads_holdout_and_cannot_edit_code(self):
        self.assertTrue(authorize("risk_manager", "read_locked_holdout", "locked_holdout").allowed)
        self.assertFalse(authorize("risk_manager", "modify_code").allowed)
        self.assertFalse(authorize("reviewer", "read_locked_holdout", "locked_holdout").allowed)
    def test_reviewer_read_only(self):
        self.assertTrue(authorize("reviewer", "read_completed_job").allowed)
        self.assertFalse(authorize("reviewer", "write_file").allowed)
    def test_no_agent_can_access_live_trading(self):
        for role in ("researcher","developer","tester","risk_manager","paper_trading_agent","orchestrator"):
            self.assertFalse(authorize(role, "open_live_terminal").allowed)
            self.assertFalse(authorize(role, "submit_paper_order", "live_order_router").allowed)
    def test_last_thirty_percent_is_chronological_holdout(self):
        train, holdout = chronological_holdout_indices(100)
        self.assertEqual(train, list(range(70)))
        self.assertEqual(holdout, list(range(70,100)))
    def test_audit_chain_detects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"audit.jsonl"
            append_hash_chained_audit(path, {"event":"started","id":"EXP-001"})
            append_hash_chained_audit(path, {"event":"finished","id":"EXP-001"})
            self.assertTrue(verify_audit_chain(path))
            rows=path.read_text().splitlines()
            row=json.loads(rows[0]); row["event"]["id"]="ALTERED"
            rows[0]=json.dumps(row); path.write_text("\n".join(rows)+"\n")
            self.assertFalse(verify_audit_chain(path))

if __name__ == "__main__":
    unittest.main()
