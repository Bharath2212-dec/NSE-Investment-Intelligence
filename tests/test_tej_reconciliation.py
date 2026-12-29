import datetime
import unittest
import polars as pl

from src.verify_tej import compare_frames, normalize_local, normalize_tej

class TejReconciliationTests(unittest.TestCase):
    def test_normalizers_keep_only_valid_eq_rows(self):
        local=normalize_local(pl.DataFrame({"trading_date":["2026-01-01","2026-01-01"],"symbol":["reliance","NIFTY"],"series":["EQ","INDEX"],"close":["100","200"]}))
        tej=normalize_tej(pl.DataFrame({"date":["2026-01-01"],"symbol":["RELIANCE"],"series":["EQ"],"close":[100.2]}))
        self.assertEqual(local.height,1); self.assertEqual(tej.height,1)
        self.assertEqual(local["symbol"][0],"RELIANCE")

    def test_compare_uses_all_overlapping_sessions(self):
        local=pl.DataFrame({"date":[datetime.date(2026,1,1),datetime.date(2026,1,2)],"symbol":["RELIANCE","RELIANCE"],"close":[100.0,102.0]})
        tej=pl.DataFrame({"date":[datetime.date(2026,1,1),datetime.date(2026,1,2)],"symbol":["RELIANCE","RELIANCE"],"close":[100.1,102.0]})
        stats,errors=compare_frames(local,tej)
        self.assertEqual(stats["matched_rows"],2); self.assertEqual(stats["matched_dates"],2)
        self.assertEqual(errors.len(),2); self.assertEqual(stats["within_0_5pct"],100.0)

    def test_empty_overlap_is_explicit(self):
        local=pl.DataFrame({"date":[datetime.date(2026,1,1)],"symbol":["RELIANCE"],"close":[100.0]})
        tej=pl.DataFrame({"date":[datetime.date(2026,1,2)],"symbol":["RELIANCE"],"close":[100.0]})
        stats,errors=compare_frames(local,tej)
        self.assertEqual(stats["matched_rows"],0); self.assertIsNone(stats["median_abs_difference_pct"])
        self.assertEqual(errors.len(),0)

if __name__=="__main__": unittest.main()
