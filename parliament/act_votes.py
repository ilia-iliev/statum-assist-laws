"""The plenary votes behind every act Parliament published in the State Gazette.

Act -> bill (bill_index) -> its plenary sittings (bills.plenary) -> the votes on it there (bill_votes)
-> the act's provisions each vote adopted (numbering, through the committee's second-reading report; provisions).
Writes votes/<id>.json once per vote and votes/acts.json. A run replaces the acts of its period and keeps the others;
running it again on the same Gazette and parliament.bg data gives the same files.
"""

import argparse
import json
import re
from collections import Counter
from datetime import date

from parliament import (
    bill_index,
    bill_votes,
    bills,
    fetch,
    gazette,
    naming,
    numbering,
    provisions,
    reports,
    transcript,
    wording,
)
from parliament.jsonfile import dump

NUMBERED = re.compile(r"(?:§|чл\.) (\d+)(?=:| )")  # '§ 5: ...', '10834-12: bill чл. 5 is not in the report'
OUT = fetch.REPO / "votes"
ACTS = OUT / "acts.json"


def scope(reading, vote, moved, created, returned):
    """(scope, [numbering issues]): the whole bill at first reading, the returned provisions after a veto,
    else its paragraphs with their enacted numbers."""
    if reading == "first":
        return {"kind": "bill"}, []
    if reading == "after_veto":
        return {"kind": "provisions", "provisions": [{"bill": None, "enacted": p} for p in returned or []]}, unreturned(returned)
    found, issues = numbering.translate(numbering.refs(bill_votes.label(vote), vote["said"] and vote["said"]["motion"] or ""), moved, created)
    return {"kind": "provisions", "provisions": found}, issues


def unreturned(returned):
    if returned is None:
        return ["no report on the veto says what was returned"]
    return [] if returned else ["the president returned the whole law"]


def on_day(item):
    return transcript.day(fetch.sten(item[0]))


def votes_on(bill, title, report, veto, sittings):
    """(vote records, [numbering issues], {vote id: where the transcript announces it, or None}) on the bill
    and the bills merged into it in the sittings {sten_id: reading}, procedure and competing bills left out."""
    family = bills.bill_family(bill["L_Act_id"])
    pattern = naming.any_of([title] + [b["L_ActL_title"] for b in family])
    moved, created, issues = numbered_by(report)
    returned = numbering.returned(veto["text"]) if veto else None
    out, spoken = [], {}
    for sten_id, reading in sorted(sittings.items(), key=on_day):
        sten = fetch.sten(sten_id)
        for vote, reading_ in bill_votes.sitting_votes(sten_id, reading, pattern):
            if bill_votes.procedural(vote) or (
                reading_ == "first" and bill_votes.foreign(vote, family)
            ):
                continue
            found, said = scope(reading_, vote, moved, created, returned)
            rec = bill_votes.vote_record(sten, int(bill["A_ns_folder"]), reading_, vote, bill_votes.bill_ref(bill), found)
            out.append(rec)
            spoken[rec["id"]] = vote["said"] and vote["said"]["pos"]
            if rec["result"] == "adopted":  # a rejected proposal may name a number the report never had
                issues += [f"{rec['id']}: {i}" for i in said]
    return out, issues, spoken


def numbered_by(report):
    """(bill number -> final number, new final numbers, [issues]) from the report; none when it numbers nothing,
    e.g. one part of a report filed in parts, and the votes keep the numbers they name."""
    if not report:
        return None, None, []
    moved, created = numbering.from_report(report["text"])
    if moved or created:
        return moved, created, []
    return None, None, [f"report {report['id']} of {report['date']} numbers none of the bill's provisions"]


def missing(votes, adopted_on):
    """What the votes found on an act's bill leave out: any vote, a reading, the day the act was adopted."""
    if not votes:
        return ["no vote in the bill's plenary sittings names it"]
    adopted = {v["reading"] for v in votes if v["result"] == "adopted"}
    issues = [f"no {r}-reading vote on the bill was adopted" for r in ("first", "second") if r not in adopted]
    if adopted_on and adopted_on not in {v["voted_at"][:10] for v in votes}:
        issues.append(f"no vote on {adopted_on}, the day the Gazette says the act was adopted")
    return issues


