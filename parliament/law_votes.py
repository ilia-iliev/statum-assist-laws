"""Each change an act made to a law's text, with the votes that adopted it: the data of a concept page.

An act changes its own law and the laws its paragraphs name ("В Закона за ... (обн., ДВ ...) в чл. 5 ...").
The act's paragraphs name the article or annex they change ("В чл. 38 ..."). The law's consolidated text notes every
line an act changed with its Gazette issue, so a change is the issue's when it adds the issue's note. A changed
article goes to the paragraphs of the issue's acts that name it, and on to the votes linked to them in
votes/acts.json. An act's own closing paragraphs are copied into the law under their own numbers.
"""

import difflib
import json
import re
from collections import defaultdict
from functools import cache
from itertools import pairwise

from parliament import gazette, naming
from parliament.act_votes import ACTS, OUT
from parliament.bill_index import LATIN
from parliament.fetch import REPO

PAGE = REPO / "preview" / "law-votes.html"
TEMPLATE = REPO / "parliament" / "law_votes.html"
HEADING = re.compile(r"^## (Член|§) (\d+[а-я]*)\.")
SECTION = re.compile(
    r"^(?:## (?!Член |§ )|\**(?:Преходни|Заключителн|Допълнителн)\w*\s.*разпоредб)"
)
PROMULGATED = re.compile(
    r"^\(обн\. - ДВ"
)  # under the title of an act's closing paragraphs copied into the law
ANNEX = re.compile(
    r"приложени\w*(?:\s*№\s*(\d+[а-я]*)|\s+([IVX]+)\b)?(?:\s+към\s+чл\.\s*(\d+[а-я]*))?", re.IGNORECASE
)  # "Приложение № 3 към чл. 156, т. 3", "приложението към чл. 9", "Приложение II"
LEAD = re.compile(r"^[^„]*")  # what a paragraph of the act changes, before its new text
WORDS = re.compile(
    r"„[^„“\n]*“"
)  # „а“, „ал. 5“, a chapter's name: words it names or puts in on its first line, not its new text
CHANGES = re.compile(
    r"(?:В\s|Създава|Член|Чл\.|§|(?:Параграф|Приложени)\w*\s[^„]*?\sсе\s(?:изменя|отменя|създава))", re.IGNORECASE
)  # not "(1) Параграф 5 влиза в сила ...", "Параграф 12 влиза в сила ..."
OTHER_LAW = re.compile(
    r"\((?:обн\.,\s*)?ДВ,\s*бр\."
)  # "В Закона за ... (обн., ДВ ...)", "(ДВ, бр. 39 от 2024 г.)": the act changes another law
NOTE = re.compile(r"\s*\([^()]*ДВ, бр\.[^()]*\)")  # "(Изм. - ДВ, бр. 60 от 2026 г.)"
POINT = re.compile(r"^\s*\d+\.\s+(.*)")
LETTER = re.compile(r"^\s*[а-я]{1,2}\)\s+(.*)")
OPENS = ("„", ",,")  # new text the act puts in, on lines of its own
CLOSES = re.compile(r"“\W*$")
EVERYWHERE = re.compile(r"навсякъде|в останалите текстове", re.IGNORECASE)
REF = re.compile(
    r"(чл\.|член|членове|§|параграф|параграфи)\s*(\d+[а-я]*)((?:\s*(?:[-–,]|и)\s*\d+[а-я]*)*)",
    re.IGNORECASE,
)
LETTERS = "абвгдежзийклмнопрстуфхцчшщъьюя"
VOTE = (
    "id",
    "sitting_id",
    "event_number",
    "voted_at",
    "topic",
    "result",
    "totals",
    "groups",
    "sources",
)


def build():
    """Every law an act linked to votes changed."""
    return [found for code in sorted(amending_acts()) if (found := law(code))["changes"]]


def law(code):
    """The changes to the law by the acts linked to votes, act by act."""
    found = law_changes(code)
    made = [p for c in found for p in c["provisions"]]
    acts = {a["gazette"]["material_id"]: a for a in linked_acts() if a["gazette"]["material_id"] in {p["act"] for p in made}}
    return {
        "code": code,
        "title": law_index(code)["law_title"],
        "acts": {m: {k: a[k] for k in ("title", "adopted_on", "gazette", "bill")} for m, a in acts.items()},
        "changes": found,
        "texts": {f"{p['act']} {p['provision']}": gazette_texts(acts[p["act"]])[p["provision"]] for p in made},
        "votes": {v: vote(v) for p in made for v in p["votes"]},
    }


@cache
def amending_acts():
    """{law: [the acts linked to votes that changed it, one per Gazette issue]}"""
    found = defaultdict(dict)
    for a in linked_acts():
        for code in amended(a):
            found[code].setdefault(issue(a), a)
    return {code: list(acts.values()) for code, acts in found.items()}


