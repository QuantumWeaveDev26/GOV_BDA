import http.cookiejar
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pilot_access import ACCOUNT_SCHEMA, LOGIN_LIMIT, LOGIN_WINDOW, SESSION_SECONDS, PilotAccounts, PilotSessions, password_digest
from register import IST, Register, RegisterError
from server import ReviewServer


# These accounts exist only in a temporary test database.
TEST_PASSWORD = "synthetic browser test password"


class PilotSessionTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows protected MFA key storage")
    def test_role_setup_is_resumable(self):
        import pyotp
        from pilot_access import setup_roles
        with tempfile.TemporaryDirectory() as directory:
            accounts = PilotAccounts(Path(directory) / "roles.db")
            keys = [pyotp.random_base32() for _ in range(4)]
            answers = [value for key in keys for value in (TEST_PASSWORD, TEST_PASSWORD, pyotp.TOTP(key).at(1800000000))]
            with patch("time.time", return_value=1800000000), patch("builtins.print"), \
                    patch("pyotp.random_base32", side_effect=keys), patch("getpass.getpass", side_effect=answers):
                setup_roles(accounts)
                setup_roles(accounts)
            self.assertEqual(["mock-engineering", "mock-land"], accounts.officers())
            self.assertEqual("commissioner", accounts.get("mock-commissioner")["role"])
            self.assertEqual("reviewer", accounts.get("mock-legal")["role"])

    @unittest.skipUnless(sys.platform == "win32", "Windows protected MFA key storage")
    def test_mfa_required_and_replay_rejected(self):
        import pyotp
        with tempfile.TemporaryDirectory() as directory:
            accounts = PilotAccounts(Path(directory) / "mfa.db")
            accounts.add("test-mfa", "reviewer", TEST_PASSWORD)
            sessions = PilotSessions(accounts, require_mfa=True)
            secret = pyotp.random_base32()
            with self.assertRaises(RegisterError):
                sessions.login("test-mfa", TEST_PASSWORD, None)
            with patch("time.time", return_value=1800000000):
                accounts.enroll("test-mfa", secret, pyotp.TOTP(secret).at(1800000000))
            with patch("time.time", return_value=1800000030):
                code = pyotp.TOTP(secret).at(1800000030)
                self.assertTrue(sessions.login("test-mfa", TEST_PASSWORD, None, code))
                with self.assertRaises(RegisterError):
                    sessions.login("test-mfa", TEST_PASSWORD, None, code)

    def test_rate_limit_and_absolute_session_expiry(self):
        accounts = Mock()
        accounts.authenticate.return_value = None
        accounts.get.return_value = {"username": "demo-reviewer", "role": "reviewer"}
        sessions = PilotSessions(accounts)
        with patch("pilot_access.monotonic", return_value=1000):
            for _ in range(LOGIN_LIMIT):
                with self.assertRaises(RegisterError) as rejected:
                    sessions.login("demo-reviewer", "incorrect", None)
                self.assertEqual(401, rejected.exception.status)
            with self.assertRaises(RegisterError) as throttled:
                sessions.login("demo-reviewer", "incorrect", None)
            self.assertEqual(429, throttled.exception.status)
            self.assertEqual(LOGIN_LIMIT, accounts.authenticate.call_count)
        accounts.authenticate.return_value = "demo-reviewer"
        login_at = 1000 + LOGIN_WINDOW
        with patch("pilot_access.monotonic", return_value=login_at):
            token = sessions.login("demo-reviewer", TEST_PASSWORD, None)
        with patch("pilot_access.monotonic", return_value=login_at + SESSION_SECONDS - 1):
            self.assertEqual("demo-reviewer", sessions.account(token)["username"])
        with patch("pilot_access.monotonic", return_value=login_at + SESSION_SECONDS):
            self.assertIsNone(sessions.account(token))


