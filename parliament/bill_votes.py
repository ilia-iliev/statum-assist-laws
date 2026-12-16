"""The plenary votes on one bill, and the record written for each."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from parliament import fetch, naming, reader, transcript

SOFIA = ZoneInfo("Europe/Sofia")
PUB = "https://www.parliament.bg"
PROCEDURE = re.compile(
    r"процедур|допускане в (?:пленарн\w+ )?зала|срок\w* за (?:писмени )?предложения|удължаване на (?:работното )?време|отлагане|почивка|разместване|допуснат|допускане|програма\w*|дневния\s+ред|включване\s+като\s+т|прекратяване на разискванията|прекъсване на разискванията",
    re.IGNORECASE,
)
PROPOSAL = re.compile(
    r"[-–]\s*предложени\w*\s+(?:от|на)\s+(?!комисия)|(?:гласува\w*|гласуване)\s+(?:на\s+)?(?:това\s+|следващото\s+|още\s+веднъж\s+)?предложени\w*(?!\s+(?:на|от)\s+комисия)|неподкрепен\w*\s+от\s+комисия|не\s+се\s+подкрепя\s+от\s+комисия|направено\s+в\s+пленарн",
    re.IGNORECASE,
)
ANNOUNCE = re.compile(
    r"(?:законопроект\w*\s+за|проект\w*\s+(?:за|на)|проекторешени\w*\s+за|решение\s+за|следва\s+(?:законът|закона)\s+за|заглавие\w*\s+на\s+закона\s*[–-]?\s*[“„\"]?закон\s+за)\s+[^.;:!?]{5,220}",
    re.IGNORECASE,
)
DETAIL = re.compile(r"\s[-–]\s")
READING = re.compile(r"\b(?:първо|второ)\s+гласуване", re.I)
PARTS = re.compile(r"наименование|параграф|член|предложение", re.I)  # what second-reading votes are on
FIRST = re.compile(r"първо\s+(?:гласуване|четене)", re.IGNORECASE)
SIGNATURE = re.compile(r"№\s*(\d{2,3}(?:-\d{1,3}){2,3})")
SPONSOR = re.compile(r"вносител\w*\s*[-–]?\s*([А-Я][а-я]+)\s+([А-Я][а-я]+)")
ENACTED = re.compile(
    r"(?:[Зз]аконът|законопроектът|кодексът)\s+(?:е|беше)\s+приет|приехме\s+(?:на\s+второ\s+четене\s+)?(?:закона|кодекса)|с\s+което\s+и\s+законът",
    re.IGNORECASE,
)


def member_rows(ballots):
    return [{k: b[k] for k in ("id", "name", "group", "vote")} for b in ballots]


def group_rows(groups, members):
    if not members or all("did_not_vote" in g for g in groups):
        return groups
    absent = {}
    for m in members:
        if m["vote"] == "did_not_vote":
            absent[m["group"]] = absent.get(m["group"], 0) + 1
    return [
        {
            "name": g["name"],
            "for": g["for"],
            "against": g["against"],
            "abstained": g["abstained"],
            "did_not_vote": absent.get(g["name"], 0),
        }
        for g in groups
    ]


def totals(tally, members):
    out = {k: tally[k] for k in ("for", "against", "abstained")}
    if members:
        out["did_not_vote"] = len(members) - tally["voted"]
    else:
        out["voted"] = tally["voted"]
    return out


def kind(reading, label):
    if reading == "first":
        return "first_reading"
    return "proposal" if PROPOSAL.search(label) else "text"


def revote(vote):
    """The roll call names a revote; without one, the chair's motion does."""
    return bool(re.search(r"прегласув", label(vote), re.IGNORECASE))


def label(vote):
    return vote["topic"] or vote["said"]["motion"]


def reading_of(topic, reading):
    """The reading a roll call's topic states first, else the one the sitting was listed for.

    Both readings in one sitting can leave "първо гласуване" on votes on parts of the bill: those are the second.
    """
    m = READING.search(topic)
    if not m:
        return reading
    if m[0].lower().startswith("първо"):
        return "second" if PARTS.search(topic, m.end()) else "first"
    return "second"


def details(topic):
    """A roll call's topic past the bill's name ('<bill> - второ гласуване - процедура ...'), where procedures are named."""
    return DETAIL.split(topic, 1)[-1]


def procedural(vote):
    said, roll = vote["said"], vote["topic"]
    if roll:
        return bool(PROCEDURE.search(details(roll)))
    return bool(PROCEDURE.search(said["motion"] if len(said["motion"]) >= 40 else said["chair"][-300:]))


