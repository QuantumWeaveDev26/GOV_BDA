"""Extract source-cited case/property metadata and BDA wing routing suggestions."""

import re

from register import DIRECTION_TYPES


CASE_NUMBER = re.compile(
    r"\b(?:"
    r"W\.?\s*P\.?(?:\s*\([A-Z]{1,4}\))?\s*(?:No\.?\s*)?\d{1,6}\s*(?:of|/)\s*\d{4}"
    r"|W\.?\s*A\.?\s*(?:No\.?\s*)?\d{1,6}\s*(?:of|/)\s*\d{4}"
    r"|C\.?\s*C\.?\s*C\.?(?:\s*\([A-Z]{1,5}\))?\s*(?:No\.?\s*)?\d{1,6}\s*(?:of|/)\s*\d{4}"
    r"|R\.?\s*F\.?\s*A\.?\s*(?:No\.?\s*)?\d{1,6}\s*(?:of|/)\s*\d{4}"
    r"|M\.?\s*F\.?\s*A\.?\s*(?:No\.?\s*)?\d{1,6}\s*(?:of|/)\s*\d{4}"
    r"|Criminal\s+Appeal\s+No\.?\s*\d{1,6}\s*(?:of|/)\s*\d{4}"
    r"|Civil\s+Appeal\s+No\.?\s*\d{1,6}\s*(?:of|/)\s*\d{4}"
    r"|Writ\s+Petition\s+No\.?\s*\d{1,6}\s*(?:of|/)\s*\d{4}"
    r"|Writ\s+Appeal\s+No\.?\s*\d{1,6}\s*(?:of|/)\s*\d{4}"
    r")\b",
    re.IGNORECASE,
)
NEUTRAL_CITATION = re.compile(r"\b\d{4}:KHC(?:-K|-D)?:\d{2,7}(?:-DB)?\b")
SURVEY_NUMBER = re.compile(
    r"(?:\bSy\.?\s*Nos?\.?\s*|\bSurvey\s+Nos?\.?\s*|(?:ಸರ್ವೆ|ಸರ್ವೇ|ಸ\.)\s*(?:ನ[ಂ೦]\.?|ಸ[ಂ೦]ಖ್ಯೆ)\s*[:\-]?\s*)"
    r"\d{1,4}(?:\s*[/\-]\s*[A-Za-z0-9೦-೯]{1,5})?(?:\s*(?:and|ಮತ್ತು|,|&)\s*\d{1,4}(?:\s*[/\-]\s*[A-Za-z0-9೦-೯]{1,5})?){0,15}(?!\d|\s*/|-\d)",
    re.IGNORECASE,
)
SITE_NUMBER = re.compile(
    r"(?:\bSite\s+Nos?\.?\s*|\bPlot\s+Nos?\.?\s*|ನಿವೇಶನ\s*(?:ನಂ\.?|ಸ[ಂ೦]ಖ್ಯೆ)\s*)"
    r"[A-Za-z0-9೦-೯]{1,10}(?:\s*[/\-]\s*[A-Za-z0-9೦-೯]{1,10}){0,4}"
    r"(?:\s+(?:or|and|ಅಥವಾ)\s+[0-9೦-೯]{1,8}\b)?",
    re.IGNORECASE,
)
LAYOUT_NAME = re.compile(
    r"\b(?:"
    r"Arkavath[iy]\s+Layout|Nadaprabhu\s+Kempegowda\s+Layout|Kempegowda\s+Layout"
    r"|Sir\s+M\.?\s*Visvesvaraya\s+Layout|Visvesvaraya\s+Layout"
    r"|Banashankari\s+(?:[1-6](?:st|nd|rd|th)|I{1,3}|IV|V|VI)\s+Stage(?:\s+Layout)?"
    r"|H\.?S\.?R\.?\s+Layout|Anjanapura(?:\s+Further\s+Extension)?\s+Layout"
    r"|BTM\s+Layout|HBR\s+Layout|HRBR\s+Layout|OMBR\s+Layout|RMV\s+(?:2nd|II)\s+Stage"
    r"|J\.?P\.?\s+Nagar(?:\s+\d(?:st|nd|rd|th)\s+Phase)?|Further\s+Extension\s+of\s+Mahalakshmi\s+Layout"
    r"|Shivaram\s+Karanth\s+Layout|Dr\.?\s*K\.?\s*Shivaram\s+Karanth\s+Layout"
    r"|[A-Z][A-Za-z0-9.\-]{2,24}(?:\s+[A-Z0-9][A-Za-z0-9.\-]{1,20}){0,3}\s+Layout"
    r")\b"
)
ORDER_DATE = re.compile(
    r"\b(?:dated|date\s+of\s+order|pronounced\s+on|decided\s+on|this\s+the)\s+"
    r"(\d{1,2}(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?(?:January|February|March|April|May|June|July|August|September|October|November|December),?\s+\d{4}"
    r"|\d{1,2}[./-]\d{1,2}[./-]\d{4})\b",
    re.IGNORECASE,
)

