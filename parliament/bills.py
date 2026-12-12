"""Plenary sittings where a bill was debated or voted."""
from datetime import date, timedelta

from parliament import fetch, transcript

EARLY_ASSEMBLY = "40"  # texts read one day, voted on a later one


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


def plenary(bill_id):
    """{sten_id: reading} for every plenary stage of the bill and of the bills merged into it."""
    found = {}
    for b in bill_family(bill_id):
        for a in b["activity"]:
            stage = a["L_Act_St2_name"] or a["L_Act_St_name"]
            if "зала" not in stage:
                continue
            ids = [a["Pl_Sten_id"]] if a["Pl_Sten_id"] else [
                s for d in days_around(date.fromisoformat(a["L_Act_St_date"]), b["A_ns_folder"]) for s in sittings_on(d)
            ]
            for s in ids:
                found.setdefault(s, reading(stage))
    return found


def discover(adopted, pattern):
    """{sten_id: reading} for an act with no bill record: transcripts around its adoption date."""
    day = date.fromisoformat(adopted)
    found = {}
    months = sorted({(d.year, d.month) for d in (day - timedelta(n) for n in range(0, 200, 10))} | {(day.year, day.month)})
    for y, m in months:
        for s in fetch.sittings(y, m):
            d = date.fromisoformat(s["t_date"])
            if d > day or (day - d).days > 190:
                continue
            said = transcript.votes(transcript.text(fetch.sten(s["t_id"])))
            if (day - d).days <= 4 and any(pattern.search(v["span"]) for v in said):
                found[s["t_id"]] = "second"
            elif any(pattern.search(v["motion"]) and "първо" in v["motion"] for v in said):
                found[s["t_id"]] = "first"
    return found
