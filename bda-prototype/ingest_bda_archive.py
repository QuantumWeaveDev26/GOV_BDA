"""Batch-ingest real disposed BDA orders from the Bengaluru High Court public archive into a staging register."""

import argparse
from collections import Counter
from contextlib import closing
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re

from deadline_alerts import DeadlineAlerts
from deadline_calculation import AMOUNT_UNIT, CalendarError, UNITS, add_period, number, project
from extraction import OrderError, extract_order
from intake_triage import suggest_routing
from pilot_access import has_pilot_accounts
from public_orders import INDEX as PUBLIC_INDEX, ROOT as PUBLIC_ROOT, summarize, update_index
from register import IST, Register, RegisterError
from staging_intake import ARCHIVE, bda_orders, download_pdf


DEFAULT_DB = Path(__file__).resolve().parent / "data" / "staging" / "pilot.sqlite3"
PRIORITY_CASES = ("WP/35302/2025", "WP/33251/2025")
WING_OFFICERS = {
    "Land Acquisition": "SLAO · Land Acquisition",
    "Estate / Allotment": "Deputy Secretary · Estate / Allotment",
    "Town Planning": "Town Planning Member",
    "Engineering": "Executive Engineer · Engineering",
    "Finance": "Finance Member · BDA",
    "Legal Cell": "Law Officer · Legal Cell",
}


LAYOUT_CANONICAL = (
    (re.compile(r"\barka[vw]a(?:th|t)[iy]\s+layout\b", re.I), "Arkavathy Layout"),
    (re.compile(r"\b(?:nadaprabhu\s+)?kempe\s*gowda\s+layout\b", re.I), "Nadaprabhu Kempegowda Layout"),
    (re.compile(r"\bsir\.?\s*m\.?\s*vi(?:sh|s)?[vw]?e(?:sh|s)?wara(?:i|y)?a?h?\s+layout\b", re.I), "Sir M. Visvesvaraya Layout"),
    (re.compile(r"\b(?:dr\.?\s*(?:k\.?\s*)?)?shivarama?\s*karan?th\s+layout\b", re.I), "Dr. K. Shivaram Karanth Layout"),
)


def canonical_layout_name(value):
    if not value:
        return None
    cleaned = " ".join(value.split())
    for pattern, canonical in LAYOUT_CANONICAL:
        if pattern.search(cleaned):
            return canonical
    return cleaned[:120]


def _candidate_rank(candidate):
    """Prefer operative, non-quoted BDA directions that carry concrete deadlines."""
    deadlines = candidate.get("deadlines") or []
    has_eight_weeks = any(re.search(r"\b(?:eight|8)\s*(?:\(8\)\s*)?weeks?\b", d.get("phrase", ""), re.I) for d in deadlines)
    has_relative_or_fixed = any(d.get("kind") in ("relative", "fixed") for d in deadlines)
    return (
        0 if candidate.get("bda_mentioned") else 1,
        0 if not candidate.get("quoted_order") and not candidate.get("earlier_order") else 1,
        0 if has_eight_weeks else 1,
        0 if has_relative_or_fixed else 1,
        0 if not candidate.get("conditional") else 1,
        -len(deadlines),
    )


