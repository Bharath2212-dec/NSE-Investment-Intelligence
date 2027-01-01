import ast
import unittest
from pathlib import Path


class OpenBBNSEExtensionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source_path = Path("openbb_nse_extension/openbb_nse/app.py")
        cls.source = cls.source_path.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)

    def test_read_only_nse_routes_are_registered(self):
        routes = set()
        methods = set()
        for node in ast.walk(self.tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute):
                    if isinstance(decorator.func.value, ast.Name) and decorator.func.value.id == "router":
                        methods.add(decorator.func.attr.upper())
                        if decorator.args and isinstance(decorator.args[0], ast.Constant):
                            routes.add(decorator.args[0].value)
        self.assertEqual(methods, {"GET"})
        self.assertTrue({
            "/health",
            "/futures",
            "/futures/summary",
            "/options/open-interest",
            "/market/universe",
            "/research/company/{symbol}",
        }.issubset(routes))

    def test_connector_defaults_to_public_nse_nexus_pages(self):
        self.assertIn(
            "https://bharath2212-dec.github.io/NSE-Investment-Intelligence",
            self.source,
        )
        self.assertIn("NSE_TERMINAL_BASE_URL", self.source)
        self.assertIn("NSE_DATA_DIR", self.source)

    def test_no_broker_order_or_write_route_is_exposed(self):
        self.assertNotIn("router.post(", self.source)
        self.assertNotIn("router.put(", self.source)
        self.assertNotIn("router.delete(", self.source)
        self.assertIn('"mode": "read_only"', self.source)
        self.assertIn('"live_quotes": False', self.source)


if __name__ == "__main__":
    unittest.main()
