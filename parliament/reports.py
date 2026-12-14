"""Committee reports on a bill, from parliament.bg."""
import html
import re

from parliament import fetch

SECOND = "второ гласуване"  # drafts are "проект второ гласуване"
VETO = re.compile(r"връщане\s+за\s+ново\s+обсъждане")  # filed as a second-reading report too
PART = re.compile(r"^Част ([IVX]+)\s*$", re.M)  # under the heading of a report filed in parts


def text(r):
    body = r.get("A_Cm_Stan_text") or ""
    body = re.sub(r"<br\s*/?>|</p>", "\n", body)
    return html.unescape(re.sub(r"<[^>]+>", "", body)).replace("\r", "").strip()


def listed(family):
    """Second-reading reports, drafts included, and reports after a veto, on the bill and the bills merged into it."""
    for b in family:
        for key in ("stan_list", "stan_list2", "stan_list2_1", "stan_list_veto"):
            for s in b.get(key) or []:
                if "второ" in (s.get("L_Act_St_name") or "") or key == "stan_list_veto":
                    yield s


def fetched(s):
    r = fetch.report(s["A_ns_C_id"], s["A_Cm_Stanid"])
    return {"id": s["A_Cm_Stanid"], "date": s["A_Cm_Stan_date"], "committee": s.get("A_ns_CL_value"), "stage": s.get("L_Act_St_name"), "text": text(r)}



def adopted(family):
    """Second-reading reports the committee adopted, latest first."""
    found = sorted((s for s in listed(family) if s.get("L_Act_St_name") == SECOND), key=lambda s: s["A_Cm_Stan_date"])
    return [fetched(s) for s in reversed(found)]


def final(family):
    """The last report the committee adopted for the second reading, or None."""
    found = [r for r in adopted(family) if not VETO.search(r["text"])]
    return joined(found) if found else None


def part(r):
    m = PART.search(r["text"][:600])
    return m and m[1]


def joined(latest_first):
    """The latest report, with the parts before it when it is one of a report filed in parts: Част I, II, III."""
    parts = latest_first[:1]
    for r in latest_first[1:]:
        if part(parts[-1]) in (None, "I") or not part(r):
            break
        parts.append(r)
    return {**parts[0], "text": "\n".join(r["text"] for r in reversed(parts))}


def veto(family):
    """The last report on the president's veto, or None."""
    return next((r for r in adopted(family) if VETO.search(r["text"])), None)
