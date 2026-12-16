"""Every vote of one plenary sitting, from whichever published files hold it, checked against the transcript.

Files are matched to a sitting by the date printed inside them, since some are attached to a neighbouring
sitting, named for another day, cut short, or published only as PDF. Each vote says how complete its data is.
"""

import difflib
import json
from datetime import date, timedelta
from functools import cache

import xlrd

from parliament import fetch, pdf, tables, transcript

SHEET = (".xls", ".xlsx")
NEIGHBOURS = 14  # days either side whose attachments may carry this sitting's files
MATCH = 0.5  # share of the transcript's votes a table must reproduce to count as this sitting's
TYPOS = 2  # transcript tallies that may be mis-typed or mis-read
NEAR = 6  # summed difference in for/against/abstained still taken as the same vote


def attachments(sten):
    return [f["Pl_StenDfile"] for f in sten.get("files") or [] if f["Pl_StenDfile"]]


def suffix(pub):
    return "." + pub.rsplit(".", 1)[-1].lower()


@cache
def parsed(pub):
    """The table in a published file, or None when it holds none we can read; kept on disk once read."""
    if not readable(pub):
        return None
    stored = fetch.CACHE / "tables" / (pub.rsplit("/", 1)[1] + ".json")
    if not stored.exists():
        stored.parent.mkdir(parents=True, exist_ok=True)
        stored.write_text(json.dumps(read(pub), ensure_ascii=False))
    t = json.loads(stored.read_text())
    return t and {**t, "votes": {int(n): v for n, v in t["votes"].items()}}


def downloaded(pub):
    """The file on disk, or None when parliament.bg does not serve it."""
    try:
        return fetch.file(pub)
    except fetch.NotServed as e:  # e.g. 2023-12: an attachment that answers 500
        fetch.warn(f"{e}; the sitting's votes are read without it")
        return None


def read(pub):
    path = downloaded(pub)
    if path is None:
        return None
    if suffix(pub) == ".pdf":
        try:
            return {**pdf.members(path), "source": pub, "format": "pdf"}
        except ValueError as e:  # a layout whose mark columns don't line up with its header, e.g. 2020-07
            fetch.warn(f"{fetch.url(pub)} is unreadable, {e}; the sitting's votes are read without it")
            return None
    try:
        return {**tables.table(tables.rows(path)), "source": pub, "format": "sheet"}
    except xlrd.XLRDError as e:  # e.g. 2018: an xls of zero bytes
        fetch.warn(f"{fetch.url(pub)} is unreadable, {e}; the sitting's votes are read without it")
        return None


@cache
def heading(pub):
    """A PDF's first words, from its first page only: a cheap look at its kind and date before parsing it."""
    path = downloaded(pub)
    return pdf.heading(path) if path else ""


def readable(pub):
    """Spreadsheets of either kind; PDFs whose heading says they list MPs, whatever their name."""
    return suffix(pub) in SHEET or (
        suffix(pub) == ".pdf" and pdf.kind(heading(pub)) == "members"
    )


def neighbours(day, own_id):
    """Other sitting ids within NEIGHBOURS days, nearest first; the API lists some days twice."""
    months = sorted({(d.year, d.month) for d in (day + timedelta(n) for n in range(-NEIGHBOURS, NEIGHBOURS + 1))})
    found = [(abs((date.fromisoformat(s["t_date"]) - day).days), s["t_id"]) for y, m in months for s in fetch.sittings(y, m)]
    return [sid for gap, sid in sorted(found) if gap <= NEIGHBOURS and sid != own_id]


def triple(t):
    return (t["for"], t["against"], t["abstained"])


def close(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) <= NEAR


def heard(s):
    """The counts a table may hold for one announcement: in 2020-04, both halls' or the main hall's alone."""
    return [triple(s["tally"])] + ([triple(s["hall"])] if "hall" in s else [])


def held(s):
    """The count a roll call holds: the main hall's alone when two halls voted."""
    return triple(s.get("hall") or s["tally"])


def totals_of(t):
    if t["kind"] != "members":
        return {n: v["totals"] for n, v in t["votes"].items()}
    return {n: tables.tally(v) for n, v in t["votes"].items()}


def agreement(t, said):
    """Share of the transcript's announced votes that this table reproduces."""
    filed = [triple(v) for v in totals_of(t).values()]
    if not said:
        return 1.0
    return sum(any(close(h, f) for h in heard(s) for f in filed) for s in said) / len(said)


def belongs(t, day, said, own):
    if t is None or not t["votes"]:
        return False
    if t["date"] not in (day, None) or (t["date"] is None and not own):
        return False
    return agreement(t, said) >= MATCH


