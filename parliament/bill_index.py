"""The parliament.bg bill a Gazette act was passed from: the one whose record names the act's issue and title."""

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
    """The bill names the act's Gazette issue or, while its record names none yet, was adopted the day the act was;
    for an act with no text to date it by, within PROMULGATION of its publication.
    A listed bill parliament.bg serves an empty record for was not."""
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
    """Why a bill with the act's title was not passed as it."""
    if not bill:
        return "parliament.bg serves no record for it"
    if bill["L_Act_dv_iss"]:
        return f"it names Gazette issue {int(bill['L_Act_dv_iss'])}/{bill['L_Act_dv_year']}"
    if bill["L_Act_date2"].startswith(NO_DATE):
        return "it names no Gazette issue or adoption date yet"
    if not act["adopted_on"]:
        return (f"it names no Gazette issue yet and was adopted on {bill['L_Act_date2'][:10]}, "
                f"not within {PROMULGATION.days} days before the act was published on {act['published_on']}")
    return f"it names no Gazette issue yet and was adopted on {bill['L_Act_date2'][:10]}, the act on {act['adopted_on']}"


def record(bill_id, published):
    """The bill's record; parliament.bg serves an empty one for a few bills it lists."""
    bill = fetch.bill(bill_id, published)
    if not bill:
        fetch.warn(f"bill {bill_id} is listed, but parliament.bg serves an empty record for it")
    return bill


def bills(act):
    """Bill records with the act's title that it was passed as; one unless the records are off."""
    published = date.fromisoformat(act["published_on"])
    return [b for b in (record(i, published) for i in same_title(act)) if passed_as(b, act)]
