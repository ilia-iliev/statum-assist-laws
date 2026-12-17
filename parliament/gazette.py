"""Acts of Parliament as published in the State Gazette (dv/)."""
import json
import re
from datetime import date

from parliament.fetch import REPO

FIRST = "2009-09-01"  # earlier sittings published no vote files
ISSUER = "Народно събрание"
KINDS = {"law", "amending-law"}
ADOPTED_ON = re.compile(r"приет\s+от\s+[XLVIІ\w\s-]*?Народно\s+събрание\s+на\s+(\d{1,2})\s+(\w+)\s+(\d{4})", re.I)
SIGNED = re.compile(r"\s*(?:Законът|Кодексът)\s+е\s+приет")  # the line after the last provision
PROVISION = re.compile(r"^(?:\*\*)?(§|Чл\.|Член|Параграф)\s*(\d+[а-я]?|единствен)\.")
MONTHS = "януари февруари март април май юни юли август септември октомври ноември декември".split()


def adopted_on(body):
    m = ADOPTED_ON.search(body)
    return m and date(int(m[3]), MONTHS.index(m[2].lower()) + 1, int(m[1])).isoformat()


def sections(body):
    """[(label, text)] of the act's own paragraphs and articles, in order.

    A line inside quotes still counts when it carries the next number: the quote before it was left open.
    """
    out, depth = [], 0
    for line in body.splitlines():
        if SIGNED.match(line):
            break
        m = PROVISION.match(line.strip())
        label = m and (f"{m[1].lower()} {m[2]}" if m[2] == "единствен" else f"{'§' if m[1] == '§' else 'чл.'} {m[2]}")
        if label and (depth == 0 or label == following([p for p, _ in out], label)):
            out.append((label, line.strip()[m.end():]))
            depth = 0
        elif out:
            out[-1] = (out[-1][0], f"{out[-1][1]}\n{line}")
        depth = max(0, depth + line.count("„") - line.count("“"))
    return out


def following(found, label):
    """The provision after the last one of label's kind."""
    kind = label.split(" ")[0]
    last = [p for p in found if p.startswith(kind + " ")]
    number = last[-1].split(" ")[1] if last else "0"
    return f"{kind} {int(number) + 1}" if number.isdigit() else None


def act(folder, issue, m):
    body = (folder / m["path"]).read_text() if "path" in m else None
    texts = sections(body) if body is not None else None
    return {
        "issue": issue["number"],
        "year": issue["year"],
        "material_id": m["idMat"],
        "title": m["title"],
        "url": m["url"],
        "published_on": issue["publishedAt"],
        "adopted_on": body and adopted_on(body),
        "provisions": [label for label, _ in texts] if texts is not None else None,
        "texts": texts,
    }


def acts(since, until, issues=(), skip=()):
    """Read only the requested issues and skip materials already in the vote index."""
    paths = (REPO / f"dv/{year}/{number:03}/issue.json" for year, number in issues) if issues else REPO.glob("dv/*/*/issue.json")
    out = []
    for path in sorted(paths):
        issue = json.loads(path.read_text())
        if since <= issue["publishedAt"] <= until:
            for m in issue["materials"]:
                if m["issuer"] == ISSUER and m["kind"] in KINDS and m["idMat"] not in skip:
                    out.append(act(path.parent, issue, m))
    return out
