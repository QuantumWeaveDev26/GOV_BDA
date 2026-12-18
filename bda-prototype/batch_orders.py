"""Stage a folder of public court PDFs, or download an approved URL manifest."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3

from extraction import MAX_BYTES, extract_order
from register import timestamp
from staging_intake import download_pdf

SCHEMA = """
CREATE TABLE IF NOT EXISTS order_versions (
    digest TEXT PRIMARY KEY, case_id TEXT NOT NULL, prior_digest TEXT REFERENCES order_versions(digest),
    classification TEXT NOT NULL, source TEXT NOT NULL, imported_at TEXT NOT NULL, report_json TEXT NOT NULL
)
"""
CASE = re.compile(r"(?:WRIT\s+(PETITION|APPEAL)|W\.?\s*([PA])\.?)\s*(?:(?:NO\.?)\s*|/\s*)?([0-9]+)\s*(?:OF|/)\s*([0-9]{4})\b", re.I)


def case_number(value):
    match = CASE.search(value or "")
    if not match:
        raise ValueError("No supported WP or WA case number in the PDF")
    kind, abbreviation, number, year = match.groups()
    return f"W{abbreviation.upper() if abbreviation else kind[0].upper()}/{int(number)}/{year}"


def stage(db, folder, source, data, local_ocr=False):
    digest = sha256(data).hexdigest()
    existing = db.execute("SELECT case_id FROM order_versions WHERE digest=?", (digest,)).fetchone()
    if existing:
        return {"status": "duplicate", "case": existing[0], "sha256": digest}
    if len(data) > MAX_BYTES:
        raise ValueError("PDF exceeds 20 MB")
    report = extract_order(data, local_ocr=local_ocr)
    structured = report["structured_order"]
    case = case_number(structured["case_number"])
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM order_versions WHERE digest=?", (digest,)).fetchone():
            return {"status": "duplicate", "case": case, "sha256": digest}
        prior = db.execute("SELECT digest FROM order_versions WHERE case_id=? ORDER BY rowid DESC LIMIT 1",
                           (case,)).fetchone()
        classification = "revised_order_candidate" if prior else "new"
        path = folder / (digest + ".pdf")
        if not path.exists():
            temporary = path.with_suffix(".tmp")
            temporary.write_bytes(data)
            temporary.replace(path)
        db.execute("INSERT INTO order_versions VALUES (?,?,?,?,?,?,?)",
                   (digest, case, prior[0] if prior else None, classification, source, timestamp(), json.dumps(report)))
    return {"status": classification, "case": case, "sha256": digest, "prior_sha256": prior[0] if prior else None}


def run(destination, folder=None, urls=None, local_ocr=False):
    destination.mkdir(parents=True, exist_ok=True)
    originals = destination / "originals"
    originals.mkdir(exist_ok=True)
    files = sorted(f for f in folder.iterdir() if f.is_file() and f.suffix.lower() == ".pdf") if folder else []
    links = [s.strip() for s in urls.read_text(encoding="utf-8-sig").splitlines() if s.strip()] if urls else []
    with closing(sqlite3.connect(destination / "batch.sqlite3", timeout=30)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute(SCHEMA)
        result = []
        for entry in [*files, *links]:
            source = entry.name if isinstance(entry, Path) else entry
            try:
                if isinstance(entry, Path):
                    with entry.open("rb") as fp:
                        data = fp.read(MAX_BYTES + 1)
                else:
                    data = download_pdf(entry)
                item = stage(db, originals, source, data, local_ocr)
            except (ValueError, OSError) as error:
                item = {"status": "error", "message": str(error)}
            result.append({"source": source, **item})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--folder", type=Path)
    sources.add_argument("--urls", type=Path)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--ocr", action="store_true")
    args = parser.parse_args()
    rows = run(args.destination, args.folder, args.urls, args.ocr)
    print(json.dumps(rows, indent=2))
    raise SystemExit(any(row["status"] == "error" for row in rows))
