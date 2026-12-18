"""Score a separately transcribed pack against the exact stored OCR run."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata
from scan_study import OUT


def normalized(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC",text).replace("\u200c","").replace("\u200d","")).strip()


def distance(reference, predicted):
    # Standard global Levenshtein distance with one row of storage.
    previous = list(range(len(predicted)+1))
    for i, char in enumerate(reference, 1):
        row = [i]
        for j, other in enumerate(predicted, 1):
            row.append(min(previous[j]+1, row[-1]+1, previous[j-1]+int(char != other)))
        previous = row
    return previous[-1]


def score(folder, evidence):
    counts = {"characters": 0, "raw_errors": 0, "assisted_errors": 0}
    details = {}
    for key, text in evidence["pages"].items():
        transcript = folder / (key + ".txt")
        reference = normalized(transcript.read_text(encoding="utf-8-sig"))
        if not reference or not re.search(r"[ಅ-ಹ]", reference):
            raise ValueError(f"Missing Kannada transcription for {key}")
        if "[?]" in reference:
            raise ValueError(f"Adjudicate unreadable portions of {key} before scoring")
        details[key] = dict(characters=len(reference), raw_errors=distance(reference, normalized(text["raw"])),
                            assisted_errors=distance(reference, normalized(text["suggested"])))
        for field in counts:
            counts[field] += details[key][field]
    if not counts["characters"]:
        raise ValueError("Empty study")
    return dict(counts=counts, raw_cer=counts["raw_errors"]/counts["characters"],
                assisted_cer=counts["assisted_errors"]/counts["characters"], pages=details)


if __name__ == "__main__":
    from zipfile import ZipFile
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    args = parser.parse_args()
    evidence = json.loads((OUT / "probe-output.json").read_text(encoding="utf8"))
    archive = OUT.parent / "Kannada-blind-review.zip"
    if sha256(archive.read_bytes()).hexdigest() != evidence["package_sha256"]:
        parser.error("The original ZIP differs from the OCR run")
    with ZipFile(archive) as z:
        for key in evidence["pages"]:
            name = key + ".pdf"
            if (args.folder / name).read_bytes() != z.read(name):
                parser.error("Reference page mismatch")
    print(json.dumps(score(args.folder, evidence),indent=2))