def sponsors(family):
    return {
        (m["A_ns_MPL_Name1"] + " " + m["A_ns_MPL_Name3"]).lower()
        for b in family
        for m in b["imp_list"]
    }


def undashed(signature):
    """Roll calls sometimes drop a dash from a bill's signature: 51-602-024 for 51-602-02-4."""
    return signature.replace("-", "")


def foreign(vote, family):
    """True when a first-reading vote is on a competing bill that was not merged into ours."""
    said = vote["said"]
    text = label(vote) + " " + (said["motion"] if said else "")
    signs = {undashed(s) for s in SIGNATURE.findall(text)}
    if signs:
        return not signs & {undashed(b["L_Act_sign"]) for b in family}
    m = SPONSOR.search(label(vote))
    return (
        bool(m)
        and "Министерски" not in m[0]
        and f"{m[1]} {m[2]}".lower() not in sponsors(family)
    )


def on_bill(family, title, sittings):
    """Votes on the bill and its predecessors, excluding procedure and competing bills."""
    pattern = naming.any_of([title] + [b["L_ActL_title"] for b in family])
    for sten_id in sorted(sittings, key=lambda sid: transcript.day(fetch.sten(sid))):
        sten = fetch.sten(sten_id)
        for vote, reading in sitting_votes(sten_id, sittings[sten_id], pattern):
            if procedural(vote) or (reading == "first" and foreign(vote, family)):
                continue
            yield sten, reading, vote


def sitting_votes(sten_id, reading, pattern):
    """[(vote, reading)] on the bill in one sitting: roll calls whose topic names it; votes with no topic
    (per-MP list or transcript only) when they fall where the chair has the bill on the floor."""
    _, said, votes = reader.sitting(sten_id)
    segment = transcript_segment(said, pattern, reading) if any(not v["topic"] for v in votes) else {}
    for v in votes:
        if v["topic"] and pattern.search(v["topic"]):
            yield v, reading_of(v["topic"], reading)
        elif not v["topic"] and v["said"] and v["said"]["pos"] in segment:
            yield v, segment[v["said"]["pos"]]


def transcript_segment(said, pattern, reading):
    """Votes on our bill in a sitting without roll calls: from the chair naming it to the next bill or 'the law is adopted'."""
    out, ours = {}, False
    for v in said:
        titles = ANNOUNCE.findall(v["span"])
        if titles:
            ours = bool(pattern.search(titles[-1]))
        first = reading == "first" or bool(FIRST.search(v["motion"]))
        if (first and pattern.search(v["motion"])) or (not first and ours):
            out[v["pos"]] = "first" if first else reading
        if ENACTED.search(v["after"]):
            ours = False
    return out


def bill_ref(b):
    return {
        "id": str(b["L_Act_id"]),
        "signature": b["L_Act_sign"],
        "url": f"{PUB}/bg/bills/ID/{b['L_Act_id']}",
    }


def vote_id(sten, vote):
    number = vote["number"]
    return (
        f"{sten['Pl_Sten_id']}-{number}"
        if number
        else f"{sten['Pl_Sten_id']}-t{vote['said']['pos']}"
    )


def vote_record(sten, reading, vote, bill, scope):
    assembly = int(bill["A_ns_folder"])
    said, roll = vote["said"], vote["topic"]
    tally = vote["totals"]
    rows = vote["members"] and member_rows(vote["members"])
    rec = {
        "id": vote_id(sten, vote),
        "assembly": assembly,
        "sitting_id": sten["Pl_Sten_id"],
        "event_number": vote["number"],
        "voted_at": datetime.fromisoformat(vote["at"]).replace(tzinfo=SOFIA).isoformat()
        if vote["at"]
        else transcript.day(sten),
        "reading": reading,
        "kind": kind(reading, label(vote)),
        "revote": revote(vote),
        "result": (said and said["result"])
        or ("adopted" if tally["for"] * 2 > tally["voted"] else "rejected"),
        "topic": roll,
        "motion": said["motion"] if said else None,
        "announced": said["announced"] if said else None,
        "read_text": (said["rapporteur"] or None) if said else None,
        "bill": bill_ref(bill),
        "scope": scope,
        "totals": totals(tally, rows),
        "groups": vote["groups"] and group_rows(vote["groups"], rows),
        "members": rows,
        "data": vote["data"],
        "sources": {
            "transcript_url": f"{PUB}/bg/plenaryst/ns/{assembly}/ID/{sten['Pl_Sten_id']}",
            "group_votes_url": vote["sources"]["groups"],
            "roll_call_url": vote["sources"]["members"],
        },
    }
    return {
        k: v for k, v in rec.items() if v is not None or k in ("event_number", "result")
    }
