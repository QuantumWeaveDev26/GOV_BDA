"""Build a read-only, unverified public case index separate from compliance records."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re

from deadline_calculation import AMOUNT_UNIT, number, add_period, CalendarError
from extraction import extract_order, page_texts
from staging_intake import ARCHIVE, bda_orders, download_pdf

ROOT = Path(__file__).resolve().parent / "data" / "public"
INDEX = ROOT / "orders.json"
LAYOUTS = {
    "Arkavathy": r"\barka[vw]a(?:th|t)[iy]\s+layout\b",
    "Nadaprabhu Kempegowda": r"\bkempe\s*gowda\s+layout\b",
    "Banashankari": r"\bbanashankar[iy]\s+(?:(?:[ivx]+|\d+(?:st|nd|rd|th)?)\s+)?(?:stage|layout)\b",
}


def projection(direction, disposal):
    text = direction["wording"]
    periods = list(AMOUNT_UNIT.finditer(text))
    if len(periods) != 1 or direction["conditional"]:
        return None
    match = periods[0]
    if not re.match(r"\s+from today\b", text[match.end():], re.I):
        return None
    if not re.search(r"\bBDA\b", text, re.I):
        return None
    try:
        count = number(match["amount"])
        if match["digits"] and int(match["digits"]) != count:
            return None
        return add_period(date.fromisoformat(disposal), count, match["unit"].lower().rstrip("s")).isoformat()
    except (ValueError, KeyError, CalendarError, OverflowError):
        return None


def summarize(entry, data):
    pages = page_texts(data)[0]
    text = " ".join(" ".join(p["text"] for p in pages).split())
    if not re.search(r"development\s+authority|\bb\.?d\.?a\b", text, re.I):
        return None
    report = extract_order(data)["structured_order"]
    directions = report["operative_directions"]
    for item in directions:
        item["projected"] = projection(item, entry["disposal_date"])
        item["eight"] = bool(re.search(r"\b(?:eight|8)\s*(?:\(8\)\s*)?weeks\b", item["wording"], re.I))
    directions.sort(key=lambda item: (not item["projected"], not item["eight"]))
    return {**{key: entry[key] for key in ("case_number", "cnr", "key", "disposal_date")},
            "digest": sha256(data).hexdigest(), "url": f"https://{ARCHIVE}/" + entry["key"],
            "directions": directions, "properties": report["property_metadata"],
            "layouts": [name for name, pattern in LAYOUTS.items() if re.search(pattern, text, re.I)],
            "kannada": bool(re.search("[ಀ-೿]", text))}


def add_official(path, portal, case, cnr, decided):
    """Import a reviewer-selected public judgment after checking its portal result."""
    data = path.read_bytes()
    if not re.fullmatch(r"KAHC01\d{10}", cnr) or not re.fullmatch(r"W[PA]/\d+/\d{4}", case):
        raise ValueError("Invalid CNR or WP/WA number")
    pages = page_texts(data)[0]
    header = " ".join(pages[0]["text"].upper().split())
    kind, num, year = case.split("/")
    title = "PETITION" if kind == "WP" else "APPEAL"
    if cnr not in header or not re.search(rf"WRIT {title} NO\.?\s*{num} OF {year}\b", header):
        raise ValueError("Case number or CNR does not match the PDF heading.")
    decided = date.fromisoformat(decided).isoformat()
    meta = extract_order(data)["structured_order"]
    if meta["disposal_date"] and decided != meta["disposal_date"]:
        raise ValueError("Decision date differs from PDF heading.")
    entry = dict(cnr=cnr, case_number=case, key=portal, disposal_date=decided)
    row = summarize(entry, data)
    if not row:
        raise ValueError("BDA name not found. Check the original.")
    row.update(portal=portal, url="/api/public-orders/" + cnr)
    directory = ROOT / "official"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / (row["digest"] + ".pdf")).write_bytes(data)
    direct = directory / "entries.json"
    rows = json.loads(direct.read_text()) if direct.exists() else {}
    rows[case] = row
    direct.write_text(json.dumps(rows))
    update_index(json.loads(INDEX.read_text()) if INDEX.exists() else [])


def update_index(rows):
    cases = {r["case_number"]: r for r in rows}
    direct = ROOT / "official" / "entries.json"
    if direct.exists():
        cases.update(json.loads(direct.read_text()))
    temp = INDEX.with_suffix(".tmp")
    temp.write_text(json.dumps(list(cases.values())), encoding="utf8")
    temp.replace(INDEX)
    print(len(cases), "indexed")


def sync_latest(year, limit=10):
    """Fetch missing disposed orders from the public mirror without approving them."""
    if not 1 <= limit <= 50:
        raise ValueError("Choose 1 to 50 downloads per pass.")
    ROOT.mkdir(parents=True, exist_ok=True)
    entries = list(bda_orders(str(year)).values())
    rows = json.loads(INDEX.read_text(encoding="utf8")) if INDEX.exists() else []
    cases = {row["case_number"] for row in rows}
    seen = {row["cnr"] for row in rows}
    failures, added = [], 0
    for entry in entries:
        case, cnr = entry["case_number"], entry["cnr"]
        if case in cases or cnr in seen or entry["disposal_nature"] != "DISPOSED":
            continue
        if not re.fullmatch(r"W[PA]/[0-9]+/[0-9]{4}", case):
            continue
        try:
            path = ROOT / (cnr + ".pdf")
            data = path.read_bytes() if path.exists() else download_pdf(f"https://{ARCHIVE}/" + entry["key"])
            row = summarize(entry, data)
            if not row:
                raise ValueError("No BDA reference in document")
            if not path.exists():
                path.write_bytes(data)
            rows.append(row)
            cases.add(case)
            seen.add(cnr)
            added += 1
        except (OSError, ValueError) as error:
            failures.append((cnr, str(error)))
        if added + len(failures) >= limit:
            break
    if added:
        # Merge against the latest snapshot in case an official PDF was added.
        latest = json.loads(INDEX.read_text(encoding="utf8")) if INDEX.exists() else []
        update_index(rows[-added:] + latest)
    return {"source": ARCHIVE, "matched": len(entries), "added": added, "failures": failures}


def build():
    ROOT.mkdir(parents=True, exist_ok=True)
    entries = []
    for year in range(2026, 2017, -1):
        path = ROOT / f"{year}.json"
        if not path.exists():
            path.write_text(json.dumps(list(bda_orders(str(year)).values())))
        entries.extend(json.loads(path.read_text()))
    cases = {}
    for prefix, limit in (("WA/", 30), ("WP/", 145)):
        matches = [e for e in entries if e["case_number"].startswith(prefix) and e["disposal_nature"] == "DISPOSED"]
        for entry in matches[:limit]:
            path = ROOT / (entry["cnr"] + ".pdf")
            try:
                if not path.exists():
                    path.write_bytes(download_pdf(f"https://{ARCHIVE}/" + entry["key"]))
                row = summarize(entry, path.read_bytes())
                if row:
                    cases.setdefault(row["case_number"], row)
            except (ValueError, OSError) as exc:
                print(entry["cnr"], exc)
    if not cases:
        raise RuntimeError("No readable orders found")
    update_index(cases.values())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true", help="Poll the selected public bench year hourly while running")
    parser.add_argument("--sync", type=int, metavar="YEAR", help="Refresh public archive metadata and add missing PDFs")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--official", nargs=5, metavar=("PDF", "PORTAL", "CASE", "CNR", "DATE"))
    args = parser.parse_args()
    if args.watch and args.sync is None:
        parser.error("--watch requires --sync YEAR")
    if args.sync is not None:
        if args.official:
            parser.error("Use --sync or --official in one run.")
        import time
        if not (1900 <= args.sync <= date.today().year and 1 <= args.limit <= 50):
            parser.error("Use a valid past or current year and 1 to 50 downloads.")
        while True:
            try:
                stats = sync_latest(args.sync, args.limit)
                print(json.dumps(stats), flush=True)
                if stats["failures"] and not args.watch:
                    raise SystemExit(1)
            except (ValueError, OSError) as exc:
                if not args.watch:
                    raise
                print("Public archive sync failed:", str(exc), flush=True)
            if not args.watch:
                break
            time.sleep(3600)
    elif args.official:
        path, portal, case, cnr, decided = args.official
        if portal not in ("eCourts", "Karnataka-HC"):
            parser.error("Choose Karnataka-HC or eCourts.")
        add_official(Path(path), portal, case, cnr, decided)
    else:
        build()