def amended(act):
    """The laws the act changes: its own, and those its paragraphs name. The Gazette's own list of the laws an act
    changes misses many, its own law among them."""
    texts = gazette_texts(act).values()
    return [
        code
        for code, title in law_titles().items()
        if owns(act["title"], title) or any(changing(title).match(t) for t in texts)
    ]


@cache
def law_titles():
    return {p.parent.name: json.loads(p.read_text())["law_title"] for p in sorted(REPO.glob("laws/*/index.json"))}


@cache
def linked_acts():
    """The acts whose paragraphs are linked to votes."""
    return [a for a in json.loads(ACTS.read_text())["acts"] if a["provisions"]]


def law_index(code):
    return json.loads((REPO / "laws" / code / "index.json").read_text())


@cache
def law_changes(code):
    """The changes the acts linked to votes made to the law, each with the paragraphs that made it. Acts of several
    Gazette issues may come into force in one version of the law: a change goes to the issues it notes."""
    index, issues = law_index(code), amending_acts().get(code, [])
    stepped = {issue(a): steps(code, a) for a in issues}
    out = []
    for before, after in pairwise(index["history"]):
        here = [a for a in issues if (before, after) in stepped[issue(a)]]
        acts = [x for a in here for x in issue_acts(a)]
        for c in changes(text(code, before), text(code, after)) if here else []:
            c = link(c, acts, index["law_title"]) | {"in_force": after["date"]}
            if reworded(c) and (makers := {issue(a) for a in here if made_in(c, a)}):
                out.append(narrowed(c, makers, index["law_title"]))
    return out


def narrowed(change, makers, law):
    """The change with the paragraphs of the issues that made it. One noting no act, of several issues in force on
    its day, goes to the paragraphs that say most of it."""
    found = [p for p in change["provisions"] if issue(maker(p)) in makers]
    if len(makers) > 1 and not noted(change):
        best = max(evidence(change, p, law) for p in found)
        found = [p for p in found if evidence(change, p, law) == best]
    return change | {"provisions": found}


def evidence(change, provision, law):
    """(swaps, share): the paragraph changes the change's words everywhere; the share of the words the change puts
    in that the paragraph says."""
    act = maker(provision)
    text = gazette_texts(act)[provision["provision"]]
    return swaps(change, scope(text, law, owns(act["title"], law))[1]), share(change, text)


def share(change, text):
    """The share of the words the change puts in that the paragraph says, three words at a time with their
    neighbours."""
    old, new, said = words(change["removed"]), words(change["added"]), words([text])
    ops = difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
    put = {j for op, _, _, j1, j2 in ops if op in ("insert", "replace") for j in range(j1, j2)}
    grams = {tuple(said[i : i + 3]) for i in range(len(said) - 2)}
    hit = {j for i in range(len(new) - 2) if tuple(new[i : i + 3]) in grams for j in range(i, i + 3)}
    return len(put & hit) / len(put) if put else 0


def words(lines):
    return re.findall(r"\w+", NOTE.sub("", " ".join(lines)).lower())


def maker(provision):
    return next(a for a in linked_acts() if a["gazette"]["material_id"] == provision["act"])


def issue_acts(act):
    """The acts with linked votes published in the act's Gazette issue."""
    return [a for a in linked_acts() if issue(a) == issue(act)]


def issue(act):
    return act["gazette"]["year"], act["gazette"]["issue"]


def made_in(change, act):
    """The act's issue made the change: it is among the issue's closing paragraphs; or it notes the issue more often
    than before (a later act rewriting a line keeps the line's old notes); or it notes no act anew, as the law's
    text sometimes does, and a paragraph of the issue names it."""
    tag = issue_tag(act)
    if change["section"]["act"]:
        return tag in change["section"]["act"]
    return grown(change, tag) > 0 or (
        not noted(change) and any(issue(maker(p)) == issue(act) for p in change["provisions"])
    )


def noted(change):
    """The change notes an act anew."""
    return grown(change, "ДВ, бр.") > 0


def reworded(change):
    """The change alters words, not only the notes on what changed them."""
    return [NOTE.sub("", t) for t in change["removed"]] != [NOTE.sub("", t) for t in change["added"]]


def grown(change, text):
    """How many more times the change's new lines hold the text than its old ones."""
    return sum(t.count(text) for t in change["added"]) - sum(t.count(text) for t in change["removed"])


def steps(code, act):
    """[(before, after)]: the versions the act's changes came into force in, its Gazette tag growing in each.
    The index may file the act under another version."""
    tag = issue_tag(act)
    tagged = [("\n".join(text(code, h)).count(tag), h) for h in law_index(code)["history"]]
    return [(a, b) for (m, a), (n, b) in pairwise(tagged) if n > m]


