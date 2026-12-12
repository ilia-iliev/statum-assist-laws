"""parliament.bg API and published files, cached on disk."""

import json
import subprocess
import sys
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, timedelta
from functools import cache
from pathlib import Path
from urllib.parse import quote

REPO = Path(__file__).resolve().parent.parent
CACHE = REPO / ".cache/parliament"
API = "https://www.parliament.bg/api/v1"
SITE = "https://www.parliament.bg"
_OFFLINE = ContextVar('parliament_offline', default=False)
GAP = 1.0  # seconds between requests, to stay a polite client
SETTLE = 30  # days after which a sitting's files and a month's listings stop changing
STARTED = time.time()
_last = 0.0
requests = 0


@contextmanager
def offline(enabled):
    token = _OFFLINE.set(enabled)
    try:
        yield
    finally:
        _OFFLINE.reset(token)


def download(url, path):
    """One request, spaced GAP seconds from the last; written whole or not at all."""
    global _last, requests
    time.sleep(max(0.0, _last + GAP - time.monotonic()))
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    try:
        subprocess.run(["curl", "-sf", "-m", "180", "--retry", "3", "-o", str(part), url], check=True)
    finally:
        _last = time.monotonic()
        requests += 1
    part.replace(path)
    print("fetched", url, file=sys.stderr)


def get(url, path, stale=None):
    """The cached copy, fetched again once per run while `stale` says it may still change."""
    path = CACHE / path
    if path.exists() and not (stale and not _OFFLINE.get() and path.stat().st_mtime < STARTED and stale(path)):
        return path
    if _OFFLINE.get():
        raise FileNotFoundError(path)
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


def sittings(year, month):
    return api(f"archive-period/bg/Pl_StenV/{year}/{month}/0/0", unsettled(month_end(year, month)))


def bills_filed(year, month):
    return api(f"archive-period/bg/L_Acts/{year}/{month}/1/0", unsettled(month_end(year, month)))


def file(pub_path):
    return get(SITE + quote(pub_path), "files/" + pub_path.rsplit("/", 1)[1])


def url(pub_path):
    return SITE + quote(pub_path)


def report(committee_id, report_id):
    return api(f"com-stan/{committee_id}/{report_id}")
