"""Build scoped oversight counts from verified case register records."""

from collections import Counter
from datetime import date, datetime

from executive_brief import RISK_LEVELS, contempt_risk
from pilot_access import OVERSIGHT_ROLES
from register import DIRECTION_TYPES, IST, RegisterError, case_key, normalized_name


PRIORITIES = {
    "overdue": "Overdue",
    "due_today": "Due today",
    "unconfirmed": "Needs verified date",
    "due_soon": "Due within 7 days",
    "scheduled": "Scheduled",
    "closed": "Closed",
}
AGE_BANDS = {
    "0_30": "0–30 days",
    "31_90": "31–90 days",
    "91_plus": "91+ days",
    "unknown": "Filing date unconfirmed",
}


def case_age(filed_date, as_of):
    if filed_date:
        days = (as_of - date.fromisoformat(filed_date)).days
        if days >= 0:
            band = "0_30" if days <= 30 else "31_90" if days <= 90 else "91_plus"
            return days, band
    return None, "unknown"


def totals(rows):
    priorities = Counter(row["due_state"] for row in rows)
    risks = Counter(row.get("risk_level", "closed") for row in rows)
    return {
        "total": len(rows), "open": len(rows) - priorities["closed"],
        "linked_contempt": sum(row["linked_contempt"] for row in rows),
        "open_linked_contempt": sum(row["linked_contempt"] for row in rows if row["due_state"] != "closed"),
        "high_risk": risks["critical"] + risks["high"],
        **{key: priorities[key] for key in PRIORITIES},
    }


def group(rows, key):
    groups = {}
    for row in rows:
        groups.setdefault(row[key], []).append(row)
    return [{"group": name, **totals(items)} for name, items in groups.items()]


def recurring_layouts(rows):
    layouts = {}
    for row in sorted(rows, key=lambda item: item["id"]):
        name = row["layout_name"]
        if name is None:
            continue
        layout = layouts.setdefault(normalized_name(name), {"name": name, "cases": set(), "overdue": set(), "contempt": set()})
        case = case_key(row["case_reference"])
        layout["cases"].add(case)
        if row["due_state"] == "overdue":
            layout["overdue"].add(case)
        if row["linked_contempt"]:
            layout["contempt"].add(case)
    counts = [
        {"name": layout["name"], "cases": len(layout["cases"]),
         "overdue_cases": len(layout["overdue"]), "contempt_cases": len(layout["contempt"])}
        for layout in layouts.values() if len(layout["cases"]) > 1
    ]
    return sorted(counts, key=lambda layout: (-layout["cases"], -layout["overdue_cases"], normalized_name(layout["name"])))


def dashboard(register, account, query, today=None):
    today = today or datetime.now(IST).date()
    role = account["role"] if account else "demo"
    officer = account["username"] if role == "officer" else None
    advocate = account["username"] if role == "panel_advocate" else None
    wing = account["wing"] if role == "wing_head" else None
    review_access = role in {"demo", "reviewer"}
    rows = register.list(officer, wing=wing, advocate=advocate, today=today, include_legal_review=review_access)
    options = {"wing": sorted({row["wing"] for row in rows}), "direction_type": DIRECTION_TYPES,
               "age_band": AGE_BANDS, "priority": PRIORITIES, "risk_level": RISK_LEVELS}
    filters = {}
    for name, values in query.items():
        if name not in options or len(values) != 1:
            raise RegisterError("Choose one value per dashboard filter.", status=400)
        value = values[0]
        if value and value not in options[name]:
            raise RegisterError("Choose a filter value from your visible dashboard scope.", status=400)
        if value:
            filters[name] = value

    for row in rows:
        row["case_age_days"], row["age_band"] = case_age(row["case_filed_date"], today)
        row.update(contempt_risk(row, today))
    fields = {"wing": "wing", "direction_type": "direction_type", "age_band": "age_band",
              "priority": "due_state", "risk_level": "risk_level"}
    rows = [row for row in rows if all(row[fields[key]] == value for key, value in filters.items())]
    risk_order = tuple(RISK_LEVELS)
    rows.sort(key=lambda row: (risk_order.index(row["risk_level"]), -row["risk_score"], tuple(PRIORITIES).index(row["due_state"]), row["due_date"] or "", row["id"]))
    detail_allowed = role not in OVERSIGHT_ROLES
    scope = {
        "demo": "BDA compliance register", "reviewer": "Legal Cell register", "officer": "Your assigned directions",
        "panel_advocate": "Your assigned cases",
        "commissioner": "Commissioner overview", "wing_head": f"Wing overview · {wing}",
    }[role]
    return {
        "as_of": today.isoformat(), "scope": scope, "filters": options, "selected": filters,
        "calendar": [{"date": day, "count": count, "kind": kind}
                     for kind, counts in (
                         ("compliance", Counter(row["due_date"] for row in rows
                                                if row["due_state"] != "closed" and row["due_date"])),
                         ("legal", Counter(row["legal_review"]["review_by"] for row in rows
                                           if row["due_state"] != "closed" and row.get("legal_review")
                                           and row["legal_review"].get("review_by"))))
                     for day, count in sorted(counts.items())],
        "totals": totals(rows),
        "by_wing": sorted(group(rows, "wing"), key=lambda item: (-item["overdue"], -item["open"], item["group"])),
        "by_risk": sorted(group(rows, "risk_level"), key=lambda item: risk_order.index(item["group"])),
        "by_type": group(rows, "direction_type"), "by_age": group(rows, "age_band"),
        "recurring_layouts": recurring_layouts(rows),
        "entries": rows if detail_allowed else None,
    }
