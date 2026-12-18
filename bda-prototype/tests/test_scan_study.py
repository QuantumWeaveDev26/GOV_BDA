import json
from pathlib import Path
import unittest

from deadline_calculation import CalendarError, project
from extraction import deadline_mentions, structured_order
from intake_triage import extract_case_metadata
from scan_study import MANIFEST, measure
from order_study import canonical


class StudyTests(unittest.TestCase):
    def test_labels(self):
        rows = json.loads(MANIFEST.read_text(encoding="utf8"))
        self.assertEqual(len(rows), 21)
        self.assertEqual(len({(r["sha256"], r["annexure"]) for r in rows}), len(rows))
        for r in rows:
            self.assertRegex(r["sha256"], "^[a-f0-9]{64}$")
            self.assertEqual(len(r["phrases"]), 2)
            self.assertTrue(all(r["phrases"]))

    def test_kannada_subdivision(self):
        text = "ಸ.ನಂ.21/1, 21/2, 21/3, 23, 24, 124 ಮತ್ತು 125 ರ ಜಮೀನು"
        def surveys(text):
            return [m["value"] for m in extract_case_metadata([dict(text=text, page=1)])["survey_numbers"]]
        self.assertEqual(surveys(text), [text.split(" ರ ")[0]])
        self.assertEqual(surveys("ಸ.ನಂ.21/("), [])
        self.assertEqual(surveys("ಸರ್ವೇ ನಂ.೯೦"), ["ಸರ್ವೇ ನಂ.೯೦"])

    def test_event_requires_review(self):
        text = "The survey shall be conducted on 29.10.2026 at 11.00 a.m."
        entries = deadline_mentions(text)
        self.assertEqual(entries[0]["phrase"], "on 29.10.2026 at 11.00 a.m.")
        self.assertEqual(deadline_mentions("The survey took place on 29.10.2026 at 11.00 a.m."), [])
        with self.assertRaises(CalendarError):
            project(dict(direction=text, deadlines=entries), dict(deadline_index=0))

    def test_disposition(self):
        def infer(text):
            pages = [dict(page=1, text="DATED THIS THE 2ND DAY OF JULY, 2026\n" + text)]
            return structured_order(extract_case_metadata(pages), [], pages)["disposal_date"]
        self.assertEqual(infer("The appeal is accordingly dismissed."), "2026-07-02")
        self.assertEqual(infer("We deem it appropriate to dispose the subject petition."), "2026-07-02")
        self.assertIsNone(infer("The application is disposed of. List the appeal next week."))

    def test_exact_fields(self):
        result = dict(ocr_review=[dict(text="ಕಂ\u200cದಾಯ", confidence=61)], warnings=[],
                      structured_order=dict(property_metadata=dict(survey_numbers=["ಸ.ನಂ.143"])))
        score = measure(dict(phrases=["ಕಂದಾಯ"], surveys=["43"]), result)
        self.assertEqual(score["phrase_hits"], [True])
        self.assertEqual(score["survey_hits"], [False])
        result["structured_order"]["property_metadata"]["survey_numbers"] = ["ಸ.ನ೦.೪೩"]
        score = measure(dict(phrases=[], surveys=["43"]), result)
        self.assertEqual((score["survey_hits"], score["extra_numbers"]), ([True], []))
        self.assertEqual(canonical("W.A. No. 487 of 2024"), "WA/487/2024")
        self.assertEqual(canonical("Writ Petition No. 123 of 2019"), "WP/123/2019")
