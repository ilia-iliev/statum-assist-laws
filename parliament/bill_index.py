"""The parliament.bg bill a Gazette act was passed from: the one whose record names the act's issue and title."""
import re
from datetime import date

from parliament import fetch

LATIN = str.maketrans("aceopxyk", "асеорхук")  # look-alikes typed into Cyrillic titles
AMENDING = re.compile(r"^закон за (?:изменение и допълнение|изменение|допълнение) на ")  # narrowed on adoption
CITED_ISSUE = re.compile(r"\s*\(дв, бр\. [^)]*\)$")
LOOKBACK = 48  # months before publication a bill may have been filed: one assembly


def norm(title):
    t = title.lower().translate(LATIN)
    t = re.sub(r"^зид ", "закон за изменение и допълнение ", t)
    t = re.sub(r"^общ ", "", t)
    t = t.replace("законопроект", "закон").replace("„", "").replace("“", "").replace('"', "")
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
    return [b["t_id"] for y, m in months for b in fetch.bills_filed(y, m) if norm(b["t_label"]) == title]


def passed_as(bill, act):
    """The bill names the act's Gazette issue or, while its record names none yet, was adopted the day the act was."""
    if bill["L_Act_dv_iss"]:
        return int(bill["L_Act_dv_iss"]) == act["issue"] and bill["L_Act_dv_year"] == act["year"]
    return bill["L_Act_date2"][:10] == act["adopted_on"]


def bills(act):
    """Bill records with the act's title that it was passed as; one unless the records are off."""
    published = date.fromisoformat(act["published_on"])
    return [b for b in (fetch.bill(i, published) for i in same_title(act)) if passed_as(b, act)]
