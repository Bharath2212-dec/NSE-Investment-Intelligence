import unittest
from pathlib import Path


class AnnualReportUiBindingTests(unittest.TestCase):
    def test_terminal_payload_is_bound_to_company_research_state(self):
        source = Path("src/build_terminal.py").read_text(encoding="utf-8")
        self.assertIn("Q.fundamentals=f.fundamentals||{}", source)
        self.assertIn("Q.annual_report_documents=f.annual_report_documents||{documents:[]}", source)
        self.assertIn("renderValuationHierarchy(selectedCompany);renderCompanyEcosystem(selectedCompany)", source)
        self.assertIn("function renderAnnualReportHistory(fund)", source)


if __name__ == "__main__":
    unittest.main()
