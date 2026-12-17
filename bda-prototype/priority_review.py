"""Explain a direction's review priority from verified register signals."""

import json

from ai_extraction import ModelError
from register import RegisterError


TIMING = {
    "overdue": (
        "The verified due date has passed.",
        "Check compliance evidence and whether a later order changed the deadline.",
    ),
    "due_today": (
        "The verified deadline is today.",
        "Check the latest compliance evidence and the action planned for today.",
    ),
    "due_soon": (
        "The verified deadline is within seven days.",
        "Check the assigned action and confirm when supporting evidence will be available.",
    ),
    "unconfirmed": (
        "The register has no verified due date.",
        "Verify the starting event or record why the due date remains unconfirmed.",
    ),
    "scheduled": (
        "The verified deadline is more than seven days away.",
        "Check the assigned action and its next review date.",
    ),
}
CONTEMPT = (
    "The register has a verified, active link to a contempt petition.",
    "Review the supporting reference and confirm whether a response is required.",
)


def review_priority(record, model):
    timing = record["due_state"]
    if timing == "closed":
        raise RegisterError("Review priority is available for open directions.")
    facts = {timing: TIMING[timing]}
    if any(link["kind"] == "contempt" and not link["withdrawn_at"] for link in record["case_links"]):
        facts["contempt_link"] = CONTEMPT
    result = {
        "basis": [{"key": key, "fact": fact, "review": review} for key, (fact, review) in facts.items()],
        "focus": next(iter(facts)),
        "status": "register",
    }
    if len(facts) == 1:
        return result

    schema = {
        "type": "object", "additionalProperties": False, "required": ["focus"],
        "properties": {"focus": {"type": "string", "enum": list(facts)}},
    }
    try:
        output = model.response_json(
            "Select the most immediate reason for a Legal Cell reviewer to inspect this open direction. "
            "Use only the supplied verified signals. Select a review focus without making a legal finding.",
            json.dumps({key: fact for key, (fact, _) in facts.items()}),
            "compliance_review_focus", schema, 500,
        )
        focus = output.get("focus")
        if not isinstance(focus, str) or focus not in facts:
            raise ModelError("The suggested review focus did not match the verified register facts.")
    except ModelError as exc:
        return dict(result, focus=None, status="unavailable", warning=str(exc))
    return dict(result, focus=focus, status="openai")
