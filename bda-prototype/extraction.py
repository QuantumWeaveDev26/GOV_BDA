"""Find candidate directions in a court order and preserve their source evidence."""

import base64
import hashlib
import io
import re
from bisect import bisect_right
from textwrap import wrap
from threading import Lock

import pypdfium2 as pdfium
from pypdfium2.raw import FPDF_ERR_PASSWORD


MAX_BYTES = 20 * 1024 * 1024
OCR_MAX_EDGE = 3500
MAX_PAGES = 100
MIN_PAGE_TEXT = 35
PDFIUM_LOCK = Lock()

FURNITURE = re.compile(
    r"^(?:[-–]\s*\d+\s*[-–]|HC-KAR|page\s+\d+(?:\s+of\s+\d+)?|"
    r"NC\s*:\s*\d{4}\s*:\s*KHC[\w:\- ]*|"
    r"(?:WP|WA|CCC|RP)\s+No\.?\s*[\d/]+(?:\s+of\s+\d{4})?)$", re.I
)
SCR_HEADER = re.compile(r"\AA\nB\nC\nD\nE\nF\nG\nH\n\d{2,5}(?: SUPREME COURT REPORTS \[\d{4}\] \d+ S\.C\.R\.)?\n")
SCR_FOOTER = re.compile(
    r"\n(?:[A-Z][A-Z0-9 .,&'()–/-]+ v\. [A-Z][A-Z0-9 .,&'()–/-]+"
    r"(?:\n\[[A-Z. ,]+, J{1,2}\.\])?|\[\d{4}\] \d+ S\.C\.R\. \d+)\Z"
)
SCR_REPORTER_NOTE = re.compile(r"\A[A-Z][a-z]+(?: [A-Z][a-z]+){1,3} (?:Appeal|Petition) (?:partly )?(?:allowed|dismissed)\.\n")
ORDER_HEADING = re.compile(r"(?im)^[ \t]*(?:(?:oral\s+|the\s+following\s+)?order|ಆದೇಶ)[ \t]*:?[ \t]*$")
CASE_HISTORY_HEADER = re.compile(
    r"\bdaily\s+orders\s*:\s*[^:]{1,80}\s+status\s*:\s*"
    r"(?:pending|disposed(?:\s+of)?)\s+case\s+number\s*:", re.I,
)
FINAL_ORDER_INTRO = re.compile(r"\b(?:we|i)\s+(?:proceed\s+to\s+pass|pass)\s+the\s+following\s*:?\s*$", re.I)
SENTENCE_END = re.compile(r'(?P<end>[.!?।;]["”]?)\s+(?=[A-Z0-9\u0c80-\u0cff“"(\[])')
ABBREVIATION = re.compile(r"(?:\b(?:no|nos|mr|mrs|ms|dr|smt|sri|st|vs|etc)\.|\b[A-Z]\.)$", re.I)
PARAGRAPH = re.compile(r"\n\s*\n+|(?m:^\s*(?:\d{1,2}\.\s+|\([ivxlcdm]+\)\s+))", re.I)
WRAPPED_DEADLINE = re.compile(
    r"(?<=[\w)])\n[ \t]*\n+[ \t]*(?=(?:within|on\s+or\s+before|no\s+later\s+than|not\s+later\s+than)\b)", re.I
)
CLAUSE_SPLIT = re.compile(
    r";\s+|,?\s+and\s+(?=(?:if\b|(?:the\s+)?(?:respondents?|BDA|petitioner\w*|"
    r"authority|commissioner|parties)\b.{0,75}?\b(?:shall|is|are|must)\b))", re.I
)

