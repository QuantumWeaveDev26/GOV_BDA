"""Additional development pages, separate from the original 21-page sample."""
import json
from pathlib import Path
from extraction import extract_order
from scan_study import source, single_page, OUT, normalize
from kannada_model import preview


def run():
    pages = json.loads(Path(__file__).with_name("fixtures").joinpath("kannada_probe.json").read_text(encoding="utf8"))
    totals = [0, 0, 0]
    folder = OUT / "originals"
    folder.mkdir(parents=True, exist_ok=True)
    from hashlib import sha256
    from zipfile import ZipFile, ZIP_DEFLATED
    package = OUT.parent / "Kannada-blind-review.zip"
    with ZipFile(package, "w", ZIP_DEFLATED) as archive:
        archive.writestr("README.txt", "Transcribe the visible printed text of each page in reading order. Include numbers, English and Kannada. Use UTF-8 and save each .txt with the same stem as its PDF. Do not use OCR or view predictions. Mark unreadable text with [?] and document any issues separately. Submit the files to the evaluation lead for independent scoring. Public material only.")
        for row in pages:
            data = single_page(source(row, folder, True), row)
            name = row["sha256"][:12] + "-" + str(row["page"])
            archive.writestr(name + ".pdf", data)
            archive.writestr(name + ".txt", "")
    evidence = {}
    for row in pages:
        result = extract_order(single_page(source(row, folder, True), row), full_ocr=True)
        scan = result["ocr_review"][0]
        raw = scan["text"]
        name = row["sha256"][:12] + "-" + str(row["page"])
        evidence[name] = dict(raw=raw, suggested=preview(raw,scan["kannada_suggestions"]))
        for i, text in enumerate((raw, preview(raw, scan["kannada_suggestions"]))):
            totals[i] += sum(normalize(t) in normalize(text) for t in row["phrases"])
        totals[2] += len(row["phrases"])
        print(row["page"], totals, flush=True)
    (OUT / "probe-output.json").write_text(json.dumps({"pages": evidence, "counts": totals,
        "package_sha256": sha256(package.read_bytes()).hexdigest()}), encoding="utf8")


if __name__ == "__main__":
    run()