def issue_tag(act):
    return f"бр. {act['gazette']['issue']} от {act['gazette']['year']} г."


def text(code, entry):
    """The version's non-blank lines."""
    return [
        t
        for t in (REPO / "laws" / code / entry["path"]).read_text().splitlines()
        if t.strip()
    ]


def gazette_texts(act):
    return issue_texts(act["gazette"]["published_on"])[act["gazette"]["material_id"]]


@cache
def issue_texts(published_on):
    return {a["material_id"]: a["texts"] for a in gazette.acts(published_on, published_on)}


def changes(before, after):
    """[{section, heading, removed, added}]: the lines that differ, grouped by the article of the new text
    they fall in. A line the diff only moved is left out."""
    at, kept, out = places(after), set(before) & set(after), []
    matcher = difflib.SequenceMatcher(None, before, after, autojunk=False)
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        where = (
            at[j1] if j2 > j1 else at[max(j1 - 1, 0)]
        )  # a deletion goes with the article it left
        lines = [("removed", t, where) for t in before[i1:i2]] + [
            ("added", t, at[j]) for j, t in zip(range(j1, j2), after[j1:j2])
        ]
        for kind, t, (section, heading) in lines:
            if op == "equal" or t in kept:
                continue
            if not out or (out[-1]["section"], out[-1]["heading"]) != (
                section,
                heading,
            ):
                out.append(
                    {"section": section, "heading": heading, "removed": [], "added": []}
                )
            out[-1][kind].append(t)
    return out


def places(lines):
    """[[section, heading]] of each line of the law's text. A section title goes with the article after it;
    an act's closing paragraphs name it on the line after their title. An annex, after the law's last paragraph,
    is headed by its title."""
    out, section, heading = [], {"name": "", "act": ""}, None
    for t in lines:
        if ANNEX.match(t.lstrip("*")):
            section, heading = {"name": "Приложения", "act": ""}, NOTE.sub("", t).strip("* ")
        elif SECTION.match(t):
            section, heading = {"name": t.strip("#* "), "act": ""}, None
        elif PROMULGATED.match(t) and heading is None:
            section["act"] = t
        elif m := HEADING.match(t):
            heading = f"{m[1]} {m[2]}"
        out.append([section, heading])
    after = None
    for place in reversed(out):
        place[1] = place[1] or after
        after = place[1]
    return out


def link(change, acts, law):
    """The change with the paragraphs of the acts that made it."""
    return change | {"provisions": [provision(a, p) for a in acts for p in made_by(change, a, law)]}


def made_by(change, act, law):
    """The act's paragraphs that made the change to the law."""
    label, texts = target(change["heading"]), gazette_texts(act)
    if issue_tag(act) in change["section"]["act"]:  # closing paragraphs, under their numbers
        return [label] if label in texts and names(change["section"]["name"], act["title"]) else []
    own = owns(act["title"], law)
    return [p for p, t in texts.items() if label in (found := scope(t, law, own))[0] or swaps(change, found[1])]



def swaps(change, words):
    """The change puts in or takes out one of the words: as written, or at a sentence's start."""
    old, new = ("\n".join(change[k]) for k in ("removed", "added"))
    return any(
        old.count(w) != new.count(w) or old.lower().count(w.lower()) != new.lower().count(w.lower()) for w in words
    )


def provision(act, label):
    votes = {p["provision"]: p["votes"] for p in act["provisions"]}
    return {"provision": label, "act": act["gazette"]["material_id"], "votes": votes.get(label, [])}


def names(text, title):
    """The text names the law or act titled so, inflected: "Изборния кодекс" for "Изборен кодекс"."""
    return bool(re.search(name(title), text, re.IGNORECASE))


def owns(act_title, law):
    """The act is the law, or changes it by its title: "Закон за изменение на Изборния кодекс". Not a law whose
    title ends the act's: "... до приемането на ... закона за бюджета на НЗОК за 2026 г."."""
    return bool(re.search(rf"(?:^|\sна\s+){name(law)}\W*$", act_title, re.IGNORECASE))


@cache
def changing(law):
    """A paragraph changing the law, the law named first: "В Закона за ... (обн., ДВ ...) се ...": the rest."""
    return re.compile(rf"\s*В(?:ъв)?\s+{name(law)}\s*\([^)]*\)[\s,]*(?:се\s+)?(.*)", re.DOTALL | re.IGNORECASE)


def name(title):
    """A pattern for the title inflected, with any preposition: the Gazette writes "Кодекса на застраховането" for
    the "Кодекс за застраховането". A note on a renamed law's title is left out."""
    words = re.findall(r"\w+", re.sub(r"\s*\(.*\)\s*$", "", title))
    return r"\W+".join(r"\w{1,2}" if len(w) <= 2 else naming.stem(w) for w in words)


