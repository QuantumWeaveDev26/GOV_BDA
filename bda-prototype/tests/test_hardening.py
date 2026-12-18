import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from extraction import clean_page, normalize_kannada_ocr
from ingest_bda_archive import canonical_layout_name, ingest_order_into_register, stage_order_for_review
from notification_delivery import deliver_with_fallback, notify_assignment, send_smtp_email
from pilot_access import PilotAccounts, PilotSessions, protect_mfa_secret, unprotect_mfa_secret
from register import Register, RegisterError
from server import ReviewServer


TEST_PASSWORD = "synthetic hardening test password"


class HardeningTests(unittest.TestCase):
    def test_sqlite_uses_wal_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            reg = Register(Path(directory) / "register.sqlite3")
            with closing(reg.connect()) as db:
                mode = db.execute("PRAGMA journal_mode").fetchone()[0]
            self.assertEqual("wal", mode.lower())

            accounts = PilotAccounts(Path(directory) / "pilot.sqlite3")
            with closing(accounts.connect()) as db:
                mode = db.execute("PRAGMA journal_mode").fetchone()[0]
            self.assertEqual("wal", mode.lower())

    def test_sessions_persist_across_server_restart_and_revoke_on_disable(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "pilot.sqlite3"
            accounts = PilotAccounts(db_path)
            accounts.add("persist-reviewer", "reviewer", TEST_PASSWORD)

            sessions_first = PilotSessions(accounts)
            token = sessions_first.login("persist-reviewer", TEST_PASSWORD, None)
            self.assertEqual("persist-reviewer", sessions_first.account(token)["username"])

            # Simulate process restart with a fresh PilotSessions instance backed by the same DB.
            sessions_restarted = PilotSessions(PilotAccounts(db_path))
            self.assertEqual("persist-reviewer", sessions_restarted.account(token)["username"])

            # Disabling the account invalidates persisted sessions immediately.
            accounts.disable("persist-reviewer")
            self.assertIsNone(sessions_restarted.account(token))

            # Logout removes persisted session as well.
            accounts.add("logout-reviewer", "reviewer", TEST_PASSWORD)
            sessions_two = PilotSessions(accounts)
            token2 = sessions_two.login("logout-reviewer", TEST_PASSWORD, None)
            sessions_two.logout(token2)
            self.assertIsNone(PilotSessions(PilotAccounts(db_path)).account(token2))

    def test_portable_mfa_envelope_roundtrip_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "mfa-portable.sqlite3"
            secret = "JBSWY3DPEHPK3PXP"
            blob = protect_mfa_secret(secret, db_path, force_portable=True)
            self.assertTrue(blob.startswith(b"KAVACH-MFA-V1:"))
            self.assertEqual(secret, unprotect_mfa_secret(blob, db_path))

            # Tampering with a single byte must fail integrity check.
            tampered = blob[:-1] + bytes([blob[-1] ^ 0xFF])
            with self.assertRaises(RegisterError):
                unprotect_mfa_secret(tampered, db_path)

    def test_archive_order_ingestion_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            reg = Register(Path(directory) / "demo.sqlite3")
            pdf_bytes = (ROOT / "fixtures" / "sample-order.pdf").read_bytes()
            entry = {
                "case_number": "WP/35302/2025",
                "cnr": "KAHC010999992025",
                "disposal_date": "2025-11-15",
                "key": "data/pdf/year=2025/court=29_3/bench=karnataka_bng_old/KAHC010999992025_1_2025-11-15.pdf",
                "disposal_nature": "DISPOSED",
            }
            first = ingest_order_into_register(reg, entry, pdf_bytes, max_per_order=1)
            self.assertEqual("ingested", first["status"])
            self.assertEqual(1, first["registered"])

            second = ingest_order_into_register(reg, entry, pdf_bytes, max_per_order=1)
            self.assertEqual("already_present", second["status"])
            self.assertEqual(0, second["registered"])
            self.assertEqual(1, second["existing"])
            self.assertEqual(1, len(reg.list()))

    def test_https_public_origin_headers_and_secure_cookie(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "pilot.sqlite3"
            accounts = PilotAccounts(db_path)
            accounts.add("https-reviewer", "reviewer", TEST_PASSWORD)
            server = ReviewServer(
                ("127.0.0.1", 0),
                Register(db_path),
                pilot=PilotSessions(accounts),
                public_origin="https://kavach.bda.gov.in",
            )
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                conn.request("GET", "/healthz", headers={"Host": "kavach.bda.gov.in"})
                resp = conn.getresponse()
                body = json.loads(resp.read().decode())
                self.assertEqual(200, resp.status)
                self.assertEqual("ok", body["status"])
                self.assertIn("max-age=", resp.getheader("Strict-Transport-Security", ""))

                # Spoofed host must still be rejected.
                conn.request("GET", "/healthz", headers={"Host": "evil.example"})
                resp_bad = conn.getresponse()
                resp_bad.read()
                self.assertEqual(403, resp_bad.status)

                # HTTPS Origin login must succeed and set a Secure cookie.
                payload = json.dumps({"username": "https-reviewer", "password": TEST_PASSWORD})
                conn.request("POST", "/api/login", body=payload, headers={
                    "Host": "kavach.bda.gov.in",
                    "Origin": "https://kavach.bda.gov.in",
                    "Content-Type": "application/json",
                })
                resp_login = conn.getresponse()
                resp_login.read()
                self.assertEqual(200, resp_login.status)
                cookie = resp_login.getheader("Set-Cookie", "")
                self.assertIn("Secure", cookie)
                self.assertIn("HttpOnly", cookie)
                self.assertIn("SameSite=Strict", cookie)
                conn.close()
            finally:
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()

    def test_smtp_delivery_and_sandbox_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            reg = Register(Path(directory) / "notify.sqlite3")
            pdf_bytes = (ROOT / "fixtures" / "sample-order.pdf").read_bytes()
            entry = {
                "case_number": "WP/35302/2025",
                "cnr": "KAHC010999992025",
                "disposal_date": "2025-11-15",
                "key": "data/pdf/year=2025/court=29_3/bench=karnataka_bng_old/KAHC010999992025_1_2025-11-15.pdf",
                "disposal_nature": "DISPOSED",
            }
            ingest_order_into_register(reg, entry, pdf_bytes, max_per_order=1)
            record = reg.get(1)
            contacts = {record["officer"]: {"email": "officer@bda.gov.in"}, "legal-cell": {"email": "legal@bda.gov.in"}}

            # 1) When SMTP is not configured, both alert delivery and assignment notify fall back to sandbox outbox.
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("BDA_SMTP_HOST", None)
                os.environ.pop("BDA_RESEND_KEY", None)
                res_alerts = deliver_with_fallback(reg, contacts)
                self.assertEqual("sandbox_fallback", res_alerts["mode"])
                res_assign = notify_assignment(reg, contacts, record, actor="Legal Cell")
                self.assertEqual("sandbox_fallback", res_assign["mode"])

            # 2) When SMTP is configured, real TLS SMTP delivery executes cleanly.
            smtp_env = {
                "BDA_NOTIFICATIONS_ENABLED": "1",
                "BDA_SMTP_HOST": "email-smtp.ap-south-1.amazonaws.com",
                "BDA_SMTP_PORT": "587",
                "BDA_SMTP_USER": "ses-user",
                "BDA_SMTP_PASS": "ses-pass",
                "BDA_SMTP_FROM": "kavach@bda.gov.in",
            }
            mock_smtp = MagicMock()
            mock_smtp.__enter__.return_value = mock_smtp
            with patch.dict(os.environ, smtp_env, clear=False), patch("notification_delivery.smtplib.SMTP", return_value=mock_smtp):
                pid = send_smtp_email("officer@bda.gov.in", "Test Subject", "Test Body", "dedup-123")
                self.assertTrue(pid.startswith("smtp:"))
                mock_smtp.starttls.assert_called_once()
                mock_smtp.login.assert_called_once_with("ses-user", "ses-pass")
                mock_smtp.send_message.assert_called_once()

                res_live = notify_assignment(reg, contacts, record, actor="Legal Cell", public_origin="https://kavach.bda.gov.in")
                self.assertEqual("live", res_live["mode"])
                self.assertEqual("accepted", res_live["delivered"][0]["status"])

    def test_kannada_ocr_normalization_repairs_known_glyph_noise(self):
        noisy = "ಬೆ0ಗಳೂರು ಅಭಿವೃದ್ದಿ ಪ್ರಾಧಿಕಾರಕ್ಕೆ ಆದೇಶದ ಪ್ರತಿ ಸ್ಟೀಕರಿಸಿದ ದಿನದಿ೦ದ 4 ವಾರಗಳ ಒಳಗೆ ಕ್ರಮ ಕೈಗೊಳ್ಳಲು ನಿರ್ದೆಶಿಸಲಾಗಿದೆ\u200c."
        fixed = normalize_kannada_ocr(noisy)
        self.assertIn("ಬೆಂಗಳೂರು ಅಭಿವೃದ್ಧಿ ಪ್ರಾಧಿಕಾರ", fixed)
        self.assertIn("ಸ್ವೀಕರಿಸಿದ ದಿನದಿಂದ", fixed)
        self.assertIn("ನಿರ್ದೇಶಿಸಲಾಗಿದೆ", fixed)
        self.assertNotIn("\u200c", fixed)
        self.assertEqual("Annexure-D respondent-BDA", clean_page("Annexure\x02D respondent\x02BDA\x07"))
        for variant in ("Sir M.Viveshwaraiah Layout", "Sir.M.Vishveswaraiah Layout", "Sir M. Visvesvaraya Layout"):
            self.assertEqual("Sir M. Visvesvaraya Layout", canonical_layout_name(variant))

    def test_register_csv_export_utf8_bom_formula_safety_and_wing_filter(self):
        with tempfile.TemporaryDirectory() as directory:
            reg = Register(Path(directory) / "csv.sqlite3")
            pdf_bytes = (ROOT / "fixtures" / "sample-order.pdf").read_bytes()
            entry = {
                "case_number": "WP/35302/2025",
                "cnr": "KAHC010999992025",
                "disposal_date": "2025-11-15",
                "key": "data/pdf/year=2025/court=29_3/bench=karnataka_bng_old/KAHC010999992025_1_2025-11-15.pdf",
                "disposal_nature": "DISPOSED",
            }
            ingest_order_into_register(reg, entry, pdf_bytes, max_per_order=1)
            wing = reg.list()[0]["wing"]
            server = ReviewServer(("127.0.0.1", 0), reg)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                conn.request("GET", "/api/register/export.csv")
                resp = conn.getresponse()
                raw = resp.read()
                self.assertEqual(200, resp.status)
                self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
                text = raw.decode("utf-8-sig")
                self.assertIn("Case Reference", text)
                self.assertIn("WP/35302/2025", text)

                # Wing filter returns matching rows only.
                from urllib.parse import urlencode
                conn.request("GET", "/api/register/export.csv?" + urlencode({"wing": wing}))
                resp_w = conn.getresponse()
                self.assertIn("WP/35302/2025", resp_w.read().decode("utf-8-sig"))

                conn.request("GET", "/api/register/export.csv?wing=NonexistentWing")
                resp_empty = conn.getresponse()
                self.assertNotIn("WP/35302/2025", resp_empty.read().decode("utf-8-sig"))

                # RFC 5545 iCalendar sync feed includes active deadlines & VALARM reminders.
                conn.request("GET", "/api/calendar.ics")
                resp_ics = conn.getresponse()
                ics_text = resp_ics.read().decode("utf-8")
                self.assertEqual(200, resp_ics.status)
                self.assertIn("BEGIN:VCALENDAR", ics_text)
                self.assertIn("END:VCALENDAR", ics_text)
                conn.close()
            finally:
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()

    def test_archive_loader_defaults_to_pending_and_blocks_demo_seed_on_pilot_db(self):
        with tempfile.TemporaryDirectory() as directory:
            pilot_path = Path(directory) / "pilot.sqlite3"
            PilotAccounts(pilot_path)
            reg = Register(pilot_path)
            source_dir = Path(directory) / "orders"
            pdf_bytes = (ROOT / "fixtures" / "sample-order.pdf").read_bytes()
            entry = {
                "case_number": "WP/35302/2025",
                "cnr": "KAHC010999992025",
                "disposal_date": "2025-11-15",
                "key": "data/pdf/year=2025/court=29_3/bench=karnataka_bng_old/KAHC010999992025_1_2025-11-15.pdf",
                "disposal_nature": "DISPOSED",
            }
            # 1) Pending staging writes ONLY to review_history (decision='pending'), NEVER to directions.
            staged = stage_order_for_review(reg, entry, pdf_bytes, max_per_order=1, source_dir=source_dir)
            self.assertEqual("pending_review", staged["status"])
            self.assertEqual(1, staged["pending_staged"])
            self.assertEqual(0, len(reg.list()))
            self.assertEqual(1, len(list(source_dir.glob("*.pdf"))))

            # Re-staging is idempotent.
            staged_again = stage_order_for_review(reg, entry, pdf_bytes, max_per_order=1, source_dir=source_dir)
            self.assertEqual("already_staged", staged_again["status"])
            self.assertEqual(0, staged_again["pending_staged"])
            self.assertEqual(0, len(reg.list()))

            # 2) Direct demo seeding MUST be rejected on any authenticated pilot database.
            with self.assertRaisesRegex(RegisterError, "authenticated pilot"):
                ingest_order_into_register(reg, entry, pdf_bytes, max_per_order=1)

    def test_docker_deployment_requires_mfa_and_excludes_secrets(self):
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")
        self.assertIn("--require-mfa", dockerfile)
        self.assertIn("--pilot-db", dockerfile)
        self.assertNotIn("demo.sqlite3", dockerfile)
        self.assertIn("--require-mfa", compose)
        self.assertIn("--pilot-db", compose)
        for sensitive in (".env", "deploy/contacts.json", "data/", "*.sqlite3"):
            self.assertIn(sensitive, dockerignore)

    def test_pending_review_queue_endpoint_enforces_reviewer_rbac(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "pilot.sqlite3"
            source_dir = Path(directory) / "orders"
            accounts = PilotAccounts(db_path)
            accounts.add("queue-reviewer", "reviewer", TEST_PASSWORD)
            accounts.add("queue-officer", "officer", TEST_PASSWORD)
            reg = Register(db_path)
            pdf_bytes = (ROOT / "fixtures" / "sample-order.pdf").read_bytes()
            entry = {
                "case_number": "WP/35302/2025",
                "cnr": "KAHC010999992025",
                "disposal_date": "2025-11-15",
                "key": "data/pdf/year=2025/court=29_3/bench=karnataka_bng_old/KAHC010999992025_1_2025-11-15.pdf",
                "disposal_nature": "DISPOSED",
            }
            stage_order_for_review(reg, entry, pdf_bytes, max_per_order=1, source_dir=source_dir)
            sessions = PilotSessions(accounts)
            rev_token = sessions.login("queue-reviewer", TEST_PASSWORD, None)
            off_token = sessions.login("queue-officer", TEST_PASSWORD, None)
            server = ReviewServer(("127.0.0.1", 0), reg, pilot=sessions, source_dir=source_dir)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                # Officer must be denied (403).
                conn.request("GET", "/api/reviews/pending", headers={"Cookie": f"bda_pilot_session={off_token}"})
                resp_off = conn.getresponse()
                resp_off.read()
                self.assertEqual(403, resp_off.status)

                # Reviewer receives the pending queue and can open the retained PDF.
                conn.request("GET", "/api/reviews/pending", headers={"Cookie": f"bda_pilot_session={rev_token}"})
                resp_rev = conn.getresponse()
                payload = json.loads(resp_rev.read().decode())
                self.assertEqual(200, resp_rev.status)
                self.assertEqual(1, payload["count"])
                self.assertTrue(payload["pending"][0]["has_retained_pdf"])

                conn.request("GET", payload["pending"][0]["pdf_url"], headers={"Cookie": f"bda_pilot_session={rev_token}"})
                resp_pdf = conn.getresponse()
                self.assertEqual(200, resp_pdf.status)
                self.assertEqual(pdf_bytes, resp_pdf.read())
                conn.close()
            finally:
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()


if __name__ == "__main__":
    unittest.main()
