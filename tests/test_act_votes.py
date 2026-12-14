from parliament import act_votes
from parliament.jsonfile import dump

VETO_VOTE = {"topic": "Ново обсъждане на ЗИ на Изборния кодекс, върнат за ново обсъждане по чл. 101 от Конституцията", "said": None}


def test_a_vote_after_a_veto_adopts_the_returned_provisions():
    assert act_votes.scope("after_veto", VETO_VOTE, {}, set(), ["§ 1", "§ 2"]) == (
        {"kind": "provisions", "provisions": [{"bill": None, "enacted": "§ 1"}, {"bill": None, "enacted": "§ 2"}]},
        [],
    )


def test_a_vote_after_a_veto_without_its_report_is_an_issue():
    assert act_votes.scope("after_veto", VETO_VOTE, {}, set(), None) == (
        {"kind": "provisions", "provisions": []},
        ["no report on the veto says what was returned"],
    )


def stored(published_on, material_id):
    return {"gazette": {"published_on": published_on, "year": int(published_on[:4]), "issue": 1, "material_id": material_id}}


def test_a_run_replaces_every_stored_act_of_its_period(tmp_path, monkeypatch):
    monkeypatch.setattr(act_votes, "ACTS", tmp_path / "acts.json")
    dump(act_votes.ACTS, {"acts": [stored("2025-12-30", "1"), stored("2026-02-01", "2"), stored("2026-04-01", "4")]})
    assert act_votes.merged([stored("2026-03-01", "3")], "2026-01-01", "2026-03-31") == [
        stored("2025-12-30", "1"),
        stored("2026-03-01", "3"),
        stored("2026-04-01", "4"),
    ]


def test_a_vote_the_transcript_never_announced_still_counts_as_a_source():
    unannounced = {"id": "1", "reading": "second", "kind": "proposal", "result": "adopted", "scope": {"kind": "provisions", "provisions": []}}
    assert act_votes.sources([unannounced], {"1": None}, [], {}) == {"1": ([""], "", set(), False)}


def held(reading, result="adopted", on="2026-02-13"):
    return {"reading": reading, "result": result, "voted_at": f"{on}T12:00:00+02:00"}


def test_a_bill_with_no_votes_found_is_an_issue():
    assert act_votes.missing([], "2026-02-13") == ["no vote in the bill's plenary sittings names it"]


def test_a_reading_with_no_adopted_vote_is_an_issue():
    assert act_votes.missing([held("first", "rejected"), held("second")], "2026-02-13") == ["no first-reading vote on the bill was adopted"]


def test_no_vote_on_the_day_the_act_was_adopted_is_an_issue():
    assert act_votes.missing([held("first", on="2026-02-12"), held("second", on="2026-02-12")], "2026-02-13") == [
        "no vote on 2026-02-13, the day the Gazette says the act was adopted"
    ]


def test_votes_on_both_readings_and_the_day_of_adoption_are_no_issue():
    assert act_votes.missing([held("first", on="2026-02-12"), held("second")], "2026-02-13") == []
    assert act_votes.missing([held("first"), held("second")], None) == []


def test_an_act_no_bill_is_titled_like_is_an_issue(monkeypatch):
    monkeypatch.setattr(act_votes.bill_index, "same_title", lambda act: [])
    assert act_votes.unmatched({}, []) == ["no parliament.bg bill is titled like the act"]


def test_an_act_its_like_titled_bills_were_not_passed_as_is_an_issue(monkeypatch):
    monkeypatch.setattr(act_votes.bill_index, "same_title", lambda act: [165221, 166789])
    monkeypatch.setattr(act_votes.fetch, "bill", lambda bill_id: {} if bill_id == 165221 else {"L_Act_dv_iss": "31", "L_Act_dv_year": 2026})
    assert act_votes.unmatched({}, []) == [
        "bill 165221 has the act's title, but parliament.bg serves no record for it",
        "bill 166789 has the act's title, but it names Gazette issue 31/2026",
    ]


def test_an_act_several_bills_were_passed_as_is_an_issue():
    assert act_votes.unmatched({}, [{"L_Act_id": 1}, {"L_Act_id": 2}]) == ["bills 1, 2 all name this act's Gazette issue"]


