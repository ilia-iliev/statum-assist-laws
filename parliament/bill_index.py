"""Match a Gazette act to a bill on parliament.bg by title and publication or adoption date."""

import re
from datetime import date, timedelta

from parliament import fetch

LATIN = str.maketrans("aceopxyk", "асеорхук")  # look-alikes typed into Cyrillic titles
AMENDING = re.compile(
    r"^закон за (?:изменение и допълнение|изменение|допълнение) на "
)  # narrowed on adoption
CITED_ISSUE = re.compile(r"\s*\(дв, бр\. [^)]*\)$")
COMBINED = re.compile(  # 'Общ законопроект на приетите на <date> на първо гласуване законопроект за ..., № ..., внесен от ...'
    r"^общ законопроект на приетите(?: на .+?)? на първо гласуване(?: на .+? г\.)? (?:на )?законопроекти? (за .+?)(?:,? (?:№|\d+-\d+)|, внесен|;|$)"
)
NO_DATE = "0001-01-01"  # a bill record's date not set yet
PROMULGATION = timedelta(30)  # the president promulgates within 15 days of adoption, the Gazette publishes within 15 more
LOOKBACK = 48  # months before publication a bill may have been filed: one assembly


def norm(title):
    t = title.lower().translate(LATIN)
    t = re.sub(r"^зид ", "закон за изменение и допълнение ", t)
    combined = COMBINED.match(t)
    t = f"законопроект {combined[1]}" if combined else t
    t = re.sub(r"^общ ", "", t)
    t = (
        t.replace("законопроект", "закон")
        .replace("„", "")
        .replace("“", "")
        .replace('"', "")
    )
    t = CITED_ISSUE.sub("", re.sub(r"[–—]", "-", re.sub(r"\s+", " ", t)).strip())
    return AMENDING.sub("закон за изменение на ", t.strip(" ."))


def months_before(day):
    y, m = day.year, day.month
    for _ in range(LOOKBACK + 1):
        yield y, m
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)


def same_title(act):
    """Ids of bills filed before the act's publication under its title."""
    title = norm(act["title"])
    months = months_before(date.fromisoformat(act["published_on"]))
    return [
        b["t_id"]
        for y, m in months
        for b in fetch.bills_filed(y, m)
        if norm(b["t_label"]) == title
    ]


def passed_as(bill, act):
    """Prefer the Gazette issue. If it's missing, compare adoption dates.

    Without the act's text we only know when it was published, so allow up to 30 days after adoption.
    """
    if not bill:
        return False
    if bill["L_Act_dv_iss"]:
        return (
            int(bill["L_Act_dv_iss"]) == act["issue"]
            and bill["L_Act_dv_year"] == act["year"]
        )
    if act["adopted_on"]:
        return bill["L_Act_date2"][:10] == act["adopted_on"]
    return promulgated(bill, act)


def promulgated(bill, act):
    published = date.fromisoformat(act["published_on"])
    return timedelta(0) <= published - date.fromisoformat(bill["L_Act_date2"][:10]) <= PROMULGATION


def mismatch(bill, act):
    """Why the title matched but the bill didn't."""
    if not bill:
        return "parliament.bg returned an empty record"
    if bill["L_Act_dv_iss"]:
        issue = f"{int(bill['L_Act_dv_iss'])}/{bill['L_Act_dv_year']}"
        return f"Gazette issue {issue}, expected {act['issue']}/{act['year']}"
    adopted = bill["L_Act_date2"][:10]
    if adopted == NO_DATE:
        return "no Gazette issue or adoption date listed"
    if act["adopted_on"]:
        return f"adopted on {adopted}, expected {act['adopted_on']}"
    return f"adopted on {adopted}, outside the {PROMULGATION.days} days before publication on {act['published_on']}"


def record(bill_id, published):
    """The bill's record; parliament.bg serves an empty one for a few bills it lists."""
    bill = fetch.bill(bill_id, published)
    if not bill:
        fetch.warn(f"bill {bill_id} is listed, but parliament.bg serves an empty record for it")
    return bill


def match(act):
    """Return matching bills and explain any missing or ambiguous match."""
    published = date.fromisoformat(act["published_on"])
    candidates = {i: record(i, published) for i in same_title(act)}
    if not candidates:
        return [], ["no bill on parliament.bg matches the act's title"]
    found = [b for b in candidates.values() if passed_as(b, act)]
    if not found:
        return [], [f"bill {i}: {mismatch(b, act)}" for i, b in candidates.items()]
    if len(found) > 1:
        ids = ", ".join(str(b["L_Act_id"]) for b in found)
        return found, [f"multiple bills match this act: {ids}"]
    return found, []
