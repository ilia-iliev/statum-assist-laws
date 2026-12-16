from parliament import provisions


def vote(
    id, plenary, kind="text", result="adopted", revote=False, reading="second", topic=None
):
    """A vote record as bill_votes.vote_record stores it: no topic or motion when the sitting had none."""
    rec = {
        "id": id,
        "reading": reading,
        "kind": kind,
        "result": result,
        "revote": revote,
        "topic": topic,
        "scope": {
            "kind": "provisions",
            "provisions": [{"bill": None, "plenary": p} for p in plenary],
        },
    }
    return {k: v for k, v in rec.items() if v is not None}


def test_each_paragraph_gets_the_votes_that_adopted_its_text():
    votes = [
        vote("1", []),
        vote("2", ["§ 1"], kind="proposal", result="rejected"),
        vote("3", ["§ 1"]),
        vote("4", [None], result="rejected"),
        vote("5", ["§ 2", "§ 3"]),
    ]
    assert provisions.link(["§ 1", "§ 2", "§ 3"], votes) == (
        [
            {"provision": "§ 1", "votes": ["3"], "related": ["2"]},
            {"provision": "§ 2", "votes": ["5"], "related": []},
            {"provision": "§ 3", "votes": ["5"], "related": []},
        ],
        [],
    )


def test_a_revote_replaces_the_vote_it_repeats():
    votes = [vote("7", ["§ 5"]), vote("8", ["§ 5"], revote=True)]
    assert provisions.link(["§ 5"], votes)[0] == [
        {"provision": "§ 5", "votes": ["8"], "related": ["7"]}
    ]


def test_a_rejected_revote_replaces_a_vote_announced_as_adopted():
    """11158-18: for 22, against 163, announced 'прието'; the revote 11158-19 rejects it."""
    topic = "ЗИД на Изборния кодекс – второ гласуване - параграф 2 - Вариант І"
    votes = [
        vote("18", ["§ 2"], topic=topic),
        vote(
            "19",
            ["§ 2"],
            result="rejected",
            revote=True,
            topic=topic + " - прегласуване",
        ),
        vote(
            "20",
            ["§ 2"],
            topic="ЗИД на Изборния кодекс – второ гласуване - параграф 2 - Вариант ІІ",
        ),
    ]
    assert provisions.link(["§ 2"], votes)[0] == [
        {"provision": "§ 2", "votes": ["20"], "related": ["18", "19"]}
    ]


def test_a_revote_on_one_part_keeps_the_votes_on_the_other_parts():
    topic = "Закон - второ гласуване - параграф 4 - нов - "
    votes = [
        vote("26", ["§ 4"], topic=topic + "ал. 1, ал. 2 и ал. 3"),
        vote("27", ["§ 4"], topic=topic + "ал. 4"),
        vote("28", ["§ 4"], revote=True, topic=topic + "ал. 4 - прегласуване"),
        vote("29", ["§ 4"], topic=topic + "ал. 5"),
    ]
    assert provisions.link(["§ 4"], votes)[0] == [
        {"provision": "§ 4", "votes": ["26", "28", "29"], "related": ["27"]}
    ]


def test_a_paragraph_voted_in_parts_keeps_every_part():
    votes = [vote("51", ["§ 24"]), vote("52", ["§ 24"])]
    assert provisions.link(["§ 24"], votes)[0] == [
        {"provision": "§ 24", "votes": ["51", "52"], "related": []}
    ]


def test_a_single_article_act_takes_the_votes_naming_no_paragraph():
    votes = [vote("1", [], reading="first"), vote("2", [])]
    assert provisions.link(["член единствен"], votes)[0] == [
        {"provision": "член единствен", "votes": ["2"], "related": []}
    ]


def test_a_title_vote_does_not_adopt_the_sole_paragraph():
    title = vote("11106-6", [], topic="ЗД - второ гласуване - наименование")
    text = vote("11106-8", ["параграф единствен"])
    assert provisions.link(["параграф единствен"], [title, text]) == (
        [{"provision": "параграф единствен", "votes": ["11106-8"], "related": []}], []
    )
    assert provisions.link(["параграф единствен"], [title])[0] is None


def test_a_title_vote_identified_only_by_the_chair_is_not_a_text_vote():
    title = vote("1", [])
    title["motion"] = "Подлагам на гласуване наименованието на законопроекта."
    assert provisions.link(["член единствен"], [title])[0] is None


def test_an_unnumbered_proposal_is_not_about_the_sole_paragraph_by_default():
    text = vote("11107-6", ["параграф единствен"], topic="наименование, параграф единствен")
    proposal = vote("11107-7", [], kind="proposal", result="rejected")
    assert provisions.link(["параграф единствен"], [text, proposal]) == (
        [{"provision": "параграф единствен", "votes": ["11107-6"], "related": []}], []
    )


def test_gaps_and_strays_are_issues():
    votes = [vote("1", ["§ 1"]), vote("2", ["§ 4"]), vote("3", [None])]
    assert provisions.link(["§ 1", "§ 2"], votes) == (
        None,
        [
            "§ 2: no vote adopted its text",
            "2: adopted § 4, which the act does not have",
            "3: adopted a bill paragraph the report drops",
        ],
    )


def test_no_gazette_text_is_an_issue():
    assert provisions.link(None, [vote("1", [])]) == (
        None,
        ["no Gazette text to check against"],
    )


def test_gazette_text_without_provisions_is_an_issue():
    assert provisions.link([], [vote("1", [])]) == (
        None,
        ["no provisions found in the Gazette text"],
    )


