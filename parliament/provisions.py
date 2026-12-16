"""Which votes adopted each provision of an enacted act.

Votes name provisions by the committee's numbers. The Gazette numbers what was adopted,
so a provision the plenary voted down moves the ones after it up, and one it added moves them down.
Where the wording shows which committee provision each published one is, that decides; else the numbers do.
Votes after a veto name provisions by the numbers of the law as adopted.
"""

import re
from dataclasses import dataclass, field

TITLE = re.compile(r"\b(?:наименование|заглавие)", re.IGNORECASE)
UNNUMBERED = re.compile(
    r"параграф\s*(?:\.{2,}|…)", re.IGNORECASE
)  # a proposal for a new paragraph
REVOTE = re.compile(r"\s*[-–]?\s*прегласуване\s*$", re.IGNORECASE)
COMMITTEE_DROPS = re.compile(
    r"Комисията\s+предлага\s+да\s+бъде\s+отхвърлен"
)  # never had a final number
DROPS = re.compile(r"отпадане|да\s+отпадне|да\s+бъде\s+отхвърлен", re.IGNORECASE)


@dataclass
class Placement:
    """Where provisions went in the Gazette, by wording: the committee's (by its number) and the plenary's own."""

    placed: dict = field(default_factory=dict)  # committee label -> Gazette label
    moved: dict = field(default_factory=dict)  # bill label -> committee label
    created: set = field(default_factory=set)  # committee labels of new provisions
    floor: dict = field(default_factory=dict)  # vote id -> Gazette labels it added

    def number(self, entry, down):
        """The Gazette's number for a provision a vote names."""
        p = entry["plenary"]
        return (
            self.placed[p]
            if p in self.placed and self.by_committee(entry)
            else published(p, down)
        )

    def by_committee(self, entry):
        """The vote names the provision by the committee's number, not one the chair gave it on the floor.
        A proposal adding a provision of its own is placed by its wording, before this is asked."""
        b, p = entry["bill"], entry["plenary"]
        return self.moved.get(b) == p if b else p in self.created


def plenary_numbers(vote):
    return [p["plenary"] for p in vote["scope"].get("provisions", [])]


def deciding(votes):
    """Adopted second-reading and after-veto votes on text; a revote, adopted or not, replaces the votes it repeats:
    on the same provisions, under the same topic (a paragraph may be voted in parts)."""
    out = []
    for v in votes:
        if v["reading"] in ("second", "after_veto") and v["kind"] == "text":
            if v["revote"]:
                out = [d for d in out if (plenary_numbers(d), stem(d)) != (plenary_numbers(v), stem(v))]
            if v["result"] == "adopted":
                out.append(v)
    return out


def voted_down(votes, decided):
    """Provisions the plenary rejected, or dropped on a proposal, and no vote adopted."""
    adopted = {p for v in decided if v["reading"] == "second" for p in plenary_numbers(v)}
    return {
        p
        for v in votes
        if v["reading"] == "second" and drops(v)
        for p in plenary_numbers(v)
        if p and p not in adopted
    }


def drops(vote):
    if vote["kind"] == "text":
        return vote["result"] == "rejected" and not COMMITTEE_DROPS.search(
            vote.get("motion") or ""
        )
    return vote["result"] == "adopted" and bool(
        DROPS.search(f"{vote.get('topic') or ''} {vote.get('motion') or ''}")
    )


def published(label, down):
    """The Gazette's number for the committee's `label`: None if voted down."""
    if label is None or label in down:
        return None
    if not (key := numbered(label)):
        return label
    unit, n = key
    before = [d for d in map(numbered, down) if d and d[0] == unit and d[1] < n]
    return f"{unit} {n - len(before)}"


def numbered(label):
    """(unit, number) of a label with a plain number, else None."""
    unit, n = label.rsplit(" ", 1)
    return (unit, int(n)) if n.isdigit() else None


