"""Where each provision of an enacted act came from, matched by wording.

The second-reading report gives the text of every provision the committee numbered; the Gazette prints what was
adopted. Aligned in order, the two show where the plenary voted a provision down or added one of its own.
A provision the plenary added is found in what was read or proposed before the vote that adopted it.
"""

import re

from parliament import numbering, provisions

WORD = re.compile(r"[а-яa-z0-9]+")
SHINGLE = 3  # words
SHORT = {
    "алинея": "ал",
    "алинеи": "ал",
    "член": "чл",
    "точка": "т",
    "точки": "т",
    "параграф": "§",
}
SIMILAR = 0.3  # least share of wording two texts of one provision have in common
PROPOSER = re.compile(r"н\.\s*п\.|нар\.\s*пр\.|представител\w*")  # the names follow
MARKER = re.compile(r"(§|чл\.)\s*(\d+[а-я]?)\.")  # in a text as compared
HELD = (
    0.6  # least share of a provision's wording a floor text must hold to be its source
)
START = re.compile(
    r"^„?(§|Чл\.|Член|Параграф)\s*(\d+[а-я]?|единствен)\.", re.IGNORECASE
)
BREAK = re.compile(
    r"^(?:Комисията|Глава|Раздел|Допълнителн|Преходн|Заключителн)",
    re.IGNORECASE,
)
PROPOSAL = re.compile(r"^Предложени[ея]\b", re.IGNORECASE)  # an MP's proposal follows
SETTLED = re.compile(
    r"^Предложението\b", re.IGNORECASE
)  # "... е оттеглено": the proposal ends
PROMULGATED = re.compile(
    r"\(\s*обн[^()]*(?:\([^()]*\)[^()]*)*\)", re.IGNORECASE
)  # "(обн., ДВ, бр. 59 от 2007 г.; изм. ...)"
INTRODUCES = re.compile(
    r"(?:редакция|създад|оформи)(?!.*\bкато\b)", re.IGNORECASE
)  # its own text follows, not edits "като ..."


def label(m):
    if m[2].lower() == "единствен":
        return f"{m[1].lower()} единствен"
    return f"{'§' if m[1] == '§' else 'чл.'} {m[2]}"


class Report:
    """A report read line by line.

    Each block gives the bill's text of a provision, MPs' proposals on it, then the committee's statement on it,
    with the committee's own text after the statement if it gives one.
    """

    def __init__(self, text):
        self.moved, self.created = numbering.from_report(text)
        self.out, self.bill, self.want, self.drafts = [], {}, set(), {}
        self.chunk, self.proposal, self.depth, self.last_bill = None, False, 0, None
        self.proposals = []
        for line in text.splitlines():
            self.read(line.strip())
        self.committee = [(label, chunk[1]) for label, chunk in self.out]

    def read(self, s):
        if numbering.STATEMENT.match(s):
            self.statement(s)
        elif SETTLED.match(s):
            self.close()
            self.proposal = False
        elif PROPOSAL.match(s):
            self.close()
            self.want, self.proposal = set(), True
            self.proposals.append([s, ""])
        elif self.proposal:
            self.proposals[-1][1] += "\n" + s
        elif (m := START.match(s)) and self.starts(label(m), s):
            self.start(label(m), s[m.end() :])
        elif self.depth == 0 and BREAK.match(s):  # the committee's text may follow a heading
            self.close()
        elif self.chunk:
            self.chunk[1] += "\n" + s
            self.depth = max(0, self.depth + quotes(s))

    def statement(self, s):
        """Never inside a quote: one left open ends here."""
        self.close()
        moved, created = numbering.from_report(s)
        if not (moved or created):  # on a proposal
            self.proposal = False
            return
        own = INTRODUCES.search(s)
        self.out += [
            (f, self.bill.get(b, [b, ""])) for b, f in moved.items() if f and not own
        ]
        self.want = ({f for f in moved.values() if f} | created) if own else set()
        self.last_bill = list(moved)[-1] if moved else self.last_bill
        self.bill, self.proposal = {}, False

    def starts(self, label, s):
        """A provision starts here, not inside the text one quotes; a quote left open still lets the next provision start."""
        return label in self.want or (
            s[0] != "„" and (self.depth == 0 or label in self.after())
        )

    def start(self, label, text):
        self.chunk, self.depth = [label, text], max(0, quotes(text))
        if label in self.want:
            self.want.discard(label)
            self.out.append((label, self.chunk))
        else:
            self.bill.setdefault(label, self.chunk)
            self.drafts.setdefault(label, []).append(self.chunk)
            self.last_bill = label

    def after(self):
        """The provisions that may start next: after the one being read, after the bill's last."""
        return {
            following(p) for p in (self.chunk and self.chunk[0], self.last_bill) if p
        }

    def close(self):
        self.chunk, self.depth = None, 0


def quotes(s):
    """Quotes the line opens and leaves open."""
    return s.count("„") - s.count("“")


def following(label):
    unit, n = label.split(" ")
    return f"{unit} {int(n) + 1}" if n.isdigit() else None


def shingles(text):
    """Overlapping word runs of the text, its list of amendments to a law left out: every law has one."""
    return set(runs([w for w, _ in tokens(text)[1]]))


