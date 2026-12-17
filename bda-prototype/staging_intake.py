"""Validate approved order exports before manual staging intake."""

import argparse
from functools import lru_cache
from tempfile import TemporaryDirectory
from time import time
import re
from urllib.parse import urlencode
from xml.etree import ElementTree
import json
import hashlib
from urllib.parse import urlsplit
from urllib.request import build_opener
from ai_extraction import NoRedirects
from pathlib import Path

from extraction import MAX_BYTES, OrderError, extract_order
from register import case_key


ARCHIVE = "indian-high-court-judgments.s3.ap-south-1.amazonaws.com"
COURT_HOSTS = {ARCHIVE, "judiciary.karnataka.gov.in", "ecourts.gov.in",
               "karnatakajudiciary.kar.nic.in", "judgments.ecourts.gov.in",
               "hcservices.ecourts.gov.in", "api.sci.gov.in",
               "indian-supreme-court-judgments.s3.amazonaws.com"}


@lru_cache(maxsize=4)
def respondent_index(year, refresh_hour):
    """Read one public bench-year partition. Cache only matching disposed cases."""
    import duckdb
    if not isinstance(year, str) or not re.fullmatch(r"(19|20)[0-9]{2}", year):
        raise ValueError("Enter a four-digit judgment year.")
    partition = f"year={year}/court=29_3/bench=karnataka_bng_old"
    url = f"https://{ARCHIVE}/metadata/parquet/{partition}/metadata.parquet"
    with TemporaryDirectory() as directory:
        path = Path(directory) / "orders.parquet"
        with build_opener(NoRedirects()).open(url, timeout=60) as response:
            data = response.read(100_000_001)
            if len(data) > 100_000_000:
                raise ValueError("Archive partition exceeds the size limit.")
            path.write_bytes(data)
        try:
            with duckdb.connect() as db:
                rows = db.execute("""
                    SELECT title, cnr, decision_date, pdf_link, disposal_nature
                    FROM read_parquet(?)
                    WHERE upper(trim(disposal_nature)) = 'DISPOSED' AND decision_date IS NOT NULL
                    ORDER BY decision_date DESC, cnr
                """, [str(path)]).fetchall()
        except duckdb.Error as exc:
            raise ValueError("Could not read the court index.") from exc
    results = {}
    for title, cnr, decision, link, nature in rows:
        sides = re.split(r"\s+v(?:s|ersus)?\.?\s+", title or "", maxsplit=1, flags=re.I)
        if len(sides) != 2 or not re.search(
                r"\b(?:Bangalore|Bengaluru)\s+Development\s+Authority\b|\bB\.?\s*D\.?\s*A\b", sides[1], re.I):
            continue
        if not re.fullmatch(r"KAHC01\d{10}", cnr or ""):
            continue
        key = f"data/pdf/{partition}/" + (link or "").rsplit("/", 1)[-1]
        if valid_key(key, order_prefix(cnr, year)):
            results[key] = {"title": title, "cnr": cnr, "key": key, "year": year,
                            "case_number": sides[0].split(" of ")[0], "respondent": sides[1],
                            "disposal_date": str(decision)[:10], "disposal_nature": nature}
    return results


def bda_orders(year):
    return respondent_index(year, int(time() // 3600))


def order_prefix(cnr, year):
    if not isinstance(cnr, str) or not re.fullmatch(r"KAHC01[0-9]{10}", cnr):
        raise ValueError("Enter a Bengaluru High Court CNR starting with KAHC01 and ten digits.")
    if not isinstance(year, str) or not re.fullmatch(r"(19|20)[0-9]{2}", year):
        raise ValueError("Enter the four-digit judgment year.")
    return f"data/pdf/year={year}/court=29_3/bench=karnataka_bng_old/{cnr}_"


def court_orders(cnr, year):
    prefix = order_prefix(cnr, year)
    query = urlencode({"list-type": 2, "prefix": prefix, "max-keys": 100})
    with build_opener(NoRedirects()).open(f"https://{ARCHIVE}/?{query}", timeout=30) as response:
        try:
            root = ElementTree.fromstring(response.read(512000))
        except ElementTree.ParseError as exc:
            raise ValueError("Archive returned an invalid listing.") from exc
    keys = [item.text for item in root.findall(".//{*}Contents/{*}Key") if item.text]
    return {"orders": sorted([key for key in keys if valid_key(key, prefix)], reverse=True),
            "truncated": root.findtext("{*}IsTruncated") == "true"}


def valid_key(key, prefix):
    return isinstance(key, str) and re.fullmatch(
        re.escape(prefix) + r"[0-9]+_[0-9]{4}-[0-9]{2}-[0-9]{2}\.pdf", key
    ) is not None


def download_pdf(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc not in COURT_HOSTS:
        raise ValueError("Use a direct public PDF from an approved court host.")
    with build_opener(NoRedirects()).open(url, timeout=30) as response:
        data = response.read(MAX_BYTES + 1)
    extract_order(data)
    return data


def fetch_order(url, destination):
    data = download_pdf(url)
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / (hashlib.sha256(data).hexdigest() + ".pdf")
    if not target.exists():
        from server import ReviewHandler
        ReviewHandler.retain_pdf(destination, target.stem, data)
    return target


def inspect_orders(files, local_ocr=False, full_ocr=False):
    seen = set()
    seen_cases = set()
    for path in files:
        try:
            if not path.is_file():
                raise OSError("Choose a PDF file.")
            with path.open("rb") as stream:
                report = extract_order(stream.read(MAX_BYTES + 1), local_ocr=local_ocr, full_ocr=full_ocr)
        except (OrderError, OSError) as exc:
            yield {"file": path.name, "status": "rejected", "reason": str(exc)}
            continue
        digest = report["document_sha256"]
        metadata = report["case_metadata"]
        reference = metadata.get("primary_case_reference")
        key = case_key(reference) if reference else None
        status = "review"
        if digest in seen:
            status = "duplicate"
        elif key and key in seen_cases:
            status = "same_case_review"
        yield {"file": path.name, "status": status, "sha256": digest,
               "pages": report["page_count"], "metadata": metadata}
        seen.add(digest)
        if key:
            seen_cases.add(key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", nargs="*", type=Path)
    parser.add_argument("--url", action="append", default=[])
    parser.add_argument("--inbox", type=Path, default=Path("data/staging/inbox"))
    parser.add_argument("--ocr", action="store_true")
    parser.add_argument("--full-ocr", action="store_true")
    args = parser.parse_args()
    if not args.pdf and not args.url:
        parser.error("Provide PDFs or direct public URLs.")
    items = []
    for url in args.url:
        try:
            args.pdf.append(fetch_order(url, args.inbox))
        except (OSError, ValueError, OrderError) as exc:
            items.append({"file": urlsplit(url).hostname, "status": "rejected", "reason": str(exc)})
    items.extend(inspect_orders(args.pdf, args.ocr, args.full_ocr))
    print(json.dumps(items, indent=2))
    raise SystemExit(int(any(item["status"] == "rejected" for item in items)))
