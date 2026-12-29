import importlib.util, json, tempfile, unittest
from pathlib import Path
import pandas as pd

SPEC=importlib.util.spec_from_file_location(
    "peer_valuation",Path(__file__).parents[1]/"src"/"build_peer_valuation.py")
MODULE=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class PeerValuationTests(unittest.TestCase):
    def write_inputs(self, root, count):
        companies={}
        classifications=[]
        universe=[]
        for i,symbol in enumerate(("AAA","BBB","CCC")[:count],start=1):
            companies[symbol]={"company_name":symbol+" Limited","fiscal_year":"FY2024-2025",
                "reporting_basis":"consolidated","source_url":"https://data.example/"+symbol+".json",
                "reported_facts":{"revenue":100*i,"shareholders_equity":50*i,"basic_eps":10*i}}
            classifications.append({"symbol":symbol,"sector":"Industrials","industry":"Engineering",
                "issued_size":10000000,"source_url":"https://www.nseindia.com/api/quote-equity?symbol="+symbol})
            universe.append({"symbol":symbol,"instrument_type":"CASH","asset_class":"Equity","series":"EQ","close":100*i})
        (root/"fundamentals_data.json").write_text(json.dumps({"companies":companies}),encoding="utf-8")
        pd.DataFrame(classifications).to_csv(root/"company_classification.csv",index=False)
        pd.DataFrame(universe).to_csv(root/"market_universe.csv",index=False)

    def test_same_industry_period_and_basis_medians_are_calculated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); self.write_inputs(root,3)
            MODULE.build(tmp)
            payload=json.loads((root/"peer_valuation_data.json").read_text())
            self.assertEqual(len(payload["peer_groups"]),1)
            group=payload["peer_groups"][0]
            self.assertEqual(group["industry"],"Engineering")
            self.assertEqual(group["fiscal_year"],"FY2024-2025")
            self.assertEqual(group["median_metrics"]["P/E"],10.0)
            self.assertEqual(group["median_metrics"]["P/B"],2.0)
            self.assertEqual(group["median_metrics"]["P/S"],1.0)
            self.assertNotIn("EV/EBITDA",group["median_metrics"])

    def test_small_peer_groups_do_not_publish_medians(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); self.write_inputs(root,2)
            MODULE.build(tmp)
            payload=json.loads((root/"peer_valuation_data.json").read_text())
            self.assertEqual(payload["peer_groups"],[])


if __name__=="__main__":
    unittest.main()
