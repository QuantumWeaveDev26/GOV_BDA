"""Reproduce a public Karnataka annexure study without adding filings to the register."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit
from urllib.request import urlopen

import pypdfium2 as pdf
from extraction import extract_order

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "fixtures/tribunal_scans.json"
OUT = ROOT / "data/scan-study"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def normalize(value):
    return re.sub(r"[\s\u200c\u200d]", "", unicodedata.normalize("NFC", value))


def measure(row, result):
    scan = result["ocr_review"][0]
    text = normalize(scan["text"])
    hits = [normalize(phrase) in text for phrase in row["phrases"]]
    surveys = result["structured_order"]["property_metadata"]["survey_numbers"]
    actual = set()
    for field in surveys:
        # OCR can use a Kannada zero for the dot above the abbreviation.
        field = field.replace("ನ೦", "ನಂ")
        for s in re.findall(r"\d+(?:\s*/\s*\d+)?", field):
            actual.add("".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in s if not c.isspace()))
    from kannada_model import suggest, preview
    proposals = suggest(scan["text"])
    assisted = normalize(preview(scan["text"], proposals))
    return dict(suggested_phrase_hits=[normalize(t) in assisted for t in row["phrases"]],
                suggestion_count=len(proposals), phrase_hits=hits, confidence=scan["confidence"],
                survey_hits=[s in actual for s in row["surveys"]],
                extra_numbers=sorted(actual.difference(row["surveys"])) if row["surveys"] else [],
                warnings=result["warnings"])


def single_page(data, row):
    with pdf.PdfDocument(data) as doc, pdf.PdfDocument.new() as part:
        part.import_pages(doc, pages=[row["page"] - 1])
        page = part[0]
        page.set_rotation((page.get_rotation() + row["rotate_clockwise"]) % 360)
        page.close()
        buf = io.BytesIO()
        part.save(buf)
        return buf.getvalue()


def render_digest(data):
    with pdf.PdfDocument(data) as doc:
        page = doc[0]
        pixels = page.render(scale=1).to_pil().tobytes()
        page.close()
        return digest(pixels)


def source(row, folder, download):
    path = folder / (row["sha256"] + ".pdf")
    if not path.exists() and download:
        url = row["url"]
        if urlsplit(url).netloc != "www.greentribunal.gov.in" or not url.startswith("https://"):
            raise ValueError("Unexpected tribunal source")
        with urlopen(url, timeout=90) as response:
            data = response.read(65000001)
        if len(data) > 65000000 or digest(data) != row["sha256"]:
            raise ValueError("Source changed. Check labels before accepting another version.")
        path.write_bytes(data)
    data = path.read_bytes()
    if digest(data) != row["sha256"]:
        raise ValueError("Source fingerprint mismatch")
    return data


def run(download=False, rescore=False):
    rows = json.loads(MANIFEST.read_text(encoding="utf8"))
    sources = OUT / "originals"
    sources.mkdir(parents=True, exist_ok=True)
    scores = []
    for number, row in enumerate(rows, 1):
        name = f"scan-{number:02d}"
        original = source(row, sources, download)
        output = OUT / (name + ".json")
        sample = OUT / (name + ".pdf")
        if rescore:
            result = json.loads(output.read_text(encoding="utf8"))
            if result["document_sha256"] != digest(sample.read_bytes()):
                raise ValueError("Sample changed since OCR")
            # Check that the rendered input still corresponds to this source page.
            if render_digest(sample.read_bytes()) != render_digest(single_page(original, row)):
                raise ValueError("Sample does not match manifest")
        else:
            data = single_page(original, row)
            sample.write_bytes(data)
            result = extract_order(data, full_ocr=True)
            output.write_text(json.dumps(result, ensure_ascii=False), encoding="utf8")
        score = measure(row, result)
        scores.append(dict(name=name, case=row["case"], annexure=row["annexure"], **score))
        print(name, score["phrase_hits"], score["survey_hits"], flush=True)
    totals = {}
    for field in ("phrase_hits", "suggested_phrase_hits", "survey_hits"):
        checks = [hit for score in scores for hit in score[field]]
        totals[field] = [sum(checks), len(checks)]
    print(totals)
    (OUT / "results.json").write_text(json.dumps(dict(manifest=digest(MANIFEST.read_bytes()),
        totals=totals, scores=scores), indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Fetch missing pinned public filings")
    parser.add_argument("--rescore", action="store_true", help="Recheck labels on existing OCR output")
    args = parser.parse_args()
    run(args.download, args.rescore)
