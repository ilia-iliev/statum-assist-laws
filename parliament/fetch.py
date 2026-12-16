"""parliament.bg API and published files, cached on disk."""

import json
import os
import subprocess
import sys
import time
from datetime import date, timedelta
from functools import cache
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.robotparser import RobotFileParser

REPO = Path(os.environ.get("LAWS_REPO_PATH", Path(__file__).parent.parent)).resolve()  # as the scraper names it
CACHE = REPO / ".cache/parliament"
API = "https://www.parliament.bg/api/v1"
SITE = "https://www.parliament.bg"
CONTACT = os.environ.get("SCRAPER_CONTACT")
USER_AGENT = "StatumAssist/1.0 (+https://statum-assist.vercel.app; open legislation tracker" + (
    f"; contact: {CONTACT})" if CONTACT else ")"
)  # the scraper's crawler, which the laws pipeline runs as
GAP = 1.0  # seconds between requests, to stay a polite client
SETTLE = 30  # days after which a sitting's files and a month's listings stop changing
STARTED = time.time()
_last = 0.0
requests = 0


class NotServed(Exception):
    """parliament.bg answered a request with an error, or not at all."""


class Disallowed(Exception):
    """robots.txt asks the crawler not to request this URL."""


@cache
def robots(origin):
    """The origin's robots.txt rules: none (4xx) allows everything."""
    done = subprocess.run(
        ["curl", "-s", "-m", "60", "-A", USER_AGENT, "-w", "\n%{http_code}", f"{origin}/robots.txt"], capture_output=True, text=True
    )
    text, _, code = done.stdout.rpartition("\n")
    if done.returncode or code[0] not in "24":
        raise NotServed(f"{origin}/robots.txt: HTTP {code}")
    rules = RobotFileParser()
    rules.parse(text.splitlines() if code[0] == "2" else [])
    return rules


def warn(message):
    print(f"warning: {message}", file=sys.stderr)


def download(url, path):
    """One request, spaced GAP seconds from the last; written whole or not at all."""
    global _last, requests
    parts = urlsplit(url)
    if not robots(f"{parts.scheme}://{parts.netloc}").can_fetch(USER_AGENT, url):
        raise Disallowed(url)
    time.sleep(max(0.0, _last + GAP - time.monotonic()))
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    try:
        done = subprocess.run(["curl", "-sf", "-m", "180", "--retry", "3", "-A", USER_AGENT, "-w", "%{http_code}", "-o", str(part), url], capture_output=True, text=True)
    finally:
        _last = time.monotonic()
        requests += 1
    if done.returncode:
        raise NotServed(f"{url}: HTTP {done.stdout}" if done.stdout.strip("0") else f"{url}: no answer, curl exit {done.returncode}")
    part.replace(path)
    print("fetched", url, file=sys.stderr)


def get(url, path, stale=None):
    """The cached copy, fetched again once per run while `stale` says it may still change."""
    path = CACHE / path
    if path.exists() and not (stale and path.stat().st_mtime < STARTED and stale(path)):
        return path
    download(url, path)
    return path


def cached_on(path):
    return date.fromtimestamp(path.stat().st_mtime)


def unsettled(day):
    return lambda path: cached_on(path) < day + timedelta(SETTLE)


def month_end(year, month):
    return date(year + month // 12, month % 12 + 1, 1) - timedelta(1)


def api(endpoint, stale=None):
    return json.loads(
        get(f"{API}/{endpoint}", f"api/{endpoint.replace('/', '_')}.json", stale).read_text()
    )


def bill(bill_id, published=None):
    """A bill record, fetched again until SETTLE days after `published`, when it should name the act it became."""
    return api(f"bill/{bill_id}", published and unsettled(published))


def sitting_unsettled(path):
    return unsettled(date.fromisoformat(json.loads(path.read_text())["Pl_Sten_date"]))(path)


@cache
def sten(sten_id):
    return api(f"pl-sten/{sten_id}", sitting_unsettled)


@cache
def sittings(year, month):
    return api(f"archive-period/bg/Pl_StenV/{year}/{month}/0/0", unsettled(month_end(year, month)))


@cache
def bills_filed(year, month):
    return api(f"archive-period/bg/L_Acts/{year}/{month}/1/0", unsettled(month_end(year, month)))


def file(pub_path):
    return get(SITE + quote(pub_path), "files/" + pub_path.rsplit("/", 1)[1])


def url(pub_path):
    return SITE + quote(pub_path)


def report(committee_id, report_id):
    return api(f"com-stan/{committee_id}/{report_id}")
