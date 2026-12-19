import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import notification_delivery as mail
import sms_probe


class DeliveryTests(unittest.TestCase):
    @patch.dict(os.environ, {"BDA_SMTP_HOST": "email-smtp.ap-south-1.amazonaws.com",
                             "BDA_SMTP_FROM": "test@Gmail.com", "BDA_RESEND_KEY": "example",
                             "BDA_RESEND_FROM": "example@example.org"}, clear=True)
    def test_gmail_via_ses_blocked_before_network(self):
        self.assertEqual(mail.smtp_blocker(), "ses_cannot_sign_gmail_domain")
        self.assertNotIn("email", mail.configured_channels())
        with self.assertRaisesRegex(ValueError, "ses_cannot_sign"):
            mail.send_smtp_email("recipient@example.org", "test", "test", "key")

    @patch.dict(os.environ, {"BDA_SMTP_HOST": "smtp.gmail.com", "BDA_SMTP_USER": "user@gmail.com",
                             "BDA_SMTP_PASS": "fixture", "BDA_SMTP_FROM": "other@gmail.com"}, clear=True)
    def test_gmail_account_and_tls(self):
        self.assertFalse(mail.email_provider_configured())
        os.environ["BDA_SMTP_FROM"] = "user@gmail.com"
        self.assertTrue(mail.email_provider_configured())
        os.environ["BDA_SMTP_STARTTLS"] = "0"
        self.assertFalse(mail.email_provider_configured())

    def test_ses_acceptance_reference(self):
        with patch("smtplib.SMTP.data", return_value=(250, b"Ok 123456789012345-0000")):
            smtp = mail.ReceiptSMTP()
            smtp.data("test")
            self.assertEqual("123456789012345-0000", smtp.acceptance_id)

    @patch("sns_sms.client")
    def test_probe_restricted_to_verified_sandbox_and_fixed_content(self, client):
        sns = client.return_value
        phone = "+919000000001"
        sns.get_sms_sandbox_account_status.return_value = {"IsInSandbox": True}
        sns.list_sms_sandbox_phone_numbers.return_value = {"PhoneNumbers": [{"PhoneNumber": phone, "Status": "Verified"}]}
        sns.check_if_phone_number_is_opted_out.return_value = {"isOptedOut": False}
        sns.publish.return_value = {"MessageId": "test-only"}
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "probe.db"
            self.assertTrue(sms_probe.probe(db, phone)["eligible"])
            self.assertFalse(sms_probe.probe(db, "+919000000002", send=True)["eligible"])
            sns.check_if_phone_number_is_opted_out.return_value = {"isOptedOut": True}
            self.assertFalse(sms_probe.probe(db, phone, send=True)["eligible"])
            sns.check_if_phone_number_is_opted_out.return_value = {"isOptedOut": False}
            self.assertFalse(db.exists())
            self.assertEqual(sms_probe.probe(db, phone, send=True)["state"], "accepted")
            self.assertEqual(sms_probe.probe(db, phone, send=True)["previous"], "accepted")
            sns.publish.assert_called_once()
            self.assertEqual(sns.publish.call_args.kwargs["Message"], sms_probe.TEXT)
            sns.get_sms_sandbox_account_status.return_value = {"IsInSandbox": False}
            self.assertFalse(sms_probe.probe(db, phone, send=True)["eligible"])

    def test_pilot_checks_verify_source_and_receipt_without_case_content(self):
        from hashlib import sha256
        import pilot_checks
        from register import Register
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "register.sqlite3"
            reg = Register(path)
            digest = sha256(b"sample").hexdigest()
            pdf = root / (digest + ".pdf")
            pdf.write_bytes(b"sample")
            reg.save_review(digest, {"id": "D01", "sources": []}, "private-reviewer", {"decision": "pending"})
            result = pilot_checks.collect(path, root)
            self.assertEqual(result["source_pdfs"]["matching_hash"], 1)
            self.assertEqual(result["review_chains"]["complete"], 1)
            self.assertNotIn("private-reviewer", str(result))
            pdf.write_bytes(b"replaced")
            self.assertEqual(pilot_checks.collect(path, root)["source_pdfs"]["matching_hash"], 0)
