"""Build a local-only, reviewable report with links to each original and OCR output."""
from html import escape
import json
from scan_study import MANIFEST, OUT, digest


def metric(title, pair):
    n, total = pair
    return f"<article>{title}<strong>{n} / {total}</strong>{n/total:.1%}</article>"


def build():
    scans = json.loads((OUT / "results.json").read_text(encoding="utf8"))
    orders = json.loads((OUT / "orders.json").read_text(encoding="utf8"))
    if scans["manifest"] != digest(MANIFEST.read_bytes()):
        raise ValueError("Reference labels changed. Rescore first.")
    cases = orders["summary"]
    metrics = metric("Case number", [cases["case_matches"], cases["total"]])
    metrics += metric("Disposal date", [cases["date_matches"], cases["total"]])
    metrics += metric("Target directions", cases["direction"])
    metrics += metric("Period and trigger", cases["deadline"])
    metrics += metric("Kannada phrases", scans["totals"]["phrase_hits"])
    metrics += metric("With suggested readings", scans["totals"]["suggested_phrase_hits"])
    metrics += metric("Survey numbers found", scans["totals"]["survey_hits"])
    cards = []
    for label, score in zip(json.loads(MANIFEST.read_text(encoding="utf8")), scans["scores"], strict=True):
        name = score["name"]
        checks = label["phrases"] + label["surveys"]
        hits = score["phrase_hits"] + score["survey_hits"]
        badges = " ".join(f'<span class="{"ok" if hit else "miss"}">{"✓" if hit else "Miss"} {escape(text)}</span>'
                          for text, hit in zip(checks, hits, strict=True))
        extra = ", ".join(score["extra_numbers"])
        cards.append(f"""<section><h3>{escape(label["case"])} · Annexure {escape(label["annexure"])}</h3>
        <small>PDF page {label["page"]} · OCR confidence {score["confidence"]}/100</small>
        <p lang="kn">{badges}</p>
        {f'<p>Additional unscored numbers: {escape(extra)}</p>' if extra else ''}
        <a href="{name}.pdf">Scan</a> <a href="{name}.json">OCR and fields</a>
        <a href="originals/{label['sha256']}.pdf#page={label['page']}">Full filing</a>
        <a href="{escape(label['url'])}#page={label['page']}">Tribunal</a></section>""")
    exceptions = "".join(f"""<tr><td>{escape(r['case'])}</td><td>{escape(r['extracted_case'] or 'Missing')}</td>
        <td>{r['expected_date']}</td><td>{r['extracted_date'] or 'Missing'}</td></tr>"""
        for r in orders["details"] if r["case"] != r["extracted_case"] or r["expected_date"] != r["extracted_date"])
    html = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
    <title>BDA | Extraction evidence</title><style>
    *{box-sizing:border-box}body{margin:auto;padding:4vw;max-width:1220px;background:#f3f6fa;color:#152942;font:16px/1.55 system-ui}
    h1{font-size:clamp(28px,4vw,46px);line-height:1.15;margin:12px 0}h2{margin:34px 0 10px}h3{margin:0}
    small,b{color:#475f79}main,header{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))}
    header{grid-template-columns:repeat(auto-fit,minmax(185px,1fr))}article,section,details{background:white;border:1px solid #dce4ee;padding:20px;border-radius:12px}
    article{background:#113251;color:#daedff}strong{display:block;font-size:32px;color:white}a{color:#005986;margin-right:12px;display:inline-block;font-weight:600;font-size:14px}
    span{display:inline-block;padding:4px 7px;margin:3px 0;border-radius:6px}.ok{background:#dcf6ec;color:#09563f}.miss{background:#fff1d8;color:#873909}
    details{overflow:auto}summary{cursor:pointer;font-weight:bold}td,th{padding:9px;border-bottom:1px solid #dce4ee;text-align:left}table{width:100%}
    </style><body><b>BDA / STAGING VALIDATION</b><h1>Extraction evidence</h1>
    <p>Public documents · Local OCR · Developer evaluation · Legal Cell sign-off pending</p>"""
    html += f"""<header>{metrics}</header><h2>High Court orders</h2>
    <p>Raw PDF predictions compared with the public index before portal fields are applied.
    The 20-order developer sample contains 18 selected direction phrases and two negative controls.
    On 11 of those directions the period and starting event were checked together, including one missing trigger.
    Rules were tuned on these examples. This is a regression test, not an independent validation.</p><p>
    Missing dates count as misses. A connected judgment may lead with another case number.</p>
    <details><summary>Inspect mismatches and missing fields</summary><table><tr><th>Index</th><th>Extracted</th>
    <th>Index date</th><th>Extracted date</th></tr>{exceptions}</table></details>
    <h2>Kannada annexures</h2><p>One page per National Green Tribunal annexure. These filings include other Karnataka agencies.
    The assisted score simulates accepting every proposed reading. Badges reflect the original OCR.
    The source transcript and legal fields stay unchanged until human review.
    The tests check two selected phrases per page and selected survey numbers on labelled pages.
    A match anywhere on the page counts. Additional numbers are unscored. Confidence is the OCR engine’s estimate.
    These checks do not measure full transcription accuracy, deadline accuracy or legal correctness.</p>
    <main>{"".join(cards)}</main></body></html>"""
    (OUT / "index.html").write_text(html, encoding="utf8")


if __name__ == "__main__":
    build()
