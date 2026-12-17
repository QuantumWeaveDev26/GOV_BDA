"""Capture email and SMS messages in the local staging register."""

import argparse
import json
from contextlib import closing
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from deadline_alerts import DeadlineAlerts
from register import IST, Register, timestamp


def messages(alert):
    recipient = alert["recipient"] or "legal-cell"
    message = f"BDA staging: open the register to review a {alert['phase']} notice for {alert['due_date']} (IST)."
    email = EmailMessage()
    email["From"] = "staging@bda.invalid"
    email["To"] = "inbox@bda.invalid"
    email["Subject"] = "BDA staging deadline notice"
    email.set_content(message)
    yield "email", recipient, email.as_string()
    yield "sms", recipient, json.dumps({"recipient": recipient, "message": message})


def capture(register, today=None):
    today = today or datetime.now(IST).date()
    alerts = DeadlineAlerts(register)
    alerts.scan(today)
    with closing(register.connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        current = alerts.current_notices(db, None, today)
        db.execute("""
            CREATE TABLE IF NOT EXISTS staging_messages (
                kind TEXT, alert_id INTEGER, channel TEXT, recipient TEXT,
                payload TEXT, captured_at TEXT,
                PRIMARY KEY (kind, alert_id, channel)
            )
        """)
        before = db.total_changes
        captured_at = timestamp()
        db.executemany("""
            INSERT INTO staging_messages VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT DO NOTHING
        """, [(alert.get("kind", "compliance"), alert["id"], channel, recipient, payload, captured_at)
              for alert in current for channel, recipient, payload in messages(alert)])
        return {"mode": "sandbox", "visible_alerts": len(current), "new_messages": db.total_changes - before}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("Choose an existing staging register.")
    print(json.dumps(capture(Register(args.db))))
