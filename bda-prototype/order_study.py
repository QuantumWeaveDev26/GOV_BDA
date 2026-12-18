"""Check raw extraction against the local portal index before metadata enrichment."""
import json
from pathlib import Path
import re

from extraction import extract_order
from public_orders import INDEX
from scan_study import OUT, digest


def canonical(value):
    match = re.fullmatch(r"(WRIT PETITION|WRIT APPEAL|W\.?\s*[PA]\.?)\s*(?:NO\.?\s*)?(\d+)\s*(?:OF|/)\s*(\d{4})",
                         (value or "").upper())
    if not match:
        return None
    return "/".join(["WA" if "A" in match[1] else "WP", *match.groups()[1:]])


def check_direction(label, result):
    def clean(text):
        return re.sub(r"\s+", "", (text or "").casefold())
    candidates = result["operative_directions"]
    if not label["direction"]:
        return {"empty": not candidates}
    matches = [d for d in candidates if clean(label["direction"]) in clean(d["wording"])]
    checks = {"direction": bool(matches)}
    if label["period"]:
        checks["deadline"] = any(
            clean(label["period"]) in clean(entry["phrase"])
            and (clean(label["trigger"]) in clean(entry.get("trigger")) if label["trigger"] else not entry.get("trigger"))
            for candidate in matches for entry in candidate["deadlines"])
    return checks


def study():
    records = json.loads(INDEX.read_text(encoding="utf8"))
    labels = {r["digest"]: r for r in json.loads((INDEX.parents[2] / "fixtures/order_checks.json").read_text())}
    checks = {}
    details = []
    seen = set()
    for row in records:
        path = INDEX.parent / ("official/" + row["digest"] if row.get("portal") else row["cnr"])
        data = path.with_suffix(".pdf").read_bytes()
        if digest(data) != row["digest"] or row["digest"] in seen:
            raise ValueError("Duplicate or changed document")
        seen.add(row["digest"])
        result = extract_order(data)["structured_order"]
        if row["digest"] in labels:
            label = labels[row["digest"]]
            checks[label["case"]] = check_direction(label, result)
        details.append(dict(case=row["case_number"], expected_date=row["disposal_date"],
                            extracted_case=canonical(result["case_number"]), extracted_date=result["disposal_date"]))
    results = dict(total=len(details), case_matches=sum(r["case"] == r["extracted_case"] for r in details),
                   date_matches=sum(r["expected_date"] == r["extracted_date"] for r in details),
                   date_missing=sum(not r["extracted_date"] for r in details))
    if len(checks) != len(labels):
        raise ValueError("Missing labelled orders in local snapshot")
    for key in ("direction", "deadline", "empty"):
        values = [entry[key] for entry in checks.values() if key in entry]
        results[key] = [sum(values), len(values)]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "orders.json").write_text(json.dumps(dict(summary=results, details=details, checks=checks), indent=2), encoding="utf8")
    print(results)


if __name__ == "__main__":
    study()
