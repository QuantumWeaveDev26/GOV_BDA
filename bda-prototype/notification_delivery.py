"""Deliver current deadline alerts through configured email and messaging providers."""
import argparse
import base64
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from ai_extraction import NoRedirects
from deadline_alerts import DeadlineAlerts
from register import IST, Register, case_key, timestamp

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


def pending(alerts, contacts):
    for alert in alerts:
        if alert["acknowledged_at"]:
            continue
        kind = alert.get("kind", "compliance")
        for channel, address in endpoints(contacts, alert):
            key = sha256(json.dumps([case_key(alert["case_reference"]), alert["due_date"],
                                     kind, alert["phase"], channel, address]).encode()).hexdigest()
            yield key, kind, alert, channel, address


def deliver(register, contacts, send, today=None):
    alerts = DeadlineAlerts(register)
    local_today = today or datetime.now(IST).date()
    alerts.scan(local_today)
    with closing(register.connect()) as db, db:
        db.execute(SCHEMA)
        due = list(pending(alerts.current_notices(db, None, local_today), contacts))
        keys = {item[0] for item in due}
        db.executemany("UPDATE notification_logs SET status='cancelled', updated_at=? WHERE dedup_key=?",
                       [(timestamp(), row[0]) for row in db.execute(
                           "SELECT dedup_key FROM notification_logs WHERE status='queued'") if row[0] not in keys])
        db.executemany("INSERT OR IGNORE INTO notification_logs VALUES (?, ?, ?, ?, ?, 'queued', NULL, ?)",
                       [(key, kind, alert["id"], address, channel, timestamp())
                        for key, kind, alert, channel, address in due])
    counts = {"accepted": 0, "rejected": 0, "unknown": 0, "skipped": 0}
    for key, kind, alert, channel, address in due:
        with closing(register.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = pending(alerts.current_notices(db, None, local_today), contacts)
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


def provider(channel, address, body, key):
    if channel == "email":
        payload = json.dumps({"from": os.environ["BDA_RESEND_FROM"], "to": [address],
                              "subject": "BDA deadline notice", "text": body}).encode()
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
    if not args.deliver:
        print(json.dumps({"mode": "dry-run", "current_destinations": len(selected)}))
    else:
        required = {"email": ["BDA_RESEND_KEY", "BDA_RESEND_FROM"],
                    "sms": ["BDA_TWILIO_ACCOUNT_SID", "BDA_TWILIO_AUTH_TOKEN", "BDA_TWILIO_SMS_FROM"],
                    "whatsapp": ["BDA_TWILIO_ACCOUNT_SID", "BDA_TWILIO_AUTH_TOKEN", "BDA_TWILIO_WHATSAPP_FROM"]}
        missing = sorted({name for entry in selected for name in required[entry[3]] if not os.getenv(name)})
        if missing:
            parser.error("Missing variables: " + ", ".join(missing))
        print(json.dumps(deliver(register, contacts, provider)))