def test_a_revote_that_repeats_nothing_is_an_issue():
    votes = [vote("32", ["§ 5"]), vote("33", [], revote=True)]
    assert provisions.link(["§ 5"], votes) == (
        None,
        ["33: no earlier vote matches this revote"],
    )


def test_the_gazette_numbers_without_what_the_plenary_voted_down():
    votes = [
        vote("1", ["§ 1"]),
        vote("2", ["§ 2"], kind="proposal", result="rejected"),
        vote("3", ["§ 2"], result="rejected"),
        vote("4", ["§ 3", "§ 4"]),
        vote("5", ["§ 3"], result="rejected"),
    ]
    assert provisions.link(["§ 1", "§ 2", "§ 3"], votes) == (
        [
            {"provision": "§ 1", "votes": ["1"], "related": []},
            {"provision": "§ 2", "votes": ["4"], "related": ["5"]},
            {"provision": "§ 3", "votes": ["4"], "related": []},
        ],
        [],
    )


def test_a_paragraph_the_plenary_drops_on_a_proposal_moves_the_rest_up():
    votes = [
        vote("1", ["§ 1"]),
        vote(
            "2",
            ["§ 2"],
            kind="proposal",
            topic="ЗИД - второ гласуване - параграф 2 - предложение от Х за отпадане",
        ),
        vote("3", ["§ 3"]),
    ]
    assert provisions.link(["§ 1", "§ 2"], votes) == (
        [
            {"provision": "§ 1", "votes": ["1"], "related": []},
            {"provision": "§ 2", "votes": ["3"], "related": []},
        ],
        [],
    )


def test_a_paragraph_the_plenary_adds_on_a_proposal_is_an_issue():
    votes = [
        vote("1", ["§ 1"]),
        vote(
            "2",
            [],
            kind="proposal",
            topic="ЗИД - второ гласуване - параграф ....№51-654-04-41 - предложение от Х",
        ),
    ]
    assert provisions.link(["§ 1"], votes) == (
        None,
        ["2: the plenary adopted a new paragraph the report does not number"],
    )


def test_a_revote_matches_the_vote_with_the_same_topic():
    votes = [
        vote(
            "1",
            [None],
            kind="proposal",
            result="rejected",
            topic="Закон - второ гласуване - параграф 43а - предложение от Х",
        ),
        vote(
            "2",
            ["§ 43а"],
            kind="proposal",
            result="rejected",
            revote=True,
            topic="Закон - второ гласуване - параграф 43а - предложение от Х - прегласуване",
        ),
    ]
    assert list(provisions.orphan_revotes(votes)) == []


def test_a_bill_paragraph_the_committee_dropped_does_not_move_the_rest():
    dropped = vote("2", ["§ 45"], result="rejected")
    dropped["motion"] = (
        "подлагам на гласуване § 45 по вносител, който Комисията предлага да бъде отхвърлен"
    )
    votes = [vote("1", ["§ 44"]), dropped, vote("3", ["§ 46"])]
    assert provisions.link(["§ 44", "§ 46"], votes)[1] == []


def test_an_adopted_proposal_decides_a_paragraph_no_text_vote_adopted():
    votes = [
        vote("1", ["§ 55"]),
        vote("2", ["§ 56"], kind="proposal"),
        vote("3", ["§ 55"], kind="proposal"),
    ]
    assert provisions.link(["§ 55", "§ 56"], votes) == (
        [
            {"provision": "§ 55", "votes": ["1"], "related": ["3"]},
            {"provision": "§ 56", "votes": ["2"], "related": []},
        ],
        [],
    )


def test_a_vote_after_a_veto_readopts_the_returned_provisions_by_their_gazette_numbers():
    votes = [
        vote("1", ["§ 1"]),
        vote("2", ["§ 2"], result="rejected"),
        vote("3", ["§ 3"]),
        vote("4", ["§ 2"], reading="after_veto"),
        vote("5", ["§ 2"], reading="after_veto", revote=True),
    ]
    assert provisions.link(["§ 1", "§ 2"], votes) == (
        [
            {"provision": "§ 1", "votes": ["1"], "related": []},
            {"provision": "§ 2", "votes": ["3", "5"], "related": ["4"]},
        ],
        [],
    )


def test_wording_places_committee_provisions_after_one_the_plenary_added():
    committee = vote("47", [], topic="параграф 10 - 11 - нови")
    committee["scope"]["provisions"] = [
        {"bill": None, "plenary": "§ 10"},
        {"bill": None, "plenary": "§ 11"},
    ]
    kept = vote("49", [])
    kept["scope"]["provisions"] = [{"bill": "§ 4", "plenary": "§ 12"}]
    stated = vote("50", [])
    stated["scope"]["provisions"] = [
        {"bill": "§ 5", "plenary": "§ 14"}
    ]  # the chair renumbered it on the floor
    added = vote("44", [], kind="proposal")
    placement = provisions.Placement(
        placed={"§ 10": "§ 11", "§ 11": "§ 12", "§ 12": "§ 13", "§ 13": "§ 14"},
        moved={"§ 4": "§ 12", "§ 5": "§ 13"},
        created={"§ 10", "§ 11"},
        floor={"44": ["§ 10"]},
    )
    linked, issues = provisions.link(
        ["§ 10", "§ 11", "§ 12", "§ 13", "§ 14"],
        [added, committee, kept, stated],
        placement,
    )
    assert issues == []
    assert [(p["provision"], p["votes"]) for p in linked] == [
        ("§ 10", ["44"]),
        ("§ 11", ["47"]),
        ("§ 12", ["47"]),
        ("§ 13", ["49"]),
        ("§ 14", ["50"]),
    ]
