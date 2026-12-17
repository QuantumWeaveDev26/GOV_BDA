import unittest

from register import RegisterError, limitation_projection
from staging_intake import order_prefix, valid_key


class LimitationTests(unittest.TestCase):
    def test_statutory_periods_and_leap_year(self):
        for article, expected in [("117", "2024-03-01"), ("124", "2024-03-01"), ("116a", "2024-04-30")]:
            result = limitation_projection({"start": "2024-01-31", "article": article, "days": 1})
            self.assertEqual(expected, result["filing"])

    def test_excluded_time_precedes_reopening(self):
        projection = limitation_projection({"article": "117", "start": "2026-12-10", "excluded": 2,
                                             "closed": ["2027-01-11", "2027-01-12", "2026-12-15"]})
        self.assertEqual("2027-01-09", projection["base"])
        self.assertEqual("2027-01-11", projection["expiry"])
        self.assertEqual("2027-01-13", projection["filing"])

    def test_bad_rules_and_dates(self):
        for invalid in [{"article": "other"}, {"excluded": -1}, {"closed": ["2026-02-30"]},
                        {"article": "manual", "days": 0}, {"start": "9999-12-31"}]:
            with self.assertRaises(RegisterError):
                limitation_projection({"article": "117", "start": "2026-12-10", **invalid})

    def test_court_keys_are_bound_to_cnr_and_year(self):
        prefix = order_prefix("KAHC010044742025", "2025")
        self.assertTrue(valid_key(prefix + "1_2025-03-28.pdf", prefix))
        self.assertFalse(valid_key(prefix + "../other.pdf", prefix))
        self.assertFalse(valid_key(prefix + "1_2025-03-28.pdf", order_prefix("KAHC010384072025", "2025")))
