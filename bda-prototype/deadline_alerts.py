"""Durable in-app notices for approved dates in the case register."""

from contextlib import closing
from datetime import datetime, timedelta

from register import DUE_SOON_DAYS, IST, LATEST_LEGAL_REVIEW_EVENT, RegisterError, due_state, timestamp


CURRENT_PHASE = """
    ((a.phase = 'overdue' AND a.due_date < :today)
      OR (a.phase = 'due_today' AND a.due_date = :today)
      OR (a.phase = 'due_soon' AND a.due_date > :today AND a.due_date <= :horizon))
"""
VISIBLE = f"""
    a.cycle = d.alert_cycle AND a.due_date = d.due_date
    AND d.status IN ('open', 'in_progress')
    AND {CURRENT_PHASE}
    AND (:audience IS NULL OR a.audience = :audience)
    AND (:recipient IS NULL OR (a.recipient = :recipient AND d.officer = :recipient))
"""
LEGAL_REVIEW_DATES = f"""
    SELECT directions.id, case_reference, wing, officer, directions.status,
        json_extract(e.changes_json, '$.legal_review.after.review_by') AS due_date,
        max(e.id, coalesce((SELECT max(id) FROM events
                           WHERE direction_id = directions.id AND action = 'reopen'), 0)) AS cycle_event_id
    FROM directions JOIN events e ON e.id = ({LATEST_LEGAL_REVIEW_EVENT})
    WHERE directions.status IN ('open', 'in_progress')
"""
LEGAL_ALERT_SOURCE = f"""
    legal_review_alerts a JOIN ({LEGAL_REVIEW_DATES}) d
        ON a.direction_id = d.id AND a.cycle_event_id = d.cycle_event_id AND a.due_date = d.due_date
"""


class DeadlineAlerts:
    def __init__(self, register):
        self.register = register

    def scan(self, today=None):
        today = today or datetime.now(IST).date()
        horizon = today + timedelta(days=DUE_SOON_DAYS)
        when = timestamp()
        with closing(self.register.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            directions = db.execute("""
                SELECT id, alert_cycle, status, officer, due_date FROM directions
                WHERE status IN ('open', 'in_progress') AND due_date <= ?
            """, (horizon.isoformat(),)).fetchall()
            alerts = []
            for row in directions:
                phase = due_state(row["due_date"], row["status"], today)
                identity = (row["id"], row["alert_cycle"], phase, row["due_date"], when)
                alerts.append((*identity, "officer", row["officer"]))
                if phase == "overdue":
                    alerts.append((*identity, "reviewer", None))
            db.executemany("""
                INSERT INTO deadline_alerts(direction_id, cycle, phase, due_date, created_at, audience, recipient)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(direction_id, cycle, phase, audience) DO NOTHING
            """, alerts)
            reviews = db.execute(f"""
                SELECT id, cycle_event_id, status, due_date
                FROM ({LEGAL_REVIEW_DATES}) WHERE due_date <= ?
            """, (horizon.isoformat(),)).fetchall()
            db.executemany("""
                INSERT INTO legal_review_alerts(direction_id, cycle_event_id, phase, due_date, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(direction_id, cycle_event_id, phase) DO NOTHING
            """, [
                (row["id"], row["cycle_event_id"], due_state(row["due_date"], row["status"], today), row["due_date"], when)
                for row in reviews
            ])

    @staticmethod
    def visibility(account, today):
        return {
            "today": today.isoformat(),
            "horizon": (today + timedelta(days=DUE_SOON_DAYS)).isoformat(),
            "audience": account["role"] if account else None,
            "recipient": account["username"] if account and account["role"] == "officer" else None,
        }

    def list(self, account, today=None):
        today = today or datetime.now(IST).date()
        self.scan(today)
        with closing(self.register.connect()) as db:
            return self.current_notices(db, account, today)

    def current_notices(self, db, account, today):
        params = self.visibility(account, today)
        rows = db.execute(f"""
            SELECT a.id, a.direction_id, a.phase, a.audience, a.recipient, a.due_date, a.created_at,
                a.acknowledged_at, a.acknowledged_by, d.case_reference, d.wing, d.officer
            FROM deadline_alerts a JOIN directions d ON d.id = a.direction_id
            WHERE {VISIBLE}
        """, params).fetchall()
        if not account or account["role"] == "reviewer":
            rows += db.execute(f"""
                SELECT a.id, a.direction_id, a.phase, 'reviewer' AS audience, NULL AS recipient,
                    a.due_date, a.created_at, a.acknowledged_at, a.acknowledged_by,
                    d.case_reference, d.wing, d.officer, 'legal_review' AS kind
                FROM {LEGAL_ALERT_SOURCE}
                WHERE {CURRENT_PHASE}
            """, params).fetchall()
        ordered = sorted(rows, key=lambda row: (row["acknowledged_at"] is not None, row["due_date"], -row["id"]))
        return [dict(row) for row in ordered]

    def acknowledge(self, alert_id, account, today=None, *, legal_review=False):
        today = today or datetime.now(IST).date()
        if legal_review and account and account["role"] != "reviewer":
            raise RegisterError("This alert is unavailable. Refresh your alerts.", status=404)
        if legal_review:
            table, source, visible = "legal_review_alerts", LEGAL_ALERT_SOURCE, CURRENT_PHASE
        else:
            table, source, visible = "deadline_alerts", "deadline_alerts a JOIN directions d ON d.id = a.direction_id", VISIBLE
        params = dict(self.visibility(account, today), id=alert_id)
        with closing(self.register.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(f"""
                SELECT a.acknowledged_at, a.acknowledged_by
                FROM {source}
                WHERE a.id = :id AND {visible}
            """, params).fetchone()
            if row is None:
                raise RegisterError("This alert is unavailable. Refresh your alerts.", status=404)
            if row["acknowledged_at"]:
                return dict(row)
            values = {"acknowledged_at": timestamp(), "acknowledged_by": account["username"] if account else "Legal Cell reviewer"}
            db.execute(f"UPDATE {table} SET acknowledged_at = :acknowledged_at, acknowledged_by = :acknowledged_by WHERE id = :id",
                       dict(values, id=alert_id))
            return values
