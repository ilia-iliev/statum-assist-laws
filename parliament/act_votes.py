"""Build votes/ for specific Gazette issues or an inclusive range of publication dates."""

import argparse
import json
import re
from collections import Counter
from datetime import date
from textwrap import shorten

from parliament import bill_index, bill_votes, bills, fetch, gazette, numbering, provisions, reader, reports, wording

OUT = fetch.REPO / "votes"
ACTS = OUT / "acts.json"


def linked_act(act):
    """Find one bill, follow its readings and check the result against the published act."""
    found, issues = bill_index.match(act)
    if len(found) == 1:
        family = bills.bill_family(found[0])
        final, veto = reports.for_family(family)
        votes, linked, issues = match_votes(act, family, final, veto)
        for vote in votes:
            dump(OUT / f"{vote['id']}.json", vote)
    else:
        family, final, veto, votes, linked = [], None, None, [], None

    return {
        "gazette": {k: act[k] for k in ("issue", "year", "material_id", "url", "published_on")},
        "title": act["title"],
        "adopted_on": act["adopted_on"],
        "bill": bill_entry(family) if family else None,
        "candidates": [bill_votes.bill_ref(b) for b in found] if len(found) > 1 else None,
        "report": summary(final),
        "veto_report": summary(veto),
        "votes": [v["id"] for v in votes],
        "provisions": None if issues else linked,
        "issues": issues,
    }


def match_votes(act, family, final, veto):
    """Use the listed sittings unless nearby ones resolve more issues."""
    report = wording.Report(final["text"]) if final else None
    returned = numbering.returned(veto["text"]) if veto else None
    listed = bills.plenary(family)
    votes, linked, issues = attempt(act, family, report, returned, listed)

    # The bill sometimes lists only the day debate began. More sittings can't supply missing Gazette text.
    if issues and (act["provisions"] or missing(votes, act["adopted_on"])):
        nearby = bills.adjoining(family) | listed
        if nearby != listed:
            more_votes, more_links, remaining = attempt(act, family, report, returned, nearby)
            if len(remaining) < len(issues):
                votes, linked, issues = more_votes, more_links, remaining

    if report and not (report.moved or report.created):
        issues.append(f"report {final['id']} ({final['date']}): no provision numbers found")
    return votes, linked, issues


def attempt(act, family, report, returned, sittings):
    """A vote can name a provision missing from the report if the floor added it. Check wording before flagging it."""
    votes, heard, problems = [], {}, []
    for sten, reading, vote in bill_votes.on_bill(family, act["title"], sittings):
        named, errors = scope(reading, vote, report, returned)
        record = bill_votes.vote_record(sten, reading, vote, family[0], named)
        votes.append(record)
        if record["result"] == "adopted":
            problems.extend((record["id"], error) for error in errors)
        if report and vote["said"] and wording.adds(record):
            # Debate may read out texts for several votes at once, with procedure votes in between.
            text, _, _ = reader.sitting(record["sitting_id"])
            heard[record["id"]] = text[:vote["said"]["pos"]]

    placed = wording.placement(report, act["texts"], votes, heard)
    linked, unlinked = provisions.link(act["provisions"], votes, placed)
    issues = missing(votes, act["adopted_on"])
    issues.extend(f"{vid}: {error}" for vid, error in problems if vid not in placed.floor)
    return votes, linked, issues + unlinked


def scope(reading, vote, report, returned):
    """First reading votes on the bill; after a veto only the returned provisions are reconsidered."""
    if reading == "first":
        return {"kind": "bill"}, []
    if reading == "after_veto":
        refs = [{"bill": None, "plenary": p} for p in returned or []]
        issues = []
        if returned is None:
            issues.append("no veto report identifies the returned provisions")
        elif not returned:
            issues.append("the president returned the whole law")
    else:
        motion = vote["said"]["motion"] if vote["said"] else ""
        named = numbering.refs(bill_votes.label(vote), motion)
        moved, created = (report.moved, report.created) if report else (None, None)
        refs, issues = numbering.translate(named, moved, created)
    return {"kind": "provisions", "provisions": refs}, issues


def missing(votes, adopted_on):
    """Check both readings and the adoption date printed in the Gazette."""
    if not votes:
        return ["no votes found for this bill in the sittings checked"]
    adopted = {v["reading"] for v in votes if v["result"] == "adopted"}
    issues = [f"no {r}-reading vote on the bill was adopted" for r in ("first", "second") if r not in adopted]
    if adopted_on and adopted_on not in {v["voted_at"][:10] for v in votes}:
        issues.append(f"no vote on {adopted_on}, the day the Gazette says the act was adopted")
    return issues


