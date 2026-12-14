import subprocess

import pytest

from parliament import fetch


def answered(code, returncode):
    return lambda cmd, **kw: subprocess.CompletedProcess(cmd, returncode, stdout=code)


def test_a_request_parliament_answers_with_an_error_names_the_url_and_status(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch.subprocess, "run", answered("500", 22))
    with pytest.raises(fetch.NotServed, match=r"^https://www.parliament.bg/api/v1/pl-sten/5365: HTTP 500$"):
        fetch.download("https://www.parliament.bg/api/v1/pl-sten/5365", tmp_path / "5365.json")


def test_a_request_parliament_does_not_answer_names_the_url_and_curls_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch.subprocess, "run", answered("000", 28))
    with pytest.raises(fetch.NotServed, match=r"^https://www.parliament.bg/api/v1/pl-sten/5365: no answer, curl exit 28$"):
        fetch.download("https://www.parliament.bg/api/v1/pl-sten/5365", tmp_path / "5365.json")
