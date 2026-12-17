import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from register import Register, RegisterError


class CaseLinkTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "cases.sqlite3"
        self.register = Register(self.path)
        self.first = self.direction("WP 120/2026", "first")
        self.second = self.direction("wp  120 / 2026", "second")
        self.other = self.direction("WP 130/2026", "other")

    def direction(self, reference, digest):
        record_id, _ = self.register.add({
            "decision": "verified", "document_name": "synthetic.pdf", "case_reference": reference,
            "verified_direction": "Take synthetic action", "reviewer": "test-reviewer",
            "wing": "Test Legal", "officer": "officer-one", "deadline_basis": "No deadline in fixture",
        }, digest, {"sources": [{"page": 1, "excerpt": "Synthetic source"}]})
        return record_id

    def link(self, **fields):
        return {
            "action": "verify", "actor": "test-reviewer", "related_case_reference": "CCC 8/2026",
            "kind": "contempt", "evidence_reference": "Synthetic docket", **fields,
        }

    def test_link_is_shared_by_case_and_persists_with_withdrawal_audit(self):
        original = self.register.update_case_link(self.first, self.link())
        active, = original["case_links"]
        self.assertIsNone(active["target_direction_id"])
        self.assertEqual(original["version"], 1)
        target = self.direction("ccc 8 / 2026", "contempt")
        reopened_register = Register(self.path)
        shared, = reopened_register.get(self.second)["case_links"]
        self.assertEqual(active["id"], shared["id"])
        self.assertEqual(target, shared["target_direction_id"])
        self.assertEqual([], reopened_register.get(self.other)["case_links"])
        counts = {item["id"]: item["linked_contempt"] for item in reopened_register.list()}
        self.assertEqual({self.first: 1, self.second: 1, self.other: 0, target: 0}, counts)

        withdraw = {"action": "withdraw", "actor": "second-reviewer", "reason": "Docket number corrected",
                    "link_id": shared["id"]}
        with self.assertRaisesRegex(RegisterError, "Active case link not found"):
            reopened_register.update_case_link(self.other, withdraw)
        reopened_register.update_case_link(self.second, withdraw)
        former, = reopened_register.get(self.first)["case_links"]
        self.assertEqual("test-reviewer", former["verified_by"])
        self.assertEqual("second-reviewer", former["withdrawn_by"])
        self.assertEqual("Docket number corrected", former["withdrawal_reason"])
        self.assertTrue(former["withdrawn_at"])
        self.assertEqual(0, sum(item["linked_contempt"] for item in reopened_register.list()))
        reverified, retained = reopened_register.update_case_link(self.first, self.link(kind="pending"))["case_links"]
        self.assertEqual(("pending", former["id"]), (reverified["kind"], retained["id"]))

    def test_requires_evidence_and_rejects_self_links_and_active_duplicates(self):
        with self.assertRaisesRegex(RegisterError, "supporting reference"):
            self.register.update_case_link(self.first, self.link(evidence_reference=""))
        with self.assertRaisesRegex(RegisterError, "different from"):
            self.register.update_case_link(self.first, self.link(related_case_reference="wp 120 / 2026"))
        self.register.update_case_link(self.first, self.link())
        with self.assertRaises(RegisterError) as duplicate:
            self.register.update_case_link(self.second, self.link(related_case_reference="ccc   8 / 2026"))
        self.assertEqual(409, duplicate.exception.status)
        self.assertEqual(1, len(self.register.get(self.first)["case_links"]))