BDA = re.compile(
    r"\b(?:B\.?\s*D\.?\s*A\.?|(?:Bangalore|Bengaluru)\s+Development\s+Authority)\b|"
    r"ಬೆ[ಂ೦]ಗಳೂರು\s+ಅಭಿವೃ(?:ದ್ಧಿ|ದ್ದಿ)\s+ಪ್ರಾಧಿಕಾರ", re.I
)
DIRECTION = re.compile(
    r"\b(?:is|are)\s+(?:hereby\s+)?restrained\s+from\b|"
    r"\b(?:allotment|payment|refund|transfer|decision)\b[^.;]{0,75}\bshould be (?:made|completed|issued) within\b|"
    r"\bdisposed\s+off?,?\s+directing\s+(?:the\s+)?respondents?\b|"
    r"\b(?:is|are|be|hereby|accordingly)\s+(?:hereby\s+|accordingly\s+)?directed\b|"
    r"\b(?:we|this court|i)\s+(?:hereby\s+|accordingly\s+)?direct\b|"
    r"\b(?:specific|following)\s+direction\s+to\b|\bappropriate\s+to\s+direct\b|"
    r"\b(?:shall|must)\s+(?!be\s+(?:read|understood)\b)[\w-]+|"
    r"\b(?:shall\s+be\s+at\s+liberty|(?:is|are)\s+at\s+liberty|it\s+is\s+open\s+(?:to|for))\b|"
    r"ನಿರ್ದೇಶಿಸಲಾಗಿದೆ|ನಿರ್ದೇಶಿಸುತ್ತೇವೆ|ಸಲ್ಲಿಸಬೇಕು|ಪರಿಗಣಿಸಬೇಕು|ಪಾವತಿಸಬೇಕು|ಕೈಗೊಳ್ಳಬೇಕು|ಮಾಡತಕ್ಕದ್ದು|ಮಾಡಬೇಕು|ಒಳಗಾಗಿ|ಒಳಗೆ",
    re.I,
)
NON_OPERATIVE = re.compile(
    r"(?:\b(?:learned\s+)?counsel\b.{0,100}?\b(?:submits?|contends?|argues?|prays?|requests?)\b|"
    r"\b(?:it\s+is\s+(?:submitted|contended|prayed)|praying\s+(?:to|for)|the\s+prayer\s+is)\b|"
    r"\b(?:earlier|previously)\s+(?:was|were)\s+directed\b)", re.I
)
CASE_ONLY = re.compile(r"\b(?:petition|appeal|application|case)\s+(?:stands?|is|are|shall\s+stand)\s+(?:disposed\s+of|dismissed|allowed)\b", re.I)
QUASHING_DISPOSITION = re.compile(
    r"\b(?:impugned|challenged)\s+[^.;]{1,240}?\s+(?:is|are)\s+(?:hereby\s+)?(?:quashed|set\s+aside)\b",
    re.I,
)
HEREBY_QUASHED = re.compile(r"\b(?:is|are)\s+hereby\s+(?:quashed|set\s+aside)\b", re.I)
PRESENT_DISPOSITION = re.compile(
    r"\b(?:the|this)\s+present\s+(?:appeal|petition)\s+(?:succeeds|is\s+(?:partly\s+)?allowed)\b", re.I,
)
EARLIER_DIRECTION = re.compile(
    r"\b(?:had\s+(?:(?:also|earlier|previously)\s+)?(?:directed|ordered)|"
    r"(?:earlier|previous)\s+order\s+(?:directs?|directed|requires?|required))\b", re.I
)
ACTOR = re.compile(r"\b(?:respondents?|petitioners?)(?:\s+(?:Nos?\.?|number)\s*\d+(?:\s*(?:and|&)\s*\d+)?)?\b", re.I)
PASSIVE_BDA = re.compile(
    rf"\b(?:shall|must)\s+be\s+[^,;.]+?\bby\s+(?:the\s+)?"
    rf"(?:respondents?\s*[-–]\s*)?(?P<party>{BDA.pattern})", re.I
)
DIRECTED_BDA = re.compile(
    rf"\b(?:direction\s+to|direct)\s+(?:the\s+)?(?:commissioner\s*,\s*)?"
    rf"(?P<party>{BDA.pattern})", re.I
)
PASSIVE_RESTRAINT = re.compile(r"\bno\s+coercive\s+(?:steps?|action)\s+(?:shall|must)\s+be\s+taken\b", re.I)
QUOTE_MARKERS = re.compile(r'(?m)(?P<open>^["“](?=\w|\())|(?P<close>(?<=[.!?;।])["”](?=[ \t]*$))')
INCORPORATION = re.compile(r"\bdisposed\s+(?:of\s+)?(?:on|in)\s+(?:the\s+)?same\s+terms\b", re.I)
ADOPTION_CLAUSE = re.compile(
    r"\b(?:the|this)\s+(?:present\s+)?(?:writ\s+)?(?:petition|appeal)\s+(?:stands?|is)\s+"
    + INCORPORATION.pattern, re.I,
)
CONDITIONAL = re.compile(r"\b(?:if|in\s+the\s+event|subject\s+to|provided\s+that|upon)\b|ಒಂದು ವೇಳೆ|ಒದಗಿಸಿದಲ್ಲಿ", re.I)

