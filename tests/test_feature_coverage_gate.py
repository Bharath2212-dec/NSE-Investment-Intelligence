import csv, importlib.util, json, tempfile, unittest
from pathlib import Path

SPEC=importlib.util.spec_from_file_location("validate_feature_coverage",Path(__file__).parents[1]/"src"/"validate_feature_coverage.py")
MODULE=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

class FeatureCoverageGateTests(unittest.TestCase):
    def write_json(self, root, name, payload):
        (root/name).write_text(json.dumps(payload),encoding="utf-8")

    def write_csv(self, root, name, rows):
        with (root/name).open("w",newline="",encoding="utf-8") as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]) if rows else ["symbol"])
            writer.writeheader()
            writer.writerows(rows)

    def test_empty_outputs_block_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.write_csv(root,"market_universe.csv",[])
            self.assertEqual(MODULE.main(tmp),1)
            report=json.loads((root/"feature_coverage_status.json").read_text())
            self.assertEqual(report["status"],"blocked")

    def test_complete_provenance_backed_fixture_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            symbols=["AAA","BBB","CCC"]
            self.write_csv(root,"market_universe.csv",[
                {"symbol":s,"instrument_type":"CASH","asset_class":"Equity","series":"EQ"} for s in symbols])
            companies={}
            for s in symbols:
                companies[s]={"key_ratios":{"data":[{"name":"ROE","company_value":12.5}]},
                              "reported_facts":{"revenue":100}}
            self.write_json(root,"fundamentals_data.json",{"companies":companies})
            self.write_csv(root,"company_classification.csv",[
                {"symbol":s,"sector":"Industrials","industry":"Engineering","source_url":"https://issuer.example/classification"} for s in symbols])
            self.write_json(root,"peer_valuation_data.json",{"peer_groups":[
                {"members":symbols,"median_metrics":{"ROE":12.5}}]})
            relation={"company_symbol":"AAA","counterparty":"Example Components Ltd",
                      "source_url":"https://issuer.example/report.pdf","source_page":42,
                      "evidence_excerpt":"The company disclosed Example Components Ltd as a key supplier."}
            self.write_json(root,"supply_chain_data.json",{"relationships":[relation],"candidates":[]})
            self.write_json(root,"supply_chain_discovery_summary.json",{
                "discovery_cache_symbols":3,"companies_refreshed":3})
            self.assertEqual(MODULE.main(tmp),0)
            report=json.loads((root/"feature_coverage_status.json").read_text())
            self.assertEqual(report["status"],"passed")

if __name__=="__main__":
    unittest.main()
