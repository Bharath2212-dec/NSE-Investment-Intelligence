import importlib.util
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "openrouter_research", Path(__file__).resolve().parents[1] / "src" / "openrouter_research.py"
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)

class FakeResponse:
    status_code = 200
    def raise_for_status(self): pass
    def json(self):
        return {"model": "free/test-model", "choices": [{"message": {"content": "Evidence summary only."}}]}

class FakeSession:
    def __init__(self, response=None): self.calls = 0; self.response = response or FakeResponse()
    def post(self, *args, **kwargs): self.calls += 1; return self.response

class OpenRouterResearchTests(unittest.TestCase):
    def payload(self):
        return {"bull_bear": {"debates": [{
            "symbol": "ABC", "as_of": "2027-01-02", "bull_case": ["Score 70 from supplied metrics."],
            "bear_case": ["Financial coverage is incomplete."], "judge": "INCONCLUSIVE",
            "data_note": "Mapped evidence only."
        }]}}

    def test_missing_key_is_disabled_without_network(self):
        session = FakeSession()
        result = mod.enrich(self.payload(), api_key="", cache_dir=Path("unused"), session=session)
        self.assertEqual(result["status"], "disabled_no_api_key")
        self.assertEqual(session.calls, 0)

    def test_single_batched_request_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = FakeSession()
            first = mod.enrich(self.payload(), api_key="test-key", cache_dir=Path(tmp), session=session)
            second = mod.enrich(self.payload(), api_key="test-key", cache_dir=Path(tmp), session=session)
            self.assertEqual(first["status"], "available")
            self.assertEqual(first["summary"], "Evidence summary only.")
            self.assertTrue(second["cached"])
            self.assertEqual(session.calls, 1)

    def test_quota_limit_falls_back(self):
        class Limited(FakeResponse):
            status_code = 429
        with tempfile.TemporaryDirectory() as tmp:
            result = mod.enrich(self.payload(), api_key="test-key", cache_dir=Path(tmp), session=FakeSession(Limited()))
            self.assertEqual(result["status"], "quota_limited_fallback")
            self.assertIsNone(result["summary"])

if __name__ == "__main__": unittest.main()
