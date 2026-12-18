"""Store locally reviewed directions and their action history in SQLite."""

import hashlib
import hmac
import json
import re
import sqlite3
import unicodedata
from contextlib import closing
from datetime import date, datetime, timedelta, timezone


IST = timezone(timedelta(hours=5, minutes=30))
DUE_SOON_DAYS = 7
DIRECTION_TYPES = {
    "unclassified": "Unclassified",
    "representation": "Representation or application",
    "report": "Action-taken or status report",
    "documents": "Produce or file documents",
    "land_property": "Land or property action",
    "payment": "Payment or financial action",
    "other": "Other direction",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS court_imports (
    digest TEXT PRIMARY KEY, archive_entry TEXT NOT NULL, imported_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS review_history (
    id INTEGER PRIMARY KEY, digest TEXT NOT NULL, candidate_id TEXT NOT NULL,
    reviewer TEXT NOT NULL, reviewed_at TEXT NOT NULL, payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS reviews_by_document ON review_history(digest);
CREATE TABLE IF NOT EXISTS directions (
    id INTEGER PRIMARY KEY,
    source_key TEXT NOT NULL UNIQUE,
    document_sha256 TEXT NOT NULL,
    document_name TEXT NOT NULL,
    source_json TEXT NOT NULL,
    case_reference TEXT NOT NULL,
    case_key TEXT NOT NULL,
    case_filed_date TEXT,
    direction_type TEXT NOT NULL DEFAULT 'unclassified',
    layout_name TEXT,
    property_reference TEXT NOT NULL,
    direction TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    review_note TEXT NOT NULL,
    wing TEXT NOT NULL,
    officer TEXT NOT NULL,
    due_date TEXT,
    deadline_basis TEXT NOT NULL,
    deadline_calculation_json TEXT,
    status TEXT NOT NULL CHECK (status IN ('open', 'in_progress', 'completed', 'superseded')),
    version INTEGER NOT NULL DEFAULT 1,
    alert_cycle INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    direction_id INTEGER NOT NULL REFERENCES directions(id),
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT NOT NULL,
    evidence_reference TEXT NOT NULL,
    changes_json TEXT NOT NULL,
    occurred_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS events_by_direction ON events(direction_id, id);
CREATE TABLE IF NOT EXISTS deadline_alerts (
    id INTEGER PRIMARY KEY,
    direction_id INTEGER NOT NULL REFERENCES directions(id),
    cycle INTEGER NOT NULL,
    phase TEXT NOT NULL CHECK (phase IN ('due_soon', 'due_today', 'overdue')),
    audience TEXT NOT NULL CHECK (audience IN ('officer', 'reviewer')),
    recipient TEXT,
    due_date TEXT NOT NULL,
    created_at TEXT NOT NULL,
    acknowledged_at TEXT,
    acknowledged_by TEXT,
    UNIQUE (direction_id, cycle, phase, audience),
    CHECK ((audience = 'officer' AND recipient IS NOT NULL) OR (audience = 'reviewer' AND recipient IS NULL))
);
CREATE TABLE IF NOT EXISTS legal_review_alerts (
    id INTEGER PRIMARY KEY,
    direction_id INTEGER NOT NULL REFERENCES directions(id),
    cycle_event_id INTEGER NOT NULL REFERENCES events(id),
    phase TEXT NOT NULL CHECK (phase IN ('due_soon', 'due_today', 'overdue')),
    due_date TEXT NOT NULL,
    created_at TEXT NOT NULL,
    acknowledged_at TEXT,
    acknowledged_by TEXT,
    UNIQUE (direction_id, cycle_event_id, phase)
);
CREATE TABLE IF NOT EXISTS case_links (
    id INTEGER PRIMARY KEY,
    source_case_key TEXT NOT NULL,
    verified_direction_id INTEGER NOT NULL REFERENCES directions(id),
    related_case_key TEXT NOT NULL CHECK (related_case_key <> source_case_key),
    related_case_reference TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('pending', 'contempt')),
    evidence_reference TEXT NOT NULL,
    verified_by TEXT NOT NULL,
    verified_at TEXT NOT NULL,
    withdrawn_by TEXT,
    withdrawn_at TEXT,
    withdrawal_reason TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS active_case_links
    ON case_links(source_case_key, related_case_key) WHERE withdrawn_at IS NULL;
CREATE INDEX IF NOT EXISTS case_links_by_source ON case_links(source_case_key, id);
CREATE TABLE IF NOT EXISTS case_advocates (
    id INTEGER PRIMARY KEY,
    case_key TEXT NOT NULL,
    advocate TEXT NOT NULL,
    granted_by TEXT NOT NULL,
    granted_at TEXT NOT NULL,
    grant_reference TEXT NOT NULL,
    revoked_by TEXT,
    revoked_at TEXT,
    revocation_reason TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS active_case_advocates
    ON case_advocates(case_key, advocate) WHERE revoked_at IS NULL;
CREATE INDEX IF NOT EXISTS case_advocates_history ON case_advocates(case_key, id);
"""

MUTABLE_FIELDS = ("wing", "officer", "due_date", "deadline_basis", "status", "case_filed_date", "direction_type", "layout_name")
LEGAL_REVIEW_CHOICES = {
    "pending": "Decision pending",
    "comply": "Comply",
    "extension": "Seek an extension",
    "appeal": "Appeal",
}
LATEST_LEGAL_REVIEW_EVENT = """
    SELECT id FROM events
    WHERE direction_id = directions.id AND action = 'legal_review'
    ORDER BY id DESC LIMIT 1
"""
LATEST_LEGAL_REVIEW = f"SELECT changes_json FROM events WHERE id = ({LATEST_LEGAL_REVIEW_EVENT})"
ADVOCATE_SCOPE = """
    (:advocate IS NULL OR EXISTS (
        SELECT 1 FROM case_advocates WHERE case_key = directions.case_key
            AND advocate = :advocate AND revoked_at IS NULL
    ))
"""
ADVOCATE_DETAILS = (
    "id", "case_reference", "case_filed_date", "direction_type", "direction", "wing",
    "due_date", "deadline_basis", "deadline_calculation", "document_name", "evidence", "status", "due_state", "layout_name",
)


class RegisterError(ValueError):
    def __init__(self, message, *, status=422):
        super().__init__(message)
        self.status = status


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def evidence_token(secret, document_sha256, candidate):
    payload = canonical_json([document_sha256, candidate]).encode("utf-8")
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def verify_evidence(secret, payload):
    digest = payload.get("document_sha256")
    candidate = payload.get("candidate")
    token = payload.get("evidence_token")
    if not isinstance(digest, str) or not isinstance(candidate, dict) or not isinstance(token, str):
        raise RegisterError("Reload the PDF to recover the source evidence.")
    if len(token) != 64 or not token.isascii() or not hmac.compare_digest(token, evidence_token(secret, digest, candidate)):
        raise RegisterError("Source evidence changed or the review session expired. Extract the PDF again.", status=409)
    if not candidate.get("sources"):
        raise RegisterError("A source page is required to register a direction.")
    return digest, candidate


def field(payload, name, label, limit, *, required=True):
    value = payload.get(name, "")
    if not isinstance(value, str):
        raise RegisterError(f"{label} must be text.")
    value = value.strip()
    if required and not value:
        raise RegisterError(f"Enter {label.lower()}.")
    if len(value) > limit:
        raise RegisterError(f"{label} must be {limit:,} characters or fewer.")
    return value


def verified_date(payload, name):
    value = payload.get(name)
    if value is None or value == "":
        return None
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise RegisterError("Enter a valid date in YYYY-MM-DD format.") from exc
    if parsed.isoformat() != value:
        raise RegisterError("Enter a valid date in YYYY-MM-DD format.")
    return value


def limitation_projection(inputs):
    """Calculate from a reviewer-selected provision and verified calendar inputs."""
    if not isinstance(inputs, dict):
        raise RegisterError("Enter the limitation inputs.")
    article = field(inputs, "article", "Applicable rule", 10)
    days = {"117": 30, "124": 30, "116a": 90, "manual": inputs.get("days")}.get(article)
    if type(days) is not int or not 1 <= days <= 3650:
        raise RegisterError("Choose a rule or supply 1 to 3650 calendar days.")
    start = verified_date(inputs, "start")
    if not start:
        raise RegisterError("Enter the verified start date.")
    excluded = inputs.get("excluded", 0)
    if type(excluded) is not int or not 0 <= excluded <= 3650:
        raise RegisterError("Enter verified net excluded days from 0 to 3650.")
    closures = inputs.get("closed", [])
    if not isinstance(closures, list) or len(closures) > 366:
        raise RegisterError("Provide at most 366 court closure dates.")
    closed = {verified_date({"day": value}, "day") for value in closures}
    if None in closed:
        raise RegisterError("Enter each court closure as YYYY-MM-DD.")
    try:
        base = date.fromisoformat(start) + timedelta(days=days)
        expiry = base + timedelta(days=excluded)
        filing = expiry
        while filing.isoformat() in closed:
            filing += timedelta(days=1)
    except OverflowError as exc:
        raise RegisterError("Projected date is outside the supported range.") from exc
    return {"article": article, "start": start, "days": days, "excluded": excluded,
            "closed": sorted(closed), "base": base.isoformat(), "expiry": expiry.isoformat(),
            "filing": filing.isoformat()}


def classification(payload, *, prior_layout=None):
    filed = verified_date(payload, "case_filed_date")
    if filed and date.fromisoformat(filed) > datetime.now(IST).date():
        raise RegisterError("Enter a filing date that has already occurred.")
    kind = payload.get("direction_type", "unclassified")
    if not isinstance(kind, str) or kind not in DIRECTION_TYPES:
        raise RegisterError("Choose a direction category.")
    layout = prior_layout
    if "layout_name" in payload:
        layout = " ".join(field(payload, "layout_name", "Verified layout name", 120, required=False).split()) or None
    return {"case_filed_date": filed, "direction_type": kind, "layout_name": layout}


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def normalized_name(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def case_key(reference):
    return re.sub(r"\s*/\s*", "/", normalized_name(reference))


def due_state(due_date, status, today):
    if status in {"completed", "superseded"}:
        return "closed"
    if due_date is None:
        return "unconfirmed"
    days = (date.fromisoformat(due_date) - today).days
    if days < 0:
        return "overdue"
    if days == 0:
        return "due_today"
    if days <= DUE_SOON_DAYS:
        return "due_soon"
    return "scheduled"


def review_chain(db, digest):
    previous = "0" * 64
    history = []
    for row in db.execute("SELECT * FROM review_history WHERE digest=? ORDER BY id", (digest,)):
        entry = json.loads(row["payload"])
        stored = entry.pop("receipt", None)
        material = [previous, digest, row["candidate_id"], row["reviewer"], row["reviewed_at"], entry]
        previous = hashlib.sha256(canonical_json(material).encode()).hexdigest()
        if stored is not None and stored != previous:
            raise RegisterError("Review receipt verification failed. Check the audit backup.", status=409)
        history.append(dict(entry, reviewer=row["reviewer"], reviewed_at=row["reviewed_at"], receipt=stored))
    return history, previous


class Register:
    def __init__(self, path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db:
            db.executescript(SCHEMA)
            for table in ("review_history", "events"):
                for operation in ("UPDATE", "DELETE"):
                    db.execute(f"""CREATE TRIGGER IF NOT EXISTS protect_{table}_{operation}
                        BEFORE {operation} ON {table}
                        BEGIN SELECT RAISE(ABORT, 'Append-only audit history'); END""")
                db.execute(f"""CREATE TRIGGER IF NOT EXISTS protect_{table}_replace
                    BEFORE INSERT ON {table} WHEN EXISTS(SELECT 1 FROM {table} WHERE id=NEW.id)
                    BEGIN SELECT RAISE(ABORT, 'Append-only audit history'); END""")
            with db:
                db.execute("BEGIN IMMEDIATE")
                columns = {column["name"] for column in db.execute("PRAGMA table_info(directions)")}
                if "alert_cycle" not in columns:
                    db.execute("ALTER TABLE directions ADD COLUMN alert_cycle INTEGER NOT NULL DEFAULT 1")
                if "deadline_calculation_json" not in columns:
                    db.execute("ALTER TABLE directions ADD COLUMN deadline_calculation_json TEXT")
                if "case_filed_date" not in columns:
                    db.execute("ALTER TABLE directions ADD COLUMN case_filed_date TEXT")
                if "direction_type" not in columns:
                    db.execute("ALTER TABLE directions ADD COLUMN direction_type TEXT NOT NULL DEFAULT 'unclassified'")
                if "layout_name" not in columns:
                    db.execute("ALTER TABLE directions ADD COLUMN layout_name TEXT")
                if "case_key" not in columns:
                    db.execute("ALTER TABLE directions ADD COLUMN case_key TEXT")
                    rows = db.execute("SELECT id, case_reference FROM directions").fetchall()
                    db.executemany("UPDATE directions SET case_key = ? WHERE id = ?",
                                   [(case_key(row["case_reference"]), row["id"]) for row in rows])
                db.execute("CREATE INDEX IF NOT EXISTS directions_by_case ON directions(case_key, id)")

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA busy_timeout = 5000")
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA synchronous = NORMAL")
        return db

    def log_import(self, digest, entry):
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO court_imports VALUES (?, ?, ?)",
                       (digest, canonical_json(entry), timestamp()))

    def court_import(self, digest):
        with closing(self.connect()) as db:
            row = db.execute("SELECT * FROM court_imports WHERE digest=?", (digest,)).fetchone()
        return dict(json.loads(row["archive_entry"]), imported_at=row["imported_at"]) if row else None

    def save_review(self, digest, candidate, actor, payload):
        decision = field(payload, "decision", "Review decision", 30)
        if decision not in {"pending", "verified", "needs_context", "dismissed"}:
            raise RegisterError("Invalid review decision.")
        confirmed = decision == "verified"
        sources = candidate["sources"] + candidate.get("adoption_sources", [])
        if confirmed and any(s["method"] in ("ocr", "openai_ocr") for s in sources):
            if payload.get("verified_scan") is not True:
                raise RegisterError("Verify the original scan before approval.")
        due = verified_date(payload, "verified_due_date")
        if due and not confirmed:
            raise RegisterError("Only verified directions can carry a date.")
        entry = {"candidate": candidate, "decision": decision, "due_date": due,
                 "direction": field(payload, "verified_direction", "Direction", 6000, required=confirmed),
                 "note": field(payload, "note", "Note", 3000, required=False),
                 "verified_scan": payload.get("verified_scan") is True,
                 "intake": payload.get("intake")}
        now = timestamp()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            _, previous = review_chain(db, digest)
            material = [previous, digest, candidate["id"], actor, now, entry]
            entry["receipt"] = hashlib.sha256(canonical_json(material).encode()).hexdigest()
            db.execute("INSERT INTO review_history(digest,candidate_id,reviewer,reviewed_at,payload) VALUES(?,?,?,?,?)",
                       (digest, candidate["id"], actor, now, canonical_json(entry)))
        return {"reviewed_at": now, "reviewer": actor, "receipt": entry["receipt"]}

    def reviews(self, digest):
        with closing(self.connect()) as db:
            return review_chain(db, digest)[0]

    def pending_reviews(self, limit=50):
        """Return latest pending review items not yet registered in directions."""
        with closing(self.connect()) as db:
            rows = db.execute("""
                SELECT r.id, r.digest, r.candidate_id, r.reviewer, r.reviewed_at, r.payload, c.archive_entry
                FROM review_history r
                INNER JOIN (
                    SELECT digest, candidate_id, MAX(id) AS max_id
                    FROM review_history
                    GROUP BY digest, candidate_id
                ) latest ON r.id = latest.max_id
                LEFT JOIN court_imports c ON c.digest = r.digest
                ORDER BY r.id DESC
            """).fetchall()
            registered_keys = {row[0] for row in db.execute("SELECT source_key FROM directions").fetchall()}
        items = []
        for row in rows:
            payload = json.loads(row["payload"])
            if payload.get("decision") != "pending":
                continue
            candidate = payload.get("candidate") or {}
            source_key = hashlib.sha256(
                canonical_json([row["digest"], candidate.get("sources", [])]).encode("utf-8")
            ).hexdigest()
            if source_key in registered_keys:
                continue
            archive = json.loads(row["archive_entry"]) if row["archive_entry"] else {}
            routing = candidate.get("routing_suggestion") or {}
            items.append({
                "digest": row["digest"],
                "candidate_id": row["candidate_id"],
                "case_number": archive.get("case_number") or candidate.get("case_reference") or row["digest"][:12],
                "cnr": archive.get("cnr"),
                "disposal_date": archive.get("disposal_date"),
                "direction": payload.get("direction") or candidate.get("direction") or "",
                "suggested_wing": routing.get("suggested_wing") or "Legal Cell",
                "reviewed_at": row["reviewed_at"],
                "reviewer": row["reviewer"],
                "note": payload.get("note") or "",
            })
            if len(items) >= limit:
                break
        return items

    def list(self, officer=None, *, wing=None, advocate=None, today=None, include_legal_review=False):
        today = today or datetime.now(IST).date()
        with closing(self.connect()) as db:
            rows = db.execute(f"""
                SELECT id, case_reference, case_filed_date, direction_type, layout_name, direction, wing,
                    CASE WHEN :advocate IS NULL THEN officer END AS officer, due_date, status, updated_at,
                    EXISTS (SELECT 1 FROM case_links WHERE source_case_key = directions.case_key
                            AND kind = 'contempt' AND withdrawn_at IS NULL) AS linked_contempt,
                    CASE WHEN :include_legal_review THEN ({LATEST_LEGAL_REVIEW}) END AS legal_review_json
                FROM directions
                WHERE (:officer IS NULL OR officer = :officer)
                    AND (:wing IS NULL OR wing = :wing)
                    AND {ADVOCATE_SCOPE}
                ORDER BY CASE WHEN status IN ('completed', 'superseded') THEN 1 ELSE 0 END,
                    due_date IS NULL, due_date, id DESC
            """, {"officer": officer, "wing": wing, "advocate": advocate,
                  "include_legal_review": include_legal_review and officer is None and advocate is None}).fetchall()
        records = []
        for row in rows:
            record = dict(row, due_state=due_state(row["due_date"], row["status"], today))
            raw_review = record.pop("legal_review_json")
            if raw_review:
                review = json.loads(raw_review)["legal_review"]["after"]
                record["legal_review"] = dict(review, due_state=due_state(review["review_by"], row["status"], today))
            records.append(record)
        return records

    def get(self, record_id, officer=None, *, advocate=None):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN")
            return self.detail(db, record_id, officer, advocate=advocate)

    def case_report(self, record_id):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN")
            selected = self.find(db, record_id)
            ids = db.execute("SELECT id FROM directions WHERE case_key = ? ORDER BY id", (selected["case_key"],))
            now = datetime.now(IST)
            records = [self.detail(db, row["id"], None, include_case_history=row["id"] == record_id,
                                   today=now.date()) for row in ids]
            return selected["case_reference"], records, now

    def case_comparison_inputs(self, source_id, target_ids):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN")
            rows = [self.find(db, record_id) for record_id in [source_id, *target_ids]]
            if len({row["case_key"] for row in rows}) != len(rows):
                raise RegisterError("Choose a different case for each comparison record.")
            inputs = []
            for row in rows:
                excerpts = [
                    {"page": item["page"], "text": item["excerpt"][:1100], "method": item.get("method", "text")}
                    for item in json.loads(row["source_json"]).get("sources", [])[:3]
                    if item.get("excerpt")
                ]
                if not excerpts:
                    raise RegisterError("Every comparison record needs a court order excerpt.")
                inputs.append({"id": row["id"], "case_reference": row["case_reference"], "excerpts": excerpts})
            return inputs[0], inputs[1:]

    def detail(self, db, record_id, officer, *, advocate=None, include_case_history=True, today=None):
        record = dict(self.find(db, record_id, officer, advocate=advocate))
        record["evidence"] = json.loads(record.pop("source_json"))
        calculation = record.pop("deadline_calculation_json")
        record["deadline_calculation"] = json.loads(calculation) if calculation else None
        record["due_state"] = due_state(record["due_date"], record["status"], today or datetime.now(IST).date())
        if advocate is not None:
            record["evidence"] = {
                key: value for key, value in record["evidence"].items() if key in {"sources", "adoption_sources"}
            }
            return {name: record[name] for name in ADVOCATE_DETAILS}
        events = db.execute("""
            SELECT * FROM events WHERE direction_id = ? AND (? OR action <> 'legal_review') ORDER BY id
        """, (record_id, officer is None)).fetchall()
        record["deadline_alerts"] = [dict(alert) for alert in db.execute("""
            SELECT phase, audience, recipient, due_date, created_at, acknowledged_at, acknowledged_by
            FROM deadline_alerts
            WHERE direction_id = :id AND (:officer IS NULL OR (audience = 'officer' AND recipient = :officer))
            ORDER BY id DESC
        """, {"id": record_id, "officer": officer})]
        if officer is None:
            record["deadline_alerts"].extend(dict(alert) for alert in db.execute("""
                SELECT 'legal_review' AS kind, phase, 'reviewer' AS audience, NULL AS recipient, due_date, created_at,
                    acknowledged_at, acknowledged_by
                FROM legal_review_alerts WHERE direction_id = ? ORDER BY created_at, id
            """, (record_id,)))
        record["events"] = [dict(event) for event in events]
        for event in record["events"]:
            event["changes"] = json.loads(event.pop("changes_json"))
        source_key = record.pop("case_key")
        if officer is None:
            latest_review = next((event for event in reversed(record["events"]) if event["action"] == "legal_review"), None)
            if latest_review:
                record["legal_review"] = latest_review["changes"]["legal_review"]["after"]
        if officer is None and include_case_history:
            record["case_links"] = [dict(link) for link in db.execute("""
                SELECT id, related_case_reference, kind, evidence_reference, verified_by, verified_at,
                    withdrawn_by, withdrawn_at, withdrawal_reason,
                    (SELECT MAX(id) FROM directions WHERE case_key = link.related_case_key) AS target_direction_id
                FROM case_links AS link WHERE source_case_key = ?
                ORDER BY withdrawn_at IS NOT NULL, id DESC
            """, (source_key,))]
            record["case_advocates"] = [dict(grant) for grant in db.execute("""
                SELECT id, advocate, granted_by, granted_at, grant_reference, revoked_by, revoked_at, revocation_reason
                FROM case_advocates WHERE case_key = ? ORDER BY revoked_at IS NOT NULL, id DESC
            """, (source_key,))]
        return record

    def update_advocate_access(self, record_id, payload, actor):
        action = payload.get("action")
        if action not in ("grant", "revoke"):
            raise RegisterError("Choose whether to grant or revoke case access.")
        now = timestamp()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            key = self.find(db, record_id)["case_key"]
            if action == "grant":
                advocate = field(payload, "advocate", "Panel advocate account", 64)
                reference = field(payload, "reference", "Appointment or authorization reference", 500)
                account = db.execute("""
                    SELECT 1 FROM pilot_accounts WHERE username = ? AND role = 'panel_advocate' AND enabled = 1
                """, (advocate,)).fetchone()
                if not account:
                    raise RegisterError("Choose an active panel advocate account.")
                result = db.execute("""
                    INSERT INTO case_advocates(case_key, advocate, granted_by, granted_at, grant_reference)
                    VALUES (?, ?, ?, ?, ?) ON CONFLICT(case_key, advocate) WHERE revoked_at IS NULL DO NOTHING
                """, (key, advocate, actor, now, reference))
                if not result.rowcount:
                    raise RegisterError("This advocate already has access to the case.", status=409)
            else:
                reason = field(payload, "reason", "Reason for revoking access", 600)
                grant_id = payload.get("grant_id")
                if type(grant_id) is not int or not 0 < grant_id < 2**63:
                    raise RegisterError("Choose an active advocate assignment.")
                result = db.execute("""
                    UPDATE case_advocates SET revoked_by = ?, revoked_at = ?, revocation_reason = ?
                    WHERE case_key = ? AND id = ? AND revoked_at IS NULL
                """, (actor, now, reason, key, grant_id))
                if not result.rowcount:
                    raise RegisterError("Active advocate assignment not found.", status=404)
            return self.detail(db, record_id, None)["case_advocates"]

    def update_case_link(self, record_id, payload):
        action = payload.get("action")
        if action not in ("verify", "withdraw"):
            raise RegisterError("Choose whether to verify or withdraw a case link.")
        actor = field(payload, "actor", "Name of the reviewer", 120)
        now = timestamp()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            source_key = self.find(db, record_id)["case_key"]
            if action == "withdraw":
                reason = field(payload, "reason", "Reason for withdrawing the link", 600)
                link_id = payload.get("link_id")
                if type(link_id) is not int or not 0 < link_id < 2**63:
                    raise RegisterError("Choose a related case link.")
                result = db.execute("""
                    UPDATE case_links SET withdrawn_by = ?, withdrawn_at = ?, withdrawal_reason = ?
                    WHERE source_case_key = ? AND id = ? AND withdrawn_at IS NULL
                """, (actor, now, reason, source_key, link_id))
                if not result.rowcount:
                    raise RegisterError("Active case link not found.", status=404)
            else:
                reference = field(payload, "related_case_reference", "Related case number", 120)
                related_key = case_key(reference)
                if related_key == source_key:
                    raise RegisterError("Choose a case number different from the current case.")
                kind = payload.get("kind")
                if kind not in ("pending", "contempt"):
                    raise RegisterError("Choose pending case or contempt petition.")
                evidence = field(payload, "evidence_reference", "Supporting reference", 500)
                existing = db.execute("""
                    SELECT 1 FROM case_links WHERE source_case_key = ? AND related_case_key = ? AND withdrawn_at IS NULL
                """, (source_key, related_key)).fetchone()
                if existing:
                    raise RegisterError("This related case has already been linked.", status=409)
                db.execute("""
                    INSERT INTO case_links(source_case_key, verified_direction_id, related_case_key, related_case_reference,
                        kind, evidence_reference, verified_by, verified_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (source_key, record_id, related_key, reference, kind, evidence, actor, now))
            return self.detail(db, record_id, None)

    def add(self, payload, document_sha256, candidate, *, deadline_calculation=None, require_review=False):
        if payload.get("decision") != "verified":
            raise RegisterError("Verify the direction before adding it to the case register.")
        submitted_candidate = candidate
        source_pages = candidate["sources"] + candidate.get("adoption_sources", [])
        if any(source.get("method") in ("openai_ocr", "ocr") for source in source_pages):
            if payload.get("verified_scan") is not True:
                raise RegisterError("Confirm that you checked the original scanned pages before registering this direction.")
            candidate = dict(candidate, original_scan_checked=True)
        evidence = canonical_json(candidate)
        source_key = hashlib.sha256(canonical_json([document_sha256, candidate["sources"]]).encode("utf-8")).hexdigest()
        fields = {
            "document_name": field(payload, "document_name", "Order filename", 240),
            "case_reference": field(payload, "case_reference", "Case reference", 120),
            "property_reference": field(payload, "property_reference", "Property reference", 160, required=False),
            "direction": field(payload, "verified_direction", "Verified direction", 8000),
            "reviewer": field(payload, "reviewer", "Reviewer name", 120),
            "review_note": field(payload, "review_note", "Review note", 3000, required=False),
            "wing": field(payload, "wing", "Responsible wing", 120),
            "officer": field(payload, "officer", "Assigned officer", 120),
            "due_date": verified_date(payload, "verified_due_date"),
            "deadline_basis": field(payload, "deadline_basis", "Deadline basis or reason unconfirmed", 600),
            **classification(payload),
        }
        now = timestamp()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if require_review:
                history, _ = review_chain(db, document_sha256)
                latest = next((row for row in reversed(history) if row["candidate"]["id"] == candidate["id"]), None)
                if (not latest or latest["decision"] != "verified" or latest["reviewer"] != fields["reviewer"]
                        or latest["candidate"] != submitted_candidate or latest["direction"] != fields["direction"]
                        or latest["due_date"] != fields["due_date"]):
                    raise RegisterError("Save a matching Legal Cell approval before registration.", status=409)
            existing = db.execute("SELECT id FROM directions WHERE source_key = ?", (source_key,)).fetchone()
            if existing:
                return existing["id"], False
            result = db.execute("""
                INSERT INTO directions(source_key, document_sha256, document_name, source_json,
                    case_reference, case_key, case_filed_date, direction_type, layout_name, property_reference, direction, reviewer, review_note, wing,
                    officer, due_date, deadline_basis, deadline_calculation_json, status, created_at, updated_at)
                VALUES (:source_key, :document_sha256, :document_name, :source_json, :case_reference,
                    :case_key, :case_filed_date, :direction_type, :layout_name, :property_reference, :direction, :reviewer, :review_note, :wing, :officer,
                    :due_date, :deadline_basis, :calculation, 'open', :now, :now)
            """, dict(fields, source_key=source_key, case_key=case_key(fields["case_reference"]),
                      document_sha256=document_sha256, source_json=evidence, now=now,
                      calculation=canonical_json(deadline_calculation) if deadline_calculation else None))
            record_id = result.lastrowid
            changes = {
                name: {"before": None, "after": value}
                for name, value in dict(fields, status="open").items() if name in MUTABLE_FIELDS
            }
            if deadline_calculation:
                changes["deadline_calculation"] = {"before": None, "after": deadline_calculation}
            self.log(db, record_id, "registered", fields["reviewer"], fields["review_note"], "", changes, now)
        return record_id, True

    @staticmethod
    def find(db, record_id, officer=None, *, advocate=None):
        row = db.execute(f"""
            SELECT * FROM directions WHERE id = :id AND (:officer IS NULL OR officer = :officer) AND {ADVOCATE_SCOPE}
        """, {"id": record_id, "officer": officer, "advocate": advocate}).fetchone()
        if row is None:
            raise RegisterError("Direction not found.", status=404)
        return row

    @staticmethod
    def log(db, record_id, action, actor, note, evidence, changes, now):
        db.execute("""
            INSERT INTO events(direction_id, action, actor, note, evidence_reference, changes_json, occurred_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (record_id, action, actor, note, evidence, canonical_json(changes), now))

    def record_event(self, record_id, payload, officer=None, *, deadline_calculation=None):
        action = payload.get("action")
        if action not in ("assign", "progress", "complete", "deadline", "supersede", "reopen", "classify", "legal_review"):
            raise RegisterError("Choose a register action.")
        if action == "legal_review" and officer is not None:
            raise RegisterError("A reviewer must record a legal review decision.", status=403)
        actor = field(payload, "actor", "Name of person recording this change", 120)
        note = field(payload, "note", "Action note", 3000)
        reference = field(payload, "evidence_reference", "Supporting reference", 500,
                          required=action in {"complete", "supersede", "legal_review"})
        version = payload.get("version")
        if type(version) is not int or version < 1:
            raise RegisterError("Reload the direction before saving a change.")
        now = timestamp()
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            previous = self.find(db, record_id, officer)
            if previous["version"] != version:
                raise RegisterError("This direction changed. Reload it before saving your action.", status=409)
            fields = {name: previous[name] for name in MUTABLE_FIELDS}
            status = previous["status"]
            if action == "reopen":
                if status != "completed":
                    raise RegisterError("Only a completed direction can be reopened.", status=409)
                fields["status"] = "open"
            elif action == "classify":
                fields.update(classification(payload, prior_layout=previous["layout_name"]))
            elif status in {"completed", "superseded"}:
                raise RegisterError("This direction is closed. Reopen a completed direction first.", status=409)
            elif action == "assign":
                fields["wing"] = field(payload, "wing", "Responsible wing", 120)
                fields["officer"] = field(payload, "officer", "Assigned officer", 120)
            elif action == "deadline":
                fields["due_date"] = verified_date(payload, "verified_due_date")
                fields["deadline_basis"] = field(payload, "deadline_basis", "Deadline basis or reason unconfirmed", 600)
            elif action != "legal_review":
                fields["status"] = {"progress": "in_progress", "complete": "completed", "supersede": "superseded"}[action]
            changes = {
                name: {"before": previous[name], "after": value}
                for name, value in fields.items() if previous[name] != value
            }
            if action == "legal_review":
                choice = field(payload, "legal_review_choice", "Legal review decision", 20)
                if choice not in LEGAL_REVIEW_CHOICES:
                    raise RegisterError("Choose pending, comply, seek an extension or appeal.")
                review_by = verified_date(payload, "legal_review_by")
                old_review = db.execute(f"SELECT ({LATEST_LEGAL_REVIEW}) FROM directions WHERE id = ?", (record_id,)).fetchone()[0]
                changes["legal_review"] = {
                    "before": json.loads(old_review)["legal_review"]["after"] if old_review else None,
                    "after": {"choice": choice, "review_by": review_by, "reference": reference},
                }
                if payload.get("limitation") is not None:
                    projection = limitation_projection(payload["limitation"])
                    if projection["filing"] != review_by or payload.get("confirm_limitation") is not True:
                        raise RegisterError("Recalculate and confirm the applicable rule and filing date.")
                    changes["legal_review"]["after"]["limitation"] = projection
            stored_calculation = previous["deadline_calculation_json"]
            if action == "deadline":
                new_calculation = canonical_json(deadline_calculation) if deadline_calculation else None
                if new_calculation != stored_calculation:
                    changes["deadline_calculation"] = {
                        "before": json.loads(stored_calculation) if stored_calculation else None,
                        "after": deadline_calculation,
                    }
                stored_calculation = new_calculation
            if action in {"assign", "deadline", "classify"} and not changes:
                raise RegisterError("Enter a change before saving this action.")
            new_alert_cycle = action == "reopen" or bool({"wing", "officer", "due_date"} & changes.keys())
            db.execute("""
                UPDATE directions SET wing = :wing, officer = :officer, due_date = :due_date,
                    deadline_basis = :deadline_basis, deadline_calculation_json = :calculation,
                    case_filed_date = :case_filed_date, direction_type = :direction_type, layout_name = :layout_name,
                    status = :status, version = version + 1,
                    alert_cycle = alert_cycle + :alert_cycle_increment,
                    updated_at = :updated_at WHERE id = :id
            """, dict(fields, updated_at=now, id=record_id, alert_cycle_increment=int(new_alert_cycle),
                      calculation=stored_calculation))
            self.log(db, record_id, action, actor, note, reference, changes, now)
            return self.detail(db, record_id, officer)
