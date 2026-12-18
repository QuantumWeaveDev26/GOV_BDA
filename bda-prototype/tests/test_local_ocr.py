import json
import unittest

from evaluate import FIXTURES, fixture_bytes, score
from extraction import extract_order


class LocalOCRTests(unittest.TestCase):
    def test_deadlines_on_image_only_pages(self):
        labels = json.loads((FIXTURES / "validation-labels.json").read_text(encoding="utf-8"))
        fixture = labels["bilingual_scan"]
        data = fixture_bytes(FIXTURES / fixture["file"], fixture)
        report = extract_order(data, local_ocr=True)
        self.assertEqual([1, 2], report["ocr_pages"])
        for page in report["ocr_review"]:
            self.assertTrue(page["blocks"])
            for block in page["blocks"]:
                self.assertGreater(block["bbox"]["x1"], block["bbox"]["x0"])
        for check in score(report, fixture):
            self.assertTrue(check["passed"], check)

    def test_full_mode_rechecks_embedded_text(self):
        data = (FIXTURES / "sample-order.pdf").read_bytes()
        report = extract_order(data, full_ocr=True)
        self.assertEqual([1, 2], report["ocr_pages"])
        self.assertTrue(all(page["text"] for page in report["ocr_review"]))

    def test_survey_and_site_in_both_scripts(self):
        data = (FIXTURES / "property-scan.pdf").read_bytes()
        metadata = extract_order(data, local_ocr=True)["case_metadata"]
        for field, expected in [("survey_numbers", "123/4"), ("site_numbers", "57")]:
            self.assertEqual([1, 2], [item["page"] for item in metadata[field]])
            self.assertTrue(all(expected in item["value"] for item in metadata[field]))

    def test_public_kannada_page_five_glyphs(self):
        fixture = json.loads((FIXTURES / "validation-labels.json").read_text(encoding="utf8"))["paired_kannada"]
        data = fixture_bytes(FIXTURES / fixture["file"], fixture)
        result = extract_order(data, local_ocr=True, scan_page=5)
        text = result["ocr_review"][0]["text"]
        self.assertEqual(text.count("ರದ್ದುಪಡಿಸಲಾಗಿದೆ"), 2)
        self.assertNotIn("ರದ್ದುಶಡಿಸಲಾಗಿದೆ", text)
        for check in score(result, fixture):
            self.assertTrue(check["passed"], check)
