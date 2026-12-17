"""Read an aggregate snapshot of the BDA register for pilot measurement."""

import argparse
import json
import sqlite3
from contextlib import closing
from datetime import date, datetime, time, timezone
from pathlib import Path
from statistics import median

from pilot_access import has_pilot_accounts
from register import IST, due_state


def deadline_counts(directions, today, officers):
    dated = [row for row in directions if row["due_date"]]
    return {
        "active_directions": len(directions),
        "with_verified_due_date": len(dated),
        "assigned_with_verified_due_date": sum(
            bool(row["officer"]) if officers is None else row["officer"] in officers for row in dated
        ),
        "overdue_directions": sum(due_state(row["due_date"], row["status"], today) == "overdue" for row in dated),
    }


def snapshot(path, since=None, *, now=None):
    source = path.resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(source, uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        active = db.execute("""
            SELECT wing, officer, due_date, status FROM directions
            WHERE status IN ('open', 'in_progress')
        """).fetchall()
        captured = (now or datetime.now(IST)).astimezone(IST)
        today = captured.date()
        if since and since > today:
            raise ValueError("The activity start date must be today or earlier.")
        upper = captured.astimezone(timezone.utc).isoformat(timespec="milliseconds")
        lower = (datetime.combine(since, time.min, IST).astimezone(timezone.utc).isoformat(timespec="milliseconds")
                 if since else None)
        accounts = None
        if has_pilot_accounts(db):
            accounts = {row["username"]: row["role"] for row in db.execute(
                "SELECT username, role FROM pilot_accounts WHERE enabled = 1"
            )}
        activity = db.execute("""
            SELECT COUNT(*) AS actions, COUNT(DISTINCT direction_id) AS directions
            FROM events WHERE (:start IS NULL OR occurred_at >= :start) AND occurred_at <= :end
        """, {"start": lower, "end": upper}).fetchone()
        actors = {row["actor"] for row in db.execute("""
            SELECT DISTINCT actor FROM events
            WHERE (:start IS NULL OR occurred_at >= :start) AND occurred_at <= :end
        """, {"start": lower, "end": upper})} if accounts is not None else set()
        first_notices = db.execute("""
            SELECT d.due_date, MIN(a.created_at) AS first_at
            FROM directions d JOIN deadline_alerts a ON a.direction_id = d.id
            WHERE d.status IN ('open', 'in_progress') AND a.cycle = d.alert_cycle AND a.due_date = d.due_date
                AND a.audience = 'officer' AND a.recipient = d.officer AND a.created_at <= ?
            GROUP BY d.id, d.due_date
        """, (upper,)).fetchall()

    officers = {name for name, role in accounts.items() if role == "officer"} if accounts is not None else None
    wings = {}
    for row in active:
        wings.setdefault(row["wing"], []).append(row)
    lead_days = [
        (date.fromisoformat(row["due_date"]) - datetime.fromisoformat(row["first_at"]).astimezone(IST).date()).days
        for row in first_notices
    ]
    return {
        "captured_at_ist": captured.isoformat(timespec="seconds"),
        "register_mode": "local_pilot" if accounts is not None else "demo",
        "activity_since_ist": since.isoformat() if since else None,
        "deadlines": deadline_counts(active, today, officers),
        "by_current_wing": [
            {"wing": wing, **deadline_counts(rows, today, officers)} for wing, rows in sorted(wings.items())
        ],
        "first_in_app_officer_notice": {
            "active_directions_with_notice": len(lead_days),
            "with_notice_before_due_day": sum(days > 0 for days in lead_days),
            "median_calendar_days_before_due_day": median(lead_days) if lead_days else None,
        },
        "activity": {
            "actions_recorded": activity["actions"],
            "directions_with_actions": activity["directions"],
            "enabled_reviewers_with_actions": sum(accounts.get(actor) == "reviewer" for actor in actors)
            if accounts is not None else None,
            "enabled_officers_with_actions": sum(accounts.get(actor) == "officer" for actor in actors)
            if accounts is not None else None,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path, help="Path to the rehearsal or approved pilot register.")
    parser.add_argument("--since", type=date.fromisoformat, help="Start date for activity counts in India Standard Time.")
    args = parser.parse_args()
    try:
        report = snapshot(args.db, args.since)
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(2, f"Could not read pilot metrics. {exc}\n")
    print(json.dumps(report, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