def _compute_deadline(candidate, disposal_date):
    """Derive a verified calendar projection from extracted order wording and disposal date when unambiguous."""
    deadlines = candidate.get("deadlines") or []
    for idx, entry in enumerate(deadlines):
        if entry.get("kind") == "fixed":
            try:
                calc = project(candidate, {"deadline_index": idx})
                return calc["projected_due_date"], f"Explicit court deadline ({entry['phrase']})", calc
            except CalendarError:
                pass
        if entry.get("kind") == "relative" and disposal_date:
            try:
                calc = project(candidate, {"deadline_index": idx, "trigger_date": disposal_date})
                basis = f"{entry['phrase']} from disposal date {disposal_date} ({entry.get('trigger') or 'order date'})"
                return calc["projected_due_date"], basis, calc
            except CalendarError:
                pass
            # Fallback for clean single-period relative wording (e.g., 'within eight weeks') when trigger wording is implicit.
            match = AMOUNT_UNIT.search(entry.get("phrase", ""))
            if match:
                try:
                    value = number(match.group("amount"))
                    unit = UNITS.get(" ".join(match.group("unit").casefold().split()))
                    if value and unit and (not match.group("digits") or int(match.group("digits")) == value):
                        projected = add_period(date.fromisoformat(disposal_date), value, unit).isoformat()
                        calc = {
                            "deadline_index": idx,
                            "source_phrase": entry["phrase"],
                            "trigger": entry.get("trigger") or "disposal_date",
                            "trigger_date": disposal_date,
                            "method": "elapsed_calendar_period",
                            "amount": value,
                            "unit": unit,
                            "projected_due_date": projected,
                        }
                        basis = f"{entry['phrase']} projected from Bengaluru HC disposal date {disposal_date}"
                        return projected, basis, calc
                except (KeyError, ValueError, CalendarError, OverflowError):
                    pass

    if disposal_date:
        return None, f"Disposed {disposal_date}; starting event or specific compliance date pending Legal Cell confirmation.", None
    return None, "Compliance date pending Legal Cell verification against original order.", None


def stage_order_for_review(register, entry, pdf_bytes, *, max_per_order=1, actor="Bengaluru HC Archive Intake", source_dir=None):
    """Stage extracted BDA candidate directions as PENDING in review_history until Legal Cell approves."""
    report = extract_order(pdf_bytes)
    digest = report["document_sha256"]
    register.log_import(digest, entry)

    if source_dir is not None:
        source_dir = Path(source_dir)
        source_dir.mkdir(parents=True, exist_ok=True)
        target = source_dir / f"{digest}.pdf"
        if not target.exists():
            tmp = target.with_suffix(".tmp")
            tmp.write_bytes(pdf_bytes)
            tmp.replace(target)

    candidates = report.get("candidates") or []
    if not candidates:
        return {"case": entry["case_number"], "cnr": entry["cnr"], "status": "no_candidates", "pending_staged": 0, "existing": 0, "directions": []}

    metadata = report.get("case_metadata") or {}
    ranked = sorted(candidates, key=_candidate_rank)[:max_per_order]
    existing_ids = {row["candidate"]["id"] for row in register.reviews(digest)}
    disposal_date = entry.get("disposal_date")

    staged = 0
    existing = 0
    details = []
    for candidate in ranked:
        routing = candidate.get("routing_suggestion") or suggest_routing(candidate, metadata)
        wing = routing["suggested_wing"]
        layout = canonical_layout_name(metadata.get("primary_layout_name"))
        if candidate["id"] in existing_ids:
            existing += 1
            details.append({"candidate_id": candidate["id"], "created": False, "decision": "pending", "wing": wing, "layout": layout, "due_date": None})
            continue
        review_payload = {
            "decision": "pending",
            "verified_direction": candidate["direction"].strip()[:6000],
            "note": (
                f"Staged from Bengaluru HC public archive ({entry['cnr']}, disposed {disposal_date}). "
                f"Awaiting Legal Cell verification. Suggested wing: {wing} ({routing.get('wing_evidence') or 'Legal Cell triage'})."
            ),
            "intake": {"source": "court", "reference": entry["cnr"]},
        }
        receipt = register.save_review(digest, candidate, actor, review_payload)
        staged += 1
        details.append({
            "candidate_id": candidate["id"],
            "created": True,
            "decision": "pending",
            "receipt": receipt["receipt"],
            "wing": wing,
            "direction_type": routing["suggested_direction_type"],
            "layout": layout,
            "due_date": None,
        })

    return {
        "case": entry["case_number"],
        "cnr": entry["cnr"],
        "disposal_date": disposal_date,
        "status": "pending_review" if staged else "already_staged",
        "pending_staged": staged,
        "existing": existing,
        "directions": details,
    }