def scope(text, law, own):
    """({article}, {words}): what a paragraph of an act changes in the law, the articles it names or the words it
    changes everywhere, by its lead and its numbered points. A paragraph changing another law names it first."""
    if m := changing(law).match(text):
        text = m[1]
    elif not own or OTHER_LAW.search(lead(text)):
        return set(), set()
    found = parts(text)
    return set().union(*map(targets, found)), set().union(*map(everywhere, found))


def parts(text):
    """The paragraph and its points' first lines; a point naming no article, as "В допълнителните разпоредби:",
    by its lettered points."""
    out = [text]
    for first, rest in points(text, POINT):
        out.append(first)
        if not targets(first):
            out += [f for f, _ in points(rest, LETTER)]
    return out


def points(text, mark):
    """[(first line, the text after it)] of the points the mark opens, outside the new text a paragraph quotes: from
    a line opening with „ to one closing with “. Quotes within a line are left uncounted: the Gazette leaves some open."""
    out, quoted = [], False
    for line in text.splitlines():
        if not quoted and (m := mark.match(line)):
            out.append((m[1], ""))
        elif out:
            out[-1] = (out[-1][0], f"{out[-1][1]}\n{line}")
        quoted = quoting(line.strip(), quoted)
    return out


def quoting(line, quoted):
    """Whether new text is still quoted after the line. A line opening it closes it only when its quotes balance:
    „Глава пета „а“ opens a chapter."""
    if quoted:
        return not CLOSES.search(line)
    return line.startswith(OPENS) and not (CLOSES.search(line) and line.count("„") <= line.count("“"))


def everywhere(text):
    """The words a paragraph changes everywhere in the law: „министъра на ...“."""
    first = text.strip().split("\n", 1)[0]
    if OTHER_LAW.search(first) or not EVERYWHERE.search(first):
        return set()
    return set(re.findall(r"„([^„“\n]+)“", first))


def target(heading):
    """The law's label for its article, paragraph or annex: "чл. 38", "§ 5", "приложение № 3"."""
    if not heading:
        return None
    if m := ANNEX.match(heading):
        return annex(m)
    unit, n = heading.split(" ")
    return f"{'чл.' if unit == 'Член' else '§'} {n}"


def targets(text):
    """The law's articles, paragraphs or annexes a paragraph of the act changes: "В чл. 38", "Създават се
    чл. 6а – 6г", "В приложението към чл. 9" (an annex, not the article)."""
    said = lead(text)
    if OTHER_LAW.search(said) or not CHANGES.match(said):
        return set()
    return {annex(m) for m in ANNEX.finditer(said)} | {
        f"{'§' if m[1][0] in '§пП' else 'чл.'} {n}"
        for m in REF.finditer(ANNEX.sub("", said))
        for n in numbers(m[2], m[3])
    }


def annex(m):
    """An annex's label: by its number, or else by the article it goes with."""
    number, roman, article = m.groups()
    return ("приложение" + (f" № {number or roman}" if number or roman else f" към чл. {article}" if article else "")).lower()


def lead(text):
    """What a paragraph says it changes, before its new text; "чл. 35a" typed with a Latin "a" read in Cyrillic."""
    return LEAD.match(WORDS.sub("", text.strip()))[0].translate(LATIN)


def numbers(first, rest):
    """ "6а", " – 6г" -> 6а, 6б, 6в, 6г; "33", " и 34" -> 33, 34."""
    out = [first]
    for sep, n in re.findall(r"\s*([-–,]|и)\s*(\d+[а-я]*)", rest):
        out += spanned(out[-1], n) if sep in "-–" else [n]
    return out


def spanned(a, b):
    """The numbers after a up to b: 28е..28л, 127..130."""
    (na, la), (nb, lb) = (re.match(r"(\d+)([а-я]*)", x).groups() for x in (a, b))
    if na == nb and la and lb:
        return [na + c for c in LETTERS[LETTERS.index(la) + 1 : LETTERS.index(lb) + 1]]
    return [str(n) for n in range(int(na) + 1, int(nb) + 1)] if not (la or lb) else [b]


def vote(vote_id):
    v = json.loads((OUT / f"{vote_id}.json").read_text())
    return {k: v.get(k) for k in VOTE}


def run():
    PAGE.parent.mkdir(exist_ok=True)
    PAGE.write_text(
        TEMPLATE.read_text().replace(
            "/*DATA*/null", json.dumps(build(), ensure_ascii=False)
        )
    )
    print(PAGE)


if __name__ == "__main__":
    run()
