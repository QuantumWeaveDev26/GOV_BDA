"""Render a reviewer-only, printable snapshot of the case register."""

import json
from datetime import datetime
from html import escape

from register import DIRECTION_TYPES, IST, LEGAL_REVIEW_CHOICES


STATES = {
    "open": "Open", "in_progress": "In progress", "completed": "Completed", "superseded": "Superseded",
    "overdue": "Overdue", "due_today": "Due today", "due_soon": "Due within 7 days",
    "scheduled": "Scheduled", "unconfirmed": "Date unconfirmed", "closed": "Closed",
}
ACTIONS = {
    "registered": "Direction registered", "assign": "Assignment updated", "progress": "Progress recorded",
    "complete": "Direction completed", "deadline": "Deadline updated", "supersede": "Direction superseded",
    "reopen": "Direction reopened", "classify": "Case details updated", "legal_review": "Legal review recorded",
}
FIELDS = {
    "wing": "Wing", "officer": "Officer", "due_date": "Due date", "deadline_basis": "Deadline basis",
    "deadline_calculation": "Calendar calculation", "status": "Status",
    "case_filed_date": "Case filing date", "direction_type": "Direction type", "layout_name": "Verified layout", "legal_review": "Legal review",
}
SOURCE_METHODS = {"ocr": " · OCR", "openai_ocr": " · OpenAI transcription"}


def text(value):
    return escape(str(value)) if value is not None and value != "" else "Unrecorded"


def local_time(raw):
    if isinstance(raw, str):
        try:
            raw = datetime.fromisoformat(raw)
        except ValueError:
            return text(raw)
    return raw.astimezone(IST).strftime("%d %b %Y, %H:%M IST")


def metadata(items):
    entries = "".join(f"<dt>{text(label)}</dt><dd>{text(value)}</dd>" for label, value in items)
    return f"<dl class=\"metadata\">{entries}</dl>"


def change_value(key, value):
    if key == "direction_type":
        value = DIRECTION_TYPES.get(value, value)
    elif key == "status":
        value = STATES.get(value, value)
    elif key == "legal_review" and value:
        value = f"{LEGAL_REVIEW_CHOICES[value['choice']]} · {value['review_by'] or 'Date unconfirmed'}"
    elif isinstance(value, dict):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return text(value)


def action_entry(event):
    changes = ""
    if event["action"] != "registered":
        entries = [
            f"<li>{text(FIELDS.get(key, key))} changed from {change_value(key, change['before'])} "
            f"to {change_value(key, change['after'])}</li>"
            for key, change in event["changes"].items()
        ]
        if entries:
            changes = "<ul>" + "".join(entries) + "</ul>"
    reference = event["evidence_reference"]
    supporting = f"<p><strong>Supporting reference</strong> {text(reference)}</p>" if reference else ""
    return (
        f"<li><strong>{text(ACTIONS.get(event['action'], event['action']))}</strong>"
        f"<p>{text(event['actor'])} · {local_time(event['occurred_at'])}</p>"
        f"<p>{text(event['note'])}</p>{supporting}{changes}</li>"
    )


def notice_entry(notice):
    if notice.get("kind") == "legal_review":
        phase = f"Legal review · {STATES[notice['phase']]}"
    else:
        phase = "Overdue escalation" if notice["audience"] == "reviewer" else STATES[notice["phase"]]
    recipient = notice["recipient"] or "Reviewer queue"
    acknowledged = ""
    if notice["acknowledged_at"]:
        acknowledged = f"<p>Acknowledged by {text(notice['acknowledged_by'])} · {local_time(notice['acknowledged_at'])}</p>"
    return (f"<li><strong>{text(phase)}</strong><p>{text(recipient)} · {local_time(notice['created_at'])} "
            f"· Due {text(notice['due_date'])}</p>{acknowledged}</li>")