def sources(sten):
    """Published files that may hold this sitting's votes, best first: own sheets, neighbours' sheets, PDFs."""
    day = date.fromisoformat(transcript.day(sten))
    own = attachments(sten)
    yield from ((p, True) for p in own if suffix(p) in SHEET)
    near = [p for sid in neighbours(day, sten["Pl_Sten_id"]) for p in neighbour_files(sid)]  # only now: costly
    yield from ((p, False) for p in near if suffix(p) in SHEET)
    yield from ((p, True) for p in own if suffix(p) == ".pdf")
    yield from ((p, False) for p in near if suffix(p) == ".pdf")


def neighbour_files(sten_id):
    try:
        return attachments(fetch.sten(sten_id))
    except fetch.NotServed as e:  # 21 sittings answer 500, e.g. pl-sten/5365
        fetch.warn(f"{e}; its files are not searched for a neighbouring sitting's votes")
        return []


def complete(found, said):
    """Enough tables of both kinds that every announced vote but a mis-typed one or two has its totals filed."""
    if not all(found[k] for k in ("groups", "members")):
        return False
    filed = {triple(v) for k in found for t in found[k] for v in totals_of(t).values()}
    return sum(not any(close(triple(s["tally"]), f) for f in filed) for s in said) <= TYPOS


def kind_of(t, said):
    """'summary' for a per-group table of both halls (2020-04): it holds the chair's totals, not the main hall's."""
    split = [s for s in said if "hall" in s]
    if t["kind"] != "groups" or not split:
        return t["kind"]
    filed = [triple(v) for v in totals_of(t).values()]
    both = sum(any(close(triple(s["tally"]), f) for f in filed) for s in split)
    one = sum(any(close(triple(s["hall"]), f) for f in filed) for s in split)
    return "summary" if both > one else "groups"


def chosen(sten, said):
    """{"groups" | "summary" | "members": [tables]} for this sitting, best first."""
    day, found, seen = transcript.day(sten), {"groups": [], "summary": [], "members": []}, set()
    for pub, own in sources(sten):
        if complete(found, said):
            break
        name = pub.rsplit("/", 1)[1]
        if name in seen:
            continue
        seen.add(name)
        if not own and suffix(pub) == ".pdf" and tables.iso(heading(pub)) != day:
            continue
        t = parsed(pub)
        if belongs(t, day, said, own):
            found[kind_of(t, said)].append(t)
    return found


def merged(tables_):
    """{number: (vote, source)} taking each number from the first table that has it."""
    out = {}
    for t in tables_:
        for n, v in t["votes"].items():
            out.setdefault(n, (v, t["source"]))
    return out


def derived_groups(ballots):
    out = {}
    for b in ballots:
        g = out.setdefault(
            b["group"],
            {
                "name": b["group"],
                "for": 0,
                "against": 0,
                "abstained": 0,
                "did_not_vote": 0,
            },
        )
        g[b["vote"]] += 1
    return list(out.values())


def member_state(published, counted):
    if published is None or triple(published) == triple(counted):
        return "complete"
    return "partial" if counted["voted"] < published["voted"] else "conflict"


def roll_call(n, group, members):
    m, m_src = members or (None, None)
    g = group and group[0]
    vote = {
        "number": n,
        "at": g and g["at"],
        "topic": g and g["topic"],
        "members": m,
        "sources": {"groups": None, "members": m_src and fetch.url(m_src)},
    }
    return published(vote, group)


def published(vote, group):
    """Totals and groups from a per-group table, else counted from the members; and how complete each is."""
    g, g_src = group or (None, None)
    m = vote["members"]
    counted = m and tables.tally(m)
    vote = vote | {
        "totals": g["totals"] if g else counted,
        "groups": g["groups"] if g else derived_groups(m),
        "data": {
            "totals": "groups" if g else "members",
            "groups": "published" if g else "derived",
            "members": member_state(g and g["totals"], counted) if m else None,
        },
        "sources": vote["sources"] | {"groups": g_src and fetch.url(g_src)},
    }
    if m and g:
        vote["data"] |= shortfall(g["totals"], counted)
    return vote


def shortfall(totals, counted):
    return {"members_short": totals["voted"] - counted["voted"]} if counted["voted"] != totals["voted"] else {}


def from_transcript(s):
    return {
        "number": None,
        "at": None,
        "topic": None,
        "totals": dict(s["tally"]),
        "groups": None,
        "members": None,
        "data": {"totals": "transcript", "groups": None, "members": None},
        "sources": {"groups": None, "members": None},
        "said": s,
    }


