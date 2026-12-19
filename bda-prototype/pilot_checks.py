"""Read-only engineering checks. No credentials, recipient addresses or case text in output."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from notification_delivery import configured_channels, enabled, smtp_blocker
from register import RegisterError, review_chain, timestamp


def collect(path, orders):
    result = {"captured_at": timestamp(), "external_enabled": enabled(),
              "configured_channels": sorted(configured_channels()), "smtp_blocker": smtp_blocker()}
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        result["sqlite_ok"] = db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        reviewed = list(db.execute("SELECT DISTINCT digest FROM review_history ORDER BY digest"))
        invalid = missing = valid = 0
        for row in reviewed:
            try:
                entries, _ = review_chain(db, row["digest"])
            except (ValueError, TypeError, RegisterError, AttributeError):
                invalid += 1
                continue
            missing += sum(not e["receipt"] for e in entries)
            valid += int(all(e["receipt"] for e in entries))
        result["review_chains"] = dict(total=len(reviewed), complete=valid, invalid=invalid, missing_receipts=missing)
        sources = list(db.execute("SELECT digest FROM court_imports UNION SELECT digest FROM review_history"))
        matched = 0
        for row in sources:
            digest = row["digest"]
            if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
                continue
            source = orders / (digest + ".pdf")
            if source.is_file() and not source.is_symlink():
                with source.open("rb") as f:
                    matched += int(hashlib.file_digest(f, "sha256").hexdigest() == digest)
        result["source_pdfs"] = {"total": len(sources), "matching_hash": matched}
        result["open_without_date"] = db.execute("""SELECT COUNT(*) FROM directions
            WHERE status IN ('open','in_progress') AND due_date IS NULL""").fetchone()[0]
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if {"pilot_accounts", "mfa"} <= tables:
            result["enabled_accounts"] = [dict(r) for r in db.execute("""SELECT role, COUNT(*) AS total,
                COUNT(m.username) AS enrolled FROM pilot_accounts a LEFT JOIN mfa m USING(username)
                WHERE a.enabled=1 GROUP BY role ORDER BY role""")]
            result["open_without_active_officer"] = db.execute("""SELECT COUNT(*) FROM directions d
                WHERE d.status IN ('open','in_progress') AND NOT EXISTS
                (SELECT 1 FROM pilot_accounts a WHERE a.enabled=1 AND a.role='officer' AND a.username=d.officer)""").fetchone()[0]
        result["notifications"] = [dict(r) for r in db.execute("""SELECT channel,status,COUNT(*) AS total
            FROM notification_logs GROUP BY channel,status ORDER BY channel,status""")] if "notification_logs" in tables else []
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--orders", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(collect(args.db, args.orders), indent=2))
