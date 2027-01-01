import json
import tempfile
import unittest
from pathlib import Path

from src.build_head_trader import build


class HeadTraderTests(unittest.TestCase):
    def test_unified_head_trader_joins_company_and_desk_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "quantitative_stock_metrics.csv").write_text(
                "symbol,trading_date,quant_score_0_100\nABC,2026-12-31,72\n", encoding="utf-8")
            (out / "strategy_signals.csv").write_text(
                "symbol,as_of,breakout_state\nABC,2026-12-31,UPSIDE_CONFIRMED\n", encoding="utf-8")
            (out / "trading_research_agents.json").write_text(json.dumps({
                "agents": [{"id": "trading_edge_finder", "status": "screen_available"}]
            }), encoding="utf-8")
            (out / "agentic_research.json").write_text(json.dumps({
                "universe_decisions": 1,
                "decisions": [{"symbol": "ABC", "quant_score_0_100": 72,
                               "committee": {"committee_result": "INCONCLUSIVE",
                                             "missing_fields": ["pe"]}}]
            }), encoding="utf-8")
            (out / "research_committee.json").write_text(json.dumps({
                "assessments": [{"research_gate": "VETO"}]
            }), encoding="utf-8")
            (out / "market_regime.json").write_text(json.dumps({
                "current_regime": "TRENDING"
            }), encoding="utf-8")
            result = build(tmp)
            self.assertEqual(result["role"], "HEAD_TRADER_RESEARCH_COORDINATOR")
            self.assertEqual(result["universe"]["symbols_with_research"], 1)
            self.assertEqual(result["company_briefs"][0]["symbol"], "ABC")
            self.assertEqual(result["company_briefs"][0]["evidence_gaps"], ["pe"])
            self.assertFalse(result["governance"]["live_execution_enabled"])
            self.assertTrue((out / "head_trader.json").is_file())

    def test_missing_inputs_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = build(tmp)
            self.assertEqual(result["status"], "PARTIAL")
            self.assertEqual(result["universe"]["symbols_with_research"], 0)


if __name__ == "__main__":
    unittest.main()
