"""Per-MP roll calls published only as PDF.

Layout: a date line, a header row of event numbers (100+ wrap onto two lines), then one row per MP:
name, MP id, group, [assembly], then one mark per event. Long names and groups wrap onto lines below.
Wide sittings continue on later pages with the next event numbers, same MPs again.
Most PDFs use a font whose glyph ids are Unicode shifted by a constant; pdfplumber shows them as (cid:N).
"""

import re

import pdfplumber

from parliament import tables

CID = re.compile(r"\(cid:(\d+)\)")
CYRILLIC_CID = 528  # glyph ids from here on are Cyrillic, shifted by 470; below, ASCII shifted by 29
SHIFTED = range(0x23A, 0x27A)  # the same Cyrillic shift as pdftotext shows it
MARKS = {"+", "-", "=", "0", "П", "О", "Р", tables.ONLINE}
SAME_LINE = 3
SAME_COLUMN = 3
FOOTER = ("Изготвил", "Забележка")


def decode(text):
    text = CID.sub(
        lambda m: chr(int(m[1]) + (470 if int(m[1]) >= CYRILLIC_CID else 29)), text
    )
    return "".join(chr(ord(c) + 0x1D6) if ord(c) in SHIFTED else c for c in text)


def words(page):
    return [
        {**w, "text": decode(w["text"])} for w in page.extract_words(x_tolerance=1.5)
    ]


def center(w):
    return (w["x0"] + w["x1"]) / 2


def clusters(values, gap):
    """Sorted values grouped where neighbours are within gap; returns the first value of each group."""
    out = []
    for v in sorted(values):
        if not out or v - out[-1][-1] > gap:
            out.append([v])
        else:
            out[-1].append(v)
    return [c[0] for c in out]


def lines(ws):
    """Words grouped into lines; words of one line can sit a fraction of a point apart."""
    out = []
    for w in sorted(ws, key=lambda w: w["top"]):
        if out and w["top"] - out[-1][0]["top"] <= SAME_LINE / 2:
            out[-1].append(w)
        else:
            out.append([w])
    return [sorted(line, key=lambda w: w["x0"]) for line in out]


def is_mark(w):
    return w["text"] in MARKS


def anchor(line):
    """The row's MP id; where the layout prints none (2020-12), a stand-in keyed by name, placed before the group."""
    if not line[0]["text"][:1].isalpha() or is_mark(line[0]):
        return None
    first_mark = next((i for i, w in enumerate(line) if is_mark(w)), None)
    if first_mark is None:
        return None
    ids = [w for w in line[:first_mark] if w["text"].isdigit() and len(w["text"]) > 1]
    if ids:
        return ids[0]
    if first_mark < 2:
        return None
    group = line[first_mark - 1]
    name = " ".join(w["text"] for w in line[: first_mark - 1])
    return {"text": name, "x0": group["x0"] - 1, "x1": group["x0"] - 1, "top": group["top"]}


def anchors(ws):
    """Row anchors, in the column most share (the page footer, 'Изготвил справката: ... 1', could pass otherwise)."""
    found = [a for a in map(anchor, lines(ws)) if a]
    xs = [round(w["x1"]) for w in found]
    common = max(set(xs), key=xs.count) if xs else None
    return [w for w in found if abs(w["x1"] - common) <= SAME_COLUMN]


def header(ws, title, first_row_top):
    """Event numbers in column order, from all-digit lines between title and rows; a number split over
    two lines is joined top to bottom. None when the page prints no header."""
    columns = {}
    for line in lines([w for w in ws if title < w["top"] < first_row_top - SAME_LINE]):
        texts = [w["text"] for w in line]
        if not all(t.isdigit() for t in texts) or (set(texts) == {"0"} and not columns):  # zeros alone: marks, not 100
            continue
        for w in line:
            x = next((k for k in columns if abs(k - center(w)) <= SAME_COLUMN * 2), center(w))
            columns[x] = columns.get(x, "") + w["text"]
    return [int(columns[x]) for x in sorted(columns)] or None


def nearest(rows, top):
    return min(rows, key=lambda a: abs(a["top"] - top))


def above(rows, top):
    before = [a for a in rows if a["top"] <= top + SAME_LINE]
    return before[-1] if before else None


def title_top(ws):
    return next((w["top"] for w in ws if tables.DAY.search(w["text"])), 0)  # some pages print no date line


def page_rows(ws, numbers, mps, last):
    """Add this page's MPs and marks to mps {id: {"mp", "marks"}}; returns (event numbers, last MP id)."""
    rows = anchors(ws)
    if not rows:
        return numbers, last
    title = title_top(ws) + SAME_LINE
    printed = header(ws, title, rows[0]["top"])
    numbers = printed or numbers
    start = rows[0]["top"] - SAME_LINE if printed else title
    footer = min((w["top"] for w in ws if w["text"].startswith(FOOTER)), default=float("inf"))
    body = [w for w in ws if start < w["top"] < footer - SAME_LINE]
    marks = [w for w in body if is_mark(w) and w["x0"] > max(a["x1"] for a in rows)]
    online = [w["top"] for w in marks if w["text"] == tables.ONLINE]
    plain = [w for w in marks if not any(abs(w["top"] - t) <= SAME_LINE for t in online)]  # online cells can spill over
    xs = clusters([center(w) for w in plain], SAME_COLUMN)
    if len(xs) != len(numbers):
        raise ValueError(f"{len(xs)} mark columns under {len(numbers)} event numbers")
    column = dict(zip(xs, numbers))
    new = {a["text"] for a in rows if a["text"] not in mps} | ({last} if not printed else set())
    for a in rows:
        mps.setdefault(a["text"], {"mp": {"id": a["text"], "name": [], "group": []}, "marks": {}})
    for w in body:
        owner = above(rows, w["top"])
        mp_id = owner["text"] if owner else last
        if w in marks or w in rows or mp_id not in new or w["text"].isdigit():
            continue
        mps[mp_id]["mp"]["name" if w["x0"] < rows[0]["x0"] else "group"].append(w["text"])
    for w in marks:
        n = column[min(xs, key=lambda x: abs(x - center(w)))]
        owner = above(rows, w["top"]) if w["top"] < rows[0]["top"] - SAME_LINE else nearest(rows, w["top"])
        held = mps[owner["text"] if owner else last]["marks"]
        held[n] = " ".join(sorted([held.get(n, ""), w["text"]], key=lambda t: t != tables.ONLINE)).strip()
    return numbers, rows[-1]["text"]


def group_name(parts):
    return re.sub(r"\s*\xad\s*", "-", " ".join(parts))


def heading(path):
    """The first words of the first page: the list's kind and date."""
    with pdfplumber.open(path) as pdf:
        return " ".join(w["text"] for w in words(pdf.pages[0])[:12])


def kind(heading):
    """Per-group or per-MP list, or None for any other PDF (a scan, a programme)."""
    compact = heading.replace(" ", "")
    if "гласуванияпоПГ" in compact:
        return "groups"
    if "гласуванияот" in compact:
        return "members"
    return None


def members(path):
    mps, last, day, numbers = {}, None, None, []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            ws = words(page)
            day = day or tables.iso(" ".join(w["text"] for w in ws[:12]))
            numbers, last = page_rows(ws, numbers, mps, last)
    marks = {}
    for mp_id, held in mps.items():
        mp = {
            "id": mp_id,
            "name": " ".join(" ".join(held["mp"]["name"]).split()),
            "group": group_name(held["mp"]["group"]),
        }
        for n, raw in held["marks"].items():
            marks.setdefault(n, {})[mp_id] = (mp, raw)
    return tables.members_table(day, marks)
