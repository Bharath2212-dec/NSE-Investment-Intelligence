import os
import unittest
from unittest.mock import patch

from src.provider_connectors import provider_checks


class ProviderConnectorTests(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_missing_credentials_are_reported_without_network_calls(self):
        checks = provider_checks()
        self.assertEqual([x["status"] for x in checks[:3]], ["not_configured"] * 3)
        self.assertTrue(all(x["public_display_allowed"] is False for x in checks))

    @patch.dict(os.environ, {"TWELVE_DATA_API_KEY": "test-key"}, clear=True)
    @patch("src.provider_connectors._request", return_value=(True, "ok"))
    def test_configured_provider_is_probed_and_marked_connected(self, request):
        checks = provider_checks()
        self.assertEqual(checks[0]["status"], "connected")
        request.assert_called_once()


if __name__ == "__main__":
    unittest.main()
