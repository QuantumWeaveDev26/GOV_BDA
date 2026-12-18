"""Project calendar dates from selected order wording for reviewer confirmation."""

import re
from calendar import month_abbr, monthrange
from datetime import date, timedelta

from extraction import DATE, DEADLINE, NUMBER, REFERENTIAL_TRIGGERS, UNIT, compact
from register import RegisterError, verified_date


WORD_NUMBERS = dict(zip(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen twenty".split(), range(1, 21)
))
WORD_NUMBERS.update({
    "thirty": 30, "forty": 40, "forty five": 45, "sixty": 60, "ninety": 90,
    "ಒಂದು": 1, "ಎರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ಆರು": 6, "ಎಂಟು": 8,
})
UNITS = {
    "day": "day", "days": "day", "calendar day": "day", "calendar days": "day",
    "week": "week", "weeks": "week", "month": "month", "months": "month",
    "ದಿನ": "day", "ದಿನಗಳ": "day", "ದಿನಗಳು": "day",
    "ವಾರ": "week", "ವಾರಗಳ": "week", "ತಿಂಗಳ": "month", "ತಿಂಗಳು": "month",
}
AMOUNT_UNIT = re.compile(rf"(?P<amount>{NUMBER})(?:\s*\((?P<digits>\d{{1,4}})\))?\s+(?P<unit>{UNIT})", re.I)
FIXED_DATE = re.compile(rf"(?:on\s+or\s+before|not\s+later\s+than|no\s+later\s+than|by)\s+(?:the\s+)?(?P<date>{DATE})", re.I)
DAY_MONTH_YEAR = re.compile(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})")
MONTH_NUMBERS = {abbr.lower(): i for i, abbr in enumerate(month_abbr) if abbr}
COMPOUND = re.compile(rf"\b(?:and|or|plus)\s+(?:{NUMBER}\s+{UNIT}|(?:a\s+)?half\b)", re.I)
CALENDAR_QUALIFIER = re.compile(
    r"\b(?:excluding|including)\s+(?:(?:all\s+)?(?:court\s+)?holidays|weekends|working\s+days)|"
    r"\b(?:and\s+in\s+any\s+event|whichever\s+is\s+(?:earlier|later))\b", re.I
)
TIME_SUFFIX = re.compile(r"\b(?:at|before|by)\s+\d{1,2}(?:[.:]\d{2}|\s*[ap]\.?m\.?)", re.I)


class CalendarError(RegisterError):
    """The phrase requires manual date verification."""


def number(text):
    normalized = " ".join(text.casefold().replace("-", " ").split())
    if normalized.isdecimal():
        return int(normalized)
    if normalized.startswith("twenty "):
        return 20 + WORD_NUMBERS[normalized.removeprefix("twenty ")]
    return WORD_NUMBERS[normalized]


def fixed_date(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        pass
    numeric = DAY_MONTH_YEAR.fullmatch(text)
    if numeric:
        day, month, year = map(int, numeric.groups())
        if day <= 12 and month <= 12 and day != month:
            raise CalendarError("This numeric date is ambiguous. Verify the date directly from the order.")
        return date(year, month, day)
    words = text.replace(",", " ").replace(".", " ").split()
    if len(words) != 3:
        raise CalendarError("Verify this date directly from the order.")
    day, month, year = words if words[0][0].isdecimal() else (words[1], words[0], words[2])
    day = re.sub(r"(?:st|nd|rd|th)$", "", day, flags=re.I)
    return date(int(year), MONTH_NUMBERS[month[:3].lower()], int(day))


def add_period(start, amount, unit):
    if unit in {"day", "week"}:
        return start + timedelta(days=amount if unit == "day" else amount * 7)
    year, month = divmod(start.year * 12 + start.month - 1 + amount, 12)
    month += 1
    if start.day > monthrange(year, month)[1]:
        raise CalendarError("The ending month has no matching day. Confirm the deadline manually.")
    return date(year, month, start.day)


def project(candidate, inputs):
    """Use the selected source phrase, preserving assumptions and trigger evidence."""
    index = inputs.get("deadline_index")
    deadlines = candidate.get("deadlines", [])
    if type(index) is not int or not 0 <= index < len(deadlines):
        raise CalendarError("Choose deadline wording from the order.")
    entry = deadlines[index]
    phrase = entry["phrase"]
    direction = candidate["direction"]
    matches = list(re.finditer(re.escape(phrase), direction))
    if len(matches) != 1:
        raise CalendarError("The wording is repeated or incomplete. Verify its date directly in the source.")
    suffix = direction[matches[0].end():]
    qualifiers = f"{entry.get('trigger') or ''} {suffix}"
    if COMPOUND.search(qualifiers) or CALENDAR_QUALIFIER.search(qualifiers) or TIME_SUFFIX.search(qualifiers):
        raise CalendarError("The order specifies a compound period or an additional condition. Confirm the date manually.")
    result = {"deadline_index": index, "source_phrase": phrase, "trigger": entry.get("trigger"), "trigger_date": None}
    try:
        if entry["kind"] == "fixed":
            match = FIXED_DATE.fullmatch(phrase)
            if not match:
                raise CalendarError("Verify a strict, abbreviated or time-specific deadline manually.")
            projected = fixed_date(match.group("date"))
            result["method"] = "explicit_date"
        elif entry["kind"] == "relative":
            trigger = entry.get("trigger")
            if not trigger:
                raise CalendarError("The source wording has no extracted starting event. Confirm the date manually.")
            if compact(trigger).casefold() in REFERENTIAL_TRIGGERS:
                context = entry.get("trigger_context")
                if not context:
                    raise CalendarError("The starting event referred to by this wording is unclear. Confirm the date manually.")
                result["trigger_context"] = context
            trigger_date = verified_date(inputs, "trigger_date")
            if trigger_date is None:
                raise CalendarError("Enter the verified date of the starting event.")
            span = DEADLINE.search(phrase)
            match = AMOUNT_UNIT.search(span.group()) if span and span.lastgroup == "relative" else None
            if not match:
                raise CalendarError("The period could not be read as one calendar interval.")
            value = number(match.group("amount"))
            if not value or (match.group("digits") and int(match.group("digits")) != value):
                raise CalendarError("The order contains a zero or conflicting period. Confirm the date manually.")
            unit = UNITS.get(" ".join(match.group("unit").casefold().split()))
            if unit is None:
                raise CalendarError("Working days, hours and unsupported calendar periods require manual verification.")
            projected = add_period(date.fromisoformat(trigger_date), value, unit)
            result.update(method="elapsed_calendar_period", amount=value, unit=unit, trigger_date=trigger_date)
        else:
            raise CalendarError("Event-only and urgent wording require manual date verification.")
    except CalendarError:
        raise
    except (KeyError, ValueError, OverflowError) as exc:
        raise CalendarError("The selected wording does not yield a valid calendar date.") from exc
    result["projected_due_date"] = projected.isoformat()
    return result


def approved_projection(candidate, payload):
    inputs = payload.get("deadline_projection")
    if inputs is None:
        return None
    if not isinstance(inputs, dict):
        raise CalendarError("The projection inputs must be a JSON object.")
    calculation = project(candidate, inputs)
    if calculation["projected_due_date"] != payload.get("verified_due_date"):
        raise CalendarError("The verified date differs from the projection. Reapply the projection or save a manual date with its basis.")
    return calculation
