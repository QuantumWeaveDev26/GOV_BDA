"""Auditable contempt-risk scoring and grounded bilingual executive compliance briefs."""

import json
import re
from datetime import date

from ai_extraction import ModelError
from register import DIRECTION_TYPES, RegisterError, due_state as compliance_state


RISK_LEVELS = {
    "critical": "Critical",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
    "closed": "Closed",
}
LANGUAGES = {
    "en": "English",
    "kn": "Kannada",
}
BRIEF_SCHEMA = {
    "type": "object",
    "required": ["headline", "key_risks", "recommended_checks"],
    "additionalProperties": False,
    "properties": {
        "headline": {"type": "string"},
        "key_risks": {"type": "array", "items": {"type": "string"}},
        "recommended_checks": {"type": "array", "items": {"type": "string"}},
    },
}
DISCLAIMERS = {
    "en": "Decision support summary generated strictly from verified register counts and risk signals — not legal advice.",
    "kn": "ದೃಢೀಕರಿಸಿದ ರಿಜಿಸ್ಟರ್ ಅಂಕಿಅಂಶಗಳು ಮತ್ತು ಅಪಾಯದ ಸೂಚನೆಗಳಿಂದ ಸಿದ್ಧಪಡಿಸಿದ ನಿರ್ಧಾರ ಸಹಾಯಕ ಸಾರಾಂಶ — ಇದು ಕಾನೂನು ಸಲಹೆಯಲ್ಲ.",
}


def contempt_risk(row, today):
    """Compute a transparent, auditable contempt-risk score (0–100) from verified register facts."""
    due_state = row.get("due_state")
    if row.get("status") in {"completed", "superseded"}:
        due_state = "closed"
    elif due_state != "closed" and row.get("due_date"):
        due_state = compliance_state(row["due_date"], row.get("status", "open"), today)
    if due_state == "closed":
        return {"risk_score": 0, "risk_level": "closed", "risk_factors": []}

    score = 0
    factors = []
    due_date = row.get("due_date")
    if due_state == "overdue":
        score += 45
        overdue_days = (today - date.fromisoformat(due_date)).days if due_date else 0
        factors.append(f"Verified due date passed ({overdue_days}d overdue)" if overdue_days > 0 else "Verified due date has passed")
        if overdue_days >= 15:
            score += 10
            factors.append("Overdue by 15 or more calendar days")
        if overdue_days >= 30:
            score += 10
            factors.append("Overdue by 30 or more calendar days")
    elif due_state == "due_today":
        score += 30
        factors.append("Verified due date is today")
    elif due_state == "due_soon":
        score += 20
        factors.append("Verified due date is within 7 days")
    elif due_state == "unconfirmed":
        score += 15
        factors.append("Open direction has no verified due date")
    else:
        score += 5
        factors.append("Scheduled open direction")

    writ = bool(re.match(r"^\s*(?:W\.?\s*P\.?(?=\W|\d|$)|WRIT\s+PETITION\b)", row.get("case_reference") or "", re.I))
    if writ and due_state in {"due_soon", "due_today", "overdue"}:
        factors.insert(0, "Writ petition · " + factors[0])
    if row.get("linked_contempt"):
        score += 35
        factors.append("Active verified link to a contempt petition")

    legal_review = row.get("legal_review")
    if isinstance(legal_review, dict) and legal_review.get("choice") == "pending":
        score += 15
        factors.append("Legal Cell decision (comply / extension / appeal) is pending")

    age_days = row.get("case_age_days")
    if isinstance(age_days, int) and age_days >= 91:
        score += 5
        factors.append(f"Case age exceeds 90 days ({age_days} days)")

    score = min(100, score)
    if score >= 70:
        level = "critical"
    elif score >= 40:
        level = "high"
    elif score >= 20:
        level = "medium"
    else:
        level = "low"
    return {"risk_score": score, "risk_level": level, "risk_factors": factors,
            "writ_petition": writ, "compliance_flag": due_state,
            "days_remaining": (date.fromisoformat(due_date) - today).days if due_date else None}


