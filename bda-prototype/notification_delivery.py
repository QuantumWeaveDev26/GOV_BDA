"""Deliver current deadline alerts through configured email and messaging providers."""
import argparse
import base64
from contextlib import closing
from datetime import date, datetime
import sns_sms
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import smtplib
import ssl
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from ai_extraction import NoRedirects
from deadline_alerts import DeadlineAlerts
from register import IST, Register, case_key, timestamp
from staging_delivery import capture as capture_sandbox

SCHEMA = """
CREATE TABLE IF NOT EXISTS notification_logs (
    dedup_key TEXT PRIMARY KEY, kind TEXT NOT NULL, alert_id INTEGER NOT NULL,
    recipient TEXT NOT NULL, channel TEXT NOT NULL, status TEXT NOT NULL,
    provider_id TEXT, updated_at TEXT NOT NULL
)
"""


def endpoints(contacts, alert):
    key = alert["recipient"] if alert["audience"] == "officer" else "legal-cell"
    for channel, address in contacts.get(key, {}).items():
        if channel == "email" and re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", address):
            yield channel, address.casefold()
        elif channel in {"sms", "whatsapp"} and re.fullmatch(r"\+[1-9][0-9]{7,14}", address):
            yield channel, address


def enabled():
    return os.getenv("BDA_NOTIFICATIONS_ENABLED") == "1"


def pending(alerts, contacts, today=None):
    for alert in alerts:
        if alert["acknowledged_at"]:
            continue
        kind = alert.get("kind", "compliance")
        tier = alert["phase"]
        if tier == "due_soon" and today and os.getenv("BDA_EXTRA_REMINDERS") == "1":
            days = (date.fromisoformat(alert["due_date"]) - today).days
            if days <= 3:
                tier = "one_day" if days == 1 else "three_days"
        for channel, address in endpoints(contacts, alert):
            key = sha256(json.dumps([case_key(alert["case_reference"]), alert["due_date"],
                                     kind, tier, channel, address]).encode()).hexdigest()
            yield key, kind, alert, channel, address


