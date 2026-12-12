"""Acts of Parliament as published in the State Gazette (dv/)."""
import json
import re
from datetime import date

from parliament.fetch import REPO

FIRST = "2009-09-01"  # earlier sittings published no vote files
ISSUER = "Народно събрание"
KINDS = {"law", "amending-law"}
ADOPTED_ON = re.compile(r"приет\s+от\s+[XLVIІ\w\s-]*?Народно\s+събрание\s+на\s+(\d{1,2})\s+(\w+)\s+(\d{4})", re.I)
MONTHS = "януари февруари март април май юни юли август септември октомври ноември декември".split()


def adopted_on(body):
    m = ADOPTED_ON.search(body)
    return m and date(int(m[3]), MONTHS.index(m[2].lower()) + 1, int(m[1])).isoformat()


def act(folder, issue, m):
    text = folder / m["path"] if "path" in m else None
    return {
        "issue": issue["number"],
        "year": issue["year"],
        "material_id": m["idMat"],
        "title": m["title"],
        "url": m["url"],
        "published_on": issue["publishedAt"],
        "adopted_on": text and adopted_on(text.read_text()),
    }


def acts(since):
    """Every law Parliament published on or after `since`, oldest first."""
    out = []
    for path in sorted(REPO.glob("dv/*/*/issue.json")):
        issue = json.loads(path.read_text())
        if issue["publishedAt"] >= since:
            out += [act(path.parent, issue, m) for m in issue["materials"] if m["issuer"] == ISSUER and m["kind"] in KINDS]
    return out