NUMBER = (
    r"(?:\d{1,4}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty(?:[ -](?:one|two|three|"
    r"four|five|six|seven|eight|nine))?|thirty|forty(?:[ -]five)?|sixty|ninety|ನಾಲ್ಕು|ಎರಡು|ಮೂರು|ಆರು|ಎಂಟು|ಒಂದು)"
)
KANNADA_PLURAL_UNIT = r"(?:ದಿನಗಳ|ವಾರಗಳ|ತಿಂಗಳ)"
UNIT = rf"(?:working\s+days?|business\s+days?|calendar\s+days?|days?|weeks?|months?|years?|hours?|ದಿನಗಳು|ತಿಂಗಳು|{KANNADA_PLURAL_UNIT}|ದಿನ|ವಾರ)"
MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
DATE = rf"(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}[./-]\d{{1,2}}[./-]\d{{2,4}}|\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH}\.?[,]?\s+\d{{4}}|{MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?[,]?\s+\d{{4}})"
DEADLINE = re.compile(
    rf"(?P<fixed>\bon\s+{DATE}\s+at\s+\d{{1,2}}(?:[.:]\d{{2}})?\s*[ap]\.?m\.?|"
    rf"(?:on\s+or\s+before|not\s+later\s+than|no\s+later\s+than|by|before)\s+(?:the\s+)?{DATE})|"
    rf"(?P<relative>\b(?:within|not\s+later\s+than|no\s+later\s+than|in)\s+(?:(?:a\s+period|(?:an?\s+)?(?:outer|upper)\s+limit|a\s+maximum|the\s+next)\s+(?:of\s+)?)?{NUMBER}(?:\s*\(\d{{1,4}}\))?\s+{UNIT}\b|"
    rf"{NUMBER}\s+(?:{UNIT}\s*(?:ಒಳಗೆ|ಒಳಗಾಗಿ)|{KANNADA_PLURAL_UNIT}ಲ್ಲಿ(?![\w\u0C80-\u0CFF])))|"
    r"(?P<event>\b(?:on\s+or\s+before|by|before)\s+the\s+next\s+(?:date|hearing|listing)\b|"
    r"\b(?:until|till)\s+such\s+(?:date|time)\b|"
    r"\b(?:until|till)\s+(?:the\s+)?consideration\s+of\s+[^.;,]{1,180}(?=,|\s+no\s+coercive\b))|"
    r"(?P<urgent>\b(?:forthwith|immediately|at\s+the\s+earliest|as\s+expeditiously\s+as\s+possible)\b|ತಕ್ಷಣ)", re.I
)
TRIGGER = re.compile(
    r"^\s*,?\s*(?P<event>thereafter\b|from\s+then\b|hereof\b|ಇಂದ|"
    r"(?:from|after|of)\s+(?:today|this\s+order)\b|"
    r"(?:from|after|of)\s+(?:the\s+)?(?:date\s+of\s+(?:the\s+)?)?"
    r"(?:receipt|receiving|service|communication|production|filing|submission|presentation|passing|uploading|pronouncement|such\s+\w+)"
    r"(?:(?!\s+(?:by\s+paying|in\s+accordance|and\s+if)\b)[^;,.।]){0,140})", re.I
)
KANNADA_TRIGGER = re.compile(r"(?:ಆದೇಶದ\s+ಪ್ರತಿ\s+)?(?:ಸ್ವೀಕರಿಸಿದ|ಸ್ಟೀಕರಿಸಿದ)\s+ದಿನದಿ[ಂ೦]ದ\s*$")
REFERENTIAL_TRIGGERS = frozenset({"thereafter", "from then", "hereof"})
FILING_CONDITION = re.compile(
    r"^if\s+(?P<event>(?:such|the|a|an)\s+(?:fresh\s+)?(?:representation|application)\s+"
    r"is\s+(?:made|filed|submitted|received)(?:\s+(?:by|to|with)\s+[^,.;]{1,140})?)\s*,\s*"
    r"(?:the\s+same|it)\s+(?:shall|must)\s+be\s+considered"
    rf"(?:\s+by\s+(?:the\s+)?(?:respondents?\s*[-–]\s*)?(?:{BDA.pattern}|{ACTOR.pattern}))?\s*$",
    re.I,
)


class OrderError(ValueError):
    """A user-facing PDF validation or processing problem."""


KANNADA_OCR_FIXES = (
    (re.compile(r"ಬೆ[0೦]ಗಳೂರು"), "ಬೆಂಗಳೂರು"),
    (re.compile(r"ಅಭಿವೃದ್ದಿ"), "ಅಭಿವೃದ್ಧಿ"),
    (re.compile(r"ಸ್ಟೀಕರಿಸಿದ"), "ಸ್ವೀಕರಿಸಿದ"),
    (re.compile(r"ನಿರ್ದೆಶಿಸಲಾಗಿದೆ"), "ನಿರ್ದೇಶಿಸಲಾಗಿದೆ"),
    (re.compile(r"ದಿನದಿ೦ದ"), "ದಿನದಿಂದ"),
)


CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def normalize_kannada_ocr(text):
    """Normalize known Tesseract Kannada OCR glyph confusions while preserving legal wording."""
    cleaned = text.replace("\u200c", "").replace("\u200d", "").replace("\x02", "-")
    cleaned = CONTROL_CHARS.sub("", cleaned)
    for pattern, replacement in KANNADA_OCR_FIXES:
        cleaned = pattern.sub(replacement, cleaned)
    return cleaned


