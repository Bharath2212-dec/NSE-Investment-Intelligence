import importlib.util, tempfile, unittest
from pathlib import Path
SPEC=importlib.util.spec_from_file_location("research_committee",Path(__file__).resolve().parents[1]/"src"/"build_research_committee.py")
mod=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(mod)

class ResearchCommitteeTests(unittest.TestCase):
    def test_fail_closed_on_missing_inputs(self):
        with tempfile.TemporaryDirectory() as d:
            result=mod.build(d)
            self.assertEqual(result["status"],"INPUTS_INCOMPLETE")
            self.assertEqual(result["research_only_passes"],0)
            self.assertTrue((Path(d)/"research_committee.json").is_file())

    def test_requires_walk_forward_cost_and_upstream_gates(self):
        base={"strategy":"momentum","fast":20,"slow":60,"variant":"base",
          "out_of_sample":{"sessions":100,"trades":30,"sharpe":1.2,"max_drawdown_pct":-12},
          "walk_forward_folds":[{"metrics":{"sharpe":1}},{"metrics":{"sharpe":0.4}},{"metrics":{"sharpe":0.2}}],
          "cost_stress_oos_round_trip_bps":{"40":{"sharpe":0.4},"60":{"sharpe":0.1}},
          "neighbor_robustness_pass":True,"cost_stress_pass":True,"oos_pass":True}
        result=mod.assess(base)
        self.assertEqual(result["research_gate"],"PASS_RESEARCH_ONLY")
        self.assertEqual(result["live_approval"],"NEVER_GRANTED_BY_AUTOMATED_COMMITTEE")
        base["walk_forward_folds"][2]["metrics"]["sharpe"]=-0.1
        self.assertIn("WALK_FORWARD_STABILITY_FAILED",mod.assess(base)["veto_reasons"])
        base["walk_forward_folds"][2]["metrics"]["sharpe"]=0.2
        base["cost_stress_oos_round_trip_bps"]["60"]["sharpe"]=-0.01
        self.assertIn("60_BPS_COST_STRESS_FAILED",mod.assess(base)["veto_reasons"])

    def test_neighbour_variant_never_promoted(self):
        row={"variant":"neighbor","out_of_sample":{"sessions":100,"trades":30,"sharpe":2,"max_drawdown_pct":-5},
          "walk_forward_folds":[{"metrics":{"sharpe":1}}]*3,
          "cost_stress_oos_round_trip_bps":{"40":{"sharpe":1},"60":{"sharpe":1}},
          "neighbor_robustness_pass":True,"cost_stress_pass":True,"oos_pass":True}
        self.assertIn("NEIGHBOUR_VARIANT_NOT_PROMOTABLE",mod.assess(row)["veto_reasons"])

if __name__=="__main__": unittest.main()
