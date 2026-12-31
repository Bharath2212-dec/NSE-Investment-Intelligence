import unittest

from src.build_external_data_sources import SOURCE_CATALOGUE, load_universe


class ExternalDataSourceTests(unittest.TestCase):
    def test_catalogue_has_required_source_families(self):
        ids = {item["id"] for item in SOURCE_CATALOGUE}
        self.assertTrue({"nse_official", "bse_official", "kaggle", "screener",
                         "tejhq", "dalalos", "sebi", "mca", "rbi", "mospi",
                         "amfi", "nsdl", "nifty_indices"} <= ids)

    def test_screener_is_not_marked_for_automated_ingestion(self):
        item = next(x for x in SOURCE_CATALOGUE if x["id"] == "screener")
        self.assertEqual(item["role"], "research_reference_only")
        self.assertIn("no automated scraping", item["access"])


if __name__ == "__main__":
    unittest.main()