def orphan_revotes(votes):
    """Revotes with no earlier vote of the same kind on the same provisions or topic: their provisions were misread."""
    for i, v in enumerate(votes):
        if (
            v["revote"]
            and v["reading"] == "second"
            and not any(
                e["kind"] == v["kind"]
                and (plenary_numbers(e) == plenary_numbers(v) or stem(e) == stem(v) != "")
                for e in votes[:i]
            )
        ):
            yield f"{v['id']}: no earlier vote matches this revote"


def stem(vote):
    """The topic without the revote's suffix."""
    return REVOTE.sub("", vote.get("topic") or "")


def floor_additions(votes):
    for v in votes:
        if adopted_proposal(v) and UNNUMBERED.search(v.get("topic") or ""):
            yield (
                v["id"],
                f"{v['id']}: the plenary adopted a new paragraph the report does not number",
            )


def gazette_numbers(vote, down, placement):
    """The Gazette's numbers for the provisions the vote names, or added on the floor."""
    if vote["reading"] == "after_veto":
        return plenary_numbers(vote)
    if vote["id"] in placement.floor:
        return placement.floor[vote["id"]]
    return [placement.number(e, down) for e in vote["scope"].get("provisions", [])]


def unnamed_text(vote):
    """A sole article may be put to a vote without a number. Its title is voted on separately."""
    return (
        vote["reading"] == "second" and vote["kind"] == "text"
        and not TITLE.search(f"{vote.get('topic', '')} {vote.get('motion', '')}")
    )


def by_provision(provisions, votes, decided, placement):
    """Group votes by Gazette number and check that every adopted text exists in the act."""
    down = voted_down(votes, decided)
    grouped = {p: [] for p in provisions}
    issues = []
    for vote in votes:
        numbers = gazette_numbers(vote, down, placement)
        if not numbers and len(provisions) == 1 and unnamed_text(vote):
            numbers = provisions
        for p in dict.fromkeys(numbers):
            if p in grouped:
                grouped[p].append(vote)
        if vote in decided and vote["id"] not in placement.floor:
            for named, published_as in zip(plenary_numbers(vote), numbers):
                if named is None:
                    issues.append(f"{vote['id']}: adopted a bill paragraph the report drops")
                elif published_as not in grouped:
                    issues.append(f"{vote['id']}: adopted {published_as}, which the act does not have")
    return grouped, issues


def link(provisions, votes, placement=None):
    """([{provision, votes, related}], []) when every provision has a vote that adopted it, else (None, [issues])."""
    if provisions is None:
        return None, ["no Gazette text to check against"]
    if not provisions:
        return None, ["no provisions found in the Gazette text"]
    placement = placement or Placement()
    decided = deciding(votes)
    grouped, strays = by_provision(provisions, votes, decided, placement)
    out = [entry(p, grouped[p], decided) for p in provisions]
    issues = [f"{p['provision']}: no vote adopted its text" for p in out if not p["votes"]]
    issues += strays + list(orphan_revotes(votes))
    issues += [i for v, i in floor_additions(votes) if v not in placement.floor]
    issues += list(contested(votes, placement))
    return (None if issues else out), issues


def contested(votes, placement):
    """Provisions whose wording matches floor votes on different things, not a vote and its revote."""
    by_id = {v["id"]: v for v in votes}
    claims = {}
    for v, labels in placement.floor.items():
        for p in labels:
            claims.setdefault(p, set()).add(stem(by_id[v]))
    for p, stems in claims.items():
        if len(stems) > 1:
            yield f"{p}: its wording matches several votes that added provisions on the floor"


def entry(provision, on, decided):
    """The votes that adopted the provision: its text votes, else the proposals the plenary adopted on it."""
    chosen = [v for v in on if v in decided] or [v for v in on if adopted_proposal(v)]
    return {
        "provision": provision,
        "votes": [v["id"] for v in chosen],
        "related": [v["id"] for v in on if v not in chosen],
    }


def adopted_proposal(vote):
    return (
        vote["reading"] == "second"
        and vote["kind"] == "proposal"
        and vote["result"] == "adopted"
    )
