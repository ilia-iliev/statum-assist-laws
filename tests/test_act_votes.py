import json

import pytest

from parliament import act_votes, bill_index, reader, wording

ACT = {
    "issue": 1, "year": 2026, "material_id": "1", "url": "", "published_on": "2026-02-20",
    "title": "Закон за водите", "adopted_on": "2026-02-13", "provisions": ["§ 1"], "texts": [("§ 1", "Текст.")],
}
BILL = {
    "L_Act_id": 1, "L_ActL_title": "Законопроект за водите", "L_Act_sign": "1", "A_ns_folder": "52",
    "L_Act_dv_iss": "1", "L_Act_dv_year": 2026, "union_list": [], "activity": [],
}


def test_a_vote_after_a_veto_adopts_the_returned_provisions():
    assert act_votes.scope("after_veto", {}, None, ["§ 1", "§ 2"]) == (
        {"kind": "provisions", "provisions": [{"bill": None, "plenary": "§ 1"}, {"bill": None, "plenary": "§ 2"}]},
        [],
    )


def test_a_vote_after_a_veto_without_its_report_is_an_issue():
    assert act_votes.scope("after_veto", {}, None, None) == (
        {"kind": "provisions", "provisions": []},
        ["no veto report identifies the returned provisions"],
    )


def stored(published_on, material_id):
    return {"gazette": {"published_on": published_on, "year": int(published_on[:4]), "issue": 1, "material_id": material_id}}


def test_a_run_replaces_every_stored_act_of_its_period(tmp_path, monkeypatch):
    monkeypatch.setattr(act_votes, "ACTS", tmp_path / "acts.json")
    act_votes.dump(act_votes.ACTS, {"acts": [stored("2025-12-30", "1"), stored("2026-02-01", "2"), stored("2026-04-01", "4")]})
    assert act_votes.merged([stored("2026-03-01", "3")], "2026-01-01", "2026-03-31") == [
        stored("2025-12-30", "1"),
        stored("2026-03-01", "3"),
        stored("2026-04-01", "4"),
    ]


def test_a_vote_the_transcript_never_announced_still_counts_as_a_source():
    vote = {"id": "1", "reading": "second", "kind": "proposal", "result": "adopted", "scope": {"provisions": []}}
    assert wording.sources([vote], {}, wording.Report("")) == {"1": ([""], "", set(), False)}


def held(reading, result="adopted", on="2026-02-13"):
    return {"reading": reading, "result": result, "voted_at": f"{on}T12:00:00+02:00"}


def test_a_bill_with_no_votes_found_is_an_issue():
    assert act_votes.missing([], "2026-02-13") == ["no votes found for this bill in the sittings checked"]


def test_a_reading_with_no_adopted_vote_is_an_issue():
    assert act_votes.missing([held("first", "rejected"), held("second")], "2026-02-13") == ["no first-reading vote on the bill was adopted"]


def test_no_vote_on_the_day_the_act_was_adopted_is_an_issue():
    assert act_votes.missing([held("first", on="2026-02-12"), held("second", on="2026-02-12")], "2026-02-13") == [
        "no vote on 2026-02-13, the day the Gazette says the act was adopted"
    ]


def test_votes_on_both_readings_and_the_day_of_adoption_are_no_issue():
    assert act_votes.missing([held("first", on="2026-02-12"), held("second")], "2026-02-13") == []
    assert act_votes.missing([held("first"), held("second")], None) == []


def test_no_bill_matches_the_title(monkeypatch):
    monkeypatch.setattr(bill_index, "same_title", lambda act: [])
    entry = act_votes.linked_act(ACT)
    assert entry["bill"] is None
    assert entry["issues"] == ["no bill on parliament.bg matches the act's title"]


def test_each_rejected_title_match_has_a_reason(monkeypatch):
    monkeypatch.setattr(bill_index, "same_title", lambda act: [165221, 166789])
    monkeypatch.setattr(bill_index, "record", lambda i, day: {} if i == 165221 else dict(BILL, L_Act_dv_iss="31"))
    assert act_votes.linked_act(ACT)["issues"] == [
        "bill 165221: parliament.bg returned an empty record",
        "bill 166789: Gazette issue 31/2026, expected 1/2026",
    ]


