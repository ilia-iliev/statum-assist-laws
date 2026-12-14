from datetime import date

from parliament import reader


def tally(f, a, ab):
    return {"for": f, "against": a, "abstained": ab, "voted": f + a + ab}


def said(pos, f, a, ab, span="Моля, гласувайте."):
    return {"pos": pos, "tally": tally(f, a, ab), "span": span}


def ballot(mp, group, vote):
    return {"id": mp, "name": mp, "group": group, "vote": vote}


def groups_table(day, votes):
    return {
        "kind": "groups",
        "date": day,
        "source": "/pub/StenD/gv.xls",
        "votes": {
            n: {"at": f"{day}T10:00:00", "topic": "t", "totals": t, "groups": []}
            for n, t in votes.items()
        },
    }


def test_a_table_printed_for_another_day_is_not_this_sittings():
    t = groups_table("2015-06-03", {2: tally(100, 0, 0)})
    assert not reader.belongs(t, "2015-06-04", [said(0, 100, 0, 0)], own=True)


def test_a_table_that_does_not_reproduce_the_transcript_is_not_this_sittings():
    t = groups_table("2015-06-04", {2: tally(100, 0, 0), 3: tally(90, 5, 5)})
    assert not reader.belongs(
        t, "2015-06-04", [said(0, 18, 77, 41), said(1, 45, 39, 57)], own=True
    )
    assert reader.belongs(
        t, "2015-06-04", [said(0, 100, 0, 0), said(1, 90, 5, 4)], own=True
    )


def test_an_undated_table_counts_only_when_attached_to_the_sitting():
    t = groups_table(None, {2: tally(100, 0, 0)})
    assert reader.belongs(t, "2015-06-04", [], own=True)
    assert not reader.belongs(t, "2015-06-04", [], own=False)


def test_a_cut_short_table_is_completed_from_the_next_one():
    short = groups_table("2010-07-27", {2: tally(1, 0, 0)})
    full = groups_table("2010-07-27", {2: tally(9, 9, 9), 3: tally(2, 0, 0)})
    out = reader.merged([short, full])
    assert out[2][0]["totals"] == tally(1, 0, 0) and out[3][0]["totals"] == tally(
        2, 0, 0
    )


def test_groups_are_derived_when_only_members_are_published():
    members = [
        ballot("a", "ГЕРБ", "for"),
        ballot("b", "ГЕРБ", "did_not_vote"),
        ballot("c", "БСП", "against"),
    ]
    vote = reader.roll_call(2, None, (members, "/pub/StenD/iv.xls"))
    assert vote["totals"] == tally(1, 1, 0)
    assert vote["data"] == {
        "totals": "members",
        "groups": "derived",
        "members": "complete",
    }
    assert vote["groups"][0] == {
        "name": "ГЕРБ",
        "for": 1,
        "against": 0,
        "abstained": 0,
        "did_not_vote": 1,
    }


def test_members_short_of_the_published_totals_are_partial():
    group = (
        {
            "at": "2020-04-14T10:00:00",
            "topic": "t",
            "totals": tally(3, 0, 0),
            "groups": [],
        },
        "/pub/StenD/gv.xls",
    )
    vote = reader.roll_call(
        2, group, ([ballot("a", "ГЕРБ", "for")], "/pub/StenD/iv.xls")
    )
    assert vote["data"]["members"] == "partial" and vote["data"]["members_short"] == 2


def test_a_vote_only_the_transcript_has_is_kept_in_place():
    filed = [
        reader.roll_call(n, None, ([ballot("a", "X", "for")] * k, "iv"))
        for n, k in ((2, 5), (3, 7))
    ]
    out = reader.attach(
        filed, [said(10, 5, 0, 0), said(20, 50, 50, 50), said(30, 7, 0, 0)], []
    )
    assert [v["number"] for v in out] == [2, None, 3]
    assert out[1]["data"]["totals"] == "transcript"


def test_a_mistyped_transcript_tally_is_not_a_second_vote():
    filed = [reader.roll_call(2, None, ([ballot("a", "X", "for")] * 120, "iv"))]
    out = reader.attach(filed, [said(10, 119, 0, 1)], [])
    assert [v["number"] for v in out] == [2]


def test_unmatched_votes_between_matched_ones_pair_up_in_order():
    """April 2020: the transcript announces both halls, the sheet only the main one; same vote, not a second one."""
    filed = [reader.roll_call(n, None, ([ballot("a", "X", "for")] * k, "iv")) for n, k in ((2, 5), (3, 91), (4, 7))]
    out = reader.attach(filed, [said(10, 5, 0, 0), said(20, 157, 0, 1), said(30, 7, 0, 0)], [])
    assert [v["number"] for v in out] == [2, 3, 4]
    assert out[1]["said"]["pos"] == 20


def test_a_result_read_out_again_is_not_a_vote():
    """April 2020: the chair announces the main hall's result, then both halls' together, with no new call to vote."""
    filed = [reader.roll_call(n, None, ([ballot("a", "X", "for")] * k, "iv")) for n, k in ((2, 90), (3, 7))]
    again = said(20, 157, 0, 1, span="По парламентарни групи: ГЕРБ – 78 за.")
    out = reader.attach(filed, [said(10, 90, 0, 0), again, said(30, 7, 0, 0)], [])
    assert [v["number"] for v in out] == [2, 3]