def test_an_act_with_any_issue_links_no_provisions(monkeypatch):
    monkeypatch.setattr(act_votes.provisions, "link", lambda *a: ([{"provision": "§ 1"}], []))
    act = {"issue": 1, "year": 2026, "material_id": "1", "url": "", "published_on": "2026-02-20", "title": "Закон", "adopted_on": None, "provisions": ["§ 1"]}
    monkeypatch.setattr(act_votes, "bill_entry", lambda bill: {"id": "1"})
    entry = act_votes.act_entry(act, [{"L_Act_id": 1}], None, None, [], ["no first-reading vote on the bill was adopted"], act_votes.provisions.Placement())
    assert entry["provisions"] is None


def test_a_crash_names_the_act_it_happened_on(monkeypatch):
    def broken(act):
        raise KeyError("L_Act_dv_iss")

    monkeypatch.setattr(act_votes.bill_index, "bills", broken)
    try:
        act_votes.run([{"issue": 29, "year": 2024, "material_id": "201800", "title": "Закон за ратифициране"}])
    except KeyError as e:
        assert e.__notes__ == ["while reading the votes on 29/2024 201800 Закон за ратифициране"]
    else:
        raise AssertionError("the KeyError was swallowed")


def test_the_report_lists_the_issues_of_acts_without_a_bill(capsys):
    entry = {"gazette": {"issue": 22, "year": 2026}, "title": "Закон за ратифициране", "bill": None, "votes": [], "provisions": None,
             "issues": ["no parliament.bg bill is titled like the act"]}
    act_votes.report([entry], [entry])
    assert "22/2026 Закон за ратифициране: no parliament.bg bill is titled like the act" in capsys.readouterr().out


def test_issues_on_consecutive_provisions_print_as_one():
    issues = [f"§ {n}: no vote adopted its text" for n in (1, 2, 3, 5)] + ["10834-12: bill чл. 1 is not in the report", "10834-12: bill чл. 2 is not in the report"]
    assert act_votes.collapsed(issues) == [
        "§ 1–3: no vote adopted its text",
        "§ 5: no vote adopted its text",
        "10834-12: bill чл. 1–2 is not in the report",
    ]


def test_a_report_that_numbers_no_provision_is_one_issue():
    annex = {"id": 17599, "date": "2023-12-20", "text": "Второ гласуване\nЧаст III\nПриложение № 3\nкъм чл. 108, ал. 10"}
    assert act_votes.numbered_by(annex) == (None, None, ["report 17599 of 2023-12-20 numbers none of the bill's provisions"])


def test_a_report_numbering_provisions_is_no_issue():
    report = {"id": 1, "date": "2026-01-01", "text": "Комисията подкрепя текста на вносителя за § 2."}
    assert act_votes.numbered_by(report) == ({"§ 2": "§ 2"}, set(), [])
    assert act_votes.numbered_by(None) == (None, None, [])


def test_an_act_with_issues_takes_the_votes_of_nearby_sittings_when_they_settle_more(monkeypatch, tmp_path):
    monkeypatch.setattr(act_votes, "OUT", tmp_path)
    monkeypatch.setattr(act_votes.bill_index, "bills", lambda act: [{"L_Act_id": 1}])
    monkeypatch.setattr(act_votes.bills, "bill_family", lambda bill_id: [{}])
    monkeypatch.setattr(act_votes.reports, "final", lambda family: None)
    monkeypatch.setattr(act_votes.reports, "veto", lambda family: None)
    monkeypatch.setattr(act_votes.bills, "plenary", lambda bill_id: {10861: "first"})
    monkeypatch.setattr(act_votes.bills, "adjoining", lambda bill_id: {10862: "first"})

    def attempt(act, found, family, report, veto, sittings):
        issues = [] if 10862 in sittings else ["no first-reading vote on the bill was adopted"]
        return {"issues": issues}, [{"id": f"{max(sittings)}-1"}]

    monkeypatch.setattr(act_votes, "attempt", attempt)
    assert act_votes.linked_act({})["issues"] == []
    assert [p.name for p in tmp_path.iterdir()] == ["10862-1.json"]
