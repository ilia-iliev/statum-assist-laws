"""A loose pattern for a law's name as it appears in vote topics and transcripts."""

import re

AMENDING = re.compile(
    r"^Закон за (?:изменение и допълнение|изменение|допълнение) на ", re.IGNORECASE
)
RATIFYING = re.compile(r"ратифициране\s+на\s+")
BUDGET = re.compile(r"бюджета\s+на\s+")  # roll calls may leave it out: 'Закон за държавното обществено осигуряване за 2024 г.'
NOT_CITED = r"(?<!от\s)"  # 'по чл. 101 от Конституцията' cites the law, it does not name the bill
WORDS = 3
TREATY_WORDS = (
    10  # treaties often open alike: "Споразумение между правителството на ..."
)


TYPO_LENGTH = 9  # stems this long may have one letter mistyped: 'Споразуманието'
ABBREVIATED = {"член": r"чл(?:ен)?"}  # 'съгласно чл.10' for 'съгласно член 10'


def stem(word):
    s = word[:-2] if len(word) > 5 else word
    return (ABBREVIATED.get(s) or mistyped(s)) + r"\w*"


def mistyped(s):
    """The stem, or with any letter but the first mistyped, when it is long enough to stay unlike other words."""
    if len(s) < TYPO_LENGTH:
        return re.escape(s)
    return "(?:" + "|".join(re.escape(s[:i]) + r"\w" + re.escape(s[i + 1 :]) for i in range(1, len(s))) + ")"


def law_name(title):
    return AMENDING.sub("", title)


def loose(words):
    """Short words such as 'на' and 'и' are optional: roll calls may leave them out."""
    pieces = (rf"(?:{re.escape(w)}\W+)?" if len(w) <= 2 else stem(w) + r"\W+" for w in words)
    return "".join(pieces).removesuffix(r"\W+")


def pattern(title):
    """Roll calls name a law after 'за' ('ЗИД на Закона за ...'), a ratified treaty by its own title ('Ратификация на ...')."""
    name = law_name(title).lower()
    m = re.match(r"(?:закона?|кодекса?)\s+за\s+(.*)", name)
    rest = m[1] if m else name
    treaty = RATIFYING.match(rest)
    if treaty:
        return re.compile(
            loose(re.findall(r"\w+", rest[treaty.end() :])[:TREATY_WORDS]),
            re.IGNORECASE,
        )
    budget = BUDGET.match(rest)
    rest = rest[budget.end() :] if budget else rest
    prefix = (r"за\s+" if m else "") + (r"(?:бюджета\s+на\s+)?" if budget else "")
    return re.compile(NOT_CITED + prefix + loose(re.findall(r"\w+", rest)[:WORDS]), re.IGNORECASE)


def any_of(titles):
    """One pattern matching any of the titles (enacted act, bills behind it)."""
    names = {
        pattern(
            re.sub(
                r"^.*?Законо?проект",
                "Закон",
                t.replace("Законoпроект", "Законопроект"),
                flags=re.IGNORECASE,
            )
        ).pattern
        for t in titles
        if t
    }
    return re.compile("|".join(f"(?:{n})" for n in sorted(names)), re.IGNORECASE)
