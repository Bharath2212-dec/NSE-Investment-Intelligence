from pathlib import Path
import unittest

class TerminalCommandLauncherTests(unittest.TestCase):
    def test_terminal_zero_style_commands_are_mapped_to_existing_nse_tabs(self):
        source = Path("src/build_terminal.py").read_text(encoding="utf-8")
        for token in (
            "function runTerminalCommand", "function terminalHelp",
            "WEI", "DES", "EQS", "UNIV", "FNO", "GP", "HP",
            "VAL", "CF", "SUPPLY", "PORT", "ALRT", "SRC", "AI", "HELP",
            'WEI:"overview"', 'DES:"company"', 'EQS:"invest"',
            'UNIV:"universe"', 'FNO:"fo"', 'GP:"technical"',
            'PORT:"portfolio"', 'ALRT:"alerts"',
        ):
            self.assertIn(token, source)
        self.assertIn('e.key==="/"', source)
        self.assertIn('placeholder="NSE symbol or command:', source)
        splitter = Path("src/split_terminal_payload.py").read_text(encoding="utf-8")
        self.assertIn("command_run_lazy", splitter)
        self.assertIn("runTerminalCommand(input.value)", splitter)

if __name__ == "__main__":
    unittest.main()
