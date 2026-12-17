from datetime import date, timedelta
import unittest

from executive_brief import contempt_risk
from extraction import rule_evidence, structured_order
from intake_triage import extract_case_metadata


class DisposedOrderTests(unittest.TestCase):
    def test_conditional_site_directions(self):
        pages = [{"page": 1, "method": "text", "text": """DATED THIS THE 16TH DAY OF DECEMBER, 2025
WRIT PETITION NO. 35302 OF 2025
ORDER
i) The writ petition is disposed of.
ii) The respondents are directed to consider the request for Site No.B6-SD-1545.
iii) In the event it is unavailable, BDA shall allot an equivalent site within eight weeks."""}]
        candidates, _ = rule_evidence(pages)
        order = structured_order(extract_case_metadata(pages), candidates, pages)
        first, second = order["operative_directions"]
        self.assertFalse(first["deadlines"])
        self.assertTrue(second["conditional"])
        self.assertEqual("Comply", second["action_type"])
        self.assertEqual("2025-12-16", order["disposal_date"])
        self.assertIn("Site No.B6-SD-1545", order["property_metadata"]["site_numbers"])

    def test_disposal_across_pages(self):
        pages = [{"page": 1, "method": "text", "text": "The writ petition stands disposed of, directing the respondents-BDA to allot an"},
                 {"page": 2, "method": "text", "text": "alternative site within eight weeks."}]
        candidates, _ = rule_evidence(pages)
        direction, = structured_order(extract_case_metadata(pages), candidates, pages)["operative_directions"]
        self.assertEqual([1, 2], direction["pages"])
        self.assertEqual("within eight weeks", direction["deadlines"][0]["phrase"])

    def test_writ_warning_boundaries(self):
        today = date(2026, 12, 17)
        for days, expected in [(8, "scheduled"), (7, "due_soon"), (0, "due_today"), (-1, "overdue")]:
            row = {"case_reference": "WP/123/2026", "due_date": (today + timedelta(days=days)).isoformat()}
            result = contempt_risk(row, today)
            self.assertEqual(expected, result["compliance_flag"])
            self.assertEqual(days, result["days_remaining"])
            self.assertTrue(result["writ_petition"])
            self.assertEqual(result, contempt_risk(row, today))
            self.assertEqual(0, contempt_risk(dict(row, status="completed"), today)["risk_score"])
