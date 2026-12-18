"""Compare native baseline and fine-tuned weights on held-out scans."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from urllib.request import urlopen

import pypdfium2 as pdf
from scan_study import normalize, single_page
from extraction import extract_order


def compare(model_dir, source_pdf):
    import tesserocr
    labels = json.loads(Path(__file__).with_name("fixtures").joinpath("ocr-unseen.json").read_text(encoding="utf8"))
    if source_pdf.exists():
        content = source_pdf.read_bytes()
    else:
        with urlopen(labels["source"],timeout=60) as response:
            content = response.read(65000001)
    if hashlib.sha256(content).hexdigest() != labels["sha256"]:
        raise ValueError("Held-out PDF fingerprint differs")
    out = {}
    with pdf.PdfDocument(content) as document:
        for model in ("kan", "fitted"):
            scores = []
            with tesserocr.PyTessBaseAPI(path=str(model_dir),lang=model+"+eng",oem=1,psm=3) as engine:
                for number, expected in labels["checks"].items():
                    page = document[int(number)-1]
                    bitmap = page.render(scale=min(3.5,3500/max(page.get_size())),grayscale=True)
                    engine.SetImage(bitmap.to_pil())
                    observed = normalize(engine.GetUTF8Text())
                    checks = expected.split("|")
                    scores.append([int(number),sum(normalize(word) in observed for word in checks),len(checks)])
                    bitmap.close()
                    page.close()
            out[model] = scores
    app_scores = []
    for number, expected in labels["checks"].items():
        data = single_page(content, {"page": int(number), "rotate_clockwise": 0})
        scan = extract_order(data, full_ocr=True)["ocr_review"][0]
        observed = normalize(scan["text"])
        checks = expected.split("|")
        app_scores.append([int(number), sum(normalize(word) in observed for word in checks), len(checks)])
    out["application"] = app_scores
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model_directory",type=Path)
    parser.add_argument("held_out_pdf",type=Path)
    args = parser.parse_args()
    result = compare(args.model_directory,args.held_out_pdf)
    print(json.dumps(result, indent=2))
