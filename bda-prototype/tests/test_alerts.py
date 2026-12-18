import sqlite3
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from deadline_alerts import DeadlineAlerts
from pilot_access import PilotAccounts
from pilot_metrics import snapshot
from register import IST, SCHEMA, Register, RegisterError
from server import ReviewServer
from staging_delivery import capture
from integrations import deliver, handoff, notices, send


TODAY = date(2026, 12, 10)
OFFICER = {"role": "officer", "username": "officer-one"}
OTHER = {"role": "officer", "username": "officer-two"}
REVIEWER = {"role": "reviewer", "username": "test-reviewer"}


class AlertTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "register.sqlite3"
        self.register = Register(self.path)
        self.alerts = DeadlineAlerts(self.register)

    def direction(self, due_date):
        return self.register.add({
            "decision": "verified", "document_name": "synthetic.pdf", "case_reference": "Test case",
            "verified_direction": "Take synthetic action", "reviewer": "test-reviewer",
            "wing": "Test Legal", "officer": "officer-one", "verified_due_date": due_date,
            "deadline_basis": "Synthetic date basis",
        }, "test-digest", {"sources": [{"page": 1, "excerpt": "Test source"}]})[0]

    def event(self, record, action, **fields):
        return self.register.record_event(record, dict(
            action=action, actor="test-reviewer", note="Synthetic review event",
            version=self.register.get(record)["version"], **fields,
        ))

    def test_paused_by_default_including_assignments_and_notice_bridge(self):
        from notification_delivery import deliver_with_fallback, notify_assignment
        record = self.register.get(self.direction(TODAY.isoformat()))
        contacts = {"officer-one": {"email": "test@example.org"}}
        with patch.dict("os.environ", {"BDA_SMTP_HOST": "smtp.invalid", "BDA_SMTP_FROM": "a@example.org"}, clear=True), patch("notification_delivery.provider") as sender:
            self.assertIsNone(deliver_with_fallback(self.register, contacts, today=TODAY)["live"])
            self.assertEqual("sandbox_fallback", notify_assignment(self.register, contacts, record, actor="test")["mode"])
            with self.assertRaisesRegex(ValueError, "paused"):
                send(next(notices(self.register, TODAY)))
            sender.assert_not_called()
            self.assertEqual(len(self.alerts.list(OFFICER, TODAY)), 1)

    def test_sns_schedule_and_cloudwatch(self):
        import json
        from notification_delivery import deliver_with_fallback, configured_channels
        from sns_sms import reconcile
        phone = "+919000000001"
        contacts = {"officer-one": {"sms": phone}}
        env = {"BDA_NOTIFICATIONS_ENABLED": "1", "BDA_EXTRA_REMINDERS": "1", "BDA_SMS_PROVIDER": "sns",
               "BDA_SNS_ENTITY_ID": "123", "BDA_SNS_SENDER_ID": "KAVACH", "BDA_SNS_TEMPLATE_ID": "456"}
        self.direction((TODAY + timedelta(days=7)).isoformat())
        with patch.dict("os.environ", env, clear=True), patch("sns_sms.client") as client:
            publish = client.return_value.publish
            publish.side_effect = [{"MessageId": str(n)} for n in range(5)]
            self.assertEqual({"sms"}, configured_channels())
            for n in range(10):
                result = deliver_with_fallback(self.register, contacts, today=TODAY + timedelta(days=n))
                self.assertEqual(int(n in (0, 4, 6, 7, 8)), result["live"]["accepted"])
            self.assertEqual(5, publish.call_count)
            request = publish.call_args.kwargs
            self.assertEqual(phone, request["PhoneNumber"])
            self.assertNotIn("Test case", request["Message"])
            self.assertEqual({"AWS.SNS.SMS.SMSType": "Transactional", "AWS.SNS.SMS.SenderID": "KAVACH",
                              "AWS.MM.SMS.EntityId": "123", "AWS.MM.SMS.TemplateId": "456"},
                             {k: v["StringValue"] for k, v in request["MessageAttributes"].items()})
            def report(mid, number, status):
                return {"message": json.dumps({"notification": {"messageId": mid},
                                               "delivery": {"destination": number}, "status": status})}
            events = [report("0", "wrong", "SUCCESS"), report("1", phone, "FAILURE"), report("2", phone, "SUCCESS")]
            self.assertEqual(2, reconcile(self.register, events))
            self.assertEqual(0, reconcile(self.register, events))
            with closing(self.register.connect()) as db:
                self.assertEqual(["accepted", "carrier_failure", "carrier_success", "accepted", "accepted"],
                                 [r[0] for r in db.execute("SELECT status FROM notification_logs ORDER BY provider_id")])

    def test_sns_incomplete_settings_never_fall_back_to_twilio(self):
        from notification_delivery import provider, configured_channels
        env = {"BDA_NOTIFICATIONS_ENABLED": "1", "BDA_SMS_PROVIDER": "sns", "BDA_TWILIO_ACCOUNT_SID": "fixture",
               "BDA_TWILIO_AUTH_TOKEN": "fixture", "BDA_TWILIO_SMS_FROM": "fixture"}
        with patch.dict("os.environ", env, clear=True), patch("sns_sms.client") as client:
            self.assertNotIn("sms", configured_channels())
            with self.assertRaises(ValueError):
                provider("sms", "+919000000001", "test", "test")
            client.assert_not_called()

    def test_sns_timeout_does_not_retry(self):
        from notification_delivery import deliver_with_fallback
        from botocore.exceptions import ReadTimeoutError
        self.direction(TODAY.isoformat())
        env = {"BDA_NOTIFICATIONS_ENABLED": "1", "BDA_SMS_PROVIDER": "sns", "BDA_SNS_ENTITY_ID": "123",
               "BDA_SNS_SENDER_ID": "KAVACH", "BDA_SNS_TEMPLATE_ID": "456"}
        with patch.dict("os.environ", env, clear=True), patch("sns_sms.client") as client:
            client.return_value.publish.side_effect = ReadTimeoutError(endpoint_url="test")
            for expected in (1, 0):
                result = deliver_with_fallback(self.register, {"officer-one": {"sms": "+919000000001"}}, today=TODAY)
                self.assertEqual(expected, result["live"]["unknown"])
            client.return_value.publish.assert_called_once()

    def test_local_smtp_receives_deadline_and_assignment_without_duplicates(self):
        import os
        import socketserver
        from email import policy
        from email.parser import BytesParser
        from notification_delivery import deliver_with_fallback, notify_assignment

        messages = []

        class SMTPReceiver(socketserver.StreamRequestHandler):
            def handle(self):
                self.wfile.write(b"220 loopback SMTP\r\n")
                while line := self.rfile.readline():
                    command = line.upper()
                    if command.startswith(b"EHLO"):
                        self.wfile.write(b"250 loopback\r\n")
                    elif command.startswith((b"MAIL FROM:", b"RCPT TO:")):
                        self.wfile.write(b"250 OK\r\n")
                    elif command == b"DATA\r\n":
                        self.wfile.write(b"354 End with dot\r\n")
                        lines = []
                        while entry := self.rfile.readline():
                            if entry == b".\r\n":
                                break
                            lines.append(entry)
                        messages.append(BytesParser(policy=policy.default).parsebytes(b"".join(lines)))
                        self.wfile.write(b"250 accepted\r\n")
                    elif command == b"QUIT\r\n":
                        self.wfile.write(b"221 bye\r\n")
                        break
                    else:
                        self.wfile.write(b"500 unknown command\r\n")

        record_id = self.direction("2026-12-13")
        record = self.register.get(record_id)
        contacts = {"officer-one": {"email": "officer@example.org", "sms": "+919000000001"}}
        with socketserver.ThreadingTCPServer(("127.0.0.1", 0), SMTPReceiver) as receiver:
            thread = threading.Thread(target=receiver.serve_forever, daemon=True)
            thread.start()
            try:
                env = {"BDA_NOTIFICATIONS_ENABLED": "1", "BDA_SMTP_HOST": "127.0.0.1", "BDA_SMTP_PORT": str(receiver.server_address[1]),
                       "BDA_SMTP_STARTTLS": "0", "BDA_SMTP_FROM": "kavach@example.org"}
                with patch.dict(os.environ, env, clear=True):
                    result = deliver_with_fallback(self.register, contacts, today=TODAY)
                    self.assertEqual("live_with_sandbox_fallback", result["mode"])
                    self.assertEqual(1, result["live"]["accepted"])
                    self.assertEqual(0, deliver_with_fallback(self.register, contacts, today=TODAY)["live"]["accepted"])
                    self.assertEqual("accepted", notify_assignment(
                        self.register, contacts, record, actor="Legal Cell")["delivered"][0]["status"])
                    self.assertEqual("skipped", notify_assignment(
                        self.register, contacts, record, actor="Legal Cell")["delivered"][0]["status"])
            finally:
                receiver.shutdown()
                thread.join(timeout=5)
        self.assertEqual(2, len(messages))
        self.assertEqual("officer@example.org", str(messages[0]["To"]))
        self.assertIn("2026-12-13", messages[0].get_content())
        self.assertIn("KAVACH BDA Assignment", str(messages[1]["Subject"]))
        self.assertTrue(all(msg["X-KAVACH-Idempotency-Key"] for msg in messages))
        with closing(self.register.connect()) as db:
            self.assertEqual([("assignment", "accepted"), ("compliance", "accepted")],
                             [tuple(row) for row in db.execute("SELECT kind,status FROM notification_logs ORDER BY kind")])

    def test_phone_only_configuration_delivers_without_email(self):
        import os
        from notification_delivery import deliver_with_fallback
        self.direction("2026-12-13")
        contacts = {"officer-one": {"sms": "+919000000001"}}
        env = {"BDA_NOTIFICATIONS_ENABLED": "1", "BDA_TWILIO_ACCOUNT_SID": "AC" + "0" * 32,
               "BDA_TWILIO_AUTH_TOKEN": "fixture", "BDA_TWILIO_SMS_FROM": "+12025550101"}
        import io
        from urllib.parse import parse_qs
        with patch.dict(os.environ, env, clear=True), patch("notification_delivery.build_opener") as opener:
            transport = opener.return_value.open
            transport.return_value = io.BytesIO(b'{"sid":"test-sid"}')
            result = deliver_with_fallback(self.register, contacts, today=TODAY)
            self.assertEqual("live", result["mode"])
            self.assertEqual(1, result["live"]["accepted"])
            self.assertEqual(0, deliver_with_fallback(self.register, contacts, today=TODAY)["live"]["accepted"])
            transport.assert_called_once()
            request = transport.call_args.args[0]
            self.assertEqual("https://api.twilio.com/2010-04-01/Accounts/" + env["BDA_TWILIO_ACCOUNT_SID"]
                             + "/Messages.json", request.full_url)
            form = parse_qs(request.data.decode())
            self.assertEqual(["+919000000001"], form["To"])
            self.assertEqual([env["BDA_TWILIO_SMS_FROM"]], form["From"])
            self.assertIn("2026-12-13", form["Body"][0])
            with closing(self.register.connect()) as db:
                self.assertEqual("test-sid", db.execute("SELECT provider_id FROM notification_logs").fetchone()[0])


    def test_live_adapter_claim_and_deadline_change(self):
        from notification_delivery import deliver
        from unittest.mock import Mock
        record = self.direction("2026-12-13")
        contacts = {"officer-one": {"email": "review@example.org", "sms": "+919000000001"}}
        transport = Mock(return_value="provider-reference")
        self.assertEqual(deliver(self.register, contacts, transport, TODAY)["accepted"], 2)
        self.assertEqual(deliver(self.register, contacts, transport, TODAY)["accepted"], 0)
        self.event(record, "deadline", verified_due_date="2026-12-14", deadline_basis="Verified later date")
        self.assertEqual(deliver(self.register, contacts, transport, TODAY)["accepted"], 2)
        with closing(self.register.connect()) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM notification_logs WHERE status='accepted'").fetchone()[0], 4)

    def test_stale_queued_notice_is_cancelled(self):
        from notification_delivery import deliver, pending, SCHEMA
        from unittest.mock import Mock
        record = self.direction("2026-12-13")
        contacts = {"officer-one": {"email": "review@example.org"}}
        key, kind, alert, channel, address = next(pending(self.alerts.list(None, TODAY), contacts))
        with closing(self.register.connect()) as db, db:
            db.execute(SCHEMA)
            db.execute("INSERT INTO notification_logs VALUES (?, ?, ?, ?, ?, 'queued', NULL, 'test')",
                       (key, kind, alert["id"], address, channel))
        self.event(record, "deadline", verified_due_date="2026-12-26", deadline_basis="Updated order")
        transport = Mock()
        deliver(self.register, contacts, transport, TODAY)
        transport.assert_not_called()
        with closing(self.register.connect()) as db:
            self.assertEqual(db.execute("SELECT status FROM notification_logs").fetchone()[0], "cancelled")

    def test_uncertain_provider_is_not_resent(self):
        from notification_delivery import deliver
        from unittest.mock import Mock
        self.direction("2026-12-13")
        contacts = {"officer-one": {"email": "review@example.org"}}
        transport = Mock(side_effect=TimeoutError)
        self.assertEqual(deliver(self.register, contacts, transport, TODAY)["unknown"], 1)
        self.assertEqual(deliver(self.register, contacts, transport, TODAY)["skipped"], 1)
        transport.assert_called_once()

    def test_staging_bridge_scopes_retries_and_suppresses_acknowledged_notices(self):
        record = self.direction("2026-12-09")
        packets = list(notices(self.register, TODAY))
        self.assertEqual(4, len(packets))
        self.assertEqual({"officer-one", "legal-cell"}, {p["payload"]["recipient"] for p in packets})
        self.assertNotIn("Test case", str(packets))
        with patch("integrations.send", side_effect=[OSError(), None, None, None]):
            self.assertEqual({"accepted": 3, "failed": 1}, deliver(self.register, packets))
        with patch("integrations.send") as gateway:
            self.assertEqual(1, deliver(self.register, notices(self.register, TODAY))["accepted"])
            gateway.assert_called_once_with(packets[0])
        self.alerts.acknowledge(self.alerts.list(OFFICER, TODAY)[0]["id"], OFFICER, TODAY)
        self.assertEqual(2, len(list(notices(self.register, TODAY))))
        row = self.register.get(record)
        exported = handoff(row, "efile")["payload"]
        self.assertEqual(("Test case", "Take synthetic action", "2026-12-09", None),
                         tuple(exported[k] for k in ("case_reference", "direction", "due_date", "action_taken_note")))
        self.event(record, "progress")
        updated = handoff(self.register.get(record), "efile")["payload"]
        self.assertEqual("Synthetic review event", updated["action_taken_note"])
        self.assertEqual("Take synthetic action", handoff(row, "draft")["payload"]["direction"])
        self.assertEqual("open", handoff(row, "legal-record")["payload"]["status"])

    def test_calendar_respects_scope_and_closed_directions(self):
        from oversight import dashboard
        record = self.direction("2026-12-11")
        expected = [{"kind": "compliance", "date": "2026-12-11", "count": 1}]
        self.assertEqual(expected, dashboard(self.register, OFFICER, {}, TODAY)["calendar"])
        self.assertEqual([], dashboard(self.register, OTHER, {}, TODAY)["calendar"])
        self.event(record, "complete", evidence_reference="Synthetic proof")
        self.assertEqual([], dashboard(self.register, REVIEWER, {}, TODAY)["calendar"])

    def test_unverified_preview_cannot_be_delivered(self):
        from integrations import public_preview
        from public_orders import projection
        item = {"wording": "The BDA shall act within six weeks from today.", "conditional": False, "pages": [2]}
        item["projected"] = projection(item, "2026-04-29")
        self.assertEqual("2026-06-10", item["projected"])
        packet = public_preview({"case_number": "WP/1/2026", "cnr": "test", "digest": "a"*64, "url": "test"}, item)
        self.assertIsNone(packet["payload"]["due_date"])
        self.assertIsNone(packet["payload"]["action_taken_note"])
        with self.assertRaisesRegex(ValueError, "Unverified"):
            send(packet)
        item["wording"] = "BDA shall act within eight weeks from receipt of this order."
        self.assertIsNone(projection(item, "2026-04-29"))

    def test_audit_records_are_append_only(self):
        self.direction("2026-12-12")
        candidate = {"id": "D01", "sources": [{"method": "text"}]}
        first = self.register.save_review("test", candidate, "alice", {"decision": "pending"})
        second = self.register.save_review("test", candidate, "alice", {"decision": "dismissed"})
        self.assertNotEqual(first["receipt"], second["receipt"])
        with closing(self.register.connect()) as db:
            for table in ("events", "review_history"):
                for statement in (f"UPDATE {table} SET id=id", f"DELETE FROM {table}",
                                  f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}"):
                    with self.assertRaises(sqlite3.IntegrityError):
                        db.execute(statement)
        self.assertEqual(second["receipt"], self.register.reviews("test")[-1]["receipt"])

    def test_bridge_fails_closed_and_sends_idempotency_key(self):
        packet = handoff(self.register.get(self.direction("2026-12-11")), "draft")
        with patch.dict("os.environ", {"BDA_EOFFICE_URL": "http://invalid.example", "BDA_EOFFICE_TOKEN": "test"}):
            with self.assertRaises(ValueError):
                send(packet)
        with patch.dict("os.environ", {"BDA_EOFFICE_URL": "https://gateway.invalid", "BDA_EOFFICE_TOKEN": "test"}):
            with patch("integrations.build_opener") as opener:
                client = opener.return_value
                client.open.return_value.__enter__.return_value.status = 202
                send(packet)
                request = client.open.call_args.args[0]
                self.assertEqual(packet["idempotencyKey"], request.get_header("Idempotency-key"))
                self.assertEqual("POST", request.get_method())

    def test_sandbox_delivery_is_idempotent_and_ignores_replaced_notices(self):
        record = self.direction("2026-12-12")
        self.alerts.scan(TODAY)
        self.event(record, "deadline", verified_due_date="2026-12-14", deadline_basis="Corrected date")
        self.assertEqual(2, capture(self.register, TODAY)["new_messages"])
        self.assertEqual(0, capture(Register(self.path), TODAY)["new_messages"])
        with closing(self.register.connect()) as db:
            rows = db.execute("SELECT channel, payload FROM staging_messages ORDER BY channel").fetchall()
        self.assertIn("inbox@bda.invalid", rows[0]["payload"])
        self.assertIn("officer-one", rows[1]["payload"])
        self.assertTrue(all("2026-12-14" in row["payload"] for row in rows))

    def test_unconfirmed_or_distant_dates_generate_no_notices(self):
        record = self.direction(None)
        self.assertEqual([], self.alerts.list(None, TODAY))

        distant = (TODAY + timedelta(days=8)).isoformat()
        self.event(record, "deadline", verified_due_date=distant, deadline_basis="Verified future date")
        self.assertEqual([], self.alerts.list(None, TODAY))
        self.assertEqual("due_soon", self.alerts.list(OFFICER, TODAY + timedelta(days=1))[0]["phase"])

    def test_phases_are_idempotent_and_overdue_escalates_to_reviewers(self):
        self.direction("2026-12-17")
        first, = self.alerts.list(OFFICER, TODAY)
        self.assertEqual("due_soon", first["phase"])
        self.assertEqual(first, self.alerts.list(OFFICER, TODAY)[0])
        self.assertEqual([], self.alerts.list(REVIEWER, TODAY))
        due, = self.alerts.list(OFFICER, date(2026, 12, 17))
        self.assertEqual("due_today", due["phase"])
        self.assertEqual([], self.alerts.list(REVIEWER, date(2026, 12, 17)))
        with self.assertRaisesRegex(RegisterError, "unavailable"):
            self.alerts.acknowledge(first["id"], OFFICER, date(2026, 12, 17))
        tomorrow = date(2026, 12, 18)
        officer_alert, = self.alerts.list(OFFICER, tomorrow)
        reviewer_alert, = self.alerts.list(REVIEWER, tomorrow)
        self.assertEqual("overdue", officer_alert["phase"])
        self.assertEqual("reviewer", reviewer_alert["audience"])
        self.assertEqual([], self.alerts.list(OTHER, tomorrow))
        for wrong_account in (OTHER, REVIEWER):
            with self.assertRaisesRegex(RegisterError, "unavailable"):
                self.alerts.acknowledge(officer_alert["id"], wrong_account, tomorrow)
        result = self.alerts.acknowledge(officer_alert["id"], OFFICER, tomorrow)
        self.assertEqual("officer-one", result["acknowledged_by"])
        self.assertEqual(result, self.alerts.acknowledge(officer_alert["id"], OFFICER, tomorrow))
        self.assertEqual(4, len(self.register.get(1)["deadline_alerts"]))
        self.assertEqual(3, len(self.register.get(1, "officer-one")["deadline_alerts"]))

    def test_changes_retire_old_alerts_and_reopening_creates_a_new_cycle(self):
        direction_id = self.direction("2026-12-12")
        original, = self.alerts.list(OFFICER, TODAY)
        self.event(direction_id, "deadline", verified_due_date="2026-12-12", deadline_basis="Basis wording corrected")
        self.assertEqual(original["id"], self.alerts.list(OFFICER, TODAY)[0]["id"])
        self.event(direction_id, "assign", wing="Test Engineering", officer="officer-two")
        self.assertEqual([], self.alerts.list(OFFICER, TODAY))
        assigned, = self.alerts.list(OTHER, TODAY)
        self.assertNotEqual(original["id"], assigned["id"])
        with self.assertRaisesRegex(RegisterError, "unavailable"):
            self.alerts.acknowledge(original["id"], OFFICER, TODAY)

        self.event(direction_id, "deadline", verified_due_date="2026-12-13", deadline_basis="New court direction")
        amended, = self.alerts.list(OTHER, TODAY)
        self.assertNotEqual(assigned["id"], amended["id"])
        self.assertEqual("2026-12-13", amended["due_date"])
        self.event(direction_id, "complete", evidence_reference="SYNTHETIC-MEMO")
        self.assertEqual([], self.alerts.list(None, TODAY))
        self.event(direction_id, "reopen")
        reopened, = self.alerts.list(OTHER, TODAY)
        self.assertNotEqual(amended["id"], reopened["id"])

    def test_legal_review_notices_have_independent_dates_and_acknowledgments(self):
        record = self.direction("2026-12-09")
        compliance, = self.alerts.list(REVIEWER, TODAY)
        self.event(record, "legal_review", legal_review_choice="pending",
                   legal_review_by="2026-12-14", evidence_reference="Verified synthetic checkpoint")
        escalation, legal = self.alerts.list(REVIEWER, TODAY)
        self.assertEqual(compliance, escalation)
        self.assertEqual(("legal_review", "due_soon", "2026-12-14"), (legal["kind"], legal["phase"], legal["due_date"]))
        self.assertEqual([escalation, legal], self.alerts.list(REVIEWER, TODAY))
        self.assertEqual([], [item for item in self.alerts.list(OFFICER, TODAY) if item.get("kind") == "legal_review"])
        with self.assertRaisesRegex(RegisterError, "unavailable"):
            self.alerts.acknowledge(legal["id"], OFFICER, TODAY, legal_review=True)
        acknowledged = self.alerts.acknowledge(legal["id"], REVIEWER, TODAY, legal_review=True)
        self.assertEqual("test-reviewer", acknowledged["acknowledged_by"])
        self.assertEqual(acknowledged, self.alerts.acknowledge(legal["id"], REVIEWER, TODAY, legal_review=True))
        self.assertEqual(escalation, self.alerts.list(REVIEWER, TODAY)[0])

        self.event(record, "legal_review", legal_review_choice="appeal",
                   legal_review_by="2026-12-10", evidence_reference="Verified revised synthetic checkpoint")
        with self.assertRaisesRegex(RegisterError, "unavailable"):
            self.alerts.acknowledge(legal["id"], REVIEWER, TODAY, legal_review=True)
        _, revised = self.alerts.list(REVIEWER, TODAY)
        self.assertEqual(("due_today", None), (revised["phase"], revised["acknowledged_by"]))
        self.event(record, "complete", evidence_reference="Synthetic completion memo")
        self.assertEqual([], self.alerts.list(REVIEWER, TODAY))
        self.event(record, "reopen")
        _, reopened = self.alerts.list(REVIEWER, TODAY)
        self.assertNotEqual(revised["id"], reopened["id"])
        history = self.register.get(record)["deadline_alerts"]
        self.assertTrue(any(item.get("kind") == "legal_review" and item["acknowledged_by"] == "test-reviewer" for item in history))

    def test_legal_review_table_preserves_preexisting_compliance_acknowledgment(self):
        earlier = Path(self.directory.name) / "pre-legal-notices.sqlite3"
        start = SCHEMA.index("CREATE TABLE IF NOT EXISTS legal_review_alerts")
        end = SCHEMA.index("CREATE TABLE IF NOT EXISTS case_links", start)
        with closing(sqlite3.connect(earlier)) as db, db:
            db.executescript(SCHEMA[:start] + SCHEMA[end:])
            db.execute("""
                INSERT INTO directions(source_key, document_sha256, document_name, source_json, case_reference,
                    case_key, property_reference, direction, reviewer, review_note, wing, officer, due_date,
                    deadline_basis, status, created_at, updated_at)
                VALUES ('old-notice', 'synthetic', 'test.pdf', '{}', 'Old case', 'old case', '', 'Test direction',
                    'reviewer', '', 'Test Legal', 'officer-one', '2026-12-09', 'Test date', 'open', 'test', 'test')
            """)
            db.execute("""
                INSERT INTO deadline_alerts(id, direction_id, cycle, phase, audience, due_date, created_at,
                    acknowledged_at, acknowledged_by)
                VALUES (19, 1, 1, 'overdue', 'reviewer', '2026-12-09', 'test', '2026-12-10', 'earlier-reviewer')
            """)
        reopened = Register(earlier)
        compliance, = DeadlineAlerts(reopened).list(REVIEWER, TODAY)
        self.assertEqual((19, "earlier-reviewer"), (compliance["id"], compliance["acknowledged_by"]))
        self.assertEqual([], [item for item in reopened.get(1)["deadline_alerts"] if item.get("kind") == "legal_review"])

    def test_schema_addition_preserves_an_older_register(self):
        old_path = Path(self.directory.name) / "older.sqlite3"
        db = sqlite3.connect(old_path)
        try:
            old_schema = SCHEMA.split("CREATE TABLE IF NOT EXISTS deadline_alerts")[0]
            for column in ("    alert_cycle INTEGER NOT NULL DEFAULT 1,\n", "    deadline_calculation_json TEXT,\n",
                           "    case_filed_date TEXT,\n", "    direction_type TEXT NOT NULL DEFAULT 'unclassified',\n",
                           "    case_key TEXT NOT NULL,\n", "    layout_name TEXT,\n"):
                old_schema = old_schema.replace(column, "")
            db.executescript(old_schema)
            db.execute("""
                INSERT INTO directions(source_key, document_sha256, document_name, source_json,
                    case_reference, property_reference, direction, reviewer, review_note, wing,
                    officer, due_date, deadline_basis, status, created_at, updated_at)
                VALUES ('old', 'test', 'test.pdf', '{}', 'old case', '', 'test direction', 'reviewer', '',
                    'wing', 'officer-one', '2026-12-10', 'test basis', 'open', 'test', 'test')
            """)
            db.commit()
        finally:
            db.close()
        updated = Register(old_path)
        self.assertEqual("old case", updated.get(1)["case_reference"])
        self.assertIsNone(updated.get(1)["deadline_calculation"])
        self.assertIsNone(updated.get(1)["case_filed_date"])
        self.assertEqual("unclassified", updated.get(1)["direction_type"])
        self.assertIsNone(updated.get(1)["layout_name"])
        linked = updated.update_case_link(1, {
            "action": "verify", "actor": "test-reviewer", "related_case_reference": "CCC 42/2026",
            "kind": "contempt", "evidence_reference": "Synthetic docket",
        })
        self.assertEqual("CCC 42/2026", linked["case_links"][0]["related_case_reference"])
        self.assertEqual("due_today", DeadlineAlerts(updated).list(OFFICER, TODAY)[0]["phase"])

    def test_background_server_scan_writes_notices_without_opening_the_inbox(self):
        direction = self.direction(datetime.now(IST).date().isoformat())
        server = ReviewServer(("127.0.0.1", 0), self.register)
        scanned = threading.Event()
        actual_scan = server.alerts.scan

        def observe_scan():
            actual_scan()
            scanned.set()

        server.alerts.scan = observe_scan
        worker = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()
        try:
            self.assertTrue(scanned.wait(3))
            notice, = self.register.get(direction)["deadline_alerts"]
            self.assertEqual("due_today", notice["phase"])
            self.assertEqual("officer-one", notice["recipient"])
        finally:
            server.shutdown()
            worker.join(timeout=5)
            server.server_close()

    def test_pilot_snapshot_counts_verified_dates_current_notice_cycles_and_activity(self):
        path = Path(self.directory.name) / "pilot-metrics.sqlite3"
        accounts = PilotAccounts(path)
        accounts.add("test-reviewer", "reviewer", "Synthetic test password")
        accounts.add("officer-one", "officer", "Synthetic test password")
        accounts.add("officer-two", "officer", "Synthetic test password")
        self.register = Register(path)
        self.alerts = DeadlineAlerts(self.register)
        with patch("register.timestamp", return_value="2026-12-08T18:00:00.000+00:00"):
            first = self.direction("2026-12-17")
            second, _ = self.register.add({
                "decision": "verified", "document_name": "synthetic.pdf", "case_reference": "Another test case",
                "verified_direction": "Take a second synthetic action", "reviewer": "test-reviewer",
                "wing": "Test Planning", "officer": "officer-two", "verified_due_date": "2026-12-08",
                "deadline_basis": "Synthetic date basis",
            }, "second-digest", {"sources": [{"page": 1, "excerpt": "Second synthetic source"}]})
        with patch("deadline_alerts.timestamp", return_value="2026-12-09T18:40:00.000+00:00"):
            self.alerts.scan(TODAY)
        with patch("register.timestamp", return_value="2026-12-10T06:00:00.000+00:00"):
            self.register.record_event(first, {
                "action": "progress", "actor": "officer-one", "version": 1, "note": "Synthetic progress",
            }, "officer-one")
            self.event(first, "deadline", verified_due_date="2026-12-18", deadline_basis="Verified date correction")
            self.event(second, "legal_review", legal_review_choice="pending", legal_review_by="2026-12-11",
                       evidence_reference="Synthetic legal review memo")
        accounts.disable("officer-two")

        before = path.read_bytes()
        result = snapshot(path, date(2026, 12, 9), now=datetime(2026, 12, 10, 18, tzinfo=IST))
        self.assertEqual(before, path.read_bytes())
        self.assertEqual("local_pilot", result["register_mode"])
        self.assertEqual({"active_directions": 2, "with_verified_due_date": 2, "assigned_with_verified_due_date": 1,
                          "overdue_directions": 1}, result["deadlines"])
        self.assertEqual({"active_directions_with_notice": 1, "with_notice_before_due_day": 0,
                          "median_calendar_days_before_due_day": -2}, result["first_in_app_officer_notice"])
        self.assertEqual({"actions_recorded": 3, "directions_with_actions": 2, "enabled_reviewers_with_actions": 1,
                          "enabled_officers_with_actions": 1}, result["activity"])
        self.assertEqual(["Test Legal", "Test Planning"], [item["wing"] for item in result["by_current_wing"]])
        self.assertNotIn("officer-one", str(result))
        self.assertNotIn("Synthetic legal review memo", str(result))