@pytest.mark.parametrize("issue", ["1", ""], ids=["by_issue", "by_adoption_date"])
def test_multiple_matching_bills_are_listed_as_candidates(monkeypatch, issue):
    bill = dict(BILL, L_Act_dv_iss=issue, L_Act_date2=ACT["adopted_on"])
    monkeypatch.setattr(bill_index, "same_title", lambda act: [1, 2])
    monkeypatch.setattr(bill_index, "record", lambda i, day: dict(bill, L_Act_id=i))
    entry = act_votes.linked_act(ACT)
    assert [b["id"] for b in entry["candidates"]] == ["1", "2"]
    assert entry["issues"] == ["multiple bills match this act: 1, 2"]


def test_a_crash_names_the_act_it_happened_on(monkeypatch):
    def broken(act):
        raise KeyError("L_Act_dv_iss")

    monkeypatch.setattr(bill_index, "match", broken)
    with pytest.raises(KeyError) as error:
        act_votes.run([ACT])
    assert error.value.__notes__ == ["while reading the votes on 1/2026 1 Закон за водите"]


def test_the_report_lists_the_issues_of_acts_without_a_bill(monkeypatch, capsys):
    monkeypatch.setattr(bill_index, "same_title", lambda act: [])
    entry = act_votes.linked_act(dict(ACT, material_id="242221"))
    act_votes.report([entry], [entry])
    assert "1/2026 242221: no bill on parliament.bg matches the act's title" in capsys.readouterr().out


def sitting(sid):
    topic = "първо гласуване" if sid == 1 else "второ гласуване - параграф 1"
    group = {
        "topic": f"Закон за водите - {topic}", "at": "2026-02-13T10:00:00", "groups": [],
        "totals": {"for": 150, "against": 0, "abstained": 0, "voted": 150},
    }
    vote = reader.roll_call(1, (group, "/votes.xls"), None)
    return "", [], [dict(vote, said=None)]


@pytest.fixture
def sittings(monkeypatch, tmp_path):
    monkeypatch.setattr(act_votes, "OUT", tmp_path)
    monkeypatch.setattr(bill_index, "match", lambda act: ([BILL], []))
    monkeypatch.setattr(act_votes.bills, "plenary", lambda family: {1: "first", 2: "second"})
    monkeypatch.setattr(act_votes.fetch, "sten", lambda sid: {"Pl_Sten_id": sid, "Pl_Sten_sub": "", "Pl_Sten_date": "2026-02-13"})
    monkeypatch.setattr(reader, "sitting", sitting)
    return tmp_path


def test_an_act_with_any_issue_links_no_provisions(sittings):
    entry = act_votes.linked_act(dict(ACT, adopted_on="2026-02-14"))
    assert entry["issues"] == ["no vote on 2026-02-14, the day the Gazette says the act was adopted"]
    assert entry["provisions"] is None


def test_a_report_that_numbers_no_provision_is_one_issue(monkeypatch, sittings):
    annex = {"id": 17599, "date": "2023-12-20", "stage": "", "committee": "", "text": "Второ гласуване\nЧаст III\nПриложение № 3"}
    monkeypatch.setattr(act_votes.reports, "for_family", lambda family: (annex, None))
    entry = act_votes.linked_act(ACT)
    assert entry["issues"] == ["report 17599 (2023-12-20): no provision numbers found"]
    assert entry["provisions"] is None


def test_a_report_numbering_provisions_is_no_issue(monkeypatch, sittings):
    report = {"id": 1, "date": "2026-01-01", "stage": "", "committee": "", "text": "Комисията подкрепя текста на вносителя за § 1."}
    monkeypatch.setattr(act_votes.reports, "for_family", lambda family: (report, None))
    assert act_votes.linked_act(ACT)["issues"] == []


def test_more_sittings_cannot_supply_a_missing_gazette_text(monkeypatch, sittings):
    searches = []
    monkeypatch.setattr(act_votes.bills, "adjoining", lambda family: searches.append(family) or {})
    for empty in (None, []):
        entry = act_votes.linked_act(dict(ACT, provisions=empty, texts=empty))
        assert entry["issues"]
    assert not searches


def test_an_act_with_issues_takes_the_votes_of_nearby_sittings_when_they_settle_more(monkeypatch, sittings):
    monkeypatch.setattr(act_votes.bills, "plenary", lambda family: {1: "first"})
    monkeypatch.setattr(act_votes.bills, "adjoining", lambda family: {2: "second"})
    entry = act_votes.linked_act(ACT)
    assert entry["issues"] == []
    assert entry["provisions"] == [{"provision": "§ 1", "votes": ["2-1"], "related": []}]
    assert json.loads((sittings / "2-1.json").read_text())["scope"]["provisions"] == [{"bill": "§ 1", "plenary": "§ 1"}]
