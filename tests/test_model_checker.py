import json
import tempfile
import unittest
from pathlib import Path

from src.model_checker import check


class ModelCheckerTests(unittest.TestCase):
    def test_empty_or_missing_models_are_never_reported_as_pass(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            (out / "quantitative_stock_metrics.csv").write_text("symbol,quant_score_0_100,signal\n", encoding="utf-8")
            (out / "quant_dashboard_data.json").write_text('{"stocks":[]}', encoding="utf-8")
            (out / "quant_history.json").write_text('{"history_dates":[]}', encoding="utf-8")
            (out / "fo_data_status.csv").write_text("source,status\nNSE,unavailable\n", encoding="utf-8")
            (out / "fundamentals_data.json").write_text('{"companies":{}}', encoding="utf-8")
            (out / "global_financials_status.json").write_text('{"status":"unavailable","records":0}', encoding="utf-8")
            (out / "supply_chain_data.json").write_text('{"relationships":[],"candidates":[],"sources":[]}', encoding="utf-8")
            report = check(out)
            self.assertEqual(report["models"]["technical_quant"]["status"], "FAIL")
            self.assertEqual(report["models"]["five_year_history"]["status"], "FAIL")
            self.assertEqual(report["models"]["derivatives_data"]["status"], "WARN")
            self.assertEqual(report["models"]["market_valuation"]["status"], "WARN")
            self.assertEqual(report["models"]["dcf_intrinsic_value"]["status"], "WARN")
            saved = json.loads((out / "model_health_report.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["summary"]["overall"], "FAIL")

    def test_valid_quant_rows_pass_but_missing_fundamentals_remain_warn(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            (out / "quantitative_stock_metrics.csv").write_text(
                "symbol,quant_score_0_100,signal\nABC,76.5,BUY\nXYZ,51,HOLD\n", encoding="utf-8")
            (out / "quant_dashboard_data.json").write_text(
                '{"stocks":[{"symbol":"ABC"},{"symbol":"XYZ"}]}', encoding="utf-8")
            (out / "quant_history.json").write_text(
                json.dumps({"history_dates":["2021-01-01"] * 1250}), encoding="utf-8")
            (out / "fo_data_status.csv").write_text("source,status\nNSE,unavailable\n", encoding="utf-8")
            (out / "fundamentals_data.json").write_text('{"companies":{}}', encoding="utf-8")
            (out / "global_financials_status.json").write_text('{"status":"unavailable","records":0}', encoding="utf-8")
            (out / "supply_chain_data.json").write_text('{"relationships":[],"candidates":[],"sources":[]}', encoding="utf-8")
            report = check(out)
            self.assertEqual(report["models"]["technical_quant"]["status"], "PASS")
            self.assertEqual(report["models"]["five_year_history"]["status"], "PASS")
            self.assertEqual(report["models"]["fundamentals"]["status"], "WARN")
            self.assertEqual(report["models"]["market_valuation"]["status"], "WARN")


    def test_secondary_annual_report_financials_are_reported_as_partial_coverage(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            (out / "quantitative_stock_metrics.csv").write_text(
                "symbol,quant_score_0_100,signal\\nABC,76.5,BUY\\n", encoding="utf-8")
            (out / "quant_dashboard_data.json").write_text(
                '{"stocks":[{"symbol":"ABC"}]}', encoding="utf-8")
            (out / "quant_history.json").write_text(
                json.dumps({"history_dates":["2021-01-01"] * 1250}), encoding="utf-8")
            (out / "fo_data_status.csv").write_text("source,status\\nNSE,available\\n", encoding="utf-8")
            (out / "fundamentals_data.json").write_text('{"companies":{}}', encoding="utf-8")
            (out / "global_financials_status.json").write_text(
                '{"status":"permission_required","records":0}', encoding="utf-8")
            (out / "annual_report_financials.json").write_text(json.dumps({
                "companies": {"ABC": {"bases": {"consolidated": {"records": [
                    {"fiscal_year": "FY2024-25", "reported": {"revenue": 100}}
                ]}}}}
            }), encoding="utf-8")
            (out / "annual_report_financials_status.json").write_text(
                '{"status":"AVAILABLE","companies_imported":1}', encoding="utf-8")
            (out / "supply_chain_data.json").write_text(
                '{"relationships":[],"candidates":[],"sources":[]}', encoding="utf-8")
            report = check(out)
            result = report["models"]["fundamentals"]
            self.assertEqual(result["status"], "WARN")
            self.assertEqual(result["annual_report_companies"], 1)
            self.assertEqual(result["annual_report_records"], 1)
            self.assertIn("Secondary annual-report financials are available", result["detail"])


if __name__ == "__main__":
    unittest.main()
