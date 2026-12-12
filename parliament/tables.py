"""Roll-call tables: per-group totals (gv) and per-MP votes (iv), told apart by content, not file name.

A table is {"kind": "groups" | "members", "date": "YYYY-MM-DD" | None, "votes": {number: ...}}.
groups votes: {"at", "topic", "totals", "groups"}; in 2020-21 remote sittings, online votes are counted in.
members votes: [{"id", "name", "group", "vote"}]; registrations are left out.
"""

import re
from datetime import datetime

import openpyxl
import xlrd

HEAD = re.compile(
    r"Номер \((\d+)\) ГЛАСУВАНЕ проведено на (\d\d-\d\d-\d{4}) (\d\d:\d\d)(?::\d\d)? по тема (.*)",
    re.DOTALL,
)
DAY = re.compile(r"(\d\d)-(\d\d)-(\d{4})")
COLUMNS = {
    "for": "За",
    "against": "Против",
    "abstained": "Въздържали се",
    "voted": "Гласували",
}
SYMBOL = {"+": "for", "-": "against", "=": "abstained"}
VOTED = set(SYMBOL) | {"0"}
ONLINE = "онлайн"


def cell(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def rows(path):
    if path.suffix.lower() == ".xls":
        sheet = xlrd.open_workbook(path, logfile=open("/dev/null", "w")).sheet_by_index(
            0
        )
        return [[cell(v) for v in sheet.row_values(r)] for r in range(sheet.nrows)]
    sheet = openpyxl.load_workbook(path, read_only=True).worksheets[0]
    return [[cell(v) for v in r] for r in sheet.iter_rows(values_only=True)]


def iso(text):
    m = DAY.search(text)
    return m and f"{m[3]}-{m[2]}-{m[1]}"


def table(rows_):
    """Groups or members table, by whether any row opens a numbered vote."""
    if any(r and r[0].startswith("Номер") for r in rows_):
        return groups(rows_)
    return members(rows_)


def number(v):
    return int(v) if v.isdigit() else 0


def groups(rows_):
    out, cur, cols = {}, None, None
    for r in rows_:
        first = r[0] if r else ""
        if first.startswith("Номер"):
            m = HEAD.match(first)
            cols = None
            if m and int(m[1]) in out:
                cur = out[int(m[1])]  # 2020-21: the same vote again, with online votes added
                cur["groups"] = []
                continue
            cur = m and {
                "at": datetime.strptime(f"{m[2]} {m[3]}", "%d-%m-%Y %H:%M").isoformat(),
                "topic": " ".join(m[4].split()),
                "groups": [],
            }
            if cur:
                out[int(m[1])] = cur
        elif cur and first == "ПГ":
            cols = {k: r.index(v) for k, v in COLUMNS.items()}
        elif cur and cols and first:
            counts = {k: number(r[i]) for k, i in cols.items()}
            if first.startswith("Общо"):
                cur["totals"] = counts
            else:
                cur["groups"].append({"name": first, **counts})
    votes = {n: v for n, v in out.items() if "totals" in v}
    return {
        "kind": "groups",
        "date": votes and min(v["at"] for v in votes.values())[:10],
        "votes": votes,
    }


def mark(raw):
    """'+' | '-' | '=' | '0' | registration mark, from a cell such as '+' or 'онлайн +'."""
    return raw.removeprefix(ONLINE).strip()


def ballot(raw):
    return {"vote": SYMBOL.get(mark(raw), "did_not_vote")}


def members(rows_):
    """Spreadsheet rows: name, -, id, group, registration, then one column per numbered event."""
    head = next((r for r in rows_ if sum(c.isdigit() for c in r) > 1), None)
    if head is None:
        return {
            "kind": "members",
            "date": iso(" ".join(rows_[0]) if rows_ else ""),
            "votes": {},
        }
    columns = {i: int(c) for i, c in enumerate(head) if c.isdigit()}
    mps = [
        (r, {"id": r[2], "name": " ".join(r[0].split()), "group": r[3].strip()})
        for r in rows_[rows_.index(head) + 1 :]
        if len(r) > 4 and r[0]
    ]
    return members_table(
        iso(" ".join(rows_[0])),
        {
            n: {mp["id"]: (mp, r[i] if i < len(r) else "") for r, mp in mps}
            for i, n in columns.items()
        },
    )


def members_table(day, marks):
    """{number: {mp id: (mp, raw mark)}} -> members table; numbers where nobody cast a vote are registrations."""
    votes = {}
    for n, by_mp in marks.items():
        if not any(mark(raw) in VOTED for _, raw in by_mp.values()):
            continue
        votes[n] = [{**mp, **ballot(raw)} for mp, raw in by_mp.values()]
    return {"kind": "members", "date": day, "votes": votes}


def tally(ballots):
    out = {
        k: sum(b["vote"] == k for b in ballots) for k in ("for", "against", "abstained")
    }
    return {**out, "voted": sum(out.values())}
