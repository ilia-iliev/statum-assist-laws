"""Which final paragraph numbers a vote label or chair's motion covers."""
import re

NUM = r"\d+[а-я]?"
RENUMBER = re.compile(rf"({NUM})\s*(?:[-–—]\s*({NUM}))?\s*\(\s*(?:с[т]?ава|стават|ства)\s*(?:параграфи|параграф|пар\.|§§|§)?\s*({NUM})\s*(?:(?:[-–—]|и|до)\s*(?:параграф\s*)?({NUM}))?\s*\)")
KEY = r"(?:параграф\w*|пар\.|§§|§)"
CLUSTER = re.compile(rf"{KEY}\s*(?:от\s+)?((?:{NUM}\s*(?:включително\s*)?(?:[-–—,]+|до|и)\s*(?:(?:нови|нов|новите)\s+)?{KEY}?\s*(?:от\s+)?)*{NUM})", re.I)
RANGE = re.compile(rf"({NUM})\s*(?:включително\s*)?(?:[-–—]+|до)\s*{KEY}?\s*({NUM})")


def final_numbers(text):
    """Rewrite 'N (става M)' as 'M' so only final numbering is left."""
    return RENUMBER.sub(lambda m: m[3] + (f"-{m[4]}" if m[4] else ""), text)


def expand(cluster):
    out, rest = set(), cluster
    for m in RANGE.finditer(cluster):
        a, b = int(re.match(r"\d+", m[1])[0]), int(re.match(r"\d+", m[2])[0])
        out |= {str(n) for n in range(a, b + 1)} if 0 < b - a < 400 else {m[1], m[2]}
        rest = rest.replace(m[0], " ")
    return out | set(re.findall(NUM, rest))


def covered(text):
    text = final_numbers(text)
    return set().union(*[expand(m[1]) for m in CLUSTER.finditer(text)])
