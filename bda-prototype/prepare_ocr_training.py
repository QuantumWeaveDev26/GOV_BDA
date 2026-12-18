"""Create Tesseract line TIFF and box pairs from fingerprinted public scans."""
import argparse
import json
from pathlib import Path
import pypdfium2 as pdf
from PIL import ImageOps
from scan_study import source

ROOT = Path(__file__).resolve().parent


def prepare(output, originals):
    output.mkdir(parents=True, exist_ok=True)
    originals.mkdir(parents=True, exist_ok=True)
    rows = json.loads((ROOT / "fixtures/ocr-training-lines.json").read_text(encoding="utf8"))
    for i, row in enumerate(rows):
        with pdf.PdfDocument(source(row, originals, True)) as document:
            page = document[row["page"] - 1]
            image = page.render(scale=min(3, 3500/max(page.get_size())), grayscale=True).to_pil()
            x,y,r,t = [row["line_bbox"][key] for key in ("x0", "y0", "x1", "y1")]
            cropped = image.crop((max(x-5,0),max(y-4,0),min(r+5,image.width),min(t+4,image.height)))
            w,h = cropped.size
            cropped = cropped.crop(tuple(int(value * size) for value,size in zip(row["crop"], (w,h,w,h))))
            line = ImageOps.expand(cropped,border=10,fill=255)
            line.save(output / f"line{i}.tif", dpi=(300,300))
            w,h = line.size
            (output / f"line{i}.box").write_bytes("".join(f"{c} 0 0 {w} {h} 0\n" for c in row["text"]+"\t").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--originals", type=Path, default=ROOT / "data/scan-study/originals")
    args = parser.parse_args()
    prepare(args.output, args.originals)