def direction_section(record):
    lines = [
        ("Register status", STATES[record["status"]]), ("Deadline status", STATES[record["due_state"]]),
        ("Responsible wing", record["wing"]), ("Assigned officer", record["officer"]),
        ("Legal Cell reviewer", record["reviewer"]), ("Verified due date", record["due_date"]),
        ("Deadline basis", record["deadline_basis"]), ("Direction type", DIRECTION_TYPES[record["direction_type"]]),
        ("Case filing date", record["case_filed_date"]), ("Property reference", record["property_reference"]),
        ("Order file", record["document_name"]), ("Order SHA-256", record["document_sha256"]),
    ]
    calculation = record["deadline_calculation"]
    if record.get("layout_name"):
        lines.append(("Verified layout", record["layout_name"]))
    if review := record.get("legal_review"):
        lines.extend([
            ("Legal Cell decision", LEGAL_REVIEW_CHOICES[review["choice"]]),
            ("Legal review or limitation date", review["review_by"]),
            ("Legal review reference", review["reference"]),
        ])
    if calculation:
        lines.append(("Deadline wording", calculation["source_phrase"]))
        if calculation["trigger_date"]:
            lines.extend([
                ("Starting event", calculation.get("trigger_context") or calculation["trigger"]),
                ("Verified event date", calculation["trigger_date"]),
            ])
    evidence = record["evidence"]
    sources = "".join(
        f"<figure><figcaption>{heading}Page {text(source['page'])}{SOURCE_METHODS.get(source.get('method'), '')}</figcaption>"
        f"<blockquote>{text(source['excerpt'])}</blockquote></figure>"
        for group, heading in (("sources", ""), ("adoption_sources", "Possible adoption wording · "))
        for source in evidence.get(group, [])
    ) or "<p>Source excerpts are unavailable for this record.</p>"
    if evidence.get("original_scan_checked"):
        sources += "<p>The reviewer confirmed the wording against the original scanned pages.</p>"
    events = "".join(action_entry(item) for item in record["events"])
    notices = "".join(notice_entry(item) for item in record["deadline_alerts"])
    notice_history = f"<ol>{notices}</ol>" if notices else "<p>No deadline notices recorded.</p>"
    return (
        f"<section class=\"report-direction\"><h2>Direction {record['id']}</h2>"
        f"<p class=\"direction\">{text(record['direction'])}</p>{metadata(lines)}"
        f"<h3>Order evidence</h3>{sources}<h3>Action history</h3><ol>{events}</ol>"
        f"<h3>Deadline notices</h3>{notice_history}</section>"
    )


def related_case(link):
    kind = "Contempt petition" if link["kind"] == "contempt" else "Related pending case"
    withdrawn = ""
    if link["withdrawn_at"]:
        withdrawn = (f"<p>Withdrawn by {text(link['withdrawn_by'])} · {local_time(link['withdrawn_at'])}</p>"
                     f"<p>{text(link['withdrawal_reason'])}</p>")
    return (
        f"<li><strong>{text(link['related_case_reference'])}</strong> · {kind}"
        f"<p>Verified by {text(link['verified_by'])} · {local_time(link['verified_at'])}</p>"
        f"<p>{text(link['evidence_reference'])}</p>{withdrawn}</li>"
    )


def render_report(register, record_id, account):
    reference, records, captured = register.case_report(record_id)
    links = next(record["case_links"] for record in records if record["id"] == record_id)
    link_content = f"<ul>{''.join(related_case(link) for link in links)}</ul>" if links else "<p>No related cases recorded.</p>"
    scope = f"BDA pilot register · Prepared by {text(account['username'])}" if account else "BDA compliance register"
    directions = "".join(direction_section(record) for record in records)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Case compliance report · {text(reference)}</title>
  <link rel="stylesheet" href="/styles.css">
  <script src="/case-report.js" defer></script>
</head>
<body class="case-report">
<main class="wrap">
  <nav class="actions report-controls" aria-label="Report actions">
    <a class="source-link" href="/register#direction-{record_id}">Back to case register</a>
    <button type="button" id="print-report">Print or save PDF</button>
  </nav>
  <header class="intro">
    <h1>Case compliance report</h1>
    <h2>{text(reference)}</h2>
    <p>{scope} · Snapshot taken {local_time(captured)}</p>
    <p>{len(records)} registered directions</p>
  </header>
  <section class="report-links"><h2>Related cases</h2>{link_content}</section>
  {directions}
</main>
</body>
</html>"""
