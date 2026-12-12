"""The plenary votes behind every act Parliament published in the State Gazette.

Act -> bill (bill_index) -> its plenary sittings (bills.plenary) -> the votes on it there (bill_votes).
Writes votes/<id>.json once per vote and votes/acts.json, keeping acts outside this run's period.
"""

import argparse
import json
from collections import Counter

from parliament import bill_index, bill_votes, bills, fetch, gazette, naming, transcript
from parliament.jsonfile import dump

OUT = fetch.REPO / "votes"
ACTS = OUT / "acts.json"


def scope(reading, vote):
    if reading == "first":
        return {"kind": "bill"}
    return {
        "kind": "provisions",
        "provisions": bill_votes.by_number(bill_votes.covered(vote)),
    }


def on_day(item):
    return transcript.day(fetch.sten(item[0]))


def votes_on(bill, title):
    """Vote records on the bill and the bills merged into it, procedure and competing bills left out."""
    family = bills.bill_family(bill["L_Act_id"])
    pattern = naming.any_of([title] + [b["L_ActL_title"] for b in family])
    out = []
    for sten_id, reading in sorted(bills.plenary(bill["L_Act_id"]).items(), key=on_day):
        sten = fetch.sten(sten_id)
        for vote, reading_ in bill_votes.sitting_votes(sten_id, reading, pattern):
            if bill_votes.procedural(vote) or (
                reading_ == "first" and bill_votes.foreign(vote, family)
            ):
                continue
            out.append(
                bill_votes.vote_record(
                    sten,
                    int(bill["A_ns_folder"]),
                    reading_,
                    vote,
                    bill_votes.bill_ref(bill),
                    scope(reading_, vote),
                )
            )
    return out


def bill_entry(bill):
    family = bills.bill_family(bill["L_Act_id"])
    return {
        **bill_votes.bill_ref(bill),
        "title": bill["L_ActL_title"],
        "assembly": int(bill["A_ns_folder"]),
        "merged": [bill_votes.bill_ref(b) for b in family[1:]],
    }


def act_entry(act, found, votes):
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
        "votes": [v["id"] for v in votes],
    }


def key(entry):
    g = entry["gazette"]
    return (g["published_on"], g["year"], g["issue"], g["material_id"])


def run(acts):
    """[act entry] for each act, writing its votes as it goes."""
    out = []
    for act in acts:
        found = bill_index.bills(act)
        votes = votes_on(found[0], act["title"]) if len(found) == 1 else []
        for v in votes:
            dump(OUT / f"{v['id']}.json", v)
        out.append(act_entry(act, found, votes))
        print(
            f"{act['issue']}/{act['year']} {act['material_id']}: {len(found)} bill(s), {len(votes)} votes  {act['title'][:70]}"
        )
    return out


def merged(entries):
    """This run's entries over the stored ones, oldest first."""
    stored = json.loads(ACTS.read_text())["acts"] if ACTS.exists() else []
    by_key = {key(e): e for e in stored} | {key(e): e for e in entries}
    return [by_key[k] for k in sorted(by_key)]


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
    unmatched = [e for e in ran if not e["bill"]]
    print(
        f"\n{len(ran)} acts, {len(ran) - len(unmatched)} with a bill, {sum(len(e['votes']) for e in ran)} votes, {fetch.requests} requests"
    )
    for e in unmatched:
        print(
            "no bill:" if not e["candidates"] else f"{len(e['candidates'])} bills:",
            f"{e['gazette']['issue']}/{e['gazette']['year']}",
            e["title"],
        )
    for v, n in sorted(shared.items()):
        print(f"vote {v} is claimed by {n} acts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--since",
        default=gazette.FIRST,
        help="first Gazette publication date, YYYY-MM-DD",
    )
    since = max(parser.parse_args().since, gazette.FIRST)
    ran = run(gazette.acts(since))
    entries = merged(ran)
    dump(ACTS, {"acts": entries})
    prune(entries)
    report(entries, ran)


if __name__ == "__main__":
    main()