def unmatched(act, found):
    """Why the act has no one bill it was passed from."""
    if len(found) > 1:
        return [f"bills {', '.join(str(b['L_Act_id']) for b in found)} all name this act's Gazette issue"]
    if found:
        return []
    titled = bill_index.same_title(act)
    if not titled:
        return ["no parliament.bg bill is titled like the act"]
    return [f"bill {i} has the act's title, but {bill_index.mismatch(fetch.bill(i), act)}" for i in titled]


def placement(act, report, votes, said):
    """Where each committee provision and each provision the plenary added went in the Gazette, by wording."""
    if not (report and act["texts"]):
        return provisions.Placement()
    published = list(act["texts"].items())
    placed = wording.align(wording.committee_texts(report["text"]), published)
    unplaced = [(p, t) for p, t in published if p not in placed.values()]
    moved, created = numbering.from_report(report["text"])
    floor = wording.floor(unplaced, sources(votes, said, wording.proposals(report["text"]), wording.bill_texts(report["text"])))
    return provisions.Placement(placed, moved, created, floor)


def sources(votes, said, proposed, drafts):
    """{vote id: ([its own texts], the sitting's transcript up to it, labels it names, creates)} for votes that may
    have added a provision on the floor.

    Its own texts: the chair's motion, the report's proposals by an MP it names, the bill's text of a provision
    the report drops. The transcript: a debate may read texts for many votes to come, procedure votes between.
    """
    return {
        v["id"]: (
            [v.get("motion") or ""] + by_proposer(v, proposed) + dropped(v, drafts),
            heard(v, said),
            {p for p in provisions.enacted(v) if p},
            bool(numbering.CREATES.search(v.get("motion") or "")),
        )
        for v in votes
        if adds(v)
    }


def heard(vote, said):
    """The sitting's transcript up to the vote."""
    return transcript.text(fetch.sten(vote["sitting_id"]))[: said[vote["id"]]] if said[vote["id"]] else ""


def by_proposer(vote, proposed):
    named = f"{vote.get('topic') or ''} {vote.get('motion') or ''}"
    return [t for h, t in proposed if any(re.search(rf"\b{name}\b", named) for name in wording.proposers(h))]


def dropped(vote, drafts):
    return [t for e in vote["scope"].get("provisions", []) if e["bill"] and not e["enacted"] for t in drafts.get(e["bill"], [])]


def adds(vote):
    """An adopted proposal, or a text the report has no number for."""
    return (
        vote["reading"] == "second"
        and vote["result"] == "adopted"
        and (vote["kind"] == "proposal" or None in provisions.enacted(vote))
    )


def bill_entry(bill):
    family = bills.bill_family(bill["L_Act_id"])
    return {
        **bill_votes.bill_ref(bill),
        "title": bill["L_ActL_title"],
        "assembly": int(bill["A_ns_folder"]),
        "merged": [bill_votes.bill_ref(b) for b in family[1:]],
    }


def act_entry(act, found, report, veto, votes, issues, placed):
    """The act's record: its provisions linked to the votes that adopted them, unless any issue is open."""
    linked, unlinked = provisions.link(act["provisions"], votes, placed) if len(found) == 1 else (None, [])
    issues = [i for i in issues if i.split(":")[0] not in placed.floor] + unlinked  # the wording placed it
    return {
        "gazette": {
            k: act[k] for k in ("issue", "year", "material_id", "url", "published_on")
        },
        "title": act["title"],
        "adopted_on": act["adopted_on"],
        "bill": bill_entry(found[0]) if len(found) == 1 else None,
        "candidates": [bill_votes.bill_ref(b) for b in found]
        if len(found) > 1
        else None,
        "report": summary(report),
        "veto_report": summary(veto),
        "votes": [v["id"] for v in votes],
        "provisions": None if issues else linked,
        "issues": issues,
    }


def summary(report):
    return report and {k: report[k] for k in ("id", "date", "committee", "stage")}


def key(entry):
    g = entry["gazette"]
    return (g["published_on"], g["year"], g["issue"], g["material_id"])


