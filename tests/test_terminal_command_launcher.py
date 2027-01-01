from pathlib import Path
import unittest

class TerminalCommandLauncherTests(unittest.TestCase):
    def test_terminal_zero_style_commands_are_mapped_to_existing_nse_tabs(self):
        source = Path("src/build_terminal.py").read_text(encoding="utf-8")
        for token in (
            "function runTerminalCommand", "function terminalHelp",
            "WEI", "DES", "EQS", "UNIV", "FNO", "GP", "HP",
            "VAL", "CF", "SUPPLY", "PORT", "ALRT", "SRC", "AI", "HELP",
            'openTab("overview")', 'openTab("company")',
            'openTab("invest")', 'openTab("universe")',
            'openTab("fo")', 'openTab("technical")',
            'openTab("portfolio")', 'openTab("alerts")',
        ):
            self.assertIn(token, source)
        self.assertIn('e.key==="/"', source)
        self.assertIn('placeholder="NSE symbol or command:', source)

if __name__ == "__main__":
    unittest.main()
