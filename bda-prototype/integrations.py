"""Operator-run BDA staging bridge. No network access unless --deliver is explicit."""
import argparse
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from ai_extraction import NoRedirects
from deadline_alerts import DeadlineAlerts
from register import Register, IST, timestamp


OPERATIONS = {"efile": "createEFile", "draft": "draftForApproval", "legal-record": "upsertLegalRecord"}


def envelope(operation, payload):
    packet = {"schema": "bda.bridge.v1", "operation": operation, "payload": payload}
    packet["idempotencyKey"] = sha256(json.dumps(packet, sort_keys=True).encode()).hexdigest()
    return packet


def public_preview(row, candidate):
    data = {"subject": "Court compliance · " + row["case_number"], "case_reference": row["case_number"],
            "document_sha256": row["digest"], "direction": candidate["wording"], "due_date": None,
            "action_taken_note": None, "projected_date": candidate["projected"], "pages": candidate["pages"],
            "status": "unverified", "cnr": row["cnr"], "source": row["url"]}
    return dict(envelope(OPERATIONS["efile"], data), mode="demo-preview-only")


def handoff(row, kind):
    if not row.get("reviewer"):
        raise ValueError("A verified reviewer is required.")
    data = {key: row.get(key) for key in (
        "case_reference", "id", "document_sha256", "reviewer", "wing", "officer"
    )}
    data["subject"] = "Court compliance · " + row["case_reference"]
    if kind == "efile":
        action = next((event for event in reversed(row.get("events", []))
                       if event["action"] in {"progress", "complete", "reopen", "supersede"}), None)
        data.update(direction=row["direction"], due_date=row.get("due_date"),
                    action_taken_note=action["note"] if action else None,
                    action_taken_at=action["occurred_at"] if action else None,
                    action_taken_by=action["actor"] if action else None,
                    evidence_reference=action["evidence_reference"] or None if action else None,
                    status=row["status"])
    if kind != "efile":
        data.update({key: row.get(key) for key in ("direction", "due_date", "property_reference", "layout_name")})
        data["decision"] = row.get("legal_review", {}).get("choice")
    if kind == "legal-record":
        data.update(status=row["status"], updated_at=row["updated_at"])
    return envelope(OPERATIONS[kind], data)


def nic_preview(row):
    if not row.get("reviewer"):
        raise ValueError("A verified reviewer is required.")
    return {
        "mode": "preview-only",
        "mapping": "BDA proposed NIC field mapping",
        "payload": {
            "FileNo": None,
            "Subject": "Court compliance · " + row["case_reference"],
            "OperativeDirection": row["direction"],
            "DueDate": row["due_date"],
            "WingOfficer": row.get("officer") or None,
        },
        "caseLinks": [link for link in row.get("case_links", []) if not link.get("withdrawn_at")],
        "caseReference": row["case_reference"],
        "directionId": row["id"],
    }


def notices(register, today=None):
    today = today or datetime.now(IST).date()
    alerts = DeadlineAlerts(register)
    alerts.scan(today)
    with closing(register.connect()) as db:
        current = alerts.current_notices(db, None, today)
    for alert in current:
        if alert["acknowledged_at"]:
            continue
        for channel in ("email", "sms"):
            yield envelope("deadlineNotice", {
                "channel": channel, "recipient": alert["recipient"] or "legal-cell",
                "kind": alert.get("kind", "compliance"), "noticeId": alert["id"],
                "createdAt": alert["created_at"], "phase": alert["phase"], "dueDate": alert["due_date"],
                "message": f"BDA: {alert['phase'].replace('_', ' ')} ({alert['due_date']} IST). Check the compliance register."
            })


def send(packet):
    if packet.get("operation") == "deadlineNotice" and os.getenv("BDA_NOTIFICATIONS_ENABLED") != "1":
        raise ValueError("Outbound notifications paused")
    if packet.get("mode") == "demo-preview-only" or packet["payload"].get("status") == "unverified":
        raise ValueError("Unverified previews cannot be delivered.")
    prefix = {"deadlineNotice": "NOTICES", "upsertLegalRecord": "RECORDS"}.get(packet["operation"], "EOFFICE")
    url = os.getenv("BDA_" + prefix + "_URL", "")
    token = os.getenv("BDA_" + prefix + "_TOKEN", "")
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or parts.query or parts.fragment or not token.strip()):
        raise ValueError(f"Configure an approved HTTPS {prefix} endpoint and token.")
    request = Request(url, json.dumps(packet, ensure_ascii=False).encode(), headers={
        "Content-Type": "application/json", "Authorization": "Bearer " + token,
        "Idempotency-Key": packet["idempotencyKey"]})
    with build_opener(NoRedirects()).open(request, timeout=12) as response:
        if not 200 <= response.status < 300:
            raise OSError("Gateway did not accept the packet.")


def deliver(register, packets):
    accepted = failed = 0
    with closing(register.connect()) as db:
        db.execute("CREATE TABLE IF NOT EXISTS bridge_receipts (key TEXT PRIMARY KEY, accepted_at TEXT)")
        for packet in packets:
            key = packet["idempotencyKey"]
            if db.execute("SELECT 1 FROM bridge_receipts WHERE key=?", (key,)).fetchone():
                continue
            try:
                send(packet)
            except OSError:
                failed += 1
                continue
            with db:
                db.execute("INSERT OR IGNORE INTO bridge_receipts VALUES (?,?)", (key, timestamp()))
            accepted += 1
    return {"accepted": accepted, "failed": failed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--deliver", action="store_true", help="Submit to approved gateway.")
    parser.add_argument("--kind", choices=[*OPERATIONS, "notices"], required=True)
    parser.add_argument("--direction", type=int)
    parser.add_argument("--watch", action="store_true", help="Poll current notices once a minute.")
    args = parser.parse_args()
    if args.watch and (not args.deliver or args.kind != "notices"):
        parser.error("--watch requires --deliver --kind notices.")
    if not args.db.is_file() or (args.kind != "notices" and not args.direction):
        parser.error("Choose an existing register and a direction ID for document exports.")
    register = Register(args.db)
    if args.deliver:
        from pilot_access import has_pilot_accounts
        with closing(register.connect()) as db:
            if not has_pilot_accounts(db):
                parser.error("Delivery is disabled for the demo register.")
    if args.watch:
        while True:
            print(json.dumps(deliver(register, notices(register))), flush=True)
            time.sleep(60)
    packets = notices(register) if args.kind == "notices" else [handoff(register.get(args.direction), args.kind)]
    if args.deliver:
        result = deliver(register, packets)
        print(json.dumps(result))
        raise SystemExit(int(bool(result["failed"])))
    print(json.dumps(list(packets), indent=2))