def run(acts):
    """[act entry] for each act, writing its votes as it goes."""
    out = []
    for act in acts:
        try:
            entry = linked_act(act)
        except Exception as e:
            e.add_note(f"while reading the votes on {act['issue']}/{act['year']} {act['material_id']} {act['title']}")
            raise
        out.append(entry)
        print(
            f"{act['issue']}/{act['year']} {act['material_id']}: {'1 bill' if entry['bill'] else 'no bill'}, {len(entry['votes'])} votes, "
            f"{'linked' if entry['provisions'] else f'{len(entry['issues'])} issues'}  {act['title'][:70]}"
        )
    return out


def linked_act(act):
    """The act's entry, its votes written to OUT. An act with issues is tried again with the sittings near its
    bill's plenary stages, and takes them when they leave fewer issues."""
    found = bill_index.bills(act)
    family = bills.bill_family(found[0]["L_Act_id"]) if len(found) == 1 else []
    report, veto = (reports.final(family), reports.veto(family)) if family else (None, None)
    listed = bills.plenary(found[0]["L_Act_id"]) if family else {}
    entry, votes = attempt(act, found, family, report, veto, listed)
    if entry["issues"] and family:
        near = attempt(act, found, family, report, veto, bills.adjoining(found[0]["L_Act_id"]) | listed)
        entry, votes = min((entry, votes), near, key=lambda t: len(t[0]["issues"]))
    for v in votes:
        dump(OUT / f"{v['id']}.json", v)
    return entry


def attempt(act, found, family, report, veto, sittings):
    """(the act's entry, its votes) from the votes in the sittings {sten_id: reading}."""
    votes, issues, said = votes_on(found[0], act["title"], report, veto, sittings) if family else ([], [], {})
    issues = unmatched(act, found) + (missing(votes, act["adopted_on"]) if family else []) + issues
    return act_entry(act, found, report, veto, votes, issues, placement(act, report, votes, said)), votes


def merged(entries, since, until):
    """This run's entries and the stored ones published outside its period, oldest first."""
    stored = json.loads(ACTS.read_text())["acts"] if ACTS.exists() else []
    return sorted([e for e in stored if not since <= e["gazette"]["published_on"] <= until] + entries, key=key)


def prune(entries):
    """Delete vote files no act points to any more."""
    kept = {v for e in entries for v in e["votes"]}
    for path in OUT.glob("*.json"):
        if path != ACTS and path.stem not in kept:
            path.unlink()


def report(entries, ran):
    shared = {
        v: n
        for v, n in Counter(v for e in entries for v in e["votes"]).items()
        if n > 1
    }
    print(
        f"\n{len(ran)} acts, {sum(bool(e['bill']) for e in ran)} with a bill, {sum(len(e['votes']) for e in ran)} votes, "
        f"{sum(bool(e['provisions']) for e in ran)} linked to provisions, {sum(bool(e['issues']) for e in ran)} with issues, {fetch.requests} requests"
    )
    for e in ran:
        for i in collapsed(e["issues"]):
            print(f"{e['gazette']['issue']}/{e['gazette']['year']} {e['title'][:50]}: {i}")
    for v, n in sorted(shared.items()):
        print(f"vote {v} is claimed by {n} acts")


def collapsed(issues):
    """Issues that differ only in consecutive provision numbers, as one: '§ 1–3: no vote adopted its text'."""
    runs = []  # [template, first, last]
    for issue in issues:
        m = NUMBERED.search(issue)
        if not m:
            runs.append([issue, None, None])
            continue
        template, n = issue[: m.start(1)] + "\0" + issue[m.end(1) :], int(m[1])
        if runs and runs[-1][0] == template and runs[-1][2] == n - 1:
            runs[-1][2] = n
        else:
            runs.append([template, n, n])
    return [t if a is None else t.replace("\0", str(a) if a == b else f"{a}–{b}") for t, a, b in runs]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--since",
        default=gazette.FIRST,
        help="first Gazette publication date, YYYY-MM-DD",
    )
    parser.add_argument("--until", default=date.today().isoformat(), help="last Gazette publication date, YYYY-MM-DD")
    args = parser.parse_args()
    since = max(args.since, gazette.FIRST)
    ran = run(gazette.acts(since, args.until))
    entries = merged(ran, since, args.until)
    dump(ACTS, {"acts": entries})
    prune(entries)
    report(entries, ran)


if __name__ == "__main__":
    main()
