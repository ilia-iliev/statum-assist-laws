"""Votes as announced in a plenary transcript, with the words that led up to each."""
import html
from datetime import date
import re

RESULT = re.compile(r"Гласували\s+(?:в залата\s+)?(\d+)\s+народни\s+представител[и]?\s*:?\s*([^.]*)\.")
SPEAKER = re.compile(r"(?:(?<=\s)|^)((?:ПРЕДСЕДАТЕЛ|ДОКЛАДЧИК|ЗАМЕСТНИК-МИНИСТЪР|МИНИСТЪР)?[А-ЯЁЪЮЯ][А-ЯЁЪЮЯ\-]+(?:\s+[А-ЯЁЪЮЯ][А-ЯЁЪЮЯ\-]+){1,3}(?:\s*\([^)]{1,60}\))?)\s*:\s")
PUT = re.compile(r"Подлагам|Поставям|Ще подложа|Гласуваме|Гласувайте|Моля,? (?:да )?гласува|Режим на гласуване|прегласуване|(?:към|пристъпим към) гласуване", re.I)
ADOPTED = re.compile(r"(е|са)\s+приет|се\s+приема|приема\s+се|е\s+прието", re.I)
MONTHS = "януари февруари март април май юни юли август септември октомври ноември декември".split()
STATED = re.compile(r"(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})")
TALLY_WORD = re.compile(r"(?<![а-я])за(?![а-я])|против|въздърж", re.I)
WORD = r"(?:[\s,]+(?!за\b|против|въздърж)[^\s\d.:–,-]+)"
SPELLED = {"един": 1, "една": 1, "двама": 2, "две": 2, "трима": 3, "три": 3, "четирима": 4, "четири": 4, "петима": 5, "пет": 5,
           "шестима": 6, "шест": 6, "седем": 7, "осем": 8, "девет": 9, "десет": 10}
ONLINE = r"(?:\d+|" + "|".join(sorted(SPELLED, key=len, reverse=True)) + r")(?![а-я])"
REMOTE = r"(?=\s+(?:дистанционно|онлайн))"
TOTAL = re.compile(rf"(\d+){WORD}{{0,4}}\s+(?:плюс|и)(?:\s+(?:онлайн|дистанционно))?\s+{ONLINE}{WORD}{{0,5}}[\s,]*(?:[–-]\s*)?(?:(?:стават|общо|гласували)\s*:?\s*)*(\d+)")
PLUS = re.compile(rf"(\d+){WORD}{{0,4}}\s+(?:плюс\s+({ONLINE})|и\s+({ONLINE}){REMOTE})")
FOR = r"(?<![а-яА-Я])[зЗ]а(?![а-яА-Я])[“\"]?"
HALLS = re.compile(
    r"\s*(?:По парламентарн\w* групи:[^.]*\.\s*)?Общо:\s*(?:(\d+),\s*)?([^.]*)\."
    r"|\s*По парламентарн\w* групи:[^.]*\.\s*Гласували\s+(\d+)\s+народни\s+представители\s*:?\s*([^.]*)\."
)
NEXT = re.compile(r"\s*(?!Гласували)([^.]*)\.")
REJECTED = re.compile(r"отхвърл|\bне\s+се\s+прием|\bне\s+е\s+прие|\bне\s+са\s+прие|\bне\s+се\s+подкрепя\s+от\s+залата", re.I)


def day(sten):
    """The date the transcript states, since the API files a few sittings under another day; the API's when it's mistyped."""
    m = STATED.search(sten["Pl_Sten_sub"])
    if not m:
        return sten["Pl_Sten_date"]
    return date(int(m[3]), MONTHS.index(m[2]) + 1, int(m[1])).isoformat()


def text(sten):
    body = re.sub(r"<[^>]+>", " ", sten.get("Pl_Sten_body") or "")
    return re.sub(r"\s+", " ", html.unescape(body)).strip()


def count(clause, word):
    """'за 82' or, failing that, '16 за' / '82 гласували за' opening a clause."""
    m = re.search(rf"{word}\s*[–-]?\s*(\d+|няма)", clause) or re.search(
        rf"(?:^|[,:;]|\sи)\s*(\d+)\s+(?:гласа\s+|гласували\s+)?{word}", clause
    )
    return int(m[1]) if m and m[1].isdigit() else 0


def tally(voted, clause):
    out = {"for": count(clause, FOR), "against": count(clause, "против"), "abstained": count(clause, r"въздърж\w*\s+се")}
    return out | {"voted": int(voted) if voted else sum(out.values())}


def summed(s):
    """Chamber and online counts replaced by their sum: '123 в залата плюс 8 дистанционно – стават 131' -> '131'."""
    s = TOTAL.sub(lambda m: m[2], s)
    return PLUS.sub(lambda m: str(int(m[1]) + number(m[2] or m[3])), s)


def number(word):
    return int(word) if word.isdigit() else SPELLED[word]


def reading(t, m):
    """(tally, main hall's tally or None, end) of one announcement: online votes summed in, both halls' 'Общо'
    taken in 2020-04, and the counts read from the next sentence when it gives only the number who voted."""
    voted, clause = re.match(r"(\d+)\W*(.*)", summed(f"{m[1]} {m[2]}"), re.S).groups()
    halls = HALLS.match(t, m.end())
    if halls:
        return tally(halls[1] or halls[3], halls[2] or halls[4]), tally(voted, clause), halls.end()
    following = NEXT.match(t, m.end())
    if not TALLY_WORD.search(clause) and following:
        return tally(voted, summed(following[1])), None, following.end()
    return tally(voted, clause), None, m.end()


def outcome(after):
    """The result as the chair words it, else None."""
    if REJECTED.search(after):
        return "rejected"
    if ADOPTED.search(after):
        return "adopted"
    return None


def speeches(span):
    """[(speaker, words)] in order."""
    marks = list(SPEAKER.finditer(span))
    out = [("", span[: marks[0].start()].strip())] if marks and marks[0].start() else []
    for a, b in zip(marks, marks[1:] + [None]):
        out.append((a[1], span[a.end(): b.start() if b else len(span)].strip()))
    return out or [("", span.strip())]


def chair_tail(span):
    words = [w for sp, w in speeches(span) if not sp or sp.startswith("ПРЕДСЕДАТЕЛ")]
    return next((w for w in reversed(words) if PUT.search(w)), words[-1] if words else span)[-3500:]


def motion(span):
    """The chair's call to vote, before any online roll-call exchanges."""
    tail = chair_tail(span)
    m = PUT.search(tail)
    return (tail[m.start():] if m else tail[-300:]).strip()


def again(before, now):
    """The same vote announced twice in a row: first the chamber's count alone, or the same number voting."""
    return before["voted"] == now["voted"] or not (before["for"] or before["against"] or before["abstained"])


def votes(t):
    out, start = [], 0
    for m in RESULT.finditer(t):
        if m.start() < start:  # read already as part of the previous announcement
            continue
        span = t[start: m.start()]
        counts, hall, end = reading(t, m)
        if out and not span.strip() and again(out[-1]["tally"], counts):
            span = out.pop()["span"]
        after = t[end: end + 200]
        out.append({
            "pos": m.start(),
            "tally": counts,
            "announced": t[m.start(): end + len(after.split(".")[0]) + 1].strip(),
            "result": outcome(after.split(".")[0]),
            "after": after,
            "span": span,
            "motion": motion(span),
            "chair": chair_tail(span),
            "rapporteur": " ".join(w for s, w in speeches(span) if s.startswith("ДОКЛАДЧИК")),
        } | ({"hall": hall} if hall else {}))
        start = end
    return out