def test_a_sitting_listed_twice_for_one_day_shares_its_files(monkeypatch):
    """2015-06-26: one day, two sitting ids, files attached to only one."""
    listed = [{"t_id": 5407, "t_date": "2015-06-26"}, {"t_id": 5660, "t_date": "2015-06-26"}]
    monkeypatch.setattr(reader.fetch, "sittings", lambda y, m: listed if (y, m) == (2015, 6) else [])
    assert reader.neighbours(date(2015, 6, 26), 5660) == [5407]


def split(pos, hall, both):
    """2020-04: one hall's count, then both halls'."""
    return {**said(pos, *both), "hall": tally(*hall)}


def test_a_roll_call_of_one_hall_takes_both_halls_from_the_summary():
    one_hall = groups_table("2020-04-06", {56: tally(95, 0, 0)})["votes"][56]
    both = {"at": "2020-04-06T21:05:00", "topic": "t", "totals": tally(170, 0, 0),
            "groups": [{"name": "ГЕРБ", "for": 80, "against": 0, "abstained": 0, "voted": 80}]}
    summary = {"kind": "summary", "date": "2020-04-06", "source": "/pub/StenD/obobshtena.xls", "votes": {5: both}}
    members = [ballot(str(i), "ГЕРБ", "for") for i in range(95)]
    v = reader.attach([reader.roll_call(56, (one_hall, "/pub/StenD/gv.xls"), (members, "/pub/StenD/iv.xls"))],
                      [split(0, (95, 0, 0), (170, 0, 0))], [summary])
    assert v[0]["said"]["tally"]["voted"] == 170
    assert v[0]["totals"] == tally(170, 0, 0) and v[0]["groups"] == both["groups"]
    assert v[0]["data"] == {"totals": "groups", "groups": "published", "members": "partial", "members_short": 75}
    assert v[0]["sources"]["groups"].endswith("obobshtena.xls")


def test_a_group_table_of_both_halls_is_a_summary_whatever_its_heading():
    """2020-04-14: the summary is headed like any per-group sheet."""
    said_ = [split(0, (95, 0, 0), (170, 0, 0)), split(1, (90, 3, 0), (160, 40, 0))]
    assert reader.kind_of(groups_table("2020-04-14", {5: tally(170, 0, 0), 6: tally(160, 40, 0)}), said_) == "summary"
    assert reader.kind_of(groups_table("2020-04-14", {5: tally(95, 0, 0), 6: tally(90, 3, 0)}), said_) == "groups"


def test_a_question_voted_in_each_hall_in_turn_is_one_vote():
    """2020-04-14: the opposition's hall votes § 1 at 17:37, the governing parties' at 18:25; the chair announces both."""
    everyone = {"БСП": 70, "ГЕРБ": 93}

    def hall(n, group):
        k = everyone[group]
        g = groups_table("2020-04-14", {n: tally(k, 0, 0)})["votes"][n]
        g["groups"] = [{"name": group, "for": k, "against": 0, "abstained": 0, "voted": k}]
        listed = [ballot(f"{p}{i}", p, "for" if p == group else "did_not_vote") for p in everyone for i in range(everyone[p])]
        return reader.roll_call(n, (g, "/pub/StenD/gv.xls"), (listed, "/pub/StenD/iv.xls"))  # every MP, the other hall's as not voting
    out = reader.attach([hall(13, "БСП"), hall(50, "ГЕРБ")], [said(0, 70, 0, 0), split(1, (93, 0, 0), (163, 0, 0))], [])
    assert [v["number"] for v in out] == [50]
    assert out[0]["totals"] == tally(163, 0, 0)
    assert len(out[0]["members"]) == 163 and {b["vote"] for b in out[0]["members"]} == {"for"}
    assert [g["name"] for g in out[0]["groups"]] == ["БСП", "ГЕРБ"]
    assert out[0]["data"] == {"totals": "groups", "groups": "published", "members": "complete", "rounds": [13, 50]}


def not_served(path):
    raise reader.fetch.NotServed(f"https://www.parliament.bg{path}: HTTP 500")


def test_a_file_parliament_does_not_serve_is_a_warning(monkeypatch, capsys):
    monkeypatch.setattr(reader.fetch, "file", not_served)
    assert reader.heading("/upload/2023-12/missing.pdf") == ""
    assert "warning: https://www.parliament.bg/upload/2023-12/missing.pdf: HTTP 500; the sitting's votes are read without it" in capsys.readouterr().err


def test_a_sitting_parliament_does_not_serve_is_a_warning(monkeypatch, capsys):
    monkeypatch.setattr(reader.fetch, "sten", lambda sten_id: not_served(f"/api/v1/pl-sten/{sten_id}"))
    assert reader.neighbour_files(5365) == []
    assert "warning: https://www.parliament.bg/api/v1/pl-sten/5365: HTTP 500; its files are not searched for a neighbouring sitting's votes" in capsys.readouterr().err
