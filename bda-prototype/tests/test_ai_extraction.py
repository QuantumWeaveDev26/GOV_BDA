import json
from io import BytesIO
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai_extraction import ModelError, OpenAIModel, request_failure
from extraction import model_candidates


class FixtureModel:
    name = "synthetic-fixture"

    def __init__(self, suggestions=None):
        self.suggestions = suggestions

    def __call__(self, pages):
        if self.suggestions is None:
            raise ModelError()
        return self.suggestions


class ModelEvidenceTests(unittest.TestCase):
    def test_only_verifiable_new_excerpts_are_admitted(self):
        prior = "The BDA shall file a status report by 20 December 2026."
        overlooked = "The representation is to be resolved by BDA within four weeks of receipt of this order."
        pages = [{"page": 1, "text": prior, "method": "text"}, {"page": 2, "text": overlooked, "method": "ocr"}]
        baseline = [{"sources": [{"page": 1, "excerpt": prior}]}]
        replies = [
            {"page": 1, "excerpt": prior, "actor": "BDA", "context": "operative"},
            {"page": 1, "excerpt": overlooked, "actor": "BDA", "context": "conditional"},
            {"page": 2, "excerpt": overlooked, "actor": "The Municipal Commissioner", "context": "conditional"},
            {"page": 2, "excerpt": overlooked, "actor": "BDA", "context": "conditional"},
        ]
        candidates, status, warnings = model_candidates(FixtureModel(replies), pages, baseline)
        self.assertEqual("completed", status)
        self.assertEqual(1, len(candidates))
        candidate = candidates[0]
        self.assertEqual({"page": 2, "excerpt": overlooked, "method": "ocr"}, candidate["sources"][0])
        self.assertIsNone(candidate["actor_mention"])
        self.assertTrue(candidate["conditional"])
        self.assertTrue(candidate["review_required"])
        self.assertEqual({"model": "synthetic-fixture", "context": "conditional"}, candidate["model_suggestion"])
        self.assertTrue(candidate["deadlines"])
        self.assertIn("Discarded 1 AI suggestion", warnings[0])

    def test_unavailable_model_leaves_the_order_reviewable(self):
        pages = [{"page": 1, "text": "The BDA shall issue a certified copy of the order.", "method": "text"}]
        candidates, status, warnings = model_candidates(FixtureModel(), pages, [])
        self.assertFalse(candidates)
        self.assertEqual("unavailable", status)
        self.assertIn("rule-based", warnings[0])
        with patch.dict("os.environ", {"OPENAI_API_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"):
                OpenAIModel()

    def test_numbered_transcript_passages_keep_exact_source_text(self):
        introduction = "This sentence is background to a synthetic judgment."
        ruling = "ಸೆಕ್ಷನ್ 420ರ ಅಡಿಯಲ್ಲಿನ ಮೊಕದ್ದಮೆಯನ್ನು ರದ್ದುಪಡಿಸಲಾಗಿದೆ."
        pages = [{"page": 5, "text": f"{introduction} {ruling}", "method": "openai_ocr"}]
        choices = [
            {"page": 5, "passage": 8, "excerpt": ruling, "actor": "", "context": "operative"},
            {"page": 5, "passage": 2, "excerpt": "The model paraphrased the ruling.",
             "actor": "BDA", "context": "operative"},
        ]
        model = MagicMock(return_value=choices)
        model.name = "synthetic-fixture"
        candidates, status, warnings = model_candidates(model, pages, [])
        self.assertEqual("completed", status)
        self.assertIn("Discarded 1 AI suggestion", warnings[0])
        model.assert_called_once_with([{"page": 5, "passages": [
            {"passage": 1, "text": introduction}, {"passage": 2, "text": ruling},
        ]}])
        candidate, = candidates
        self.assertEqual(ruling, candidate["direction"])
        self.assertEqual([{"page": 5, "excerpt": ruling, "method": "openai_ocr"}], candidate["sources"])
        self.assertIsNone(candidate["actor_mention"])
        self.assertEqual([], candidate["deadlines"])

    def test_rejects_a_paste_control_character_before_contacting_openai(self):
        with patch("ai_extraction.build_opener") as opener:
            for key in ("\x16", "synthetic key", "synthetic\u200bkey"):
                with patch.dict("os.environ", {"OPENAI_API_KEY": key}):
                    with self.assertRaisesRegex(ValueError, "space or control character"):
                        OpenAIModel()
        opener.assert_not_called()

    def test_http_error_shows_safe_diagnostics_without_provider_body(self):
        pages = [{"page": 1, "text": "The BDA shall issue a certified copy of the order.", "method": "text"}]
        with patch.dict("os.environ", {"OPENAI_API_KEY": "synthetic-test-key"}), patch("ai_extraction.build_opener") as opener:
            model = OpenAIModel()
            for http_status, error_code, parameter, expected in (
                (400, "invalid_json_schema", "text.format.schema", "structured output schema"),
                (400, "unsupported_parameter", "max_output_tokens", "request field max_output_tokens"),
                (400, None, "synthetic-test-key", "request format or model settings"),
                (401, "invalid_api_key", None, "rejected authentication"),
                (429, "insufficient_quota", None, "credit, usage or spending limit"),
                (429, "rate_limit_exceeded", None, "limited the request"),
            ):
                with self.subTest(status=http_status, code=error_code, parameter=parameter):
                    body = json.dumps({"error": {"code": error_code, "param": parameter,
                                                "message": "synthetic-test-key"}}).encode()
                    opener.return_value.open.side_effect = HTTPError("https://api.openai.com/v1/responses",
                                                                    http_status, "Error", {}, BytesIO(body))
                    candidates, status, warnings = model_candidates(model, pages, [])
                    self.assertEqual(([], "unavailable"), (candidates, status))
                    self.assertIn(expected, warnings[0])
                    self.assertIn(f"HTTP {http_status}", warnings[0])
                    self.assertNotIn("synthetic-test-key", warnings[0])

    def test_openai_request_uses_structured_responses_and_handles_refusal(self):
        directions = [{"page": 2, "excerpt": "Example extracted wording from the public source.",
                       "actor": "", "context": "uncertain"}]
        completed = {"status": "completed", "output": [
            {"type": "reasoning", "summary": []},
            {"type": "message", "content": [
                {"type": "output_text", "text": json.dumps({"directions": directions})},
            ]},
        ]}
        with patch.dict("os.environ", {"OPENAI_API_KEY": "synthetic-test-key"}), patch("ai_extraction.build_opener") as open_url:
            model = OpenAIModel()
            reader = MagicMock()
            open_url.return_value.open.return_value.__enter__.return_value = reader
            reader.read.return_value = json.dumps(completed).encode("utf-8")
            pages = [{"page": 2, "text": "Synthetic source wording"}]
            self.assertEqual(directions, model(pages))
            request = open_url.return_value.open.call_args.args[0]
            body = json.loads(request.data)
            self.assertEqual("https://api.openai.com/v1/responses", request.full_url)
            self.assertEqual("Bearer synthetic-test-key", request.get_header("Authorization"))
            self.assertFalse(body["store"])
            self.assertEqual(pages, json.loads(body["input"]))
            self.assertTrue(body["text"]["format"]["strict"])
            schema = body["text"]["format"]["schema"]
            directions_schema = schema["properties"]["directions"]
            self.assertNotIn("maxItems", directions_schema)
            self.assertIn("passage", directions_schema["items"]["required"])
            self.assertEqual({"type": "string"}, directions_schema["items"]["properties"]["excerpt"])
            completed["output"][1]["content"] = [{"type": "refusal", "refusal": "Fixture refusal"}]
            reader.read.return_value = json.dumps(completed).encode("utf-8")
            with self.assertRaises(ModelError):
                model(pages)

    def test_connection_check_redacts_keys_from_the_provider_diagnostic(self):
        body = json.dumps({"error": {"message": "Unsupported model.\nSynthetic-probe-key sk-proj-********test"}})
        with HTTPError("https://api.openai.com/v1/responses", 400, "Error", {}, BytesIO(body.encode())) as error:
            message = request_failure(error, probe_key="Synthetic-probe-key")
        self.assertEqual("OpenAI returned HTTP 400. Unsupported model. [redacted] [redacted]", message)

    def test_connection_check_uses_the_direction_schema_with_synthetic_text(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "synthetic-test-key"}):
            model = OpenAIModel()
        with patch.object(model, "response_json", return_value={"directions": []}) as response:
            model.check_connection()
        _, payload, name, schema, _ = response.call_args.args
        self.assertEqual("court_directions", name)
        self.assertEqual(["directions"], schema["required"])
        self.assertIn("Synthetic test order", json.loads(payload)[0]["text"])
        self.assertEqual({"probe": True}, response.call_args.kwargs)

    def test_scan_request_uses_numbered_images_with_transcription_schema(self):
        transcriptions = [{"page": 2, "text": "Synthetic text from page two."}]
        result = {"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": json.dumps({"pages": transcriptions})},
        ]}]}
        with patch.dict("os.environ", {"OPENAI_API_KEY": "synthetic-test-key"}), patch("ai_extraction.build_opener") as open_url:
            model = OpenAIModel()
            reader = open_url.return_value.open.return_value.__enter__.return_value
            reader.read.return_value = json.dumps(result).encode("utf-8")
            self.assertEqual(transcriptions, model.transcribe({2: "data:image/jpeg;base64,ZGVtbw=="}))
            body = json.loads(open_url.return_value.open.call_args.args[0].data)
            self.assertEqual("court_page_transcriptions", body["text"]["format"]["name"])
            pages_schema = body["text"]["format"]["schema"]["properties"]["pages"]
            self.assertNotIn("maxItems", pages_schema)
            self.assertEqual({"type": "string"}, pages_schema["items"]["properties"]["text"])
            label, image = body["input"][0]["content"]
            self.assertEqual({"type": "input_text", "text": "PDF page 2"}, label)
            self.assertEqual("input_image", image["type"])
            self.assertFalse(body["store"])

    def test_kannada_proofreading_resends_original_image_and_preserves_corrected_glyphs(self):
        original = "Section 420 ರದ್ದುಪಡಿಸಿತಲಾಗಿದೆ"
        corrected = "Section 420 ರದ್ದುಪಡಿಸಲಾಗಿದೆ"
        image = "data:image/png;base64,ZGVtbw=="
        with patch.dict("os.environ", {"OPENAI_API_KEY": "synthetic-test-key"}):
            model = OpenAIModel()
        with patch.object(model, "response_json", side_effect=[
            {"pages": [{"page": 5, "text": original}]},
            {"pages": [{"page": 5, "text": corrected}]},
        ]) as response:
            self.assertEqual([{"page": 5, "text": corrected}], model.transcribe({5: image}))
        _, second_input, schema_name, *_ = response.call_args.args
        self.assertEqual("court_page_proofreading", schema_name)
        draft, source = second_input[0]["content"]
        self.assertEqual({"page": 5, "draft": original}, json.loads(draft["text"]))
        self.assertEqual(image, source["image_url"])