def ingest_order_into_register(register, entry, pdf_bytes, *, max_per_order=1, reviewer="Bengaluru HC Archive Intake"):
    """Isolated demo-only helper that registers extracted directions directly. Blocked on pilot databases."""
    with closing(register.connect()) as db:
        if has_pilot_accounts(db):
            raise RegisterError(
                "Direct verified seeding is disabled on authenticated pilot databases. "
                "Stage orders as pending for Legal Cell approval."
            )
    report = extract_order(pdf_bytes)
    digest = report["document_sha256"]
    register.log_import(digest, entry)

    candidates = report.get("candidates") or []
    if not candidates:
        return {"case": entry["case_number"], "cnr": entry["cnr"], "status": "no_candidates", "registered": 0}

    metadata = report.get("case_metadata") or {}
    ranked = sorted(candidates, key=_candidate_rank)[:max_per_order]
    disposal_date = entry.get("disposal_date")
    today_iso = datetime.now(IST).date().isoformat()
    case_filed_date = disposal_date if disposal_date and disposal_date <= today_iso else None

    registered = 0
    existing = 0
    details = []
    for candidate in ranked:
        routing = candidate.get("routing_suggestion") or suggest_routing(candidate, metadata)
        wing = routing["suggested_wing"]
        officer = WING_OFFICERS.get(wing, "Law Officer · Legal Cell")
        due_date, basis, calc = _compute_deadline(candidate, disposal_date)
        case_ref = re.sub(r"\s+of\s*$", "", entry["case_number"] or metadata.get("primary_case_reference") or entry["cnr"], flags=re.I).strip()
        layout = canonical_layout_name(metadata.get("primary_layout_name"))
        prop_ref = metadata.get("primary_property_reference") or ""
        if len(prop_ref) > 160:
            prop_ref = prop_ref[:157] + "..."
        direction_text = candidate["direction"].strip()[:8000]
        payload = {
            "decision": "verified",
            "document_name": f"{entry['cnr']}.pdf",
            "case_reference": case_ref[:120],
            "property_reference": prop_ref,
            "verified_direction": direction_text,
            "reviewer": reviewer,
            "review_note": (
                f"Batch-ingested from Bengaluru HC public archive ({entry['cnr']}, disposed {disposal_date}). "
                f"Routing evidence: {routing.get('wing_evidence') or 'Legal Cell triage'}."
            ),
            "wing": wing,
            "officer": officer,
            "verified_due_date": due_date,
            "deadline_basis": basis[:600],
            "case_filed_date": case_filed_date,
            "direction_type": routing["suggested_direction_type"],
            "layout_name": layout[:120] if layout else "",
        }
        record_id, created = register.add(payload, digest, candidate, deadline_calculation=calc)
        if created:
            registered += 1
        else:
            existing += 1
        details.append({
            "id": record_id,
            "created": created,
            "wing": wing,
            "direction_type": routing["suggested_direction_type"],
            "due_date": due_date,
            "layout": layout,
            "property_reference": prop_ref or None,
        })

    return {
        "case": entry["case_number"],
        "cnr": entry["cnr"],
        "disposal_date": disposal_date,
        "status": "ingested" if registered else "already_present",
        "registered": registered,
        "existing": existing,
        "directions": details,
    }


