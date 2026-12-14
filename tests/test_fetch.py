import subprocess
from urllib.robotparser import RobotFileParser

import pytest

from parliament import fetch

URL = "https://www.parliament.bg/api/v1/pl-sten/5365"


def rules(text):
    parser = RobotFileParser()
    parser.parse(text.splitlines())
    return parser


@pytest.fixture
def allowed(monkeypatch):
    monkeypatch.setattr(fetch, "robots", lambda origin: rules(""))


@pytest.fixture(autouse=True)
def fresh_robots():
    fetch.robots.cache_clear()


def answered(code, returncode):
    return lambda cmd, **kw: subprocess.CompletedProcess(cmd, returncode, stdout=code)


def served(robots_txt, calls):
    """curl that serves `robots_txt` for robots.txt and an empty body for anything else."""

    def run(cmd, **kw):
        calls.append(cmd)
        if cmd[-1].endswith("/robots.txt"):
            return subprocess.CompletedProcess(cmd, 0, stdout=f"{robots_txt}\n200")
        open(cmd[cmd.index("-o") + 1], "w").close()
        return subprocess.CompletedProcess(cmd, 0, stdout="200")

    return run


def test_a_request_parliament_answers_with_an_error_names_the_url_and_status(
    tmp_path, monkeypatch, allowed
):
    monkeypatch.setattr(fetch.subprocess, "run", answered("500", 22))
    with pytest.raises(fetch.NotServed, match=rf"^{URL}: HTTP 500$"):
        fetch.download(URL, tmp_path / "5365.json")


def test_a_request_parliament_does_not_answer_names_the_url_and_curls_reason(
    tmp_path, monkeypatch, allowed
):
    monkeypatch.setattr(fetch.subprocess, "run", answered("000", 28))
    with pytest.raises(fetch.NotServed, match=rf"^{URL}: no answer, curl exit 28$"):
        fetch.download(URL, tmp_path / "5365.json")


def test_every_request_names_the_pipelines_crawler(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(fetch.subprocess, "run", served("", calls))
    fetch.download(URL, tmp_path / "5365.json")
    assert [c[-1] for c in calls] == ["https://www.parliament.bg/robots.txt", URL]
    assert all(c[c.index("-A") + 1] == fetch.USER_AGENT for c in calls)
    assert fetch.USER_AGENT.startswith("StatumAssist/1.0 ")


def test_a_url_robots_txt_disallows_is_never_requested(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(
        fetch.subprocess,
        "run",
        served("User-agent: StatumAssist\nDisallow: /api/", calls),
    )
    with pytest.raises(fetch.Disallowed, match=rf"^{URL}$"):
        fetch.download(URL, tmp_path / "5365.json")
    assert [c[-1] for c in calls] == ["https://www.parliament.bg/robots.txt"]