def clean_page(text):
    """Remove known page furniture and retain readable paragraph boundaries."""
    rows = normalize_kannada_ocr(text.replace("\u00ad", "").replace("\u200b", "")).splitlines()
    page = "\n".join(row.strip() for row in rows if not FURNITURE.fullmatch(row.strip())).strip()
    if SCR_HEADER.match(page):
        page = SCR_HEADER.sub("", page)
        page = SCR_REPORTER_NOTE.sub("", SCR_FOOTER.sub("", page))
    return WRAPPED_DEADLINE.sub("\n", page)


def compact(text):
    return re.sub(r"\s+", " ", text).strip()


def page_texts(data):
    try:
        with PDFIUM_LOCK, pdfium.PdfDocument(data) as document:
            return document_texts(document)
    except pdfium.PdfiumError as exc:
        if exc.err_code == FPDF_ERR_PASSWORD:
            raise OrderError("The PDF is password protected. Use an authorized unlocked copy.") from exc
        raise OrderError("The PDF could not be opened. Check that it is a valid PDF.") from exc


def document_texts(document):
    count = len(document)
    if not 1 <= count <= MAX_PAGES:
        raise OrderError(f"The PDF must contain 1 to {MAX_PAGES} pages.")
    pages = []
    warnings = []
    for index in range(count):
        try:
            page = document[index]
            try:
                text_page = page.get_textpage()
                try:
                    text = clean_page(text_page.get_text_bounded())
                finally:
                    text_page.close()
            finally:
                page.close()
        except pdfium.PdfiumError:
            text = ""
            warnings.append(f"Page {index + 1} could not be read from its text layer.")
        pages.append({"page": index + 1, "text": text, "method": "text"})

    return pages, warnings


def render_page_images(document, page_numbers, max_edge, image_format, *, max_scale=3.0):
    images = {}
    for number in page_numbers:
        page = document[number - 1]
        try:
            width, height = page.get_size()
            scale = min(max_scale, max_edge / max(width, height))
            bitmap = page.render(scale=scale, grayscale=True)
            try:
                with io.BytesIO() as encoded:
                    save_kwargs = {"quality": 92} if image_format.upper() == "JPEG" else {"optimize": True}
                    bitmap.to_pil().save(encoded, format=image_format, **save_kwargs)
                    images[number] = base64.b64encode(encoded.getvalue()).decode("ascii")
            finally:
                bitmap.close()
        finally:
            page.close()
    return images


def transcribe_pages(data, pages, model, scan_page):
    from ai_extraction import MAX_SCAN_PAGES, MAX_TRANSCRIPT_CHARS, ModelError

    warnings = []
    if scan_page is not None:
        selected = {scan_page: pages[scan_page - 1]}
    else:
        sparse = [page for page in pages if len(compact(page["text"])) < MIN_PAGE_TEXT]
        selected = {page["page"]: page for page in sparse[-MAX_SCAN_PAGES:]}
        if len(sparse) > MAX_SCAN_PAGES:
            warnings.append(f"OpenAI scan transcription is limited to the last {MAX_SCAN_PAGES} pages with little text.")
    if not selected:
        return warnings
    try:
        with PDFIUM_LOCK, pdfium.PdfDocument(data) as document:
            images = render_page_images(document, selected, 2200, "PNG")
        transcripts = model.transcribe({number: f"data:image/png;base64,{image}" for number, image in images.items()})
    except ModelError as exc:
        warnings.append(f"OpenAI scan transcription was unavailable. {exc} Check the original scanned pages.")
        return warnings
    except (ImportError, OSError, ValueError, pdfium.PdfiumError):
        warnings.append("OpenAI scan transcription was unavailable. Check the scanned pages in the original PDF.")
        return warnings

    by_page = {}
    repeated = set()
    for item in transcripts:
        if not isinstance(item, dict) or type(item.get("page")) is not int:
            continue
        number = item["page"]
        if number in by_page:
            repeated.add(number)
        wording = item.get("text")
        if number in selected and isinstance(wording, str) and len(wording) <= MAX_TRANSCRIPT_CHARS:
            by_page[number] = clean_page(wording)
    for number, wording in by_page.items():
        if number not in repeated and len(compact(wording)) >= MIN_PAGE_TEXT:
            selected[number].update(text=wording, method="openai_ocr", transcription_model=model.name)
    if scan_page is not None and selected[scan_page]["method"] != "openai_ocr":
        warnings.append(f"OpenAI returned no usable transcription for page {scan_page}. Review the original page.")
    return warnings


