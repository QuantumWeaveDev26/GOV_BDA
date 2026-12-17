import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from deadline_calculation import CalendarError, project
from extraction import deadline_mentions


def for_wording(wording, trigger_date=None):
    return project({"direction": wording, "deadlines": deadline_mentions(wording)}, {
        "deadline_index": 0, "trigger_date": trigger_date,
    })


class CalendarTests(unittest.TestCase):
    def test_relative_projection_uses_explicit_reviewed_event_date(self):
        wording = "Consider the application within a period of six weeks from receipt of a certified copy."
        with self.assertRaisesRegex(CalendarError, "verified date"):
            for_wording(wording)
        result = for_wording(wording, "2026-12-01")
        self.assertEqual("2027-01-12", result["projected_due_date"])
        self.assertEqual((6, "week", "2026-12-01"), (result["amount"], result["unit"], result["trigger_date"]))
        self.assertIn("receipt of a certified copy", result["source_phrase"])

    def test_explicit_dates_and_calendar_months(self):
        for date_text in ("15 January 2027", "15th January 2027", "January 15, 2027", "15.01.2027", "2027-01-15"):
            with self.subTest(date=date_text):
                result = for_wording(f"File the reply on or before {date_text}.")
                self.assertEqual("2027-01-15", result["projected_due_date"])
                self.assertEqual("explicit_date", result["method"])
        months = for_wording("Pass orders within two months from the date of receipt.", "2026-12-15")
        self.assertEqual("2027-02-15", months["projected_due_date"])

    def test_referential_period_keeps_the_condition_and_requires_a_verified_date(self):
        event = "such representation is made by the petitioners"
        wording = f"If {event}, the same shall be considered by BDA within four months thereafter."
        with self.assertRaisesRegex(CalendarError, "verified date"):
            for_wording(wording)
        result = for_wording(wording, "2026-12-01")
        self.assertEqual("thereafter", result["trigger"])
        self.assertEqual(event, result["trigger_context"])
        self.assertEqual("2027-04-01", result["projected_due_date"])
        with self.assertRaisesRegex(CalendarError, "starting event"):
            for_wording("The application shall be considered by BDA within four months thereafter.", "2026-12-01")

    def test_kannada_period_preserves_source_trigger_and_ocr_variant(self):
        wording = "ಆದೇಶದ ಪ್ರತಿ ಸ್ವೀಕರಿಸಿದ ದಿನದಿ೦ದ ನಾಲ್ಕು ವಾರಗಳ ಒಳಗೆ ಅರ್ಜಿಯನ್ನು ಪರಿಗಣಿಸಬೇಕು."
        result = for_wording(wording, "2026-12-10")
        self.assertEqual("2027-01-07", result["projected_due_date"])
        self.assertIn("ಸ್ವೀಕರಿಸಿದ", result["trigger"])

    def test_kannada_attached_period_requires_a_verified_start(self):
        trigger = "ಆದೇಶದ ಪ್ರತಿ ಸ್ವೀಕರಿಸಿದ ದಿನದಿಂದ"
        for period, expected_date in (
            ("ಮೂರು ತಿಂಗಳಲ್ಲಿ", "2027-03-10"),
            ("ಎರಡು ವಾರಗಳಲ್ಲಿ", "2026-12-24"),
            ("ಆರು ದಿನಗಳಲ್ಲಿ", "2026-12-16"),
        ):
            with self.subTest(period=period):
                wording = f"{trigger} {period} ಅರ್ಜಿಯನ್ನು ಪರಿಗಣಿಸಬೇಕು."
                with self.assertRaisesRegex(CalendarError, "verified date"):
                    for_wording(wording)
                result = for_wording(wording, "2026-12-10")
                self.assertEqual(expected_date, result["projected_due_date"])
                self.assertEqual(f"{trigger} {period}", result["source_phrase"])

        with self.assertRaisesRegex(CalendarError, "starting event"):
            for_wording("ಮೂರು ತಿಂಗಳಲ್ಲಿ ಅರ್ಜಿಯನ್ನು ಪರಿಗಣಿಸಬೇಕು.", "2026-12-10")

    def test_unsupported_or_ambiguous_periods_require_review(self):
        examples = [
            ("Pass orders within two months from the date of receipt.", "2026-12-31", "no matching day"),
            ("File a reply on or before 03.04.2027.", None, "ambiguous"),
            ("File a reply before 15 January 2027.", None, "strict"),
            ("File a reply by 15 January 2027 at 5 pm.", None, "additional condition"),
            ("Respond within two working days from receipt.", "2026-12-01", "Working days"),
            ("Respond within two weeks from receipt excluding court holidays.", "2026-12-01", "additional condition"),
            ("Respond within two weeks from receipt and three days after filing.", "2026-12-01", "compound period"),
            ("Respond within a period of four (5) weeks from receipt.", "2026-12-01", "conflicting period"),
            ("Respond within two weeks.", "2026-12-01", "starting event"),
            ("File a response by the next hearing.", None, "Event-only"),
        ]
        for wording, trigger_date, error in examples:
            with self.subTest(wording=wording), self.assertRaisesRegex(CalendarError, error):
                for_wording(wording, trigger_date)
