"""Translate bill numbers to plenary numbers, before the Gazette renumbers adopted texts.

Roll-call topics name paragraphs by the bill's numbers; new paragraphs by the committee's.
The committee's second-reading report says what became of each bill paragraph.
"""

import re

NUM = r"\d+[а-я]?"
PARAGRAPH = r"(?:параг[а-я]*|пар\.|§§?)"  # "парагараф" and other typos too
RANGE = re.compile(rf"({NUM})\s*(?:включително\s*)?(?:[-–—]+|до)\s*{PARAGRAPH}?\s*({NUM})")
KEY = rf"(?:{PARAGRAPH}|член[а-я]*|чл\.)"
SAME = rf"(?:{PARAGRAPH}|член[а-я]*)"  # repeated inside one list
UNIT = r"(§|чл\.)"
REJECTED = re.compile(
    rf"{UNIT}\s*({NUM}),?\s+(?:(?:и|но)\s+предлага\s+(?:той\s+)?)?да\s+бъде\s+отхвърлен"
)
PART_REJECTED = re.compile(r"не\s+подкрепя.*отхвърлен")  # a variant or point of the paragraph
STATEMENT = re.compile(r"Комисията(?:\s+\S{1,2})?\s+(?:не\s+)?(?:подкрепя|предлага)")  # "Комисията а подкрепя"
CREATED = re.compile(
    rf"създад(?:е|ат)\s+(?:нови?\s+)?(?:подразделение.*?\s+с\s+)?{UNIT}\s*({NUM}(?:\s*(?:[-–,]|и)\s*{NUM})*)"
)
SPLIT = re.compile(  # "§ 13 да се оформи в два нови параграфа 14 и 15", "§ 1 да бъде разделен на § 1 и нови § 2-5"
    rf"{UNIT}\s*({NUM})\s+да\s+(?:се\s+оформи|бъде\s+разделен)\s+(?:в|на)\s+(?:два\s+|три\s+)?(?:нови\s+)?(?:параграфа\s+)?"
    rf"((?:(?:нови?\s+)?(?:§§?\s*)?{NUM}(?:\s*[-–]\s*{NUM})?(?:\s*(?:,|и)\s*)?)+)"
)
KEPT = re.compile(
    rf"(?:за|на)\s*{UNIT}\s*({NUM})(?:[,.]?\s*който\s+става\s+(?:нов\s+)?(?:{UNIT}\s*)?({NUM}))?"
)
SOLE = rf"(параграф|член)\s+единствен(?:[,.]?\s*(?:който\s+)?става\s+(?:нов\s+)?({KEY})\s*({NUM}))?"
SOLE_KEPT = re.compile(rf"за\s+{SOLE}", re.IGNORECASE)
SOLE_REF = re.compile(SOLE, re.IGNORECASE)
SOLE_PRINTED = re.compile(r"^(Параграф|Член)\s+единствен\.", re.MULTILINE)  # the committee's text, numbered as before
KEPT_IN_A_NOTE = re.compile(
    rf"в\s+{UNIT}\s*({NUM})[,.]?\s*който\s+става\s+(?:нов\s+)?{UNIT}\s*({NUM})"
)
RETURNED = re.compile(r"връща\s+за\s+ново\s+обсъждане\s+(.*?)\s+Закона\b", re.DOTALL)
LISTED = re.compile(rf"({KEY})\s*({NUM}(?:\s*(?:[-–,]|и)\s*(?:{SAME}\s*)?{NUM})*)")
BECOMES = rf"\(\s*стават?\s+\S+\s*({NUM})\s*\)"
RANGE_OF_RENUMBERED = re.compile(
    rf"({PARAGRAPH})\s*({NUM})\s*{BECOMES}\s*(?:до|[-–—])\s*{PARAGRAPH}\s*({NUM})\s*{BECOMES}",
    re.IGNORECASE,
)
BILL_IN_PARENS = re.compile(rf"({PARAGRAPH})\s*\(\s*({NUM})\s*\)\s*({NUM})", re.IGNORECASE)  # "параграф (27) 32"
SPAN = re.compile(rf"{NUM}(?:\s*(?:[-–—]|до)\s*(?:{SAME}\s*)?{NUM})?")
CREATES = re.compile(
    rf"създаване(?:то)?\s+на\s+(?:нови?\s+)?({KEY})\s*(?:от\s+)?({NUM}(?:\s*(?:[-–—,]|и|до)\s*(?:{SAME}\s*)?{NUM}\b)*)",
    re.IGNORECASE,
)
RENAMED = re.compile(
    rf"({KEY})\s*({NUM}),?\s*който\s+(?:става\s+)?(?:нов\s+)?(?:{KEY}\s*)?({NUM})", re.IGNORECASE
)
MENTIONED = re.compile(
    rf"{PARAGRAPH}\s*(?:от\s+)?({NUM}(?:\s*(?:[-–—,]|и|до)\s*(?:{PARAGRAPH}\s*)?{NUM}\b)*)",
    re.IGNORECASE,
)
ARTICLE = re.compile(rf"чл\.\s*({NUM})")
AFTER_READING = re.compile(r"\bгласуване\b")  # not "прегласуване"
POINTS = re.compile(r"\s*[-–,]?\s*(?:т\.|ал\.)\s*\d+[а-я]?(?:\s*(?:и|,)\s*(?:т\.|ал\.)?\s*\d+[а-я]?)*")
VARIANT = re.compile(r"\s*[-–]?\s*Вариант\s+[^\s,()]+")
PARAGRAPH_KEY = re.compile(r"параграф|пар\.|§", re.IGNORECASE)
REF = re.compile(
    rf"({KEY})\s*(?:[-–]\s*)?({NUM}(?:\s*(?:[-–—,]|и|до)\s*(?:{SAME}\s*)?{NUM}\b)*)"
    rf"(?:[\s,]*\(\s*стават?\s+\S+\s*({NUM}(?:\s*(?:[-–—,]|и)\s*{NUM})*)\s*\))?"
    rf"(?:\s*[-–]?\s*(нови|нова|нов)\b)?",
    re.IGNORECASE,
)