def boundaries(text):
    """Split prose without breaking familiar case-reference abbreviations."""
    ends = {match.start() for match in PARAGRAPH.finditer(text)}
    ends.update(m.start() for m in re.finditer(r"(?m)^[ \t]*\(?[ivx]{1,6}\)\s+", text))
    for match in SENTENCE_END.finditer(text):
        punctuation = match.start() + 1
        if not ABBREVIATION.search(text[max(0, punctuation - 12):punctuation]):
            ends.add(match.end("end"))
    bounds = sorted({0, len(text), *ends})
    return zip(bounds, bounds[1:])


def clauses(text, start, end):
    """Split a sentence when both halves contain a possible direction."""
    for split in CLAUSE_SPLIT.finditer(text, start, end):
        if DIRECTION.search(text, start, split.start()) and DIRECTION.search(text, split.end(), end):
            yield start, split.start()
            start = split.end()
    yield start, end


def deadline_mentions(excerpt):
    deadlines = []
    for match in DEADLINE.finditer(excerpt):
        if match.lastgroup == "fixed" and re.match(r"on\s+\d", match.group(), re.I):
            if not re.search(r"\b(?:shall|must|directed|ordered|scheduled)\b", excerpt[:match.start()], re.I):
                continue
        event = TRIGGER.match(excerpt[match.end():]) if match.lastgroup == "relative" else None
        before = KANNADA_TRIGGER.search(excerpt[:match.start()]) if match.lastgroup == "relative" else None
        start = before.start() if before else match.start()
        end = match.end() + (event.end() if event else 0)
        trigger = event.group("event").strip() if event else before.group().strip() if before else None
        deadline = {
            "phrase": excerpt[start:end].strip(),
            "kind": match.lastgroup,
            "trigger": trigger,
            "requires_trigger_verification": match.lastgroup in {"relative", "event"},
        }
        if trigger and compact(trigger).casefold() in REFERENTIAL_TRIGGERS:
            condition = FILING_CONDITION.fullmatch(excerpt[:start]) if compact(trigger).casefold() != "hereof" else None
            deadline["trigger_context"] = condition.group("event").strip() if condition else None
        if trigger and "ಸ್ಟೀಕರಿಸಿದ" in trigger:
            deadline["raw_trigger"] = trigger
            deadline["trigger"] = trigger.replace("ಸ್ಟೀಕರಿಸಿದ", "ಸ್ವೀಕರಿಸಿದ")
        deadlines.append(deadline)
    return deadlines


def source_excerpt(record, excerpt):
    source = {"page": record["page"], "excerpt": excerpt, "method": record["method"]}
    if record.get("transcription_model"):
        source["transcription_model"] = record["transcription_model"]
    return source


def source_segments(text, spans, start, end):
    first = max(0, bisect_right([page[0] for page in spans], start) - 1)
    sources = []
    for offset, stop, record in spans[first:]:
        if offset >= end:
            break
        excerpt = compact(text[max(start, offset):min(end, stop)])
        if excerpt:
            sources.append(source_excerpt(record, excerpt))
    return sources


def quote_ranges(text, *, final_order_start=None):
    opened = []
    ranges = []
    for marker in QUOTE_MARKERS.finditer(text):
        if marker.lastgroup == "open":
            opened.append(marker.start())
        elif opened:
            ranges.append((opened.pop(), marker.end()))
    for start in opened:
        # A final-order introduction ends preceding quotes left open by PDF text extraction.
        end = final_order_start if final_order_start is not None and start < final_order_start else len(text)
        ranges.append((start, end))
    return ranges


