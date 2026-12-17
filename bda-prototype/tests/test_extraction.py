import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evaluate import evaluate
from extraction import OrderError, extract_order, rule_evidence
from oversight import dashboard
from register import Register, due_state
from server import ReviewServer


ROOT = Path(__file__).resolve().parents[1]


def make_pdf(*pages):
    target = io.BytesIO()
    canvas = Canvas(target)
    for lines in pages:
        text = canvas.beginText(52, 780)
        text.setFont("Helvetica", 11)
        for line in lines:
            text.textLine(line)
        canvas.drawText(text)
        canvas.showPage()
    canvas.save()
    return target.getvalue()


def sample_pdf():
    return make_pdf(
        [
            "SYNTHETIC SAMPLE - FOR SOFTWARE TESTING ONLY",
            "Example High Court order - BDA Review DEMO/2026",
            "",
            "The learned counsel submits that the BDA shall pay within two days.",
            "",
            "ORDER",
            "",
            "1. The Bangalore Development Authority is directed to consider the representation",
            "within a period of six weeks from the date of receipt of a certified copy of this order.",
            "",
            "2. The petitioner shall provide the supporting documents on or before 15 January 2027.",
        ],
        [
            "- 2 -",
            "3. If the records are unavailable, the BDA shall notify the petitioner within ten days",
            "after receipt of the records request.",
            "",
            "4. The BDA is directed to place the action-taken report on record.",
            "",
            "The petition stands disposed of.",
        ],
    )


