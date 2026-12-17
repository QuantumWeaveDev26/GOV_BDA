"""Compare labelled BDA court-order checks in text-only and optional OpenAI modes."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from ai_extraction import DEFAULT_MODEL, NoRedirects, OpenAIModel
from deadline_calculation import CalendarError, project
from extraction import extract_order


FIXTURES = Path(__file__).resolve().parent / "fixtures"
PUBLIC_STUDY = ("public_order", "adopted_order", "quashing_order")
PAIRED_STUDY = ("paired_english", "paired_kannada")


def contains(text, expected):
    # OCR may insert a zero-width joiner when Kannada letter clusters are read.
    folded = (text or "").casefold().replace("\u200c", "").replace("\u200d", "")
    return expected.casefold() in folded


def candidate_matches(candidate, check):
    method = check.get("method")
    allowed = {"ocr", "openai_ocr"} if method == "ocr" else {method}
    if not any(source["page"] == check["page"] and (method is None or source["method"] in allowed)
               for source in candidate["sources"]):
        return False
    if not (contains(candidate["direction"], check["direction"])
            and contains(candidate["direction"], check.get("direction_also_contains", ""))):
        return False
    if check.get("actor") and not contains(candidate["actor_mention"], check["actor"]):
        return False
    if "actor" in check and check["actor"] is None and candidate["actor_mention"] is not None:
        return False
    if any(flag in check and candidate[flag] != check[flag] for flag in ("earlier_order_context", "quoted_context")):
        return False
    if "adoption_page" in check and not any(
        source["page"] == check["adoption_page"] for source in candidate.get("adoption_sources", [])
    ):
        return False
    if check["deadline"] is None:
        return not candidate["deadlines"]
    for index, deadline in enumerate(candidate["deadlines"]):
        if not (contains(deadline["phrase"], check["deadline"])
                and contains(deadline["trigger"], check.get("trigger", ""))
                and contains(deadline.get("trigger_context"), check.get("trigger_context", ""))
                and deadline["kind"] == check.get("deadline_kind", deadline["kind"])):
            continue
        projection = check.get("projection")
        if not projection:
            return True
        try:
            preview = project(candidate, {"deadline_index": index, "trigger_date": projection["test_trigger_date"]})
        except CalendarError:
            continue
        if preview["projected_due_date"] == projection["expected_date"]:
            return True
    return False


def fixture_bytes(path, fixture):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != fixture["sha256"]:
        raise ValueError(f"{path.name} does not match the fingerprint of the labelled PDF.")
    return data


def server_report(data, port, *, scan_page=None):
    origin = f"http://127.0.0.1:{port}"
    headers = {"Origin": origin, "Content-Type": "application/pdf", "X-BDA-Use-OpenAI": "yes"}
    if scan_page is not None:
        headers["X-BDA-Scan-Page"] = str(scan_page)
    request = Request(
        f"{origin}/api/extract", data=data, method="POST",
        headers=headers,
    )
    try:
        with build_opener(ProxyHandler({}), NoRedirects()).open(request, timeout=140) as response:
            payload = response.read(2_000_001)
    except HTTPError as exc:
        with exc:
            raise ValueError(f"The local review server returned HTTP {exc.code}. Confirm the AI launcher is running.") from None
    except OSError:
        raise ValueError(f"The AI review server at {origin} did not respond.") from None
    if len(payload) > 2_000_000:
        raise ValueError("The local study response exceeds the size limit.")
    report = json.loads(payload)
    if not isinstance(report, dict) or report.get("document_sha256") != hashlib.sha256(data).hexdigest():
        raise ValueError("The local review server did not return a report for the labelled PDF.")
    if "candidates" not in report or "ai_extraction" not in report:
        raise ValueError("The local review server returned an incomplete report.")
    return report


def score(report, fixture):
    checks = []
    for check in fixture["checks"]:
        found = [c["id"] for c in report["candidates"] if candidate_matches(c, check)]
        checks.append({"label": check["label"], "passed": bool(found), "matches": found})
    if fixture.get("expect_no_current_deadlines"):
        timed = [c["id"] for c in report["candidates"]
                 if c["deadlines"] and not (c["quoted_context"] or c["earlier_order_context"])]
        checks.append({"label": "No deadline offered as current", "passed": not timed, "unexpected_ids": timed})
    if fixture.get("expect_no_bda"):
        bda = [c["id"] for c in report["candidates"] if c["bda_mentioned"]]
        checks.append({"label": "No candidate linked to BDA", "passed": not bda, "unexpected_ids": bda})
    return checks


def evaluate(name, data, fixture, *, model=None, server_port=None):
    baseline = extract_order(data)
    live = model is not None or server_port is not None
    scan_page = fixture.get("scan_page")
    if server_port is not None:
        report = server_report(data, server_port, scan_page=scan_page)
    elif model is not None:
        report = extract_order(data, model=model, scan_page=scan_page)
    else:
        report = baseline
    checks = score(report, fixture)
    result = {"file": name, "ocr_pages": report["ocr_pages"], "warnings": report["warnings"], "checks": checks}
    if live:
        result["text_only_checks"] = score(baseline, fixture)
        result["openai_transcribed_pages"] = report["openai_transcribed_pages"]
        result["ai_extraction"] = report["ai_extraction"]
        if scan_page is not None:
            checks.append({"label": f"Selected page image transcribed (page {scan_page})",
                           "passed": report["openai_transcribed_pages"] == [scan_page]})
        result["model_candidates"] = [
            {"id": item["id"], "page": item["sources"][0]["page"], "excerpt": item["direction"],
             "context": item["model_suggestion"]["context"]}
            for item in report["candidates"] if "model_suggestion" in item
        ]
        for check in checks:
            if "matches" in check:
                check["also_matched_by_rules"] = any(
                    item["id"] in check["matches"] and "model_suggestion" not in item for item in report["candidates"]
                )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    public = parser.add_mutually_exclusive_group()
    public.add_argument("--public-order", type=Path, help="Path to the public PDF for NC 2025:KHC:13300.")
    public.add_argument("--study-dir", type=Path, help="Folder containing 13300.pdf, 22406.pdf and 19388.pdf.")
    parser.add_argument("--paired-dir", type=Path,
                        help="Folder containing the matched 2022_3_558_562_EN.pdf and 2022_3_558_562_KAN.pdf reports.")
    ai = parser.add_mutually_exclusive_group()
    ai.add_argument("--ai-model", metavar="MODEL", nargs="?", const=DEFAULT_MODEL,
                    help="Run OpenAI checks using OPENAI_API_KEY from this terminal.")
    ai.add_argument("--server-port", type=int, nargs="?", const=8767,
                    help="Run OpenAI checks through the AI-enabled loopback server (default port 8767).")
    args = parser.parse_args()
    if args.server_port is not None and not 1 <= args.server_port <= 65535:
        parser.error("Enter a valid local server port.")
    live = args.ai_model is not None or args.server_port is not None
    if not (args.public_order or args.study_dir or args.paired_dir or live):
        parser.error("Choose --public-order, --study-dir, --paired-dir, --ai-model or --server-port.")
    labels = json.loads((FIXTURES / "validation-labels.json").read_text(encoding="utf-8"))
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    selected = []
    if live:
        scan = labels["bilingual_scan"]
        selected.append((FIXTURES / scan["file"], scan))
    if args.public_order:
        selected.append((args.public_order, labels["public_order"]))
    if args.study_dir:
        for key in PUBLIC_STUDY:
            fixture = labels[key]
            selected.append((args.study_dir / fixture["file"], fixture))
    if args.paired_dir:
        for key in PAIRED_STUDY:
            fixture = labels[key]
            selected.append((args.paired_dir / fixture["file"], fixture))
    reports = []
    try:
        model = OpenAIModel(args.ai_model) if args.ai_model else None
        fixtures = [(path.name, fixture_bytes(path, fixture), fixture) for path, fixture in selected]
        for name, data, fixture in fixtures:
            report = evaluate(name, data, fixture, model=model, server_port=args.server_port)
            reports.append(report)
            if live and report["ai_extraction"]["status"] != "completed":
                break
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(reports, indent=2, ensure_ascii=False))
    if live and any(report["ai_extraction"]["status"] != "completed" for report in reports):
        return 2
    return int(not all(check["passed"] for report in reports for check in report["checks"]))


if __name__ == "__main__":
    raise SystemExit(main())
