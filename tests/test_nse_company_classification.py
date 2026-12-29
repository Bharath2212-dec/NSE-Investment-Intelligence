import csv, importlib.util, tempfile, unittest
from pathlib import Path

SPEC=importlib.util.spec_from_file_location(
    "nse_company_classification",
    Path(__file__).parents[1]/"src"/"build_nse_company_classification.py")
MODULE=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class NSECompanyClassificationTests(unittest.TestCase):
    def test_official_quote_fields_are_normalized_and_sourced(self):
        row=MODULE.parse_quote("RELIANCE","Reliance Industries Limited",{
            "info":{"isin":"INE002A01018","industry":"REFINERIES/MARKETING"},
            "industryInfo":{"macro":"Energy","sector":"Oil, Gas & Consumable Fuels",
                            "industry":"Petroleum Products","basicIndustry":"Refineries & Marketing"},
            "securityInfo":{"faceValue":10,"issuedSize":6766000000},
            "priceInfo":{"lastPrice":1450.5}
        },"2026-12-29T10:00:00+00:00")
        self.assertEqual(row["sector"],"Oil, Gas & Consumable Fuels")
        self.assertEqual(row["industry"],"Petroleum Products")
        self.assertEqual(row["isin"],"INE002A01018")
        self.assertEqual(row["issued_size"],6766000000)
        self.assertEqual(row["source_status"],"available")
        self.assertTrue(row["source_url"].startswith("https://www.nseindia.com/api/quote-equity"))

    def test_missing_industry_fields_are_not_fabricated(self):
        row=MODULE.parse_quote("ABC","ABC Limited",{"info":{},"industryInfo":{}}, "2026-12-29")
        self.assertEqual(row["sector"],"")
        self.assertEqual(row["industry"],"")
        self.assertEqual(row["source_status"],"partial_classification")

    def test_universe_filter_excludes_etfs_and_derivatives(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"market_universe.csv"
            rows=[
                {"symbol":"AAA","security_name":"AAA Ltd","instrument_type":"CASH","asset_class":"Equity","series":"EQ"},
                {"symbol":"GOLDBEES","security_name":"Gold ETF","instrument_type":"CASH","asset_class":"ETF","series":"EQ"},
                {"symbol":"AAA26","security_name":"AAA Futures","instrument_type":"FUTSTK","asset_class":"Futures","series":"FUTSTK"},
            ]
            with path.open("w",newline="",encoding="utf-8") as f:
                writer=csv.DictWriter(f,fieldnames=list(rows[0]))
                writer.writeheader(); writer.writerows(rows)
            self.assertEqual(MODULE.eligible_companies(path),{"AAA":"AAA Ltd"})


if __name__=="__main__":
    unittest.main()