def returned(veto):
    """Provisions the president returned, by the numbers of the law as adopted; [] for the whole law."""
    m = RETURNED.search(veto)
    return [f"{unit(k)} {n}" for k, ns in LISTED.findall(m[1]) for n in in_order(ns)] if m else []


def unit(key):
    return "чл." if key.lower().startswith(("член", "чл")) else "§"


def from_report(text):
    """Map bill numbers to committee numbers (None if dropped) and collect new committee numbers."""
    moved, created = {}, set()
    for line in statements(text):
        if m := REJECTED.search(line):
            moved[f"{m[1]} {m[2]}"] = None
        elif PART_REJECTED.search(line):
            continue
        elif m := SPLIT.search(line):
            first, *rest = sorted(expand(m[3]), key=number)
            moved[f"{m[1]} {m[2]}"] = f"{m[1]} {first}"
            created |= {f"{m[1]} {n}" for n in rest}
        elif m := CREATED.search(line):
            created |= {f"{m[1]} {n}" for n in expand(m[2])}
        elif m := KEPT.search(line):
            moved[f"{m[1]} {m[2]}"] = f"{m[3] or m[1]} {m[4] or m[2]}"
        elif m := KEPT_IN_A_NOTE.search(line):
            moved[f"{m[1]} {m[2]}"] = f"{m[3]} {m[4]}"
        elif m := SOLE_KEPT.search(line):
            label, becomes = sole(m)
            moved[label] = becomes or label
    for m in SOLE_PRINTED.finditer(text):
        moved.setdefault(f"{m[1].lower()} единствен", f"{m[1].lower()} единствен")
    return moved, created


def statements(text):
    """The committee's statements, each on its own line or in its own table cell.

    A final report may keep a draft's "подкрепя/не подкрепя"; its numbering still holds.
    """
    for cell in re.split(r"[\n\t]", text):
        cell = cell.strip()
        if STATEMENT.match(cell):
            yield cell


def refs(topic, motion=""):
    """[(paragraph, named as new, number it becomes)] in a second-reading roll-call topic, read with the chair's motion."""
    created = {f"{unit(k)} {n}" for k, c in CREATES.findall(motion) for n in in_order(c)}
    renamed = in_spoken_order(RENAMED.findall(motion))
    renamed |= {label: b for label, b in map(sole, SOLE_REF.finditer(motion)) if b}
    found = with_created(through_renaming(topic_refs(topic), renamed, created), created)
    return named_by_chair(list(dict.fromkeys(found)), motion)


def in_spoken_order(renames):
    """{paragraph: number it becomes} from the chair's renumbering; a number lower than the one said before it is a slip."""
    out, last = {}, {}
    for key, a, b in renames:
        u = unit(key)
        if number(b) > last.get(u, 0):
            out[f"{u} {a}"], last[u] = f"{u} {b}", number(b)
    return out


def sole(m):
    """("параграф единствен", number it becomes or None) of a SOLE match."""
    return f"{m[1].lower()} единствен", m[2] and f"{unit(m[2])} {m[3]}"


def topic_refs(topic):
    """[(paragraph, named as new, number it becomes)] as the topic says."""
    named = POINTS.sub("", VARIANT.sub("", AFTER_READING.split(topic)[-1]))
    named = RANGE_OF_RENUMBERED.sub(r"\1 \2 - \4 (става параграф \3 - \5)", named)
    named = BILL_IN_PARENS.sub(r"\1 \2 (става параграф \3)", named)
    out = [(label, False, b) for label, b in map(sole, SOLE_REF.finditer(named))]
    named = SOLE_REF.sub(" ", named)
    for m in REF.finditer(named):
        if unit(m[1]) == "чл." and PARAGRAPH_KEY.search(named, 0, m.start()):
            continue  # an article the paragraph amends
        u, numbers = unit(m[1]), re.findall(NUM, m[2])
        listed = in_order(m[2])
        new = set(listed) if m[4] == "нови" else {numbers[-1]} if m[4] else set()
        becomes = in_order(m[3]) if m[3] else []
        becomes = becomes if len(becomes) == len(listed) else [None] * len(listed)
        out += [(f"{u} {n}", n in new, b and f"{u} {b}") for n, b in zip(listed, becomes)]
    return out


