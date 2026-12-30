import importlib.util
import tempfile
import unittest
from pathlib import Path

SPEC=importlib.util.spec_from_file_location("ai_research",Path(__file__).resolve().parents[1]/"src"/"build_ai_research.py")
mod=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(mod)

class AIResearchTests(unittest.TestCase):
    def test_debate_is_evidence_based_and_deterministic(self):
        rows=[{"symbol":"ABC","quant_score_0_100":"82","return_6m_pct":"14","sharpe_60d":"1.4","max_drawdown_full_history_pct":"-9","rsi14":"56"}]
        result=mod.build_debates(rows,{})
        self.assertEqual(result[0]["symbol"],"ABC")
        self.assertIn(result[0]["judge"],{"BULL CASE","BEAR CASE","INCONCLUSIVE"})
        self.assertTrue(result[0]["bull_case"] or result[0]["bear_case"])
    def test_insider_cluster_requires_two_distinct_buyers(self):
        rows=[{"symbol":"ABC","transaction_date":"2026-12-01","transaction_type":"buy","person":"Director A"},
              {"symbol":"ABC","transaction_date":"2026-12-10","transaction_type":"purchase","person":"Director B"}]
        result=mod.build_insider_clusters(rows)
        self.assertEqual(result["clusters"][0]["distinct_buyers"],2)
    def test_no_cluster_from_missing_or_non_purchase_data(self):
        result=mod.build_insider_clusters([{"symbol":"ABC","transaction_date":"2026-12-01","transaction_type":"sell","person":"Director A"}])
        self.assertEqual(result["clusters"],[])
    def test_transcript_requires_sufficient_text(self):
        result=mod.build_earnings([{"symbol":"ABC","transcript_text":"growth "*100}])
        self.assertEqual(result["analysed_calls"],1)
        self.assertIsNone(result["calls"][0]["audio_stress_score"])
    def test_empty_inputs_report_missing_sources(self):
        self.assertEqual(mod.build_insider_clusters([])["status"],"awaiting_authorised_source")
        self.assertEqual(mod.build_earnings([])["status"],"awaiting_authorised_source")

if __name__=="__main__": unittest.main()