# Official BDA wings mentioned in the Government First Call 2 PS 4 problem statement.
WING_RULES = (
    ("Land Acquisition", re.compile(
        r"\b(?:land\s+acquisition|SLAO|ALAO|Additional\s+Land\s+Acquisition\s+Officer|"
        r"Special\s+Land\s+Acquisition\s+Officer|acquisition\s+proceedings|preliminary\s+notification|"
        r"final\s+notification|award|denotif\w*|reconvey\w*|release\s+of\s+land|possession\s+mahazar|"
        r"Sy\.?\s*No\.?|Survey\s+No\.?)\b|ಭೂಸ್ವಾಧೀನ",
        re.IGNORECASE,
    )),
    ("Estate / Allotment", re.compile(
        r"\b(?:allot\w*|alternative\s+site|incentive\s+site|sale\s+deed|lease[\s-]+cum[\s-]+sale|"
        r"possession\s+certificate|khata|katha|site\s+No\.?|allotment\s+letter|deputy\s+secretary|"
        r"estate\s+officer|cancel\w*\s+of\s+allotment)\b|ನಿವೇಶನ|ಹಂಚಿಕೆ|ಖಾತಾ",
        re.IGNORECASE,
    )),
    ("Town Planning", re.compile(
        r"\b(?:town\s+planning|CDP|RMP|master\s+plan|change\s+of\s+land\s+use|CLU|layout\s+plan|"
        r"building\s+plan|sanction\w*\s+plan|development\s+plan|zoning|civic\s+amenity|CA\s+site|"
        r"relinquishment\s+deed)\b|ನಗರ\s+ಯೋಜನೆ",
        re.IGNORECASE,
    )),
    ("Engineering", re.compile(
        r"\b(?:engineering|executive\s+engineer|assistant\s+executive\s+engineer|demoli\w*|"
        r"encroachment|road\s+widening|drain|formation\s+of\s+layout|fencing|compound\s+wall|"
        r"construction|infrastructure|boundary\s+wall|precipitate|coercive\s+steps)\b|ಎಂಜಿನಿಯರಿಂಗ್|ಒತ್ತುವರಿ",
        re.IGNORECASE,
    )),
    ("Finance", re.compile(
        r"\b(?:compensation|re-?determin\w*\s+compensation|refund|interest\s+at|pay\s+the\s+amount|"
        r"disburs\w*|deposit\s+the\s+amount|finance\s+member|accounts\s+officer|cost\s+of\s+Rs\.?|"
        r"rupees|₹)\b|ಪರಿಹಾರ|ಹಣ\s+ಪಾವತಿ",
        re.IGNORECASE,
    )),
    ("Legal Cell", re.compile(
        r"\b(?:Legal\s+Cell|affidavit|status\s+report|compliance\s+report|statement\s+of\s+objections|"
        r"contempt|writ\s+appeal|certified\s+copy|quashed|dismissed|disposed\s+of)\b|ರದ್ದುಪಡಿಸಲಾಗ|ಅಫಿಡವಿಟ್",
        re.IGNORECASE,
    )),
)

TYPE_RULES = (
    ("representation", re.compile(r"\b(?:representation|application|consider\s+the\s+(?:request|claim|representation|application))\b|ಅರ್ಜಿಯನ್ನು\s+ಪರಿಗಣಿಸ", re.IGNORECASE)),
    ("payment", re.compile(r"\b(?:compensation|refund|pay\s+(?:the\s+)?(?:amount|sum|cost)|disburs\w*|interest\s+at|deposit\s+(?:the\s+)?(?:amount|compensation))\b|ಪರಿಹಾರ", re.IGNORECASE)),
    ("land_property", re.compile(r"\b(?:allot\w*|alternative\s+site|reconvey\w*|release\s+of\s+land|possession(?!\s+certificate)|encroachment|demoli\w*|precipitate|coercive\s+steps|survey|layout(?!\s+plan)|site\s+No\.?)\b|ನಿವೇಶನ|ಭೂಸ್ವಾಧೀನ", re.IGNORECASE)),
    ("documents", re.compile(r"\b(?:sale\s+deed|khata|katha|possession\s+certificate|certified\s+copy|sanctioned\s+(?:layout\s+|building\s+)?plan|issue\s+(?:the\s+)?(?:document|deed|certificate|endorsement|sanction\w*\s+plan)|produce\s+(?:the\s+)?(?:record|file|document))\b|ಖಾತಾ|ದಾಖಲೆ", re.IGNORECASE)),
    ("report", re.compile(r"\b(?:status\s+report|compliance\s+report|action[\s-]+taken\s+report|affidavit|file\s+a\s+report)\b", re.IGNORECASE)),
)


