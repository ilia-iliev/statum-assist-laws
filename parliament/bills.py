"""Plenary sittings where a bill was debated or voted."""
from datetime import date, timedelta

from parliament import fetch

EARLY_ASSEMBLY = "40"  # texts read one day, voted on a later one
NEAR = timedelta(7)  # a debate the record lists on one day may have been voted on another this close


def bill_family(bill_id):
    main = fetch.bill(bill_id)
    return [main] + [fetch.bill(u["L_Act_id"]) for u in main["union_list"]]


def reading(stage):
    if "първо" in stage:
        return "first"
    if "вето" in stage:
        return "after_veto"
    return "second"


def sittings_on(day):
    return [s["t_id"] for s in fetch.sittings(day.year, day.month) if s["t_date"] == day.isoformat()]


def days_around(day, assembly):
    span = 4 if assembly == EARLY_ASSEMBLY else 0
    return [day + timedelta(d) for d in range(-span, span + 1)]


def sitting_id(stage):
    """The stage's sitting, None when unknown: 0 or the placeholder 1."""
    return stage["Pl_Sten_id"] if stage["Pl_Sten_id"] not in (0, 1, None) else None


def stages(bill_id):
    """(bill, stage record, stage name) for every plenary stage of the bill and of the bills merged into it."""
    for b in bill_family(bill_id):
        for a in b["activity"]:
            stage = a["L_Act_St2_name"] or a["L_Act_St_name"]
            if "зала" in stage:
                yield b, a, stage


def plenary(bill_id):
    """{sten_id: reading} for every plenary stage of the bill and of the bills merged into it."""
    found = {}
    for b, a, stage in stages(bill_id):
        ids = [sitting_id(a)] if sitting_id(a) else [
            s for d in days_around(date.fromisoformat(a["L_Act_St_date"]), b["A_ns_folder"]) for s in sittings_on(d)
        ]
        for s in ids:
            found.setdefault(s, reading(stage))
    return found


def adjoining(bill_id):
    """{sten_id: reading} for the sittings within NEAR of a reading's plenary stages, short of the other reading's:
    the record may list only the day a debate began, or ended. Between the readings, the first's."""
    days = {"first": [], "second": []}
    for _, a, stage in stages(bill_id):
        days.get(reading(stage), []).append(date.fromisoformat(a["L_Act_St_date"]))
    first, second = days["first"], days["second"]
    spans = {}
    if first:
        spans["first"] = (min(first) - NEAR, min([max(first) + NEAR] + [d - timedelta(1) for d in second]))
    if second:
        spans["second"] = (max([min(second) - NEAR] + [d + timedelta(1) for d in first]), max(second) + NEAR)
    found = {}
    for r, (start, end) in spans.items():
        for d in between(start, end):
            for s in sittings_on(d):
                found.setdefault(s, r)
    return found


def between(start, end):
    return [start + timedelta(n) for n in range((end - start).days + 1)]