def through_renaming(found, renamed, created):
    """The chair says what a paragraph becomes when the topic does not.

    A paragraph the chair renames is the bill's even if the topic calls it new; it is new too if the chair creates its number.

    A topic naming more of the numbers paragraphs become than of the paragraphs is written in final numbers.
    """
    sources = {b: a for a, b in renamed.items()}
    labels = {r[0] for r in found}
    if len(labels & sources.keys()) > len(labels & renamed.keys()):
        return [(sources[l], False, l) if l in sources else (l, new, b) for l, new, b in found]
    out = []
    for l, new, b in found:
        if new and l in renamed:
            out += [(l, True, None)] * (l in created) + [(l, False, renamed[l])]
        else:
            out.append((l, new, b or (None if new else renamed.get(l))))
    return out


def with_created(found, created):
    """Paragraphs the chair creates are new: the ones the topic names, and the ones inside its span."""
    found = [(l, new or (not b and l in created), b) for l, new, b in found]
    inside = [c for c in sorted(created, key=number) if within_span(c, found)]
    return found + [(c, True, None) for c in inside if (c, True, None) not in found]


def within_span(label, found):
    """The label lies between the first and last refs of its unit."""
    u = label.split()[0]
    numbers = [number(x) for r in found for x in (r[0], r[2]) if x and x.split()[0] == u]
    return bool(numbers) and min(numbers) <= number(label) <= max(numbers)


def named_by_chair(found, motion):
    """The chair's motion corrects a topic written before the vote."""
    return with_named_articles(within_named_span(found, motion), motion)


def within_named_span(found, motion):
    """Drop paragraphs past the ones the chair names: the chair split them off into another vote."""
    named = [number(n) for m in MENTIONED.finditer(motion) for n in in_order(m[1])]
    if not named:
        return found
    kept = [
        r
        for r in found
        if not r[0].startswith("§")
        or any(min(named) <= number(x) <= max(named) for x in (r[0], r[2]) if x)
    ]
    return kept or found


def with_named_articles(found, motion):
    """Add articles the chair names between the topic's first and last: the topic left them out."""
    articles = [r for r in found if r[0].startswith("чл.")]
    if not articles:
        return found
    span = range(min(number(r[0]) for r in articles), max(number(r[0]) for r in articles) + 1)
    have = {r[0] for r in found}
    added = [(f"чл. {n}", False, None) for n in dict.fromkeys(ARTICLE.findall(motion)) if number(n) in span and f"чл. {n}" not in have]
    paragraphs = [r for r in found if not r[0].startswith("чл.")]
    return sorted(articles + added, key=lambda r: number(r[0])) + paragraphs


def number(label):
    return int(re.search(r"\d+", label)[0])


def expand(cluster):
    """Expand numeric ranges, keeping just the endpoints for implausibly large ranges."""
    out = set()
    for m in RANGE.finditer(cluster):
        a, b = number(m[1]), number(m[2])
        if 0 < b - a < 400:
            out.update(str(n) for n in range(a, b + 1))
        else:
            out.update(m.groups())
    return out | set(re.findall(NUM, RANGE.sub(" ", cluster)))


def in_order(cluster):
    """'13, параграф 11' -> ['13', '11']; '9 - 12' -> ['9', '10', '11', '12']."""
    out = []
    for m in SPAN.finditer(cluster):
        span = re.sub(SAME, " ", m[0], flags=re.IGNORECASE)
        out += sorted(expand(span), key=lambda n: (int(re.match(r"\d+", n)[0]), n))
    return out


def past_the_bill(paragraphs, moved, created):
    """A number beyond the end of the bill can repeat a paragraph under its new number."""
    last = max((number(k) for k in moved if k.startswith("§")), default=0)
    targets = {b for _, _, b in paragraphs if b} | {moved.get(r[0]) for r in paragraphs}
    return {t for t in targets - {None} if t.startswith("§") and number(t) > last and t not in created}


def translate(paragraphs, moved, created):
    """Use the number stated at the vote, else the report's, else the original label."""
    out, issues = [], []
    repeated = past_the_bill(paragraphs, moved, created) if moved else set()
    for label, new, becomes in paragraphs:
        if label in repeated:
            continue  # the topic named a renumbered paragraph again by its final number
        if not (moved or created):
            out.append({"bill": None if new else label, "plenary": becomes or label})
        elif new or (label not in moved and label in created):
            out.append({"bill": None, "plenary": label})
        elif label not in moved:
            out.append({"bill": label, "plenary": None})
            issues.append(f"bill {label} is not in the report")
        else:
            out.append({"bill": label, "plenary": becomes or moved[label]})
    return out, issues