def deliver(register, contacts, send, today=None, *, channels=None):
    alerts = DeadlineAlerts(register)
    local_today = today or datetime.now(IST).date()
    alerts.scan(local_today)
    with closing(register.connect()) as db, db:
        db.execute(SCHEMA)
        due = [item for item in pending(alerts.current_notices(db, None, local_today), contacts, local_today)
               if channels is None or item[3] in channels]
        keys = {item[0] for item in due}
        db.executemany("UPDATE notification_logs SET status='cancelled', updated_at=? WHERE dedup_key=?",
                       [(timestamp(), row[0]) for row in db.execute(
                           "SELECT dedup_key, channel FROM notification_logs WHERE status='queued'")
                        if row[0] not in keys and (channels is None or row[1] in channels)])
        db.executemany("INSERT OR IGNORE INTO notification_logs VALUES (?, ?, ?, ?, ?, 'queued', NULL, ?)",
                       [(key, kind, alert["id"], address, channel, timestamp())
                        for key, kind, alert, channel, address in due])
    counts = {"accepted": 0, "rejected": 0, "unknown": 0, "skipped": 0}
    for key, kind, alert, channel, address in due:
        with closing(register.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = pending(alerts.current_notices(db, None, local_today), contacts, local_today)
            if not any(item[0] == key and item[2]["id"] == alert["id"] for item in current):
                db.execute("UPDATE notification_logs SET status='cancelled', updated_at=? WHERE dedup_key=? AND status='queued'",
                           (timestamp(), key))
                counts["skipped"] += 1
                continue
            claimed = db.execute("""UPDATE notification_logs SET status='sending', alert_id=?, updated_at=?
                                    WHERE dedup_key=? AND status IN ('queued','cancelled')""",
                                 (alert["id"], timestamp(), key)).rowcount
        if not claimed:
            counts["skipped"] += 1
            continue
        provider_id = None
        try:
            body = f"BDA deadline notice. {alert['phase'].replace('_', ' ')}. Due {alert['due_date']} IST. Check your register."
            provider_id = send(channel, address, body, key)
            status = "accepted"
        except HTTPError as error:
            status = "rejected" if 400 <= error.code < 500 and error.code != 408 else "unknown"
        except (OSError, ValueError, KeyError):
            status = "unknown"
        with closing(register.connect()) as db, db:
            db.execute("UPDATE notification_logs SET status=?,provider_id=?,updated_at=? WHERE dedup_key=?",
                       (status, provider_id, timestamp(), key))
        counts[status] += 1
    return counts


def smtp_configured():
    return bool(os.environ.get("BDA_SMTP_HOST", "").strip() and (
        os.environ.get("BDA_SMTP_FROM", "").strip() or os.environ.get("BDA_SMTP_USER", "").strip()
    ))


def smtp_blocker():
    host = os.getenv("BDA_SMTP_HOST", "").strip().lower().rstrip(".")
    sender = (os.getenv("BDA_SMTP_FROM") or os.getenv("BDA_SMTP_USER", "")).strip().lower()
    if not host:
        return "missing_host"
    if not re.fullmatch(r"[^@<>\s]+@[a-z0-9.-]+\.[a-z]+", sender):
        return "invalid_from"
    port = os.getenv("BDA_SMTP_PORT", "587").strip()
    if not re.fullmatch(r"[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
        return "unsupported_port"
    if host not in {"localhost", "127.0.0.1"} and os.getenv("BDA_SMTP_PORT") != "465" and os.getenv("BDA_SMTP_STARTTLS", "1").strip() == "0":
        return "tls_required"
    if host.startswith("email-smtp.") and host.endswith(".amazonaws.com"):
        if sender.split("@")[1] in {"gmail.com", "googlemail.com"}:
            return "ses_cannot_sign_gmail_domain"
        if not os.getenv("BDA_SMTP_USER", "").strip() or not os.getenv("BDA_SMTP_PASS", "").strip():
            return "missing_ses_credentials"
    if host == "smtp.gmail.com":
        if sender != os.getenv("BDA_SMTP_USER", "").strip().lower() or not os.getenv("BDA_SMTP_PASS", "").strip():
            return "gmail_requires_matching_authenticated_sender"
    return None


def email_provider_configured():
    if os.getenv("BDA_SMTP_HOST", "").strip():
        return smtp_blocker() is None
    return bool(os.getenv("BDA_RESEND_KEY", "").strip() and os.getenv("BDA_RESEND_FROM", "").strip())


class ReceiptMixin:
    """Keep the provider's final acceptance ID separately from a local Message-ID."""
    def data(self, msg):
        code, reply = super().data(msg)
        match = re.fullmatch(rb"Ok ([a-zA-Z0-9-]{12,128})", reply.strip())
        if code == 250 and match:
            self.acceptance_id = match[1].decode("ascii")
        return code, reply


class ReceiptSMTP(ReceiptMixin, smtplib.SMTP):
    pass


class ReceiptSMTPSSL(ReceiptMixin, smtplib.SMTP_SSL):
    pass


def send_smtp_email(address, subject, body, key):
    """Send a real TLS-encrypted email via AWS SES Mumbai, Gmail SMTP, or any standard SMTP relay."""
    blocker = smtp_blocker()
    if blocker:
        raise ValueError(blocker)
    host = os.environ["BDA_SMTP_HOST"].strip()
    port = int(os.environ.get("BDA_SMTP_PORT", "587"))
    username = os.environ.get("BDA_SMTP_USER", "").strip()
    password = os.environ.get("BDA_SMTP_PASS", "").strip()
    sender = (os.environ.get("BDA_SMTP_FROM") or username).strip()
    if not sender:
        raise ValueError("Set BDA_SMTP_FROM or BDA_SMTP_USER for SMTP delivery.")
    msg = EmailMessage()
    msg["From"] = sender
    msg["Date"] = formatdate(localtime=False, usegmt=True)
    msg["To"] = address
    msg["Subject"] = subject
    msg_id = make_msgid(domain=sender.split("@", 1)[-1] if "@" in sender else "kavach.local")
    msg["Message-ID"] = msg_id
    msg["X-KAVACH-Idempotency-Key"] = key
    msg.set_content(body)
    context = ssl.create_default_context()
    if port == 465:
        with ReceiptSMTPSSL(host, port, timeout=12, context=context) as client:
            if username:
                client.login(username, password)
            client.send_message(msg)
    else:
        with ReceiptSMTP(host, port, timeout=12) as client:
            client.ehlo()
            if os.environ.get("BDA_SMTP_STARTTLS", "1").strip() != "0":
                client.starttls(context=context)
                client.ehlo()
            if username:
                client.login(username, password)
            client.send_message(msg)
    acceptance_id = getattr(client, "acceptance_id", None)
    if isinstance(acceptance_id, str) and host.startswith("email-smtp."):
        return "ses:" + acceptance_id
    return f"smtp:{msg_id.strip('<>')}"


def provider(channel, address, body, key, *, subject="BDA deadline notice"):
    if not enabled():
        raise ValueError("Outbound notifications paused")
    if channel == "sms" and os.getenv("BDA_SMS_PROVIDER", "twilio") != "twilio":
        return sns_sms.publish(address, body)
    if channel == "email":
        if os.getenv("BDA_SMTP_HOST", "").strip():
            return send_smtp_email(address, subject, body, key)
        payload = json.dumps({"from": os.environ["BDA_RESEND_FROM"], "to": [address],
                              "subject": subject, "text": body}).encode()
        req = Request("https://api.resend.com/emails", payload, {
            "Authorization": "Bearer " + os.environ["BDA_RESEND_KEY"],
            "Content-Type": "application/json", "Idempotency-Key": key,
        })
        field = "id"
    else:
        account = os.environ["BDA_TWILIO_ACCOUNT_SID"]
        if not re.fullmatch(r"AC[0-9a-fA-F]{32}", account):
            raise ValueError("Invalid Twilio account SID")
        token = os.environ["BDA_TWILIO_AUTH_TOKEN"]
        sender = os.environ["BDA_TWILIO_WHATSAPP_FROM" if channel == "whatsapp" else "BDA_TWILIO_SMS_FROM"]
        prefix = "whatsapp:" if channel == "whatsapp" else ""
        payload = urlencode({"From": sender, "To": prefix + address, "Body": body}).encode()
        authorization = base64.b64encode(f"{account}:{token}".encode()).decode()
        req = Request(f"https://api.twilio.com/2010-04-01/Accounts/{account}/Messages.json", payload,
                      {"Authorization": "Basic " + authorization, "Content-Type": "application/x-www-form-urlencoded"})
        field = "sid"
    with build_opener(NoRedirects()).open(req, timeout=12) as response:
        return str(json.load(response)[field])


def configured_channels():
    channels = {"email"} if email_provider_configured() else set()
    if os.getenv("BDA_TWILIO_ACCOUNT_SID") and os.getenv("BDA_TWILIO_AUTH_TOKEN"):
        for channel in ("sms", "whatsapp"):
            if os.getenv(f"BDA_TWILIO_{channel.upper()}_FROM"):
                channels.add(channel)
    if os.getenv("BDA_SMS_PROVIDER", "twilio") != "twilio":
        channels.discard("sms")
        if os.getenv("BDA_SMS_PROVIDER") == "sns" and not sns_sms.missing_settings():
            channels.add("sms")
    return channels


def deliver_with_fallback(register, contacts, *, today=None, send=None):
    """Deliver deadline alerts via SMTP/Resend when configured, always keeping sandbox outbox as fallback."""
    channels = None if send is not None else configured_channels()
    if not enabled() or not contacts or channels == set():
        sandbox = capture_sandbox(register, today=today)
        return {"mode": "sandbox_fallback", "sandbox": sandbox, "live": None}
    has_unconfigured_destinations = channels is not None and any(
        item[3] not in channels for item in pending(DeadlineAlerts(register).list(None, today), contacts))
    counts = deliver(register, contacts, send or provider, today=today, channels=channels)
    if has_unconfigured_destinations or counts["unknown"] or counts["rejected"]:
        sandbox = capture_sandbox(register, today=today)
        return {"mode": "live_with_sandbox_fallback", "live": counts, "sandbox": sandbox}
    return {"mode": "live", "live": counts, "sandbox": None}


def notify_assignment(register, contacts, record, *, actor, public_origin=None, send=None):
    """Send an immediate assignment email (or capture in sandbox outbox) when a direction is assigned."""
    officer = record.get("officer") or ""
    email_targets = [addr for ch, addr in endpoints(contacts or {}, {"audience": "officer", "recipient": officer}) if ch == "email"]
    if not email_targets:
        email_targets = [addr for ch, addr in endpoints(contacts or {}, {"audience": "reviewer", "recipient": None}) if ch == "email"]
    due = record.get("due_date") or "Unconfirmed (verify starting event date)"
    link = f"{public_origin.rstrip('/')}/register#direction-{record['id']}" if public_origin else f"/register#direction-{record['id']}"
    subject = f"KAVACH BDA Assignment · {record['case_reference']} ({record['wing']})"
    body = (
        f"A court direction has been assigned in KAVACH (BDA Court Compliance Monitor).\n\n"
        f"Case Reference : {record['case_reference']}\n"
        f"Responsible Wing: {record['wing']}\n"
        f"Assigned Officer: {officer}\n"
        f"Verified Due Date: {due}\n"
        f"Assigned By     : {actor}\n"
        f"Register Link   : {link}\n\n"
        "Sign in to KAVACH to review the source and direction.\n"
    )
    key = sha256(json.dumps(["assignment", record["id"], officer, record.get("updated_at") or ""]).encode()).hexdigest()
    delivered = []
    if enabled() and email_targets and (send is not None or email_provider_configured()):
        sender = send or (lambda ch, addr, txt, k: provider(ch, addr, txt, k, subject=subject))
        for address in email_targets:
            recipient_key = sha256(f"{key}|{address}".encode()).hexdigest()
            with closing(register.connect()) as db, db:
                db.execute(SCHEMA)
                claimed = db.execute(
                    "INSERT OR IGNORE INTO notification_logs VALUES (?, 'assignment', ?, ?, 'email', 'sending', NULL, ?)",
                    (recipient_key, record["id"], address, timestamp())).rowcount
            if not claimed:
                delivered.append({"recipient": address, "status": "skipped"})
                continue
            pid = None
            try:
                pid = sender("email", address, body, recipient_key)
                status = "accepted"
            except HTTPError as error:
                status = "rejected" if 400 <= error.code < 500 and error.code != 408 else "unknown"
            except (OSError, ValueError, KeyError):
                status = "unknown"
            with closing(register.connect()) as db, db:
                db.execute("UPDATE notification_logs SET status=?,provider_id=?,updated_at=? WHERE dedup_key=?",
                           (status, pid, timestamp(), recipient_key))
            delivered.append({"recipient": address, "status": status, "provider_id": pid})
    if not delivered or any(item["status"] in {"rejected", "unknown"} for item in delivered):
        with closing(register.connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS staging_messages (
                    kind TEXT, alert_id INTEGER, channel TEXT, recipient TEXT,
                    payload TEXT, captured_at TEXT,
                    PRIMARY KEY (kind, alert_id, channel)
                )
            """)
            db.execute(
                "INSERT OR REPLACE INTO staging_messages VALUES (?, ?, ?, ?, ?, ?)",
                ("assignment", record["id"], "email", officer or "legal-cell", f"Subject: {subject}\n\n{body}", timestamp()),
            )
        return {"mode": "sandbox_fallback", "delivered": delivered}
    return {"mode": "live", "delivered": delivered}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--contacts", type=Path, required=True)
    parser.add_argument("--deliver", action="store_true")
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Choose an existing staging register.")
    contacts = json.loads(args.contacts.read_text(encoding="utf-8-sig"))
    register = Register(args.db)
    selected = list(pending(DeadlineAlerts(register).list(None), contacts))
    if args.deliver and not enabled():
        parser.error("Notifications paused. Set BDA_NOTIFICATIONS_ENABLED=1 to allow delivery.")
    if not args.deliver:
        print(json.dumps({"mode": "dry-run", "current_destinations": len(selected), "smtp_configured": smtp_configured(), "smtp_blocker": smtp_blocker(),
                          "enabled": enabled(), "configured_channels": sorted(configured_channels()),
                          "sns_missing": sns_sms.missing_settings() if os.getenv("BDA_SMS_PROVIDER") == "sns" else []}))
    else:
        missing = sorted({entry[3] for entry in selected if entry[3] not in configured_channels()})
        if missing:
            parser.error("Configure a provider for each selected channel: " + ", ".join(missing))
        print(json.dumps(deliver_with_fallback(register, contacts)))