def batch_ingest(db_path, *, year="2025", target_orders=45, max_per_order=1, cache_dir=PUBLIC_ROOT,
                 from_cache=False, demo_seed=False, source_dir=None):
    """Fetch disposed BDA orders from the Bengaluru HC archive and stage as pending for Legal Cell approval."""
    register = Register(db_path)
    if demo_seed:
        with closing(register.connect()) as db:
            if has_pilot_accounts(db):
                raise RegisterError(
                    "Direct verified seeding (--demo-seed) is blocked on authenticated pilot databases. "
                    "Omit --demo-seed to stage orders as pending for Legal Cell approval."
                )
    cache_dir.mkdir(parents=True, exist_ok=True)
    source_mode = "archive"
    if from_cache:
        entries = json.loads(PUBLIC_INDEX.read_text(encoding="utf8")) if PUBLIC_INDEX.is_file() else []
        source_mode = "cache"
    else:
        try:
            entries = list(bda_orders(str(year)).values())
        except (OSError, ValueError):
            if not PUBLIC_INDEX.is_file():
                raise
            entries = json.loads(PUBLIC_INDEX.read_text(encoding="utf8"))
            source_mode = "cache_fallback"

    # Prioritize showcase Writ Petitions first, then all other disposed WP/WA orders.
    def _entry_priority(item):
        case = item.get("case_number", "")
        if case in PRIORITY_CASES:
            return (0, PRIORITY_CASES.index(case), item.get("disposal_date", ""))
        if case.startswith("WP/"):
            return (1, 0, item.get("disposal_date", ""))
        return (2, 0, item.get("disposal_date", ""))

    ordered = sorted(entries, key=_entry_priority)
    public_rows = json.loads(PUBLIC_INDEX.read_text(encoding="utf8")) if PUBLIC_INDEX.is_file() else []
    public_by_cnr = {row["cnr"]: row for row in public_rows}

    ingested_cases = []
    skipped = []
    failures = []
    wings = Counter()
    layouts = Counter()
    dated_count = 0

    for entry in ordered:
        if len(ingested_cases) >= target_orders:
            break
        cnr = entry["cnr"]
        pdf_path = cache_dir / f"{cnr}.pdf"
        if pdf_path.is_file():
            data = pdf_path.read_bytes()
        elif source_mode != "archive":
            continue
        else:
            try:
                data = download_pdf(f"https://{ARCHIVE}/{entry['key']}")
                pdf_path.write_bytes(data)
            except (OSError, ValueError, OrderError) as exc:
                failures.append({"case": entry.get("case_number"), "cnr": cnr, "error": str(exc)})
                continue
        try:
            if cnr not in public_by_cnr:
                row = summarize(entry, data)
                if row:
                    public_by_cnr[cnr] = row
            if demo_seed:
                outcome = ingest_order_into_register(register, entry, data, max_per_order=max_per_order)
            else:
                outcome = stage_order_for_review(register, entry, data, max_per_order=max_per_order, source_dir=source_dir)
            if outcome["status"] == "no_candidates":
                skipped.append({"case": entry["case_number"], "cnr": cnr, "reason": "no_candidates"})
                continue
            ingested_cases.append(outcome)
            for d in outcome["directions"]:
                wings[d["wing"]] += 1
                if d["layout"]:
                    layouts[d["layout"]] += 1
                if d.get("due_date"):
                    dated_count += 1
        except (OSError, ValueError, OrderError, RegisterError) as exc:
            failures.append({"case": entry.get("case_number"), "cnr": cnr, "error": str(exc)})

    if public_by_cnr:
        update_index(list(public_by_cnr.values()))

    if demo_seed:
        alerts = DeadlineAlerts(register)
        alerts.scan()

    return {
        "db": str(db_path),
        "mode": "demo_seed_verified" if demo_seed else "pending_legal_cell_review",
        "source_mode": source_mode,
        "year": str(year),
        "archive_matches": len(entries),
        "orders_processed": len(ingested_cases),
        "new_entries": sum(item.get("registered", item.get("pending_staged", 0)) for item in ingested_cases),
        "already_present": sum(item.get("existing", 0) for item in ingested_cases),
        "with_projected_due_date": dated_count,
        "by_wing": dict(wings.most_common()),
        "top_layouts": dict(layouts.most_common(10)),
        "priority_cases_included": [item["case"] for item in ingested_cases if item["case"] in PRIORITY_CASES],
        "skipped_no_candidates": len(skipped),
        "failures": len(failures),
        "sample_cases": [item["case"] for item in ingested_cases[:15]],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Target SQLite database (default: data/staging/pilot.sqlite3).")
    parser.add_argument("--source-dir", type=Path, default=None, help="Optional directory to retain source PDFs by SHA-256 for reviewer inspection.")
    parser.add_argument("--year", default="2025", help="Bengaluru High Court archive judgment year.")
    parser.add_argument("--limit", type=int, default=45, help="Number of real disposed BDA orders to process (default: 45).")
    parser.add_argument("--max-per-order", type=int, default=1, help="Maximum candidates staged per order (default: 1).")
    parser.add_argument("--from-cache", action="store_true", help="Ingest directly from locally cached data/public PDFs without network.")
    parser.add_argument("--demo-seed", action="store_true", help="Isolated local demo ONLY: register directly without Legal Cell approval (blocked on pilot DBs).")
    args = parser.parse_args()
    summary = batch_ingest(
        args.db, year=args.year, target_orders=args.limit, max_per_order=args.max_per_order,
        from_cache=args.from_cache, demo_seed=args.demo_seed, source_dir=args.source_dir,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
