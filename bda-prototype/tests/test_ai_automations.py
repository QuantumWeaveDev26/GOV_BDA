import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ai_extraction import ModelError
from executive_brief import contempt_risk, generate_executive_brief
from extraction import extract_order
from intake_triage import extract_case_metadata, suggest_routing
from oversight import dashboard
from pilot_access import PilotAccounts, PilotSessions
from register import Register
from server import ReviewServer


class FakeBriefModel:
    name = "synthetic-brief-model"

    def __init__(self, reply=None):
        self.reply = reply
        self.calls = []

    def response_json(self, instructions, input_content, name, schema, limit):
        self.calls.append((instructions, json.loads(input_content), name))
        if self.reply is None:
            raise ModelError("Synthetic outage")
        return self.reply


class AIAutomationTests(unittest.TestCase):
    def test_case_metadata_extracts_case_numbers_citations_and_property_refs(self):
        pages = [
            {
                "page": 1,
                "method": "text",
                "text": (
                    "NC: 2025:KHC:13300 IN THE HIGH COURT OF KARNATAKA AT BENGALURU "
                    "DATED THIS THE 28th DAY OF March, 2025 WRIT PETITION NO. 2520 OF 2025 "
                    "concerning Sy. No. 45/2 and Site No. 124 in Arkavathy Layout."
                ),
            },
            {
                "page": 2,
                "method": "openai_ocr",
                "text": "Additional reference to Banashankari 6th Stage and ಸರ್ವೆ ನಂ. 88/1.",
            },
        ]
        meta = extract_case_metadata(pages)
        self.assertEqual("WRIT PETITION NO. 2520 OF 2025", meta["primary_case_reference"])
        self.assertEqual("Arkavathy Layout", meta["primary_layout_name"])
        self.assertIn("Sy. No. 45/2", meta["primary_property_reference"])
        self.assertIn("Site No. 124", meta["primary_property_reference"])
        self.assertEqual("2025:KHC:13300", meta["neutral_citations"][0]["value"])
        self.assertEqual(1, meta["neutral_citations"][0]["page"])
        self.assertEqual(2, len(meta["survey_numbers"]))
        self.assertEqual(2, meta["survey_numbers"][1]["page"])
        self.assertTrue(meta["requires_reviewer_confirmation"])

    def test_suggest_routing_maps_bda_wings_and_types_with_evidence(self):
        cases = (
            (
                {"direction": "The Additional Land Acquisition Officer, BDA shall consider the representation within two months.", "bda_mentioned": True},
                "Land Acquisition", "representation",
            ),
            (
                {"direction": "BDA shall allot an alternative site and execute the sale deed for Site No. 14.", "bda_mentioned": True},
                "Estate / Allotment", "land_property",
            ),
            (
                {"direction": "The BDA shall re-determine compensation and pay the amount within eight weeks.", "bda_mentioned": True},
                "Finance", "payment",
            ),
            (
                {"direction": "Town Planning wing shall issue the sanctioned layout plan within four weeks.", "bda_mentioned": True},
                "Town Planning", "documents",
            ),
            (
                {"direction": "The criminal proceedings under Section 420 of IPC is hereby quashed.", "bda_mentioned": False},
                "Legal Cell", "other",
            ),
        )
        for candidate, expected_wing, expected_type in cases:
            with self.subTest(expected_wing=expected_wing, expected_type=expected_type):
                routing = suggest_routing(candidate)
                self.assertEqual(expected_wing, routing["suggested_wing"])
                self.assertEqual(expected_type, routing["suggested_direction_type"])
                self.assertTrue(routing["wing_evidence"])
                self.assertTrue(routing["requires_reviewer_confirmation"])

    def test_contempt_risk_scores_transparently_from_verified_signals(self):
        today = date(2026, 12, 11)
        critical = contempt_risk({
            "due_state": "overdue",
            "due_date": "2026-11-01",
            "linked_contempt": 1,
            "legal_review": {"choice": "pending"},
            "case_age_days": 120,
        }, today)
        self.assertEqual("critical", critical["risk_level"])
        self.assertEqual(100, critical["risk_score"])
        self.assertGreaterEqual(len(critical["risk_factors"]), 4)

        high = contempt_risk({"due_state": "overdue", "due_date": "2026-12-05", "linked_contempt": 0}, today)
        self.assertEqual("high", high["risk_level"])
        self.assertEqual(45, high["risk_score"])

        medium = contempt_risk({"due_state": "due_soon", "due_date": "2026-12-15", "linked_contempt": 0}, today)
        self.assertEqual("medium", medium["risk_level"])
        self.assertEqual(20, medium["risk_score"])

        closed = contempt_risk({"due_state": "closed", "due_date": "2026-11-01", "linked_contempt": 1}, today)
        self.assertEqual(("closed", 0, []), (closed["risk_level"], closed["risk_score"], closed["risk_factors"]))

    def test_executive_brief_supports_bilingual_deterministic_openai_and_fallback(self):
        summary = {
            "as_of": "2026-12-11",
            "scope": "Commissioner overview",
            "totals": {"total": 3, "open": 2, "overdue": 1, "high_risk": 1, "due_today": 0, "due_soon": 1, "unconfirmed": 0, "scheduled": 0, "closed": 1, "linked_contempt": 1},
            "by_wing": [{"group": "Land Acquisition", "total": 2, "overdue": 1, "open": 2, "linked_contempt": 1}],
            "by_risk": [{"group": "critical", "total": 1, "overdue": 1, "open": 1, "linked_contempt": 1}],
            "by_type": [{"group": "representation", "total": 2, "overdue": 1}],
            "recurring_layouts": [{"name": "Arkavathy Layout", "cases": 2, "overdue_cases": 1, "contempt_cases": 1}],
        }
        en = generate_executive_brief(summary, language="en")
        self.assertEqual("deterministic", en["mode"])
        self.assertIn("2 open directions", en["headline"])
        self.assertIn("not legal advice", en["disclaimer"])

        kn = generate_executive_brief(summary, language="kn")
        self.assertEqual("deterministic", kn["mode"])
        self.assertEqual("kn", kn["language"])
        self.assertIn("ಬಾಕಿ ನಿರ್ದೇಶನಗಳು", kn["headline"])

        model = FakeBriefModel({
            "headline": "Land Acquisition holds 1 overdue contempt-linked direction in Arkavathy Layout.",
            "key_risks": ["1 overdue direction with active contempt link."],
            "recommended_checks": ["Review Land Acquisition compliance evidence today."],
        })
        ai_brief = generate_executive_brief(summary, model=model, language="en")
        self.assertEqual("openai", ai_brief["mode"])
        self.assertEqual("synthetic-brief-model", ai_brief["model"])
        self.assertEqual("bda_executive_compliance_brief", model.calls[0][2])

        fallback = generate_executive_brief(summary, model=FakeBriefModel(None), language="en")
        self.assertEqual("deterministic", fallback["mode"])
        self.assertIn("OpenAI brief unavailable", fallback["warning"])

    def test_sample_order_extract_and_oversight_brief_endpoint(self):
        sample_pdf = (ROOT / "fixtures" / "sample-order.pdf").read_bytes()
        extracted = extract_order(sample_pdf)
        self.assertIn("case_metadata", extracted)
        self.assertTrue(extracted["candidates"])
        self.assertIn("routing_suggestion", extracted["candidates"][0])

        with tempfile.TemporaryDirectory() as folder:
            db_path = Path(folder) / "demo.sqlite3"
            register = Register(db_path)
            model = FakeBriefModel({
                "headline": "Synthetic register headline",
                "key_risks": ["Zero overdue items in empty demo register."],
                "recommended_checks": ["Register verified directions to monitor deadlines."],
            })
            server = ReviewServer(("127.0.0.1", 0), register, model=model)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                origin = f"http://127.0.0.1:{server.server_port}"
                req = urllib.request.Request(
                    f"{origin}/api/oversight/brief",
                    data=json.dumps({"language": "kn", "use_openai": False}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "Origin": origin},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    payload = json.load(resp)
                self.assertEqual("deterministic", payload["mode"])
                self.assertEqual("kn", payload["language"])

                # Missing confirmation must be rejected when use_openai=True.
                bad_req = urllib.request.Request(
                    f"{origin}/api/oversight/brief",
                    data=json.dumps({"language": "en", "use_openai": True}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "Origin": origin},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as err:
                    urllib.request.urlopen(bad_req, timeout=5)
                self.assertEqual(422, err.exception.code)
                err.exception.close()

                # Confirmed public/synthetic OpenAI brief succeeds.
                ai_req = urllib.request.Request(
                    f"{origin}/api/oversight/brief",
                    data=json.dumps({
                        "language": "en",
                        "use_openai": True,
                        "confirmed_public_or_synthetic": True,
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json", "Origin": origin},
                    method="POST",
                )
                with urllib.request.urlopen(ai_req, timeout=5) as resp:
                    ai_payload = json.load(resp)
                self.assertEqual("openai", ai_payload["mode"])
                self.assertEqual("Synthetic register headline", ai_payload["headline"])
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