class ExtractionTests(unittest.TestCase):
    def test_case_history_printout_requires_an_individual_order(self):
        history = make_pdf([
            "High Court of Karnataka - Case Status",
            "Daily Orders: WP 12345/2026",
            "Status: Pending",
            "Case Number: WP 12345/2026",
            "The BDA shall file its report before the next date.",
        ])
        with self.assertRaisesRegex(OrderError, "individual court order PDF"):
            extract_order(history)

    def test_sample_directions_and_deadlines(self):
        result = extract_order(sample_pdf())
        candidates = result["candidates"]
        self.assertEqual(2, result["page_count"])
        self.assertEqual(4, len(candidates))
        self.assertIn("receipt of a certified copy", candidates[0]["deadlines"][0]["trigger"])
        self.assertTrue(candidates[0]["deadlines"][0]["requires_trigger_verification"])
        self.assertEqual("fixed", candidates[1]["deadlines"][0]["kind"])
        self.assertEqual("petitioner", candidates[1]["actor_mention"].lower())
        self.assertFalse(candidates[1]["bda_mentioned"])
        self.assertTrue(candidates[2]["conditional"])
        self.assertEqual(2, candidates[2]["sources"][0]["page"])
        self.assertEqual([], candidates[3]["deadlines"])
        self.assertTrue(all(candidate["review_required"] for candidate in candidates))

    def test_direction_can_span_two_pages(self):
        result = extract_order(make_pdf(
            ["ORDER", "The respondent No. 2 is directed to issue the corrected document"],
            ["- 2 -", "within thirty days from the date of receipt of this order."],
        ))
        candidate, = result["candidates"]
        self.assertEqual([1, 2], [source["page"] for source in candidate["sources"]])
        self.assertIn("respondent No. 2", candidate["actor_mention"])
        self.assertIn("thirty days", candidate["deadlines"][0]["phrase"])

    def test_conditional_deadlines_are_separated_by_actor(self):
        result = extract_order(make_pdf([
            "ORDER",
            "It is open for the petitioners to submit a representation within two weeks from receipt",
            "of a certified copy of this order and if such representation is made the BDA shall",
            "consider it within an outer limit of four months, thereafter, in accordance with law.",
        ]))
        first, second = result["candidates"]
        self.assertIn("two weeks", first["deadlines"][0]["phrase"])
        self.assertFalse(first["bda_mentioned"])
        self.assertIn("four months", second["deadlines"][0]["phrase"])
        self.assertEqual("thereafter", second["deadlines"][0]["trigger"])
        self.assertTrue(second["conditional"])

    def test_kannada_text_candidate(self):
        page = {"page": 1, "text": "ಆದೇಶ\nಬೆಂಗಳೂರು ಅಭಿವೃದ್ಧಿ ಪ್ರಾಧಿಕಾರವು ಅರ್ಜಿಯನ್ನು ನಾಲ್ಕು ವಾರಗಳ ಒಳಗೆ ಪರಿಗಣಿಸಬೇಕು.", "method": "text"}
        candidates, _ = rule_evidence([page])
        candidate, = candidates
        self.assertIn("ನಾಲ್ಕು ವಾರಗಳ ಒಳಗೆ", candidate["deadlines"][0]["phrase"])
        self.assertEqual(1, candidate["sources"][0]["page"])

    def test_adopted_prior_order_is_flagged_and_passive_assignee_is_retained(self):
        result = extract_order(make_pdf([
            "ORAL ORDER",
            "The earlier order reads as follows:",
            '"If records are given by the petitioner, the matter shall be considered by the',
            'respondent-Bangalore Development Authority within two months thereafter."',
        ], ["The petition stands disposed on the same terms."]))
        candidate, = result["candidates"]
        self.assertTrue(candidate["quoted_context"])
        self.assertEqual("Bangalore Development Authority", candidate["actor_mention"])
        self.assertEqual("thereafter", candidate["deadlines"][0]["trigger"])
        adoption, = candidate["adoption_sources"]
        self.assertEqual(2, adoption["page"])
        self.assertIn("disposed on the same terms", adoption["excerpt"])
        self.assertTrue(any("adopts" in warning for warning in result["warnings"]))

    def test_historical_disposal_is_not_suggested_as_current_adoption(self):
        result = extract_order(make_pdf([
            "ORAL ORDER",
            "The earlier order reads as follows:",
            '"The BDA is directed to consider the application.',
            'The petition stands disposed on the same terms."',
            "",
            "The petition is dismissed.",
        ]))
        candidate, = result["candidates"]
        self.assertTrue(candidate["quoted_context"])
        self.assertNotIn("adoption_sources", candidate)

    def test_final_quashing_is_cited_without_an_assignee_or_deadline(self):
        result = extract_order(make_pdf(
            ['"The impugned allotment was quashed in a prior case.',
             "The petitioners ask that the impugned decision be set aside."],
            ["Accordingly, we proceed to pass the following:", "ORDER", "(i) The writ petition is allowed.", "",
             "(ii) The challenged allotment letter and the sale deed are hereby quashed."],
        ))
        disposition, = result["candidates"]
        self.assertIn("sale deed", disposition["direction"])
        self.assertEqual([2], [source["page"] for source in disposition["sources"]])
        self.assertIsNone(disposition["actor_mention"])
        self.assertEqual([], disposition["deadlines"])
        self.assertFalse(disposition["quoted_context"])

    def test_unheaded_final_quashing_continues_across_report_pages(self):
        gutter = list("ABCDEFGH")
        result = extract_order(make_pdf(
            gutter + ["561", '"The present appeal succeeds in part. The earlier notice is hereby quashed."',
                      "9. For the reasons above, the present appeal succeeds in part.",
                      "The criminal proceedings against the", "SAMPLE PARTY v. SAMPLE AUTHORITY", "[A. B. JUDGE, J.]"],
            gutter + ["562 SUPREME COURT REPORTS [2022] 3 S.C.R.", "Case Reporter Appeal partly allowed.",
                      "appellant for the offence under Section 420 of IPC is hereby quashed.",
                      "The present appeal is allowed to that extent."],
        ))
        disposition, = result["candidates"]
        self.assertEqual("The criminal proceedings against the appellant for the offence under Section 420 of IPC is hereby quashed.",
                         disposition["direction"])
        self.assertEqual([1, 2], [source["page"] for source in disposition["sources"]])
        self.assertIsNone(disposition["actor_mention"])
        self.assertEqual([], disposition["deadlines"])

    def test_passive_restraint_retains_the_end_event_and_leaves_actor_for_review(self):
        result = extract_order(make_pdf([
            "ORDER",
            "Till the consideration of the representation,",
            "no coercive steps shall be taken against the petitioners.",
        ]))
        restraint, = result["candidates"]
        self.assertIsNone(restraint["actor_mention"])
        deadline, = restraint["deadlines"]
        self.assertEqual("event", deadline["kind"])
        self.assertIn("consideration of the representation", deadline["phrase"])
        self.assertTrue(deadline["requires_trigger_verification"])

    def test_current_direction_and_historical_deadlines_are_distinguished(self):
        result = extract_order(make_pdf([
            "ORAL ORDER",
            "The earlier court had also directed that the BDA shall respond within six months.",
            "The petition stands disposed of with a specific direction to the Commissioner,",
            "Bangalore Development Authority to review the application within two months of receipt.",
            "Till such time, the respondents shall not alter the record.",
        ]))
        earlier, current, restraint = result["candidates"]
        self.assertTrue(earlier["earlier_order_context"])
        self.assertEqual("Bangalore Development Authority", current["actor_mention"])
        self.assertFalse(current["earlier_order_context"])
        self.assertEqual("of receipt", current["deadlines"][0]["trigger"])
        self.assertEqual("event", restraint["deadlines"][0]["kind"])

    def test_scan_without_ocr_has_a_page_warning(self):
        target = io.BytesIO()
        pdf = Canvas(target)
        pdf.drawImage(ImageReader(Image.new("RGB", (30, 30), "white")), 50, 520)
        pdf.showPage()
        pdf.save()
        result = extract_order(target.getvalue())
        self.assertEqual([], result["candidates"])
        self.assertIn("pages 1", result["warnings"][0])

    def test_rejects_invalid_and_encrypted_pdfs(self):
        for data in (b"not pdf", b"%PDF-1.7\ninvalid"):
            with self.subTest(data=data), self.assertRaises(OrderError):
                extract_order(data)
        writer = PdfWriter()
        writer.append(PdfReader(io.BytesIO(sample_pdf())))
        writer.encrypt("test")
        encrypted = io.BytesIO()
        writer.write(encrypted)
        with self.assertRaisesRegex(OrderError, "password protected"):
            extract_order(encrypted.getvalue())


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls.directory.name) / "register.sqlite3"
        cls.server = ReviewServer(("127.0.0.1", 0), Register(cls.db_path))
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.worker.join(timeout=5)
        cls.server.server_close()
        cls.directory.cleanup()

    def request(self, path, data=None, content_type="application/json"):
        request = urllib.request.Request(self.base_url + path, data=data, headers={"Content-Type": content_type})
        with urllib.request.urlopen(request) as response:
            return response.status, json.load(response)

    def direction_payload(self, candidate_index=0, *, pdf=None):
        _, report = self.request("/api/extract", sample_pdf() if pdf is None else pdf, "application/pdf")
        candidate = dict(report["candidates"][candidate_index])
        return {
            "document_sha256": report["document_sha256"],
            "evidence_token": candidate.pop("evidence_token"),
            "candidate": candidate,
            "decision": "verified",
            "document_name": "synthetic.pdf",
            "case_reference": "DEMO / 2026",
            "reviewer": "Test reviewer",
            "wing": "Legal Cell",
            "officer": "Test officer",
            "verified_direction": candidate["direction"],
            "deadline_basis": "Receipt date to be confirmed",
        }

    def save(self, path, payload):
        return self.request(path, json.dumps(payload).encode("utf-8"))

    def test_homepage_and_sample_load(self):
        with urllib.request.urlopen(self.base_url) as response:
            self.assertIn(b"Court order review", response.read())
        with urllib.request.urlopen(self.base_url + "/sample.pdf") as response:
            self.assertEqual("application/pdf", response.headers.get_content_type())
            self.assertEqual(4, len(extract_order(response.read())["candidates"]))

    def test_adoption_evidence_persists_in_register_and_case_report(self):
        pdf = make_pdf(
            ["ORDER", '"The Bangalore Development Authority shall consider the application within two months."'],
            ["The petition stands disposed on the same terms."],
        )
        payload = self.direction_payload(pdf=pdf)
        status, saved = self.save("/api/register", payload)
        self.assertEqual(201, status)
        record_id = saved["id"]
        _, record = self.request(f"/api/register/{record_id}")
        self.assertEqual([1], [item["page"] for item in record["evidence"]["sources"]])
        self.assertEqual([2], [item["page"] for item in record["evidence"]["adoption_sources"]])
        with urllib.request.urlopen(f"{self.base_url}/register/{record_id}/report") as response:
            report = response.read().decode("utf-8")
        self.assertIn("Possible adoption wording · Page 2", report)

    def test_posts_pdf_and_rejects_cross_origin(self):
        url = self.base_url + "/api/extract"
        request = urllib.request.Request(url, data=sample_pdf(), headers={"Content-Type": "application/pdf"})
        with urllib.request.urlopen(request) as response:
            self.assertEqual(4, len(json.load(response)["candidates"]))
        request.add_header("Origin", "https://example.invalid")
        with self.assertRaises(urllib.error.HTTPError) as failure:
            urllib.request.urlopen(request)
        self.assertEqual(403, failure.exception.code)
        failure.exception.close()

    def test_openai_requires_per_order_opt_in(self):
        base_headers = {"Content-Type": "application/pdf", "Origin": self.base_url}
        model = Mock(name="openai_fixture", return_value=[])
        model.name = "openai-fixture"
        with patch.object(self.server, "model", model):
            for enabled in (False, True):
                headers = dict(base_headers)
                if enabled:
                    headers["X-BDA-Use-OpenAI"] = "yes"
                request = urllib.request.Request(self.base_url + "/api/extract", data=sample_pdf(), headers=headers)
                with urllib.request.urlopen(request, timeout=5) as response:
                    result = json.load(response)
                self.assertEqual("completed" if enabled else "disabled", result["ai_extraction"]["status"])
                self.assertEqual(4, len(result["candidates"]))
                self.assertEqual(int(enabled), model.call_count)

    def test_case_comparison_restricts_inputs_and_leaves_links_for_review(self):
        case = {
            "decision": "verified", "document_name": "synthetic-public-order.pdf", "reviewer": "Test reviewer",
            "wing": "Legal Cell", "officer": "Test officer", "deadline_basis": "Synthetic test",
            "review_note": "Internal memo excluded from OpenAI input",
        }
        references = ("WP 321/2026", "CCC 24/2026", "WP 999/2026")
        excerpts = (
            "The BDA shall consider the representation for Site 45 in Raman Layout.",
            "The petition concerns the earlier direction about Site 45 in Raman Layout.",
            "The BDA shall consider the representation for Site 91 in a different layout.",
        )
        records = []
        for page, (reference, excerpt) in enumerate(zip(references, excerpts), start=1):
            candidate = {"sources": [{"page": page, "excerpt": excerpt, "method": "text"}]}
            payload = dict(case, case_reference=reference, verified_direction=excerpt)
            records.append(self.server.register.add(payload, f"comparison-digest-{page}", candidate)[0])
        source, related, other = records
        same_case = self.server.register.add(
            dict(case, case_reference="wp 321 / 2026", verified_direction=excerpts[0]), "comparison-sibling",
            {"sources": [{"page": 1, "excerpt": excerpts[0], "method": "text"}]},
        )[0]
        response = {
            "target_id": related, "reason": "property",
            "source_page": 1, "source_quote": "Site 45 in Raman Layout",
            "target_page": 2, "target_quote": "Site 45 in Raman Layout",
        }
        model = Mock(name="openai_fixture")
        model.name = "openai-fixture"
        model.response_json.return_value = {"matches": [
            dict(response, target_id=other, target_page=3), dict(response, target_page=3), response,
        ]}
        path = f"/api/register/{source}/case-comparison"
        with patch.object(self.server, "model", model):
            for payload in (
                {"direction_ids": [related], "confirmed_public_or_synthetic": False},
                {"direction_ids": [same_case], "confirmed_public_or_synthetic": True},
                {"direction_ids": [related, related], "confirmed_public_or_synthetic": True},
            ):
                with self.assertRaises(urllib.error.HTTPError) as denied:
                    self.save(path, payload)
                self.assertEqual(422, denied.exception.code)
                denied.exception.close()
            model.response_json.assert_not_called()
            code, result = self.save(path, {"direction_ids": [related], "confirmed_public_or_synthetic": True})
        self.assertEqual(200, code)
        suggestion, = result["suggestions"]
        self.assertEqual(("CCC 24/2026", "Shared property or layout"), (suggestion["case_reference"], suggestion["reason"]))
        self.assertEqual({"page": 2, "quote": "Site 45 in Raman Layout", "method": "text"}, suggestion["target_excerpt"])
        request_text = model.response_json.call_args.args[1]
        self.assertEqual([related], [item["id"] for item in json.loads(request_text)["targets"]])
        self.assertNotIn("Internal memo", request_text)
        self.assertNotIn("Test officer", request_text)
        self.assertEqual([], self.server.register.get(source)["case_links"])

    def test_study_compares_local_server_and_text_only_reports(self):
        pdf = make_pdf(["ORDER", "The challenged allotment letter is quashed."])
        labels = {"expect_no_current_deadlines": True, "checks": [{
            "label": "Quashing", "page": 1, "method": "text", "actor": None,
            "direction": "is quashed", "deadline": None,
        }]}
        model = Mock(return_value=[])
        model.name = "openai-fixture"
        with patch.object(self.server, "model", model):
            result = evaluate("synthetic-quashing.pdf", pdf, labels, server_port=self.server.server_port)
        self.assertEqual("completed", result["ai_extraction"]["status"])
        self.assertTrue(all(check["passed"] for check in result["checks"]))
        self.assertTrue(all(check["passed"] for check in result["text_only_checks"]))
        self.assertEqual([], result["model_candidates"])
        model.assert_called_once()

    def test_pair_study_requests_and_scores_the_labelled_page_image(self):
        fixture = json.loads((ROOT / "fixtures" / "validation-labels.json").read_text(encoding="utf-8"))["paired_kannada"]
        pdf = make_pdf(*(["Synthetic page with selectable placeholder text."] for _ in range(5)))
        wording = "ಸೆಕ್ಷನ್ 420ರ ಅಡಿಯಲ್ಲಿನ ಮೊಕದ್ದಮೆಯನ್ನು ರದ್ದುಪಡಿಸಲಾಗಿದೆ."
        model = Mock(return_value=[{"page": 5, "passage": 1, "excerpt": "", "context": "operative", "actor": None}])
        model.name = "openai-fixture"
        model.transcribe.return_value = [{"page": 5, "text": wording}]
        with patch.object(self.server, "model", model):
            result = evaluate("synthetic-pair.pdf", pdf, fixture, server_port=self.server.server_port)
        self.assertEqual({5}, set(model.transcribe.call_args.args[0]))
        self.assertEqual([5], result["openai_transcribed_pages"])
        self.assertTrue(all(check["passed"] for check in result["checks"]))
        self.assertEqual([False, True, True], [check["passed"] for check in result["text_only_checks"]])
        self.assertEqual(5, result["model_candidates"][0]["page"])

    def test_priority_review_uses_only_verified_factors_and_preserves_register(self):
        _, saved = self.save("/api/register", dict(
            self.direction_payload(), case_reference="SYNTHETIC PRIORITY CASE", verified_due_date="2020-01-01",
            review_note="Private test memo",
        ))
        record_path = f"/api/register/{saved['id']}"
        path = record_path + "/priority-review"
        consent = {"confirmed_public_or_synthetic": True}
        model = Mock()
        model.response_json.return_value = {"focus": "contempt_link"}
        with patch.object(self.server, "model", model):
            with self.assertRaises(urllib.error.HTTPError) as denied:
                self.save(path, {})
            self.assertEqual(422, denied.exception.code)
            denied.exception.close()
            _, single = self.save(path, consent)
            self.assertEqual(("register", "overdue"), (single["status"], single["focus"]))
            model.response_json.assert_not_called()

            self.save(record_path + "/case-links", {
                "action": "verify", "kind": "contempt", "related_case_reference": "SYNTHETIC CCC 34",
                "evidence_reference": "Synthetic docket note", "actor": "Test reviewer",
            })
            _, before = self.request(record_path)
            _, explanation = self.save(path, consent)
            self.assertEqual(("openai", "contempt_link"), (explanation["status"], explanation["focus"]))
            supplied = json.loads(model.response_json.call_args.args[1])
            self.assertEqual({"overdue", "contempt_link"}, supplied.keys())
            for word in ("SYNTHETIC", "2020-01-01", "Private test memo"):
                self.assertNotIn(word, json.dumps(supplied))
            self.assertEqual(before, self.request(record_path)[1])

            model.response_json.return_value = {"focus": "invented_fact"}
            _, fallback = self.save(path, consent)
            self.assertEqual(("unavailable", None), (fallback["status"], fallback["focus"]))
            self.assertEqual(explanation["basis"], fallback["basis"])
            self.assertEqual(before, self.request(record_path)[1])
            link_id = before["case_links"][0]["id"]
            self.save(record_path + "/case-links", {
                "action": "withdraw", "link_id": link_id, "reason": "Synthetic correction", "actor": "Test reviewer",
            })
            model.response_json.reset_mock()
            _, single = self.save(path, consent)
            self.assertEqual(["overdue"], [item["key"] for item in single["basis"]])
            model.response_json.assert_not_called()

    def test_openai_can_transcribe_one_page_with_garbled_selectable_text(self):
        pdf = make_pdf(
            ["ORDER", "The BDA shall file a status report within three days."],
            ["Garbled selectable text with broken words and missing characters."],
        )
        model = Mock(name="openai_fixture", return_value=[])
        model.name = "openai-fixture"
        model.transcribe.return_value = [{"page": 2, "text": "The BDA shall file a compliance report within four weeks."}]
        url = self.base_url + "/api/extract"
        headers = {"Content-Type": "application/pdf", "Origin": self.base_url, "X-BDA-Scan-Page": "2"}
        opt_in = {**headers, "X-BDA-Use-OpenAI": "yes"}
        with patch.object(self.server, "model", model):
            for attempt, message in (
                (headers, "Enable OpenAI"),
                ({**opt_in, "X-BDA-Scan-Page": "3"}, "Choose a page number from 1 to 2"),
            ):
                request = urllib.request.Request(url, data=pdf, headers=attempt)
                with self.assertRaises(urllib.error.HTTPError) as rejection:
                    urllib.request.urlopen(request, timeout=5)
                with rejection.exception as response:
                    self.assertEqual(422, response.code)
                    self.assertIn(message, json.load(response)["error"])
            self.assertEqual([], model.mock_calls)

            request = urllib.request.Request(url, data=pdf, headers=opt_in)
            with urllib.request.urlopen(request, timeout=5) as response:
                report = json.load(response)
        self.assertEqual([2], report["openai_transcribed_pages"])
        self.assertEqual({2}, set(model.transcribe.call_args.args[0]))
        sources = [entry["sources"][0] for entry in report["candidates"]]
        self.assertEqual([(1, "text"), (2, "openai_ocr")], [(source["page"], source["method"]) for source in sources])

    def test_openai_scan_requires_verification_before_registration(self):
        scanned_pdf = (ROOT / "fixtures" / "ocr-bilingual.pdf").read_bytes()
        english = "The Bangalore Development Authority shall consider the application within six weeks from receipt of a certified copy."
        kannada = "ಬೆಂಗಳೂರು ಅಭಿವೃದ್ಧಿ ಪ್ರಾಧಿಕಾರವು ಆದೇಶದ ಪ್ರತಿ ಸ್ವೀಕರಿಸಿದ ದಿನದಿಂದ ನಾಲ್ಕು ವಾರಗಳ ಒಳಗೆ ಅರ್ಜಿಯನ್ನು ಪರಿಗಣಿಸಬೇಕು."
        model = Mock(name="openai_fixture", return_value=[])
        model.name = "openai-fixture"
        model.transcribe.return_value = [{"page": 1, "text": english}, {"page": 2, "text": kannada}]
        headers = {"Content-Type": "application/pdf", "Origin": self.base_url}
        with patch.object(self.server, "model", model):
            url = self.base_url + "/api/extract"
            request = urllib.request.Request(url, data=scanned_pdf, headers=headers)
            with urllib.request.urlopen(request, timeout=5) as response:
                baseline = json.load(response)
            self.assertEqual([], baseline["openai_transcribed_pages"])
            model.transcribe.assert_not_called()
            headers["X-BDA-Use-OpenAI"] = "yes"
            request = urllib.request.Request(url, data=scanned_pdf, headers=headers)
            with urllib.request.urlopen(request, timeout=5) as response:
                report = json.load(response)
        self.assertEqual([], report["ocr_pages"])
        self.assertEqual([1, 2], report["openai_transcribed_pages"])
        self.assertEqual([], report["ocr_pages"])
        images = model.transcribe.call_args.args[0]
        self.assertEqual({1, 2}, set(images))
        self.assertTrue(all(image.startswith("data:image/png;base64,") for image in images.values()))
        self.assertEqual({1, 2}, {source["page"] for item in report["candidates"] for source in item["sources"]})
        candidate = report["candidates"][0]
        payload = {
            "document_sha256": report["document_sha256"],
            "evidence_token": candidate.pop("evidence_token"), "candidate": candidate,
            "decision": "verified", "document_name": "ocr-bilingual.pdf", "case_reference": "SYNTHETIC SCAN",
            "reviewer": "Test reviewer", "wing": "Legal Cell", "officer": "Test officer",
            "verified_direction": candidate["direction"], "deadline_basis": "Synthetic receipt date to be verified",
        }
        with self.assertRaises(urllib.error.HTTPError) as rejection:
            self.save("/api/register", payload)
        self.assertEqual(422, rejection.exception.code)
        self.assertIn("original scanned pages", rejection.exception.read().decode("utf-8"))
        code, saved = self.save("/api/register", dict(payload, verified_scan=True))
        self.assertEqual(201, code)
        _, record = self.request(f"/api/register/{saved['id']}")
        self.assertTrue(record["evidence"]["original_scan_checked"])
        self.assertEqual("openai-fixture", record["evidence"]["sources"][0]["transcription_model"])

    def test_register_requires_verified_direction_assignee_and_original_evidence(self):
        payload = self.direction_payload(2)
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.save("/api/register", dict(payload, decision="pending"))
        self.assertEqual(422, error.exception.code)
        error.exception.close()
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.save("/api/register", dict(payload, officer=""))
        self.assertEqual(422, error.exception.code)
        error.exception.close()
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.save("/api/register", dict(payload, verified_due_date="2026-02-30"))
        self.assertEqual(422, error.exception.code)
        error.exception.close()
        payload["candidate"]["sources"][0]["page"] = 99
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.save("/api/register", payload)
        self.assertEqual(409, error.exception.code)
        error.exception.close()

    def test_registered_direction_persists_and_lifecycle_preserves_audit(self):
        payload = self.direction_payload()
        status, saved = self.save("/api/register", payload)
        self.assertEqual(201, status)
        record_id = saved["id"]
        path = f"/api/register/{record_id}"
        duplicate_status, duplicate = self.save("/api/register", payload)
        self.assertEqual((200, {"id": record_id, "created": False}), (duplicate_status, duplicate))
        _, record = self.request(path)
        self.assertEqual("unconfirmed", record["due_state"])
        self.assertEqual(1, record["evidence"]["sources"][0]["page"])
        self.assertEqual(1, len(record["events"]))

        event = {"version": 1, "actor": "Test reviewer", "note": "Test assignment change"}
        _, updated = self.save(path + "/events", dict(event, action="assign", wing="Land Acquisition", officer="Second officer"))
        self.assertEqual("Second officer", updated["officer"])
        self.assertEqual({"before": "Test officer", "after": "Second officer"}, updated["events"][-1]["changes"]["officer"])
        with self.assertRaises(urllib.error.HTTPError) as stale:
            self.save(path + "/events", dict(event, action="progress"))
        self.assertEqual(409, stale.exception.code)
        stale.exception.close()

        _, updated = self.save(path + "/events", dict(event, action="deadline", version=2,
            verified_due_date="2026-12-25", deadline_basis="Verified receipt date in synthetic fixture"))
        self.assertEqual("2026-12-25", updated["due_date"])
        with self.assertRaises(urllib.error.HTTPError) as missing_evidence:
            self.save(path + "/events", dict(event, action="complete", version=3))
        self.assertEqual(422, missing_evidence.exception.code)
        missing_evidence.exception.close()
        self.save(path + "/events", dict(event, action="complete", version=3, evidence_reference="DEMO-MEMO-001"))
        stored = Register(self.db_path).get(record_id)
        self.assertEqual("closed", stored["due_state"])
        self.assertEqual("completed", stored["status"])
        self.assertEqual(["registered", "assign", "deadline", "complete"], [item["action"] for item in stored["events"]])
        self.assertEqual("DEMO-MEMO-001", stored["events"][-1]["evidence_reference"])
        url = self.base_url + f"/register/{record_id}/report"
        with urllib.request.urlopen(url, timeout=5) as response:
            report = response.read().decode("utf-8")
            self.assertEqual("no-store", response.headers["Cache-Control"])
        for line in ("Case compliance report", "DEMO-MEMO-001", "2026-12-25", "Second officer", "Order SHA-256"):
            self.assertIn(line, report)
        _, register = self.request("/api/register")
        closed = next(item for item in register["directions"] if item["id"] == record_id)
        self.assertEqual("closed", closed["due_state"])

    def test_due_state_uses_date_boundary_and_no_unverified_date(self):
        as_of = date(2026, 12, 10)
        self.assertEqual("overdue", due_state("2026-12-09", "open", as_of))
        self.assertEqual("due_today", due_state("2026-12-10", "open", as_of))
        self.assertEqual("due_soon", due_state("2026-12-17", "in_progress", as_of))
        self.assertEqual("scheduled", due_state("2026-12-18", "open", as_of))
        self.assertEqual("unconfirmed", due_state(None, "open", as_of))
        self.assertEqual("closed", due_state("2026-12-09", "superseded", as_of))

    def test_deadline_projection_stays_read_only_until_verified_and_keeps_evidence(self):
        payload = self.direction_payload(2)
        inputs = {"deadline_index": 0, "trigger_date": "2026-12-01"}
        before = self.request("/api/register")[1]
        status, projection = self.save("/api/deadlines/preview", dict(payload, **inputs))
        self.assertEqual(200, status)
        self.assertEqual("2026-12-11", projection["projected_due_date"])
        self.assertEqual(before, self.request("/api/register")[1])
        with self.assertRaises(urllib.error.HTTPError) as mismatch:
            self.save("/api/register", dict(payload, verified_due_date="2026-12-10", deadline_projection=inputs))
        self.assertEqual(422, mismatch.exception.code)
        mismatch.exception.close()

        status, saved = self.save("/api/register", dict(payload, verified_due_date="2026-12-11", deadline_projection=inputs))
        self.assertEqual(201, status)
        path = f"/api/register/{saved['id']}"
        _, record = self.request(path)
        self.assertEqual(projection, record["deadline_calculation"])
        self.assertEqual(projection, record["events"][0]["changes"]["deadline_calculation"]["after"])
        _, renewed = self.save(path + "/deadline-preview", dict(inputs, trigger_date="2026-12-03"))
        self.assertEqual("2026-12-13", renewed["projected_due_date"])
        self.assertEqual("2026-12-11", self.request(path)[1]["due_date"])
        _, manual = self.save(path + "/events", {
            "action": "deadline", "actor": "Test reviewer", "note": "Checked the synthetic court calendar",
            "version": 1, "verified_due_date": "2026-12-14", "deadline_basis": "Manual date after checking the order",
        })
        self.assertIsNone(manual["deadline_calculation"])
        self.assertEqual({"before": projection, "after": None}, manual["events"][-1]["changes"]["deadline_calculation"])

    def test_legal_review_date_and_decision_have_an_independent_audit_history(self):
        _, saved = self.save("/api/register", dict(
            self.direction_payload(), case_reference="SYNTHETIC LEGAL REVIEW", verified_due_date="2026-12-22",
        ))
        record_id = saved["id"]
        path = f"/api/register/{record_id}"
        pending = {
            "action": "legal_review", "version": 1, "actor": "Test reviewer",
            "legal_review_choice": "pending", "legal_review_by": "2026-12-14",
            "note": "Review the response options", "evidence_reference": "Synthetic legal memo",
        }
        with self.assertRaises(urllib.error.HTTPError) as missing_reference:
            self.save(path + "/events", dict(pending, evidence_reference=""))
        self.assertEqual(422, missing_reference.exception.code)
        missing_reference.exception.close()
        _, flagged = self.save(path + "/events", pending)
        self.assertEqual("2026-12-22", flagged["due_date"])
        self.assertEqual("2026-12-14", flagged["legal_review"]["review_by"])
        self.assertEqual(1, flagged["alert_cycle"])
        queued = next(item for item in self.server.register.list(today=date(2026, 12, 14), include_legal_review=True)
                      if item["id"] == record_id)
        self.assertEqual(("scheduled", "due_today"), (queued["due_state"], queued["legal_review"]["due_state"]))
        with self.assertRaises(urllib.error.HTTPError) as stale:
            self.save(path + "/events", dict(pending, legal_review_choice="appeal"))
        self.assertEqual(409, stale.exception.code)
        stale.exception.close()
        _, decided = self.save(path + "/events", dict(
            pending, version=flagged["version"], legal_review_choice="extension",
            evidence_reference="Synthetic extension decision",
        ))
        self.assertEqual("2026-12-22", decided["due_date"])
        self.assertEqual("open", decided["status"])
        change = decided["events"][-1]["changes"]["legal_review"]
        self.assertEqual(("pending", "extension"), (change["before"]["choice"], change["after"]["choice"]))
        with urllib.request.urlopen(f"{self.base_url}/register/{record_id}/report") as response:
            report = response.read().decode("utf-8")
        self.assertIn("Seek an extension", report)
        self.assertIn("Synthetic extension decision", report)
        self.assertIn("2026-12-22", report)

    def test_recurring_layouts_use_distinct_cases_in_the_visible_wing(self):
        pdf = make_pdf([
            "SYNTHETIC LAYOUT ANALYTICS FIXTURE", "ORDER",
            "The BDA shall file the north parcel record.",
            "The BDA shall inspect the north boundary.",
            "The BDA shall file the second layout record.",
            "The BDA shall record its decision on the remaining parcel.",
        ])
        directions = (
            ("SYNTHETIC WP 801/2026", "North Test Layout", "Test Planning", "2026-12-09"),
            ("synthetic wp 801 / 2026", " north  test layout ", "Test Planning", "2026-12-09"),
            ("SYNTHETIC WP 802/2026", "North test layout", "Test Works", "2026-12-20"),
            ("SYNTHETIC WP 803/2026", "", "Test Planning", "2026-12-09"),
        )
        records = []
        for index, (reference, layout, wing, due) in enumerate(directions):
            payload = dict(self.direction_payload(index, pdf=pdf), case_reference=reference, layout_name=layout, wing=wing,
                           verified_due_date=due, property_reference="North Test Layout")
            _, saved = self.save("/api/register", payload)
            records.append(saved["id"])
        self.save(f"/api/register/{records[0]}/case-links", {
            "action": "verify", "kind": "contempt", "actor": "Test reviewer",
            "related_case_reference": "SYNTHETIC CCC 804/2026", "evidence_reference": "Synthetic docket note",
        })
        register = self.server.register
        today = date(2026, 12, 10)
        summary = dashboard(register, {"role": "commissioner"}, {}, today=today)
        self.assertEqual([{"name": "North Test Layout", "cases": 2, "overdue_cases": 1, "contempt_cases": 1}],
                         summary["recurring_layouts"])
        self.assertIsNone(summary["entries"])
        scoped = dashboard(register, {"role": "wing_head", "wing": "Test Planning"}, {}, today=today)
        self.assertEqual([], scoped["recurring_layouts"])
        _, live = self.request("/api/oversight")
        self.assertEqual(2, next(item for item in live["recurring_layouts"] if item["name"] == "North Test Layout")["cases"])

        classify = {"action": "classify", "version": 1, "actor": "Test reviewer",
                    "note": "Synthetic layout review", "direction_type": "report"}
        path = f"/api/register/{records[2]}/events"
        _, older_client = self.save(path, classify)
        self.assertEqual("North test layout", older_client["layout_name"])
        _, cleared = self.save(path, dict(classify, version=older_client["version"], layout_name=""))
        self.assertIsNone(cleared["layout_name"])
        self.assertEqual({"before": "North test layout", "after": None}, cleared["events"][-1]["changes"]["layout_name"])
        self.assertEqual([], dashboard(register, {"role": "commissioner"}, {}, today=today)["recurring_layouts"])


if __name__ == "__main__":
    if sys.argv[1:] == ["--write-sample"]:
        fixture = ROOT / "fixtures" / "sample-order.pdf"
        fixture.parent.mkdir(exist_ok=True)
        fixture.write_bytes(sample_pdf())
    else:
        unittest.main()