def _deterministic_brief(summary, language):
    totals = summary["totals"]
    open_count = totals["open"]
    overdue = totals["overdue"]
    contempt = totals.get("open_linked_contempt", totals["linked_contempt"])
    high_risk = totals.get("high_risk", 0)
    unconfirmed = totals["unconfirmed"]
    due_soon = totals["due_soon"] + totals["due_today"]
    # Only wings with open work that needs attention; closed-only wings are not a priority.
    wings = sorted(
        (w for w in summary["by_wing"] if w.get("open", 1) and (w["overdue"] or w.get("high_risk"))),
        key=lambda w: (-w["overdue"], -w.get("high_risk", 0), w["group"]),
    )
    layouts = summary.get("recurring_layouts") or []

    if language == "kn":
        headline = (
            f"{summary['scope']} ({summary['as_of']} IST): ಒಟ್ಟು {open_count} ಬಾಕಿ ನಿರ್ದೇಶನಗಳು, "
            f"{overdue} ಅವಧಿ ಮೀರಿದವು, {high_risk} ಗಂಭೀರ/ಹೆಚ್ಚಿನ ಅಪಾಯದಲ್ಲಿವೆ."
        )
        key_risks = []
        if overdue:
            key_risks.append(f"{overdue} ನಿರ್ದೇಶನಗಳ ದೃಢೀಕರಿಸಿದ ಗಡುವು ಮೀರಿದೆ; ತಕ್ಷಣದ ಅನುಪಾಲನಾ ಪುರಾವೆ ಪರಿಶೀಲನೆ ಅಗತ್ಯವಿದೆ.")
        if contempt:
            key_risks.append(f"{contempt} ನಿರ್ದೇಶನಗಳಿಗೆ ನ್ಯಾಯಾಂಗ ನಿಂದನೆ (Contempt) ಅರ್ಜಿಗಳ ದೃಢೀಕರಿಸಿದ ಸಂಪರ್ಕವಿದೆ.")
        if unconfirmed:
            key_risks.append(f"{unconfirmed} ತೆರೆದ ನಿರ್ದೇಶನಗಳಿಗೆ ಇನ್ನೂ ದೃಢೀಕರಿಸಿದ ಗಡುವು ದಿನಾಂಕ ದಾಖಲಾಗಿಲ್ಲ.")
        if layouts:
            top = layouts[0]
            key_risks.append(f"ಪುನರಾವರ್ತಿತ ಬಡಾವಣೆ: {top['name']} ({top['cases']} ಪ್ರಕರಣಗಳು, {top['overdue_cases']} ಅವಧಿ ಮೀರಿದ ಪ್ರಕರಣಗಳು).")
        if not key_risks:
            key_risks.append("ಪ್ರಸ್ತುತ ಆಯ್ಕೆಯಲ್ಲಿ ಅವಧಿ ಮೀರಿದ ಅಥವಾ ನ್ಯಾಯಾಂಗ ನಿಂದನೆ ಸಂಪರ್ಕಿತ ನಿರ್ದೇಶನಗಳಿಲ್ಲ.")

        checks = []
        if wings:
            wing_names = ", ".join(
                f"{w['group']} ({w['overdue']} ಅವಧಿ ಮೀರಿದ, {w.get('high_risk', 0)} ಹೆಚ್ಚಿನ ಅಪಾಯ)" for w in wings[:3])
            checks.append(f"ಹೆಚ್ಚಿನ ಒತ್ತಡವಿರುವ ವಿಭಾಗಗಳನ್ನು ಪರಿಶೀಲಿಸಿ: {wing_names}.")
        if due_soon:
            checks.append(f"ಮುಂದಿನ 7 ದಿನಗಳಲ್ಲಿ ಗಡುವಿರುವ {due_soon} ನಿರ್ದೇಶನಗಳ ಪ್ರಗತಿ ಮತ್ತು ಕ್ರಮ ವರದಿ ಖಚಿತಪಡಿಸಿ.")
        if unconfirmed:
            checks.append("ದೃಢೀಕರಿಸದ ದಿನಾಂಕಗಳ ಮೂಲ ಪ್ರಮಾಣೀಕೃತ ಪ್ರತಿ ಸ್ವೀಕೃತಿ ದಿನಾಂಕವನ್ನು ಕಾನೂನು ಕೋಶದಿಂದ ಪರಿಶೀಲಿಸಿ.")
        if not checks:
            checks.append("ಮುಂಬರುವ ಗಡುವುಗಳಿಗೆ ನಿಯೋಜಿತ ಅಧಿಕಾರಿಗಳ ಅನುಪಾಲನಾ ಪ್ರಗತಿಯನ್ನು ನಿಯಮಿತವಾಗಿ ಪರಿಶೀಲಿಸಿ.")
    else:
        headline = (
            f"{summary['scope']} ({summary['as_of']} IST): {open_count} open directions, "
            f"{overdue} overdue, and {high_risk} in Critical/High contempt-risk tiers."
        )
        key_risks = []
        if overdue:
            key_risks.append(f"{overdue} open direction(s) have passed their verified due date and need immediate compliance verification.")
        if contempt:
            key_risks.append(f"{contempt} open direction(s) carry an active verified link to a contempt petition.")
        if unconfirmed:
            key_risks.append(f"{unconfirmed} open direction(s) still lack a verified due date and do not trigger automated alerts.")
        if layouts:
            top = layouts[0]
            key_risks.append(f"Recurring layout hotspot: {top['name']} ({top['cases']} distinct cases, {top['overdue_cases']} with overdue actions).")
        if not key_risks:
            key_risks.append("No overdue or contempt-linked directions appear in the current filtered scope.")

        checks = []
        if wings:
            wing_names = ", ".join(
                f"{w['group']} ({w['overdue']} overdue, {w.get('high_risk', 0)} high risk)" for w in wings[:3])
            checks.append(f"Prioritize wing follow-up with {wing_names}.")
        if due_soon:
            checks.append(f"Confirm action-taken evidence for {due_soon} direction(s) due today or within 7 days.")
        if unconfirmed:
            checks.append("Have the Legal Cell verify receipt/starting event dates for unconfirmed deadlines.")
        if not checks:
            checks.append("Continue routine monitoring of upcoming deadlines and officer acknowledgments.")

    return {
        "mode": "deterministic",
        "model": None,
        "language": language,
        "as_of": summary["as_of"],
        "scope": summary["scope"],
        "headline": headline,
        "key_risks": key_risks[:5],
        "recommended_checks": checks[:5],
        "disclaimer": DISCLAIMERS[language],
    }