def bill_entry(family):
    bill = family[0]
    return {
        **bill_votes.bill_ref(bill),
        "title": bill["L_ActL_title"],
        "assembly": int(bill["A_ns_folder"]),
        "merged": [bill_votes.bill_ref(b) for b in family[1:]],
    }


def summary(report):
    return report and {k: report[k] for k in ("id", "date", "committee", "stage")}


def run(acts):
    for act in acts:
        try:
            entry = linked_act(act)
        except Exception as e:
            e.add_note(f"while reading the votes on {act['issue']}/{act['year']} {act['material_id']} {act['title']}")
            raise
        status = "unresolved" if entry["issues"] else "linked"
        title = shorten(act["title"], width=80, placeholder="…")
        print(f"{act['issue']}/{act['year']} {act['material_id']}: {len(entry['votes'])} votes, {status}  {title}")
        yield entry


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


def save(entries):
    entries.sort(key=key)
    dump(ACTS, {"acts": entries})


def key(entry):
    g = entry["gazette"]
    return (g["published_on"], g["year"], g["issue"], g["material_id"])


def prune(entries):
    """Delete vote files no act points to any more."""
    kept = {v for e in entries for v in e["votes"]}
    for path in OUT.glob("*.json"):
        if path != ACTS and path.stem not in kept:
            path.unlink()


def report(entries, ran):
    matched = sum(bool(e["bill"]) for e in ran)
    linked = sum(bool(e["provisions"]) for e in ran)
    votes = sum(len(e["votes"]) for e in ran)
    print(f"\nActs: {len(ran)} ({matched} matched to bills, {linked} fully linked, {len(ran) - linked} unresolved)")
    print(f"Votes: {votes}  Requests: {fetch.requests}")
    for e in ran:
        g = e["gazette"]
        for issue in e["issues"]:
            print(f"{g['issue']}/{g['year']} {g['material_id']}: {issue}")
    for vote, count in Counter(v for e in entries for v in e["votes"]).items():
        if count > 1:
            print(f"vote {vote} is claimed by {count} acts")


def rebuild(since, until, issues, missing_only):
    entries = json.loads(ACTS.read_text())["acts"] if ACTS.exists() else []
    skip = set()
    if missing_only:
        skip = {e["gazette"]["material_id"] for e in entries}
    elif issues:
        entries = [e for e in entries if (e["gazette"]["year"], e["gazette"]["issue"]) not in issues]
    else:
        entries = [e for e in entries if not since <= e["gazette"]["published_on"] <= until]

    ran = []
    for entry in run(gazette.acts(since, until, issues, skip)):
        entries.append(entry)
        ran.append(entry)
        if missing_only:
            save(entries)

    # A replacement is complete only after all the selected acts have been read.
    if not missing_only:
        save(entries)
        prune(entries)
    report(entries, ran)


def issue_ref(value):
    if not re.fullmatch(r"\d+/\d{4}", value):
        raise argparse.ArgumentTypeError("expected a Gazette issue such as 9/2026")
    number, year = map(int, value.split("/"))
    if not number or not year:
        raise argparse.ArgumentTypeError("issue number and year must be positive")
    return year, number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", metavar="YYYY-MM-DD", type=date.fromisoformat, help=f"first publication date (default: {gazette.FIRST})")
    parser.add_argument("--until", metavar="YYYY-MM-DD", type=date.fromisoformat, help="last publication date (default: today)")
    parser.add_argument("--issue", metavar="N/YYYY", type=issue_ref, action="append", help="select an archived issue instead of dates (repeatable)")
    parser.add_argument("--missing-only", action="store_true", help="skip acts already in votes/acts.json and save after each new act")
    args = parser.parse_args()
    if args.issue and (args.since or args.until):
        parser.error("--issue cannot be combined with --since or --until")
    if args.since and args.until and args.since > args.until:
        parser.error("--since must not be after --until")

    if args.issue:
        rebuild(gazette.FIRST, date.max.isoformat(), set(args.issue), args.missing_only)
    else:
        since = max(gazette.FIRST, args.since.isoformat()) if args.since else gazette.FIRST
        until = (args.until or date.today()).isoformat()
        rebuild(since, until, set(), args.missing_only)


if __name__ == "__main__":
    main()
