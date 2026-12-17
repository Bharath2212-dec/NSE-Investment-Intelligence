import unittest

from src.build_terminal import (
    TERMINAL_UNIVERSE_LIMIT,
    TERMINAL_OPTIONS_LIMIT,
    TERMINAL_OI_LIMIT,
)


class TerminalPayloadCoverageTests(unittest.TestCase):
    def test_universe_limit_covers_all_current_instruments(self):
        self.assertGreaterEqual(TERMINAL_UNIVERSE_LIMIT, 39050)

    def test_option_limit_covers_all_current_contracts(self):
        self.assertGreaterEqual(TERMINAL_OPTIONS_LIMIT, 40432)

    def test_open_interest_limit_covers_all_current_strike_rows(self):
        self.assertGreaterEqual(TERMINAL_OI_LIMIT, 20663)


if __name__ == "__main__":
    unittest.main()