def generate_executive_brief(summary, *, model=None, language="en"):
    """Generate a grounded executive compliance brief in English or Kannada."""
    if language not in LANGUAGES:
        raise RegisterError("Choose English (en) or Kannada (kn) for the compliance brief.", status=400)

    baseline = _deterministic_brief(summary, language)
    if model is None:
        return baseline

    # Send strictly aggregate, RBAC-scoped register facts (never private row notes or unverified claims).
    grounded_input = {
        "as_of": summary["as_of"],
        "scope": summary["scope"],
        "language": LANGUAGES[language],
        "totals": summary["totals"],
        "by_wing": summary["by_wing"][:8],
        "by_risk": summary.get("by_risk", []),
        "by_type": [
            {"type": DIRECTION_TYPES.get(item["group"], item["group"]), "total": item["total"], "overdue": item["overdue"]}
            for item in summary["by_type"]
        ],
        "recurring_layouts": summary.get("recurring_layouts", [])[:5],
    }
    instructions = (
        f"Prepare a concise executive compliance brief in {LANGUAGES[language]} for Bangalore Development Authority leadership. "
        "Use ONLY the exact verified counts, wing totals, contempt-risk tiers, and recurring layout names supplied in the JSON input. "
        "Do not invent case numbers, officer names, dates, or legal opinions. "
        "Return one clear headline (<= 220 chars), up to 4 concise key_risks, and up to 4 operational recommended_checks "
        "for Legal Cell and wing follow-up. Treat this strictly as operational decision support, not legal advice."
    )
    try:
        output = model.response_json(
            instructions,
            json.dumps(grounded_input, ensure_ascii=False),
            "bda_executive_compliance_brief",
            BRIEF_SCHEMA,
            1200,
        )
        headline = str(output.get("headline", "")).strip()
        key_risks = [str(item).strip() for item in output.get("key_risks", []) if isinstance(item, str) and item.strip()]
        checks = [str(item).strip() for item in output.get("recommended_checks", []) if isinstance(item, str) and item.strip()]
        if not headline or not key_risks or not checks:
            raise ModelError("OpenAI returned an incomplete executive brief.")
    except ModelError as exc:
        return dict(baseline, warning=f"OpenAI brief unavailable ({exc}). Showing verified register summary instead.")

    return {
        "mode": "openai",
        "model": model.name,
        "language": language,
        "as_of": summary["as_of"],
        "scope": summary["scope"],
        "headline": headline[:320],
        "key_risks": [item[:280] for item in key_risks[:5]],
        "recommended_checks": [item[:280] for item in checks[:5]],
        "disclaimer": DISCLAIMERS[language],
    }