def _compact(text):
    return " ".join((text or "").split())


def _collect_matches(pages, pattern, *, limit=6, group=0, exclude=None):
    found = []
    seen = set()
    for page in pages:
        text = page.get("text") or ""
        if not text:
            continue
        for match in pattern.finditer(text):
            raw = _compact(match.group(group))
            if not raw or (exclude and exclude(raw)):
                continue
            key = re.sub(r"\s+", " ", raw).casefold()
            if key in seen:
                continue
            seen.add(key)
            found.append({"value": raw, "page": page["page"], "method": page.get("method", "text")})
            if len(found) >= limit:
                return found
    return found


def _ignore_layout(value):
    folded = value.casefold()
    return folded in {"the layout", "said layout", "this layout", "such layout", "same layout", "a layout", "bda layout"} or len(value) < 6


def extract_case_metadata(pages):
    """Extract source-cited case numbers, neutral citations, property references and layouts."""
    cases = _collect_matches(pages, CASE_NUMBER, limit=5)
    citations = _collect_matches(pages, NEUTRAL_CITATION, limit=3)
    dates = _collect_matches(pages, ORDER_DATE, limit=3, group=1)
    surveys = _collect_matches(pages, SURVEY_NUMBER, limit=6)
    sites = _collect_matches(pages, SITE_NUMBER, limit=6)
    layouts = _collect_matches(pages, LAYOUT_NAME, limit=5, exclude=_ignore_layout)

    property_parts = [item["value"] for item in surveys[:3]] + [item["value"] for item in sites[:3]]
    return {
        "primary_case_reference": cases[0]["value"] if cases else (citations[0]["value"] if citations else None),
        "primary_layout_name": layouts[0]["value"] if layouts else None,
        "primary_property_reference": "; ".join(property_parts) if property_parts else None,
        "case_references": cases,
        "neutral_citations": citations,
        "order_dates": dates,
        "survey_numbers": surveys,
        "site_numbers": sites,
        "layout_names": layouts,
        "requires_reviewer_confirmation": True,
    }


def suggest_routing(candidate, metadata=None):
    """Propose responsible BDA wing and direction category backed by matched evidence cues."""
    text = _compact(candidate.get("direction", ""))
    metadata = metadata or {}
    has_bda = bool(candidate.get("bda_mentioned"))
    matched_wing = None
    wing_evidence = None
    for wing_name, pattern in WING_RULES:
        match = pattern.search(text)
        if match:
            matched_wing = wing_name
            wing_evidence = _compact(match.group(0))
            break

    # Fall back to document-level property cues only when BDA is implicated in the candidate.
    if matched_wing is None and has_bda:
        if metadata.get("survey_numbers"):
            matched_wing = "Land Acquisition"
            wing_evidence = metadata["survey_numbers"][0]["value"]
        elif metadata.get("site_numbers") or metadata.get("layout_names"):
            matched_wing = "Estate / Allotment"
            wing_evidence = (metadata["site_numbers"] or metadata["layout_names"])[0]["value"]
        else:
            matched_wing = "Legal Cell"
            wing_evidence = "BDA referenced; Legal Cell triage required"
    elif matched_wing is None:
        matched_wing = "Legal Cell"
        wing_evidence = "No specific wing keyword detected; Legal Cell review required"

    matched_type = "unclassified"
    type_evidence = None
    for code, pattern in TYPE_RULES:
        match = pattern.search(text)
        if match:
            matched_type = code
            type_evidence = _compact(match.group(0))
            break
    if matched_type == "unclassified" and re.search(r"\b(?:quashed|dismissed|disposed|allowed)\b|ರದ್ದುಪಡಿಸಲಾಗ", text, re.IGNORECASE):
        matched_type = "other"
        type_evidence = "Final court disposition"

    return {
        "suggested_wing": matched_wing,
        "wing_evidence": wing_evidence,
        "suggested_direction_type": matched_type,
        "suggested_direction_label": DIRECTION_TYPES[matched_type],
        "type_evidence": type_evidence,
        "requires_reviewer_confirmation": True,
    }
