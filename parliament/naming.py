"""A loose pattern for a law's name as it appears in vote topics and transcripts."""

import re

AMENDING = re.compile(
    r"^Закон за (?:изменение и допълнение|изменение|допълнение) на ", re.IGNORECASE
)
RATIFYING = re.compile(r"ратифициране\s+на\s+")
WORDS = 3
TREATY_WORDS = (
    10  # treaties often open alike: "Споразумение между правителството на ..."
)


def stem(word):
    return re.escape(word[:-2] if len(word) > 5 else word) + r"\w*"


def law_name(title):
    return AMENDING.sub("", title)


def loose(words):
    return r"\W+".join(stem(w) for w in words)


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
    prefix = r"за\s+" if m else ""
    return re.compile(prefix + loose(re.findall(r"\w+", rest)[:WORDS]), re.IGNORECASE)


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