def tokens(text):
    """(the text as compared, [(word, offset)])."""
    text = PROMULGATED.sub("", text).lower().replace("ѝ", "и")
    return text, [(SHORT.get(m[0], m[0]), m.start()) for m in WORD.finditer(text)]


def runs(words):
    return [
        tuple(words[i : i + SHINGLE]) for i in range(max(1, len(words) - SHINGLE + 1))
    ]


def similarity(a, b):
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0


def align(committee, published):
    """{committee label: published label} pairing texts of one kind in order, the most wording in common overall."""
    committee = in_law_order(committee)
    a, b = [shingles(t) for _, t in committee], [shingles(t) for _, t in published]
    best = [[0.0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a)):
        for j in range(len(b)):
            best[i + 1][j + 1] = max(
                best[i][j + 1],
                best[i + 1][j],
                best[i][j] + paired(committee[i], published[j], a[i], b[j]),
            )
    return dict(backtrack(best, committee, published, a, b))


def in_law_order(committee):
    """Articles before paragraphs as the report has them, each by number: a report may discuss one out of turn."""
    kinds = list(dict.fromkeys(kind(c) for c, _ in committee))

    def key(c):
        n = c[0].split(" ")[1]
        return kinds.index(kind(c[0])), int(re.match(r"\d*", n)[0] or 0), n

    return sorted(committee, key=key)


def paired(c, p, a, b):
    """The pair's share of common wording, or -1 if they can't be one provision."""
    s = similarity(a, b)
    return s if s >= SIMILAR and kind(c[0]) == kind(p[0]) else -1


def kind(label):
    return label.split(" ")[0].lower()


def backtrack(best, committee, published, a, b):
    i, j, out = len(a), len(b), []
    while i and j:
        if best[i][j] == best[i - 1][j]:
            i -= 1
        elif best[i][j] == best[i][j - 1]:
            j -= 1
        else:
            out.append((committee[i - 1][0], published[j - 1][0]))
            i, j = i - 1, j - 1
    return reversed(out)


def placement(report, published, votes, heard):
    """Align committee texts first. Only unmatched Gazette texts need a search of floor proposals."""
    if not published or not report:
        return provisions.Placement()
    placed = align(report.committee, published)
    unplaced = [(p, t) for p, t in published if p not in placed.values()]
    additions = floor(unplaced, sources(votes, heard, report)) if unplaced else {}
    return provisions.Placement(placed, report.moved, report.created, additions)


def adds(vote):
    """An adopted proposal, or a text the report has no number for."""
    return (
        vote["reading"] == "second" and vote["result"] == "adopted"
        and (vote["kind"] == "proposal" or None in provisions.plenary_numbers(vote))
    )


def sources(votes, heard, report):
    """What was put to the vote: motion, named MPs' proposals, and bill texts dropped by the committee."""
    out = {}
    for vote in votes:
        if not adds(vote):
            continue
        motion = vote.get("motion", "")
        named = f"{vote.get('topic', '')} {motion}"
        own = [motion] + [t for h, t in report.proposals if any(re.search(rf"\b{name}\b", named) for name in proposers(h))]
        for ref in vote["scope"]["provisions"]:
            if ref["bill"] and not ref["plenary"]:
                own.extend(text for _, text in report.drafts.get(ref["bill"], []))
        labels = set(provisions.plenary_numbers(vote)) - {None}
        out[vote["id"]] = own, heard.get(vote["id"], ""), labels, bool(numbering.CREATES.search(motion))
    return out


def proposers(heading):
    """Surnames of the MPs the proposal's heading names."""
    return re.findall(
        r"[А-Я][а-я]+\s+([А-Я][а-я]+(?:-[А-Я][а-я]+)?)", PROPOSER.split(heading, 1)[-1]
    )


def held(a, source):
    """(the share of wording a the source holds, the provision it is read under there or None)."""
    text, words = tokens(source)
    shingled = runs([w for w, _ in words])
    share = len(a & set(shingled)) / len(a)
    at = words[longest_run([r in a for r in shingled])][1] if words else 0
    under = [m for m in MARKER.finditer(text) if m.start() <= at]
    return (
        share,
        f"{'§' if under[-1][1] == '§' else 'чл.'} {under[-1][2]}" if under else None,
    )


def longest_run(found):
    """Where the longest run of True starts."""
    best, start, length = 0, 0, 0
    for i, f in enumerate(found + [False]):
        if f:
            length += 1
        else:
            if length > best:
                best, start = length, i - length
            length = 0
    return start


def floor(unplaced, sources):
    """{vote id: [published labels]} for the provisions no committee text matches.

    Each goes to the votes whose texts hold most of its wording, a vote that creates a provision before one that
    edits it. A vote's own texts (its motion, the proposal it adopted) count as they are; the sitting's transcript
    counts where it reads the wording under a number the vote names.
    """
    out = {}
    for label, text in unplaced:
        a = shingles(text)
        scores = {v: score(a, *source) for v, source in sources.items()}
        best = max(scores.values(), default=None)
        for v in (v for v, sc in scores.items() if best and sc == best and sc[0]):
            out.setdefault(v, []).append(label)
    return out


def score(a, own, heard, named, creates):
    share = max(
        [held(a, t)[0] for t in own]
        + [s for s, under in [held(a, heard)] if under in named]
    )
    return share >= HELD, share, creates