def rule_evidence(pages, *, kannada_dispositions=True):
    parts = []
    spans = []
    offset = 0
    for page in pages:
        if page["text"]:
            part = page["text"]
            spans.append((offset, offset + len(part), page))
            parts.append(part)
            offset += len(part) + 1
    text = "\n".join(parts)
    headings = list(ORDER_HEADING.finditer(text))
    operative_start = headings[-1].end() if headings else 0
    final_order_start = None
    if headings:
        heading_start = headings[-1].start()
        if FINAL_ORDER_INTRO.search(text[max(0, heading_start - 100):heading_start]):
            final_order_start = heading_start
    quoted = quote_ranges(text, final_order_start=final_order_start)
    candidates = []
    adoption_sources = []
    for left, right in boundaries(text):
        if right <= operative_start:
            continue
        for start, end in clauses(text, max(left, operative_start), right):
            excerpt = compact(text[start:end])
            if not excerpt or NON_OPERATIVE.search(excerpt):
                continue
            in_quote = any(first < end and last > start for first, last in quoted)
            if ADOPTION_CLAUSE.search(excerpt):
                # An unclosed PDF quotation can extend past the current disposal clause.
                if not any(first < end and start < last < len(text) for first, last in quoted):
                    adoption_sources = source_segments(text, spans, start, end)
            is_disposition = not in_quote and bool(
                (headings and QUASHING_DISPOSITION.search(excerpt)) or (kannada_dispositions and "ರದ್ದುಪಡಿಸಲಾಗಿದೆ" in excerpt)
            )
            if not is_disposition and not in_quote and HEREBY_QUASHED.search(excerpt):
                recent = PRESENT_DISPOSITION.finditer(text, max(operative_start, start - 450), start)
                is_disposition = any(
                    not any(first < cue.end() and last > cue.start() for first, last in quoted) for cue in recent
                )
            # An agreement is a review candidate only when adopted by the final order.
            joint_memo = re.search(r"\b(?:this|the) (?:writ )?petition (?:stands|is) disposed of in\s+terms\s+of\s+the\s+joint\s+memo\b",
                                   text[end:end + 400], re.I)
            adopted_promise = joint_memo and re.search(r"\brespondents? agreed to (?:consider|pay|allot|execute)\b", excerpt, re.I)
            if adopted_promise:
                in_quote = True
            if not adopted_promise and not is_disposition and not DIRECTION.search(excerpt):
                continue
            deadlines = deadline_mentions(excerpt)
            bda = BDA.search(excerpt)
            if re.search(r"\b(?:he|she|counsel|petitioner)\s+(?:therefore\s+)?(?:submits|prays|claims|requests|contends|contended|submitted|argued)\s+that\b", excerpt, re.I):
                continue
            if (not is_disposition and CASE_ONLY.search(excerpt) and not deadlines and not bda
                    and not re.search(r"\bdirecting\s+(?:the\s+)?respondents?\b", excerpt, re.I)):
                continue
            sources = source_segments(text, spans, start, end)
            actor = ACTOR.search(excerpt)
            explicit_assignee = PASSIVE_BDA.search(excerpt) or DIRECTED_BDA.search(excerpt)
            actor_text = None
            if explicit_assignee:
                actor_text = explicit_assignee.group("party").strip()
            elif not is_disposition and not PASSIVE_RESTRAINT.search(excerpt):
                if bda and (not actor or bda.start() < actor.start()):
                    actor_text = bda.group().strip()
                elif actor:
                    actor_text = actor.group()
            candidates.append({
                "id": f"D{len(candidates) + 1:02}",
                "direction": excerpt,
                "actor_mention": actor_text,
                "bda_mentioned": bool(bda),
                "conditional": bool(CONDITIONAL.search(excerpt)),
                "quoted_context": in_quote,
                "earlier_order_context": bool(EARLIER_DIRECTION.search(excerpt)),
                "deadlines": deadlines,
                "sources": sources,
                "review_required": True,
            })
            if adopted_promise:
                candidates[-1]["adoption_sources"] = source_segments(
                    text, spans, end + joint_memo.start(), end + joint_memo.end())
    return candidates, adoption_sources


def model_candidates(model, pages, baseline):
    from ai_extraction import CONTEXTS, MAX_CONTEXT_CHARS, ModelError

    review_pages = {}
    remaining = MAX_CONTEXT_CHARS
    for page in reversed(pages):
        wording = compact(page["text"])
        if wording and remaining:
            review_pages[page["page"]] = dict(page, text=wording[-remaining:])
            remaining -= len(review_pages[page["page"]]["text"])
    if not review_pages:
        return [], "skipped", []
    inputs = []
    passages = {}
    for number, page in sorted(review_pages.items()):
        wording = page["text"]
        if page["method"] == "openai_ocr":
            tagged = []
            for start, end in boundaries(wording):
                for passage in wrap(wording[start:end].strip(), width=1600, break_on_hyphens=False):
                    index = len(tagged) + 1
                    tagged.append({"passage": index, "text": passage})
                    passages[number, index] = passage
            if tagged:
                inputs.append({"page": number, "passages": tagged})
                continue
        inputs.append({"page": number, "text": wording})
    try:
        suggestions = model(inputs)
    except ModelError as exc:
        detail = f" {exc}" if str(exc) else ""
        return [], "unavailable", [f"OpenAI suggestions are unavailable.{detail} Review the rule-based results against the order."]

    seen = {}
    for item in baseline:
        for source in item["sources"]:
            seen.setdefault(source["page"], []).append(compact(source["excerpt"]))
    accepted = []
    rejected = 0
    for item in suggestions:
        if not isinstance(item, dict) or type(item.get("page")) is not int:
            rejected += 1
            continue
        number = item["page"]
        page = review_pages.get(number)
        passage_id = item.get("passage", 0)
        if type(passage_id) is not int:
            rejected += 1
            continue
        quote = passages.get((number, passage_id)) if passage_id else item.get("excerpt")
        if not isinstance(quote, str) or not 24 <= len(quote) <= 1600:
            rejected += 1
            continue
        quote = compact(quote)
        context = item.get("context")
        if not page or quote not in page["text"] or context not in CONTEXTS:
            rejected += 1
            continue
        if any(quote in prior or prior in quote for prior in seen.get(number, []) if prior):
            continue
        seen.setdefault(number, []).append(quote)
        actor = item.get("actor")
        accepted.append({
            "id": f"D{len(baseline) + len(accepted) + 1:02}", "direction": quote,
            "actor_mention": actor if isinstance(actor, str) and 0 < len(actor) <= 160 and actor in quote else None,
            "bda_mentioned": bool(BDA.search(quote)), "conditional": context == "conditional" or bool(CONDITIONAL.search(quote)),
            "quoted_context": context == "quoted" or bool(quote_ranges(quote)),
            "earlier_order_context": context == "earlier" or bool(EARLIER_DIRECTION.search(quote)),
            "deadlines": deadline_mentions(quote),
            "sources": [source_excerpt(page, quote)], "review_required": True,
            "model_suggestion": {"model": model.name, "context": context},
        })
    warnings = []
    total = sum(len(compact(page["text"])) for page in pages)
    if total > MAX_CONTEXT_CHARS:
        warnings.append("OpenAI reviewed an excerpt from the end of the order. Inspect the remaining pages for missing directions.")
    if rejected:
        warnings.append(f"Discarded {rejected} AI suggestions that could not be verified against the selected source text.")
    return accepted, "completed", warnings


