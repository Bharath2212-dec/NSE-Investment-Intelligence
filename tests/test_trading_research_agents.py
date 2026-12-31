import importlib.util, json, tempfile, unittest
from pathlib import Path
SPEC=importlib.util.spec_from_file_location("trading_agents",Path(__file__).resolve().parents[1]/"src"/"build_trading_research_agents.py")
mod=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(mod)
class TradingAgentTests(unittest.TestCase):
 def test_seven_agents_and_data_gates(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)
   (p/"strategy_signals.csv").write_text("symbol,as_of,breakout_state,volume_ratio_20d,breakout_reference_high_55d,breakout_reference_low_55d\nABC,2026-12-30,UPSIDE_CONFIRMED,2.0,120,80\nXYZ,2026-12-30,NO_CONFIRMED_BREAKOUT,1.8,100,70\n")
   (p/"quantitative_stock_metrics.csv").write_text("symbol,return_6m_pct\nABC,12\n")
   (p/"market_regime.json").write_text(json.dumps({"current_regime":"TRENDING"}))
   r=mod.build(p)
   self.assertEqual(r["agent_count"],7)
   self.assertEqual(r["agents"][2]["status"],"blocked_intraday_data_required")
   self.assertEqual(r["agents"][5]["status"],"awaiting_aligned_macro_data")
   self.assertEqual(r["agents"][6]["status"],"awaiting_user_journal_data")
   self.assertTrue((p/"trading_research_agents.json").exists())
 def test_empty_inputs_do_not_fabricate_signals(self):
  with tempfile.TemporaryDirectory() as d:
   r=mod.build(d)
   self.assertEqual(r["universe_symbols"],0)
   self.assertEqual(r["agents"][0]["status"],"no_current_candidates")
if __name__=="__main__":unittest.main()
