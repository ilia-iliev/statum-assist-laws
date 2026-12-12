"""Write laws/ZTRRUL/acts.json, votes/*.json and reports/*.md."""
import json
import re
import shutil
from collections import Counter

from parliament.jsonfile import dump
from parliament.ztrrul import acts, build, enacted

LAW = build.LAW
REF = re.compile(r"ДВ, бр\. (\d+) от (\d{4})")


def refs(day):
    return Counter(f"{n}/{y}" for n, y in REF.findall((LAW / f"versions/{day}.md").read_text()))


def published_on(issue):
    n, y = issue.split("/")
    return json.loads((enacted.REPO / f"dv/{y}/{int(n):03d}/issue.json").read_text())["publishedAt"]


def all_days():
    return [h["date"] for h in json.loads((LAW / "index.json").read_text())["history"]]


def versions_by_issue():
    """{DV issue: [version dates whose new history notes cite it]}"""
    days = all_days()
    out = {}
    for old, new in zip(days, days[1:]):
        for issue in refs(new) - refs(old):
            out.setdefault(issue, []).append(new)
    return out


def main():
    for d in ("votes", "reports"):
        shutil.rmtree(LAW / d, ignore_errors=True)
    linked = versions_by_issue()
    records = []
    for a in acts.ACTS:
        record, votes, reports = build.build_act(*a)
        record["gazette"]["published_on"] = published_on(a[0])
        days = linked.get(a[0]) or [d for d in all_days() if d == record["gazette"]["published_on"]]
        record["versions"] = [f"versions/{d}.md" for d in days]
        records.append(record)
        for v in votes:
            dump(LAW / f"votes/{v['id']}.json", v)
        for r in reports:
            (LAW / "reports").mkdir(parents=True, exist_ok=True)
            (LAW / f"reports/{r['id']}.md").write_text(f"# {r['committee']}, {r['date']} ({r['stage']})\n\n{r['text']}\n")
        print(a[0], len(votes), "votes", len(reports), "reports", record["versions"])
    dump(LAW / "acts.json", {"law_code": "ZTRRUL", "acts": records})


if __name__ == "__main__":
    main()