class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.path = Path(cls.directory.name) / "pilot.sqlite3"
        cls.accounts = PilotAccounts(cls.path)
        for username, role in (("demo-reviewer", "reviewer"), ("officer-one", "officer"), ("officer-two", "officer")):
            cls.accounts.add(username, role, TEST_PASSWORD)
        cls.accounts.add("test-commissioner", "commissioner", TEST_PASSWORD)
        cls.accounts.add("test-wing-head", "wing_head", TEST_PASSWORD, wing="Test Legal Cell")
        cls.accounts.add("test-advocate", "panel_advocate", TEST_PASSWORD)
        cls.server = ReviewServer(("127.0.0.1", 0), Register(cls.path), pilot=PilotSessions(cls.accounts),
                                  source_dir=Path(cls.directory.name) / "sources")
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=5)
        cls.server.server_close()
        cls.directory.cleanup()

    def client(self):
        return build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def request(self, client, path, body=None, *, origin=None):
        headers = {}
        if body is not None:
            headers["Origin"] = self.base if origin is None else origin
            headers["Content-Type"] = "application/pdf" if isinstance(body, bytes) else "application/json"
            if not isinstance(body, bytes):
                body = json.dumps(body).encode("utf-8")
        return client.open(Request(self.base + path, data=body, headers=headers), timeout=10)

    def payload(self, client, path, body=None):
        with self.request(client, path, body) as response:
            return json.load(response)

    def sign_in(self, username):
        client = self.client()
        with self.request(client, "/api/login", {"username": username, "password": TEST_PASSWORD}) as response:
            self.assertTrue(json.load(response)["signed_in"])
            cookie = response.headers["Set-Cookie"]
            self.assertIn("HttpOnly", cookie)
            self.assertIn("SameSite=Strict", cookie)
        return client

    def reject(self, status, client, path, body=None, *, origin=None):
        with self.assertRaises(HTTPError) as rejected:
            self.request(client, path, body, origin=origin)
        self.assertEqual(status, rejected.exception.code)
        rejected.exception.close()

    def test_pilot_database_cannot_be_opened_as_demo(self):
        with self.assertRaisesRegex(RegisterError, "authenticated pilot"):
            ReviewServer(("127.0.0.1", 0), Register(self.path))
        demo_path = self.path.parent / "demo.sqlite3"
        Register(demo_path)
        with self.assertRaisesRegex(RegisterError, "separate database"):
            PilotAccounts(demo_path)

    def test_legacy_accounts_keep_their_credentials_and_enabled_state(self):
        path = self.path.parent / "legacy-pilot.sqlite3"
        salt = bytes(16)
        digest = password_digest(TEST_PASSWORD, salt)
        db = sqlite3.connect(path)
        try:
            with db:
                db.execute("""CREATE TABLE pilot_accounts (
                    username TEXT PRIMARY KEY, role TEXT NOT NULL CHECK (role IN ('reviewer', 'officer')),
                    salt BLOB NOT NULL, digest BLOB NOT NULL, enabled INTEGER NOT NULL DEFAULT 1
                )""")
                db.executemany("INSERT INTO pilot_accounts VALUES (?, ?, ?, ?, ?)", [
                    ("legacy-reviewer", "reviewer", salt, digest, 1),
                    ("legacy-officer", "officer", salt, digest, 0),
                ])
        finally:
            db.close()
        accounts = PilotAccounts(path)
        self.assertEqual("legacy-reviewer", accounts.authenticate("legacy-reviewer", TEST_PASSWORD))
        self.assertIsNone(accounts.authenticate("legacy-officer", TEST_PASSWORD))
        self.assertIsNone(accounts.get("legacy-reviewer")["wing"])
        with self.assertRaisesRegex(RegisterError, "exact register wing"):
            accounts.add("legacy-wing", "wing_head", TEST_PASSWORD)
        accounts.add("legacy-wing", "wing_head", TEST_PASSWORD, wing="Test Legal Cell")
        self.assertEqual("Test Legal Cell", PilotAccounts(path).get("legacy-wing")["wing"])

    def test_legacy_wing_assignments_survive_adding_the_advocate_role(self):
        path = self.path.parent / "legacy-wing.sqlite3"
        salt = bytes(16)
        digest = password_digest(TEST_PASSWORD, salt)
        db = sqlite3.connect(path)
        try:
            with db:
                db.execute(ACCOUNT_SCHEMA.replace("'panel_advocate', ", ""))
                db.execute("INSERT INTO pilot_accounts VALUES (?, ?, ?, ?, ?, ?)",
                           ("legacy-wing", "wing_head", salt, digest, 1, "Engineering"))
        finally:
            db.close()
        accounts = PilotAccounts(path)
        self.assertEqual("legacy-wing", accounts.authenticate("legacy-wing", TEST_PASSWORD))
        self.assertEqual("Engineering", accounts.get("legacy-wing")["wing"])
        accounts.add("new-advocate", "panel_advocate", TEST_PASSWORD)
        self.assertEqual(["new-advocate"], accounts.advocates())

    def test_anonymous_requests_and_cross_origin_login_are_rejected(self):
        anonymous = self.client()
        with self.request(anonymous, "/register") as response:
            self.assertTrue(response.geturl().endswith("/signin"))
            self.assertIn(b'id="sign-in-form"', response.read())
        self.reject(401, anonymous, "/api/register")
        self.reject(401, anonymous, "/api/alerts")
        self.reject(401, anonymous, "/api/oversight")
        self.reject(401, anonymous, "/api/extract", b"%PDF-test")
        self.reject(403, anonymous, "/api/login", {"username": "demo-reviewer", "password": TEST_PASSWORD},
                    origin="https://example.invalid")
        self.reject(401, anonymous, "/api/login", {"username": "demo-reviewer", "password": "wrong"})

    def test_review_and_officer_scopes_are_enforced_and_audit_names_are_bound(self):
        reviewer = self.sign_in("demo-reviewer")
        officer_one = self.sign_in("officer-one")
        officer_two = self.sign_in("officer-two")
        identity = self.payload(reviewer, "/api/session")
        self.assertEqual(["officer-one", "officer-two"], identity["officers"])
        self.assertEqual(["test-advocate"], identity["advocates"])

        source = (ROOT / "fixtures" / "sample-order.pdf").read_bytes()
        self.reject(403, officer_one, "/api/extract", source)
        self.reject(403, officer_one, "/api/register", {})
        extracted = self.payload(reviewer, "/api/extract", source)
        candidate = extracted["candidates"][0]
        yesterday = (datetime.now(IST).date() - timedelta(days=1)).isoformat()
        direction = {
            "case_reference": "PILOT SYNTHETIC / 2026", "document_name": "sample-order.pdf",
            "decision": "verified", "verified_direction": candidate["direction"],
            "reviewer": "untrusted override", "wing": "Test Legal Cell", "officer": "not-enrolled",
            "deadline_basis": "Synthetic verified test date", "verified_due_date": yesterday, "candidate": candidate,
            "case_filed_date": yesterday, "direction_type": "report",
            "document_sha256": extracted["document_sha256"], "evidence_token": candidate.pop("evidence_token"),
        }
        dismissed = dict(direction, decision="dismissed", verified_due_date=None)
        self.reject(403, officer_one, "/api/reviews", dismissed)
        self.payload(reviewer, "/api/reviews", dismissed)
        receipt = self.payload(reviewer, "/api/reviews", direction)
        self.assertEqual(len(receipt["receipt"]), 64)
        self.reject(409, reviewer, "/api/register", dict(direction, officer="officer-one", verified_due_date=None))
        self.reject(409, reviewer, "/api/register", dict(direction, officer="officer-one", verified_direction="Edited"))
        self.reject(422, reviewer, "/api/register", direction)
        direction["officer"] = "officer-one"
        record = self.payload(reviewer, "/api/register", direction)
        path = f"/api/register/{record['id']}"
        original = self.payload(officer_one, path)
        export_url = "/api/eoffice/" + str(record["id"])
        self.reject(403, officer_one, export_url)
        self.reject(403, officer_one, export_url + "/efile")
        efile = self.payload(reviewer, export_url + "/efile")
        self.assertEqual(original["direction"], efile["payload"]["direction"])
        self.assertIsNone(efile["payload"]["action_taken_note"])
        packet = self.payload(reviewer, export_url)
        history = packet["document_reviews"]
        self.assertEqual(["dismissed", "verified"], [row["decision"] for row in history])
        self.assertEqual("demo-reviewer", history[-1]["reviewer"])
        retained_path = self.payload(reviewer, path)["retained_source_url"]
        self.assertNotIn("retained_source_url", original)
        self.reject(401, self.client(), retained_path)
        self.reject(403, officer_one, retained_path)
        with self.request(reviewer, retained_path) as response:
            self.assertEqual("application/pdf", response.headers["Content-Type"])
            self.assertEqual(source, response.read())
        self.reject(403, officer_one, "/api/deadlines/preview", {})
        support_path = self.payload(reviewer, path)["support_upload_url"]
        self.reject(403, officer_one, support_path, source)
        self.reject(422, reviewer, support_path, b"Not a PDF")
        evidence = self.payload(reviewer, support_path, source)["reference"]
        self.reject(403, officer_one, evidence)
        with self.request(reviewer, evidence) as response:
            self.assertEqual(source, response.read())
        self.reject(403, officer_one, path + "/deadline-preview", {})
        self.assertEqual("demo-reviewer", original["reviewer"])
        self.assertEqual("demo-reviewer", original["events"][0]["actor"])
        self.assertEqual(1, len(self.payload(officer_one, "/api/register")["directions"]))
        self.assertEqual([], self.payload(officer_two, "/api/register")["directions"])
        self.reject(404, officer_two, path)
        commissioner = self.sign_in("test-commissioner")
        wing_head = self.sign_in("test-wing-head")
        for leader in (commissioner, wing_head):
            with self.request(leader, "/register") as response:
                self.assertTrue(response.geturl().endswith("/oversight"))
                self.assertIn(b"Compliance overview", response.read())
            summary = self.payload(leader, "/api/oversight?direction_type=report")
            self.assertEqual(1, summary["totals"]["overdue"])
            self.assertEqual(["Test Legal Cell"], summary["filters"]["wing"])
            self.assertIsNone(summary["entries"])
            self.assertNotIn(original["case_reference"], json.dumps(summary))
            for restricted in ("/api/register", "/api/alerts", path, "/sample.pdf"):
                self.reject(403, leader, restricted)
            for restricted in (path + "/events", path + "/deadline-preview", "/api/register"):
                self.reject(403, leader, restricted, {})
        self.assertEqual(1, self.payload(officer_one, "/api/oversight")["entries"][0]["case_age_days"])
        self.assertEqual([], self.payload(officer_two, "/api/oversight")["entries"])
        self.reject(400, wing_head, "/api/oversight?wing=Test%20Engineering")
        links_path = path + "/case-links"
        link = {"action": "verify", "actor": "untrusted override", "related_case_reference": "CCC 123/2026",
                "kind": "contempt", "evidence_reference": "Synthetic docket entry"}
        for restricted in (officer_one, officer_two, commissioner, wing_head):
            self.reject(403, restricted, links_path, link)
        linked = self.payload(reviewer, links_path, link)
        self.assertEqual("demo-reviewer", linked["case_links"][0]["verified_by"])
        self.assertNotIn("case_links", self.payload(officer_one, path))
        leader_totals = self.payload(wing_head, "/api/oversight")
        self.assertEqual(1, leader_totals["totals"]["linked_contempt"])
        self.assertNotIn(link["related_case_reference"], json.dumps(leader_totals))
        officer_alert, = self.payload(officer_one, "/api/alerts")["alerts"]
        reviewer_alert, = self.payload(reviewer, "/api/alerts")["alerts"]
        self.assertEqual(("overdue", "officer-one"), (officer_alert["phase"], officer_alert["recipient"]))
        self.assertEqual(("overdue", "reviewer"), (reviewer_alert["phase"], reviewer_alert["audience"]))
        self.assertEqual([], self.payload(officer_two, "/api/alerts")["alerts"])
        ack = f"/api/alerts/{officer_alert['id']}/acknowledge"
        self.reject(404, officer_two, ack, {})
        self.reject(404, reviewer, ack, {})
        result = self.payload(officer_one, ack, {"actor": "untrusted override"})
        self.assertEqual("officer-one", result["acknowledged_by"])
        self.assertEqual(result, self.payload(officer_one, ack, {}))

        action = {"action": "progress", "actor": "untrusted override", "note": "Synthetic work started", "version": 1}
        self.reject(404, officer_two, path + "/events", action)
        for blocked in ("assign", "deadline", "classify", "complete", "reopen", "supersede", "legal_review"):
            self.reject(403, officer_one, path + "/events", dict(action, action=blocked))
        progress = self.payload(officer_one, path + "/events", action)
        self.assertEqual("officer-one", progress["events"][-1]["actor"])
        revised = self.payload(reviewer, path + "/events", dict(action, action="classify", version=2,
                               direction_type="documents", case_filed_date=""))
        self.assertEqual({"before": "report", "after": "documents"}, revised["events"][-1]["changes"]["direction_type"])
        self.assertEqual(original["alert_cycle"], revised["alert_cycle"])
        self.assertIsNone(revised["case_filed_date"])
        self.payload(reviewer, path + "/events", dict(action, action="assign", version=3,
                     wing="Test Engineering", officer="officer-two"))
        self.assertEqual(0, self.payload(wing_head, "/api/oversight")["totals"]["total"])
        self.reject(400, wing_head, "/api/oversight?wing=Test%20Engineering")
        summary = self.payload(commissioner, "/api/oversight?wing=Test%20Engineering&age_band=unknown")
        self.assertEqual(1, summary["totals"]["overdue"])
        self.assertEqual("documents", summary["by_type"][0]["group"])
        self.assertEqual(1, summary["totals"]["linked_contempt"])
        self.assertEqual(0, self.payload(wing_head, "/api/oversight")["totals"]["linked_contempt"])
        self.reject(404, officer_one, path)
        self.reject(404, officer_one, path + "/events", dict(action, version=4))
        self.assertEqual([], self.payload(officer_one, "/api/alerts")["alerts"])
        self.assertEqual("officer-two", self.payload(officer_two, "/api/alerts")["alerts"][0]["recipient"])
        self.assertEqual("officer-two", self.payload(officer_two, path)["officer"])
        legal_review = self.payload(reviewer, path + "/events", dict(
            action, action="legal_review", version=4, legal_review_choice="pending",
            evidence_reference="Synthetic private Legal Cell memo",
        ))
        self.assertEqual("demo-reviewer", legal_review["events"][-1]["actor"])
        self.assertEqual("pending", self.payload(reviewer, "/api/register")["directions"][0]["legal_review"]["choice"])
        self.assertNotIn("legal_review", self.payload(officer_two, "/api/register")["directions"][0])
        officer_view = self.payload(officer_two, path)
        self.assertNotIn("legal_review", officer_view)
        self.assertNotIn("Synthetic private Legal Cell memo", json.dumps(officer_view))
        self.check_panel_access(reviewer, officer_two, commissioner, path, original)
        self.accounts.disable("officer-two")
        self.reject(401, officer_two, path)
        self.payload(reviewer, "/api/logout", {})
        self.reject(401, reviewer, path)

    def check_panel_access(self, reviewer, officer, commissioner, path, original):
        advocate = self.sign_in("test-advocate")
        self.assertEqual([], self.payload(advocate, "/api/session")["advocates"])
        self.assertEqual([], self.payload(advocate, "/api/register")["directions"])
        self.reject(404, advocate, path)
        self.reject(403, advocate, "/api/alerts")
        self.reject(403, advocate, "/api/alerts/1/acknowledge", {})
        self.reject(403, advocate, "/api/extract", b"%PDF-test")
        assignment_path = path + "/advocate-access"
        grant = {"action": "grant", "advocate": "test-advocate", "reference": "Test panel appointment",
                 "actor": "untrusted override"}
        for restricted in (advocate, officer, commissioner):
            self.reject(403, restricted, assignment_path, grant)
        self.reject(422, reviewer, assignment_path, dict(grant, advocate="officer-one"))

        # Store another direction in the same case and a direction in the linked contempt case.
        payload = {
            "decision": "verified", "document_name": "synthetic.pdf", "verified_direction": "Synthetic follow-up",
            "reviewer": "demo-reviewer", "wing": "Test Legal Cell", "officer": "officer-one",
            "deadline_basis": "Test basis",
        }
        other_records = []
        for index, reference in enumerate((original["case_reference"].lower(), "CCC 123/2026"), start=1):
            record_id, _ = self.server.register.add(dict(payload, case_reference=reference), f"pilot-panel-{index}",
                                                    {"sources": [{"page": 1, "excerpt": "Synthetic source"}]})
            other_records.append(record_id)
        sibling, unrelated = other_records
        stored, = self.payload(reviewer, assignment_path, grant)["case_advocates"]
        self.assertEqual("demo-reviewer", stored["granted_by"])
        self.reject(409, reviewer, assignment_path, grant)
        self.assertEqual({original["id"], sibling}, {row["id"] for row in self.payload(advocate, "/api/register")["directions"]})
        self.assertEqual(2, self.payload(advocate, "/api/oversight")["totals"]["total"])
        self.reject(404, advocate, f"/api/register/{unrelated}")
        record = self.payload(advocate, path)
        self.assertEqual(original["direction"], record["direction"])
        self.assertEqual(original["evidence"]["sources"], record["evidence"]["sources"])
        for private in ("case_links", "case_advocates", "officer", "events", "deadline_alerts", "review_note", "legal_review"):
            self.assertNotIn(private, record)
        report_path = f"/register/{original['id']}/report"
        for denied in (advocate, officer, commissioner):
            self.reject(403, denied, report_path)
        with self.request(reviewer, report_path) as response:
            report = response.read().decode("utf-8")
        self.assertIn("Prepared by demo-reviewer", report)
        self.assertIn("Synthetic follow-up", report)
        self.assertIn("CCC 123/2026", report)
        self.assertEqual(2, report.count('<section class="report-direction">'))
        for endpoint in ("events", "deadline-preview", "case-links", "case-comparison", "priority-review"):
            self.reject(403, advocate, path + "/" + endpoint, {})
        revoke = {"action": "revoke", "grant_id": stored["id"], "reason": "Test engagement closed"}
        self.reject(404, reviewer, f"/api/register/{unrelated}/advocate-access", revoke)
        revoked, = self.payload(reviewer, f"/api/register/{sibling}/advocate-access", revoke)["case_advocates"]
        self.assertEqual(("demo-reviewer", "Test engagement closed"), (revoked["revoked_by"], revoked["revocation_reason"]))
        self.assertEqual(0, self.payload(advocate, "/api/oversight")["totals"]["total"])
        self.reject(404, advocate, path)
        self.payload(reviewer, assignment_path, grant)
        self.reject(404, reviewer, assignment_path, revoke)
        self.assertEqual(original["direction"], self.payload(advocate, path)["direction"])
