from parliament import tables

MEMBERS = [
    ["Регистрации и гласувания от:", "27-11-2020", "", "", "", "", ""],
    ["", "", "", "", "1", "2", "3"],
    ["АННА ВАСИЛЕВА", "", "1465", "ГЕРБ", "онлайн", "онлайн +", "0"],
    ["ИВАН ПЕТРОВ", "", "1300", "БСП", "П", "-", "="],
    ["МАРИЯ ИВАНОВА", "", "1301", "БСП", "О", "0", ""],
]

GROUPS = [
    [
        "Номер (2) ГЛАСУВАНЕ проведено на 27-11-2020 10:05 по тема Закон за X",
        "",
        "",
        "",
        "",
    ],
    ["ПГ", "За", "Против", "Въздържали се", "Гласували"],
    ["Общо:", "1", "1", "0", "2"],
    ["ГЕРБ", "0", "0", "0", "0"],
    [
        "Номер (2) ГЛАСУВАНЕ проведено на 27-11-2020 10:05 по тема Закон за X",
        "",
        "",
        "",
        "",
    ],
    ["ПГ", "За", "Против", "Въздържали се", "Гласували"],
    ["Общо: система за гласуване + онлайн", "2", "1", "0", "3"],
    ["ГЕРБ", "1", "0", "0", "1"],
]


def test_members_count_online_votes_and_drop_registrations():
    t = tables.table(MEMBERS)
    assert t["kind"] == "members" and t["date"] == "2020-11-27"
    assert list(t["votes"]) == [2, 3]
    assert tables.tally(t["votes"][2]) == {
        "for": 1,
        "against": 1,
        "abstained": 0,
        "voted": 2,
    }
    anna = t["votes"][2][0]
    assert anna == {
        "id": "1465",
        "name": "АННА ВАСИЛЕВА",
        "group": "ГЕРБ",
        "vote": "for",
    }


def test_groups_count_online_votes_when_a_vote_repeats_with_them():
    t = tables.table(GROUPS)
    assert t["kind"] == "groups" and t["date"] == "2020-11-27"
    vote = t["votes"][2]
    assert vote["totals"]["voted"] == 3 and "hall_totals" not in vote
    assert vote["groups"] == [
        {"name": "ГЕРБ", "for": 1, "against": 0, "abstained": 0, "voted": 1}
    ]


def test_members_sheet_with_only_a_registration_has_no_votes():
    t = tables.table(MEMBERS[:2] + [r[:5] for r in MEMBERS[2:]])
    assert t["votes"] == {}