def links(votes, said):
    """{roll call index: transcript vote index}: same tallies in order, and between two such, equally many
    unmatched on each side paired in order (a mis-typed tally, or 2020's two halls announced together)."""
    sm = difflib.SequenceMatcher(None, [held(s) for s in said], [triple(v["totals"]) for v in votes], autojunk=False)
    out = {}
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal" or (op == "replace" and i2 - i1 == j2 - j1):
            out.update({j1 + k: i1 + k for k in range(j2 - j1)})
    return out


def attach(votes, said, summaries):
    """Link each roll call to its transcript vote, both halls summed; add votes only the transcript has, in place."""
    link = links(votes, said)
    for i, v in enumerate(votes):
        v["said"] = said[link[i]] if i in link else None
    out = both_halls(votes, summaries)
    for j, s in enumerate(said):
        if j in link.values() or not transcript.PUT.search(s["span"]) or any(close(h, triple(v["totals"])) for h in heard(s) for v in votes):
            continue  # linked, a result read out again with no call to vote, or a mis-typed tally
        before = [k for k, v in enumerate(out) if v["said"] and v["said"]["pos"] < s["pos"]]
        out.insert(before[-1] + 1 if before else 0, from_transcript(s))
    return out


def both_halls(votes, summaries):
    """2020-04: MPs sat in two halls, each voting the same question in turn, and the chair announced the second
    hall's count, then both. The two roll calls are added up; failing a first one, both halls' totals and groups
    come from the summary, in order, or else from the chair, since the groups at hand would be one hall's."""
    pending = [(v, t["source"]) for t in summaries for _, v in sorted(t["votes"].items())]
    out = list(votes)
    for i, v in enumerate(out):
        if not (v["said"] and "hall" in v["said"]):
            continue
        first = other_hall(v, out[:i])
        if first:
            out[out.index(first)], out[i] = None, halls_summed(first, v)
            continue
        both = triple(v["said"]["tally"])
        k = next((k for k, (sv, _) in enumerate(pending) if close(triple(sv["totals"]), both)), None)
        if k is None:
            out[i] = v | {"totals": v["said"]["tally"], "groups": None, "data": {"totals": "transcript", "groups": None, "members": "partial"}}
        else:
            out[i], pending = published(v, pending[k]), pending[k + 1:]
    return [v for v in out if v]


def other_hall(vote, earlier):
    """The same question's roll call in the other hall: same topic, counts the chair's total less this hall's."""
    rest = tuple(b - h for b, h in zip(triple(vote["said"]["tally"]), triple(vote["said"]["hall"])))
    same = [e for e in earlier if e and e["topic"] == vote["topic"] and not (e["said"] and "hall" in e["said"]) and "rounds" not in e["data"]]
    near = [e for e in same if close(triple(e["totals"]), rest)]
    return min(near, key=lambda e: sum(abs(x - y) for x, y in zip(triple(e["totals"]), rest)), default=None)


def added(a, b):
    return {k: a.get(k, 0) + b.get(k, 0) for k in a.keys() | b.keys() if k != "name"}


def cast(ballots):
    """Each MP once, with the ballot cast: both halls' lists name every MP, the other hall's as not voting."""
    out = {}
    for b in ballots:
        if b["id"] not in out or out[b["id"]]["vote"] == "did_not_vote":
            out[b["id"]] = b
    return list(out.values())


def halls_summed(first, second):
    """One vote from the roll calls of both halls."""
    groups = {}
    for g in (first["groups"] or []) + (second["groups"] or []):
        groups[g["name"]] = {"name": g["name"]} | added(groups.get(g["name"], {}), g)
    members = first["members"] and second["members"] and cast(first["members"] + second["members"])
    totals = added(first["totals"], second["totals"])
    vote = second | {"totals": totals, "groups": list(groups.values()), "members": members}
    vote["data"] = {
        "totals": "groups",
        "groups": "published",
        "members": member_state(totals, tables.tally(members)) if members else None,
        "rounds": [first["number"], second["number"]],
    } | (shortfall(totals, tables.tally(members)) if members else {})
    return vote


@cache
def sitting(sten_id):
    """Transcript, announcements and roll calls, shared by every bill debated at this sitting."""
    sten = fetch.sten(sten_id)
    text = transcript.text(sten)
    said = transcript.votes(text)
    found = chosen(sten, said)
    groups, members = merged(found["groups"]), merged(found["members"])
    filed = [
        roll_call(n, groups.get(n), members.get(n))
        for n in sorted(groups.keys() | members.keys())
    ]
    return text, said, attach(filed, said, found["summary"])
