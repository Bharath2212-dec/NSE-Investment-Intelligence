import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src.build_universe import build


class BuildUniversePerformanceTests(unittest.TestCase):
    def test_filters_latest_session_before_rowwise_classification(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            rows = []
            for i in range(1200):
                rows.append({
                    "symbol": f"OLD{i}", "security_name": f"Old Company {i}",
                    "isin": f"INEOLD{i:06d}", "series": "EQ",
                    "open": 10, "high": 11, "low": 9, "close": 10,
                    "volume": 100, "turnover": 1000,
                    "trading_date": "2024-01-02",
                })
            rows.extend([
                {
                    "symbol": "NSETEST_DUMMY", "security_name": "NSETEST Dummy",
                    "isin": "DUMMY001", "series": "EQ",
                    "open": 1, "high": 1, "low": 1, "close": 1,
                    "volume": 1, "turnover": 1, "trading_date": "2026-12-24",
                },
                {
                    "symbol": "RELIANCE", "security_name": "Reliance Industries Limited",
                    "isin": "INE002A01018", "series": "EQ",
                    "open": 1500, "high": 1520, "low": 1490, "close": 1510,
                    "volume": 100000, "turnover": 151000000,
                    "trading_date": "2026-12-24",
                },
            ])
            pd.DataFrame(rows).to_csv(out / "all_securities.csv", index=False)

            original_apply = pd.DataFrame.apply
            apply_lengths = []

            def tracked_apply(frame, *args, **kwargs):
                apply_lengths.append(len(frame))
                return original_apply(frame, *args, **kwargs)

            with patch.object(pd.DataFrame, "apply", new=tracked_apply):
                build(out)

            universe = pd.read_csv(out / "market_universe.csv")
            self.assertEqual(universe["symbol"].tolist(), ["RELIANCE"])
            # Only the valid latest-session row reaches row-wise classification;
            # historical rows and the dummy latest-session row are excluded first.
            self.assertEqual(apply_lengths, [1])


    def test_preserves_official_face_value_from_security_master(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            pd.DataFrame([{
                "symbol": "RELIANCE", "security_name": "Reliance Industries Limited",
                "isin": "INE002A01018", "series": "EQ", "open": 100, "high": 101,
                "low": 99, "close": 100, "volume": 1000, "turnover": 100000,
                "trading_date": "2026-12-24",
            }]).to_csv(out / "all_securities.csv", index=False)
            pd.DataFrame([{
                "TckrSymb": "RELIANCE", "SctySrs": "EQ", "ISIN": "INE002A01018",
                "FinInstrmNm": "Reliance Industries Limited", "FinInstrmTp": "0",
                "SctyCtgy": "EQ", "SctySts": "ACTIVE", "ParVal": 10,
            }]).to_csv(out / "nse_security_master.csv", index=False)
            build(out)
            universe = pd.read_csv(out / "market_universe.csv")
            self.assertEqual(float(universe.loc[0, "face_value"]), 10.0)


if __name__ == "__main__":
    unittest.main()