def local_transcripts(data, numbers):
    import json
    import subprocess
    from pathlib import Path

    script = Path(__file__).with_name("local_ocr.cjs")
    for start in range(0, len(numbers), 4):
        with PDFIUM_LOCK, pdfium.PdfDocument(data) as document:
            images = render_page_images(document, numbers[start:start + 4], OCR_MAX_EDGE, "PNG", max_scale=3.5)
        try:
            result = subprocess.run(["node", str(script)], input=json.dumps(images).encode(),
                                    capture_output=True, check=True, timeout=150)
            for number, item in json.loads(result.stdout).items():
                yield int(number), clean_page(item["text"]), item["confidence"], item["blocks"]
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise OrderError("Local OCR failed. Check Node.js and run npm ci in the application folder.") from exc


def structured_order(metadata, candidates, pages):
    from deadline_calculation import fixed_date

    disposal = None
    ending = " ".join(page["text"] for page in pages[-2:])
    # Only infer a decision date from a heading and a final disposition.
    # Pending applications being disposed of alone do not establish disposal.
    disposition = re.compile(
        r"\b(?:petition|appeal|case)s?\s+(?:is|are|stands?)\s+"
        r"(?:(?:hereby|accordingly|partly|thus|therefore)\s+){0,2}(?:disposed?|allowed|dismissed)\b"
        r"|\b(?:we|I) deem it appropriate to dispose (?:of )?the (?:subject )?(?:writ )?(?:petition|appeal)\b"
        r"|\b(?:appeal|petition) does not survive and the same is dismissed\b"
        r"|\bwe\s+(?:dispose of|dismiss|allow)\s+(?:this|these|the)\s+(?:writ )?(?:appeal|petition)s?\b"
        r"|\b(?:in view of|consequent upon) (?:the )?disposal of (?:this|the|these) (?:writ )?(?:appeal|petition)s?\b",
        re.I)
    if disposition.search(compact(ending)):
        header = compact(pages[0]["text"][:500])
        found = re.search(r"(?:DATED THIS THE|AT BENGALURU ON THE) (.+?\d{4})\b", header, re.I)
        if found:
            try:
                disposal = fixed_date(re.sub(" DAY OF ", " ", found[1], flags=re.I)).isoformat()
            except (KeyError, ValueError):
                pass
    directions = []
    for candidate in candidates:
        if candidate["earlier_order_context"] or (candidate["quoted_context"] and not candidate.get("adoption_sources")):
            continue
        text = candidate["direction"]
        action = None
        if re.search(r"\b(?:file|prefer|lodge)\s+(?:an?\s+)?(?:writ\s+)?appeal\b", text, re.I):
            action = "Appeal"
        elif re.search(r"\b(?:seek|apply for)\s+(?:an?\s+)?extension\b", text, re.I):
            action = "Seek Extension"
        elif candidate["bda_mentioned"] or re.search(r"\brespondents?\b", text, re.I):
            action = "Comply"
        directions.append({"candidate_id": candidate["id"], "wording": text,
                           "pages": [source["page"] for source in candidate["sources"]],
                           "deadlines": candidate["deadlines"], "conditional": candidate["conditional"],
                           "action_type": action, "requires_review": True})
    properties = {key: [item["value"] for item in metadata[key]]
                  for key in ("survey_numbers", "layout_names", "site_numbers")}
    return {"case_number": metadata["primary_case_reference"], "disposal_date": disposal,
            "disposal_date_source": "judgment_heading_inferred" if disposal else None,
            "operative_directions": directions, "property_metadata": properties,
            "action_status": "proposed_for_review"}


def extract_order(data, *, model=None, scan_page=None, local_ocr=False, full_ocr=False):
    if len(data) > MAX_BYTES or not data.startswith(b"%PDF-"):
        raise OrderError("Choose a valid PDF up to 20 MB.")
    pages, warnings = page_texts(data)
    if pages and CASE_HISTORY_HEADER.search(pages[0]["text"][:1500]):
        raise OrderError("This PDF is a case history printout. Upload the individual court order PDF for review.")
    can_transcribe = model is not None and hasattr(model, "transcribe")
    ocr_review = []
    if full_ocr and (scan_page is not None or model is not None):
        raise OrderError("Choose full local OCR or a single image page.")
    if local_ocr or full_ocr:
        numbers = [page["page"] for page in pages if full_ocr or len(compact(page["text"])) < MIN_PAGE_TEXT]
        if scan_page is not None:
            if not 1 <= scan_page <= len(pages):
                raise OrderError("Select an existing page for local OCR.")
            numbers = [scan_page]
        for number, wording, confidence, blocks in local_transcripts(data, numbers):
            from kannada_model import suggest
            ocr_review.append({"page": number, "confidence": confidence, "text": wording, "blocks": blocks,
                               "kannada_suggestions": suggest(wording)})
            if wording:
                pages[number - 1].update(text=wording, method="ocr")
            else:
                warnings.append(f"No OCR text on page {number}. Check the original and any embedded text.")
        if pages and CASE_HISTORY_HEADER.search(pages[0]["text"][:1500]):
            raise OrderError("Upload an individual order instead of a case history printout.")
        if numbers:
            warnings.append("Local OCR used. Verify all wording and numbers against the original PDF.")
    elif scan_page is not None:
        if not can_transcribe:
            raise OrderError("Enable OpenAI to transcribe a selected page image.")
        if type(scan_page) is not int or not 1 <= scan_page <= len(pages):
            raise OrderError(f"Choose a page number from 1 to {len(pages)} for this PDF.")
    if can_transcribe:
        warnings.extend(transcribe_pages(data, pages, model, scan_page))
    unreadable = [page["page"] for page in pages if len(compact(page["text"])) < MIN_PAGE_TEXT]
    if unreadable:
        warnings.append(f"Little or no readable text on pages {', '.join(map(str, unreadable))}. Review these pages in the original PDF.")
    for scan in ocr_review:
        if scan["confidence"] < 75:
            warnings.append(f"Low OCR confidence on page {scan['page']}. Check names, dates and property numbers against the scan.")
        if re.search(r"(?:ಸ\.|ಸರ್ವೆ|ಸರ್ವೇ)\s*ನ[ಂ೦]\.?\s*\d+\s*/(?![0-9೦-೯])", scan["text"]):
            warnings.append(f"Possible incomplete survey subdivision on page {scan['page']}. Verify the full number manually.")
    candidates, adoption_sources = rule_evidence(pages, kannada_dispositions=model is None)
    ai_status = "disabled"
    if model:
        suggestions, ai_status, ai_warnings = model_candidates(model, pages, candidates)
        candidates.extend(suggestions)
        warnings.extend(ai_warnings)
    if adoption_sources:
        for candidate in candidates:
            if candidate["quoted_context"] and candidate["sources"][-1]["page"] <= adoption_sources[0]["page"]:
                candidate["adoption_sources"] = adoption_sources
    if adoption_sources or any(INCORPORATION.search(compact(page["text"])) for page in pages):
        warnings.append("The order refers to disposal on the same terms. Verify which quoted directions the court adopts.")
    from intake_triage import extract_case_metadata, suggest_routing

    case_metadata = extract_case_metadata(pages)
    for candidate in candidates:
        candidate["routing_suggestion"] = suggest_routing(candidate, case_metadata)
    if not candidates:
        warnings.append("No candidate directions were detected. Review the original order in full.")
    return {
        "schema_version": 1,
        "document_sha256": hashlib.sha256(data).hexdigest(),
        "page_count": len(pages),
        "ocr_review": ocr_review,
        "ocr_pages": [page["page"] for page in pages if page["method"] == "ocr"],
        "openai_transcribed_pages": [page["page"] for page in pages if page["method"] == "openai_ocr"],
        "warnings": warnings,
        "ai_extraction": {"status": ai_status, "model": model.name if model else None},
        "case_metadata": case_metadata,
        "structured_order": structured_order(case_metadata, candidates, pages),
        "candidates": candidates,
    }
