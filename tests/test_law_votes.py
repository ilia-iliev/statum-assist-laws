import json
from functools import cache

from parliament import law_votes
from parliament.act_votes import OUT


@cache
def law(code):
    return law_votes.law(code)


ACTS = {a["gazette"]["material_id"]: a for a in json.loads(law_votes.ACTS.read_text())["acts"]}
IK_ACT, ZSV_ACT, ZKI_ACT = "245132", "244426", "244694"  # бр. 71: ЗИД на ИК; бр. 60: ЗИД на ЗСВ; бр. 67: ЗИД на ЗКИ


@cache
def act_changes(code, material_id):
    """The changes the act's Gazette issue made to the law."""
    return [c for c in law_votes.law_changes(code) if law_votes.made_in(c, ACTS[material_id])]


def changes(code):
    """The changes to the law by its act of the concept page's first laws."""
    return act_changes(code, {"IK": IK_ACT, "ZSV": ZSV_ACT, "ZKI": ZKI_ACT}[code])


def change(code, heading):
    return next(c for c in changes(code) if c["heading"] == heading)


def votes_of(c):
    return [v for p in c["provisions"] for v in p["votes"]]


def test_targets_read_ranges_and_lists():
    assert law_votes.targets("Създават се чл. 6а – 6г:\n„Чл. 6а. ...") == {
        "чл. 6а",
        "чл. 6б",
        "чл. 6в",
        "чл. 6г",
    }
    assert law_votes.targets("Членове 33 и 34 се отменят.") == {"чл. 33", "чл. 34"}
    assert law_votes.targets(
        "Създава се глава четиринадесета „а“ с чл. 151б и 151в:\n„Глава"
    ) == {"чл. 151б", "чл. 151в"}
    assert law_votes.targets(
        "В чл. 2, ал. 10 думите „чл. 29б“ се заменят с „чл. 28н“."
    ) == {"чл. 2"}
    assert law_votes.targets(
        "В допълнителните разпоредби се правят следните изменения:\n1. В § 1:\nа) точка 35"
    ) == {"§ 1"}


def test_targets_leave_out_other_laws_and_the_acts_own_provisions():
    assert (
        law_votes.targets(
            "В Закона за енергетиката (обн., ДВ, бр. 107 от 2003 г.) в чл. 3 ..."
        )
        == set()
    )
    assert (
        law_votes.targets("(1) Параграфи 5 и 7 влизат в сила от 1 януари 2027 г.")
        == set()
    )


def test_changes_group_lines_by_article_and_leave_out_moved_lines():
    before = [
        "## Член 1.",
        "(1) Старо.",
        "## Член 2.",
        "Текст.",
        "## Член 3.",
        "Местен.",
    ]
    after = ["## Член 1.", "(1) Ново.", "## Член 2.", "Местен.", "Текст.", "## Член 3."]
    found = [
        (c["heading"], c["removed"], c["added"])
        for c in law_votes.changes(before, after)
    ]
    assert found == [("Член 1", ["(1) Старо."], ["(1) Ново."])]


def test_a_section_title_goes_with_the_article_after_it():
    lines = ["## Член 5.", "Текст.", "## Раздел II. Нов", "## Член 6а."]
    assert [h for _, h in law_votes.places(lines)] == [
        "Член 5",
        "Член 5",
        "Член 6а",
        "Член 6а",
    ]


def test_a_change_links_to_the_vote_on_its_paragraph_renumbered_by_the_committee():
    c = change("ZSV", "Член 145")  # bill § 11 "който става § 18"
    assert [p["provision"] for p in c["provisions"]] == ["§ 18"]
    assert votes_of(c) == ["11144-15"]


def test_a_change_links_to_the_adopted_variant_not_one_the_chair_misannounced():
    c = change("IK", "Член 11")  # § 2 Вариант I: 22 for, 163 against, announced adopted, revoted and rejected
    assert votes_of(c) == ["11158-20"]


def test_the_vote_carries_the_counts_by_group_of_its_record():
    v = law("ZSV")["votes"]["11144-15"]
    assert v["totals"] == {"for": 180, "against": 0, "abstained": 0, "did_not_vote": 60}
    assert {g["name"]: g["for"] for g in v["groups"]} == {
        "ПБ": 119,
        "ГЕРБ - СДС": 16,
        "ДПС": 6,
        "ДБ": 17,
        "ПП": 11,
        "ВЪЗРАЖДАНЕ": 11,
    }
    assert v["groups"] == json.loads((OUT / "11144-15.json").read_text())["groups"]


def test_a_vote_without_a_roll_call_topic_or_group_counts_has_none(tmp_path, monkeypatch):
    monkeypatch.setattr(law_votes, "OUT", tmp_path)
    record = {"id": "1-1", "sitting_id": 1, "event_number": 1, "voted_at": "2023-12-01", "result": "adopted", "totals": {}, "sources": {}}
    (tmp_path / "1-1.json").write_text(json.dumps(record))
    assert law_votes.vote("1-1") == {**record, "topic": None, "groups": None}


def test_a_paragraph_voted_in_parts_links_to_each_vote():
    assert votes_of(change("ZSV", "Член 173")) == ["11144-22", "11144-23"]


def test_changes_link_to_votes_across_sittings():
    sittings = {
        law("ZSV")["votes"][v]["sitting_id"]
        for c in changes("ZSV")
        for v in votes_of(c)
    }
    assert sittings == {11143, 11144}


def test_many_changes_link_to_their_own_votes_in_one_sitting():
    found = {v for c in changes("IK") for v in votes_of(c)}
    assert len(found) == 50
    assert {law("IK")["votes"][v]["sitting_id"] for v in found} == {11158}


def test_one_vote_on_a_block_links_to_every_change_in_it():
    found = [v for c in changes("ZKI") for v in votes_of(c)]
    assert found.count("11149-3") > 80


def test_an_act_coming_into_force_in_stages_shows_each_stage():
    assert {c["in_force"] for c in changes("ZKI")} == {
        "2026-07-24",
        "2027-01-11",
    }


def test_every_change_links_to_a_vote():
    unlinked = [(entry["code"], c["heading"]) for entry in law_votes.build() for c in entry["changes"] if not votes_of(c)]
    assert unlinked == []


GPK_ACT, CORRUPTION, REVENUE = "246208", "243769", "242170"  # бр. 92: ЗИД на ГПК; бр. 51: ЗПКЛЗПД; бр. 30: ЗИД на ЗСПИРП


def test_an_act_changes_its_own_law_and_the_laws_its_paragraphs_name():
    assert {"GPK", "ZSV"} <= set(law_votes.amended(ACTS[GPK_ACT]))  # the Gazette's target laws leave out the ГПК
    assert {"NK2", "ZSV", "ZKI"} <= set(law_votes.amended(ACTS[CORRUPTION]))  # the Gazette lists none


def test_an_act_whose_title_ends_in_another_laws_title_does_not_change_it():
    assert "ZBNZK2" not in law_votes.amended(ACTS[REVENUE])  # "... и закона за бюджета на НЗОК за 2026 г."


def test_a_law_shows_the_changes_of_every_act_that_changed_it():
    found = law("ZSV")
    assert {ZSV_ACT, GPK_ACT, CORRUPTION} <= set(found["acts"])
    assert {p["act"] for c in found["changes"] for p in c["provisions"]} == set(found["acts"])


def made(code, material_id):
    """[(article, [(act, paragraph)])] of the changes an act's issue made to a law."""
    return [
        (c["heading"], [(p["act"], p["provision"]) for p in c["provisions"]])
        for c in act_changes(code, material_id)
    ]


def test_targets_read_an_article_list_after_a_long_quoted_name():
    assert law_votes.targets(
        "Създава се глава четиринадесета с наименование „Отчетност и контрол върху дейността на Сметната палата“"
        " с чл. 127 – 130:\n\n„Глава четиринадесета"
    ) == {"чл. 127", "чл. 128", "чл. 129", "чл. 130"}


def test_a_paragraph_citing_a_recent_law_without_promulgation_changes_that_law():
    text = " В Закона за насърчаване на научните изследвания и иновациите (ДВ, бр. 39 от 2024 г.) се правят следните изменения:\n\n1. В чл. 28, ал. 10, т. 4 думите „а“ се заменят със „б“.\n"
    assert law_votes.targets(text) == set()
    assert law_votes.scope(text, "Закон за насърчаване на научните изследвания и иновациите", own=False) == ({"чл. 28"}, set())


def test_a_paragraph_changing_another_law_names_the_articles_of_each_point():
    text = (
        " В Закона за обществените поръчки (обн., ДВ, бр. 13 от 2016 г.; изм., бр. 16 от 2026 г.) се правят следните изменения:\n\n"
        "1. В чл. 38, ал. 4 думите „министъра на електронното управление“ се заменят с „министъра на иновациите“.\n\n"
        "2. Член 47а се изменя така:\n\n„Чл. 47а. (1) Текст по чл. 12.\n\n2. Точка по чл. 13.“\n"
    )
    assert law_votes.scope(text, "Закон за обществените поръчки", own=False) == ({"чл. 38", "чл. 47а"}, set())
    assert law_votes.scope(text, "Закон за защита на потребителите", own=True) == (set(), set())


def test_a_paragraph_changing_another_law_names_it_in_the_genitive():
    assert law_votes.scope(
        " В Закона за данъците върху доходите на физическите лица (обн., ДВ, бр. 95 от 2006 г.) в чл. 73а, ал. 1 ...",
        "ЗАКОН ЗА ДАНЪЦИТЕ ВЪРХУ ДОХОДИТЕ НА ФИЗИЧЕСКИТЕ ЛИЦА", own=False,
    ) == ({"чл. 73а"}, set())
    assert law_votes.scope(
        " В Изборния кодекс (обн., ДВ, бр. 19 от 2014 г.) се създава чл. 5а:\n„Чл. 5а.", "Изборен кодекс", own=False
    ) == ({"чл. 5а"}, set())


def test_a_paragraph_changing_words_everywhere_in_a_law_names_them():
    assert law_votes.scope(
        " В Закона за защита на потребителите (обн., ДВ, бр. 99 от 2005 г.) навсякъде думите „министъра на икономиката“"
        " се заменят с „министъра на икономиката и инвестициите“.",
        "Закон за защита на потребителите", own=False,
    ) == (set(), {"министъра на икономиката", "министъра на икономиката и инвестициите"})


SP, INVEST, OIL = "241044", "243857", "243856"  # бр. 16: ЗИД на ЗСП; бр. 55: ЗИД на ЗНИ, ЗИД на ЗАРИДСНПНП


def test_an_act_changing_another_law_links_its_paragraph_on_that_law_not_its_own_paragraphs():
    assert made("ZNNII", SP) == [("Член 28", [(SP, "§ 82")]), ("Член 55", [(SP, "§ 82")])]


def test_a_later_act_rewriting_lines_the_act_changed_is_not_the_act():
    assert {c["in_force"] for c in act_changes("ZNNII", SP)} == {"2026-02-10"}


def test_acts_that_came_into_force_on_one_day_keep_their_own_changes():
    taxes, procedure = "242046", "245886"  # бр. 30 and бр. 85, both in ZDDFL's version of 2026-01-01
    assert made("ZDDFL", procedure) == [("Член 73а", [(procedure, "§ 32")])]
    assert "Член 73а" not in dict(made("ZDDFL", taxes))


def test_two_acts_of_one_issue_changing_a_law_each_link_their_changes():
    found = dict(made("ZARIDS", OIL))
    assert found["Член 4"] == [(OIL, "§ 1"), (INVEST, "§ 58")]  # т. 10; the ministry's name
    assert found["Член 5"] == [(INVEST, "§ 58")]


def test_a_chapter_with_a_long_name_links_its_articles():
    assert ("Член 128", [(SP, "§ 22")]) in made("ZSP", SP)


def test_a_change_the_law_notes_no_act_on_links_to_the_paragraph_naming_it():
    assert votes_of(change("IK", "§ 1")) == ["11158-141"]  # § 63 adds words to § 1, т. 15; the law notes it nowhere


def test_points_are_read_past_a_quote_the_gazette_leaves_open():
    text = (  # бр. 71 от 2026 г., § 64: „Комисията за финансов надзор, наричана ... is never closed
        " В Закона за пазарите на финансови инструменти (обн., ДВ, бр. 15 от 2018 г.) се правят следните изменения:\n\n"
        "1. В чл. 3:\n\nа) в ал. 1 думите „Комисията („комисията“)“ се заменят с „Комисията, наричана „Комисията“;\n\n"
        "2. Член 4а се изменя така:\n\n„Чл. 4а. (1) Текст:\n\n1. точка по чл. 9;\n\n2. точка.“\n\n"
        ",,г) доходи;“.\n\n"
        "3. В чл. 5 думите „а“ се заличават.\n"
    )
    assert law_votes.scope(text, "Закон за пазарите на финансови инструменти", own=False) == (
        {"чл. 3", "чл. 4а", "чл. 5"},
        set(),
    )


def test_a_point_changing_words_in_the_rest_of_the_law_names_them():
    text = (
        " В Закона за пазарите на финансови инструменти (обн., ДВ, бр. 15 от 2018 г.) се правят следните изменения:\n\n"
        "1. В чл. 3 думата „комисията“ се заменя с „Комисията“.\n\n"
        "2. В останалите текстове на закона думата „комисията“ се заменя с „Комисията“.\n"
    )
    assert law_votes.scope(text, "Закон за пазарите на финансови инструменти", own=False) == (
        {"чл. 3"},
        {"комисията", "Комисията"},
    )


def test_a_paragraph_changing_words_everywhere_links_only_changes_that_swap_them(monkeypatch):
    texts = {"§ 1": " В чл. 5 думата „срок“ се заменя с „период“.", "§ 2": " Навсякъде думите „Комисията“ се заменят с „КФН“."}
    monkeypatch.setattr(law_votes, "gazette_texts", lambda act: texts)
    act = {"title": "Закон за изменение на Закона за X", "provisions": [], "gazette": {"issue": 1, "year": 2026}}
    keeps = {"section": {"name": "", "act": ""}, "heading": "Член 5", "removed": ["Комисията дава срок."], "added": ["Комисията дава период."]}
    swaps = keeps | {"heading": "Член 6", "removed": ["Комисията реши."], "added": ["КФН реши."]}
    assert law_votes.made_by(keeps, act, "Закон за X") == ["§ 1"]
    assert law_votes.made_by(swaps, act, "Закон за X") == ["§ 2"]


def test_a_law_renamed_is_named_without_the_note_on_its_title():
    title = "Закон за отнемане на незаконно придобитото имущество (загл. изм. - дв, бр. 84 от 2023 г., в сила от 06.10.2023 г.)"
    assert law_votes.scope(
        " В Закона за отнемане на незаконно придобитото имущество (ДВ, бр. 38 от 2018 г.) в чл. 24 ...", title, own=False
    ) == ({"чл. 24"}, set())


def test_a_law_named_with_another_preposition_is_named():
    assert law_votes.scope(
        " В Кодекса на застраховането (ДВ, бр. 102 от 2015 г.) в чл. 471, ал. 2 се създават т. 7 и 8:\n\n„7. превози;“",
        "Кодекс за застраховането", own=False,
    ) == ({"чл. 471"}, set())


def test_points_naming_paragraphs_in_words_name_them():
    text = (
        " В допълнителните разпоредби се правят следните изменения и допълнения:\n\n"
        "1. Параграф 2 се изменя така:\n\n„§ 2. Текст по чл. 5.“\n\n"
        "2. В § 3 думата „стоки“ се заменя с „продукти“.\n\n3. Параграфи 4 – 6 се отменят.\n"
    )
    assert law_votes.scope(text, "Закон за защита на потребителите", own=True) == (
        {"§ 2", "§ 3", "§ 4", "§ 5", "§ 6"},
        set(),
    )


def test_words_changed_everywhere_are_found_at_the_start_of_a_sentence(monkeypatch):
    texts = {"§ 1": " Навсякъде думите „министърът на икономиката“ се заменят с „министърът на икономиката и инвестициите“."}
    monkeypatch.setattr(law_votes, "gazette_texts", lambda act: texts)
    act = {"title": "Закон за изменение на Закона за X", "provisions": [], "gazette": {"issue": 1, "year": 2026}}
    change = {"section": {"name": "", "act": ""}, "heading": "Член 6", "removed": ["Министърът на икономиката реши."],
              "added": ["Министърът на икономиката и инвестициите реши."]}
    assert law_votes.made_by(change, act, "Закон за X") == ["§ 1"]


def test_words_changed_everywhere_only_in_case_are_found(monkeypatch):
    texts = {"§ 1": " В останалите текстове на закона думата „комисията“ се заменя с „Комисията“."}
    monkeypatch.setattr(law_votes, "gazette_texts", lambda act: texts)
    act = {"title": "Закон за изменение на Закона за X", "provisions": [], "gazette": {"issue": 1, "year": 2026}}
    change = {"section": {"name": "", "act": ""}, "heading": "Член 6", "removed": ["Решение на комисията."],
              "added": ["Решение на Комисията."]}
    assert law_votes.made_by(change, act, "Закон за X") == ["§ 1"]


def test_a_line_that_only_gains_a_note_is_no_change():
    assert "Член 37" not in [c["heading"] for c in changes("ZSV")]  # ал. 9 notes бр. 60; its words stay


def test_a_point_naming_no_article_names_them_in_its_lettered_points():
    text = (
        " В Закона за движението по пътищата (ДВ, бр. 20 от 1999 г.) се правят следните изменения:\n\n"
        "1. Създава се глава пета „а“ с чл. 170г и 170д:\n\n„Глава пета „а“\n\nМЕРКИ\n\nЧл. 170г. Текст:\n\n2. В чл. 9 текст.“\n\n"
        "2. В допълнителните разпоредби:\n\nа) в § 6б думата „х“ се заменя с „у“;\n\nб) параграф 6в се изменя така:\n\n„§ 6в. Текст.“\n"
    )
    assert law_votes.scope(text, "ЗАКОН ЗА ДВИЖЕНИЕТО ПО ПЪТИЩАТА", own=False) == (
        {"чл. 170г", "чл. 170д", "§ 6б", "§ 6в"},
        set(),
    )


def test_targets_read_an_article_lettered_in_latin():
    assert law_votes.targets(" В чл. 35a се правят следните изменения и допълнения:") == {"чл. 35а"}  # бр. 67, § 32


def test_an_annex_is_a_heading_of_its_own():
    lines = ["## § 84.", "Параграф 9 влиза в сила.", "Приложение № 3 към чл. 156, т. 3 (Изм. - ДВ, бр. 1 от 2020 г.)", "1. Ред."]
    annex = "Приложение № 3 към чл. 156, т. 3"
    assert [h for _, h in law_votes.places(lines)] == ["§ 84", "§ 84", annex, annex]


def test_targets_read_an_annex():
    assert law_votes.targets("Приложение № 3 към чл. 156, т. 3 се изменя така:\n„Приложение № 3") == {"приложение № 3"}
    assert law_votes.targets("В приложението към чл. 9, ал. 1, т. 2 в т. 10 накрая се добавя „и“.") == {
        "приложение към чл. 9"
    }
    assert law_votes.target("Приложение № 2А към чл. 14, т. 2") == "приложение № 2а"


def test_a_change_to_an_annex_links_to_the_paragraph_changing_it():
    budget = "245041"  # бр. 69: § 37 adds to т. 10 of ZOARAK's annex, the line after the law's last paragraph
    assert made("ZOARAK", budget) == [("Приложение към чл. 9, ал. 1, т. 2", [(budget, "§ 37")])]


def test_a_change_with_no_note_goes_to_the_paragraph_putting_in_its_words_not_one_naming_its_article():
    offer, funds = "241742", "245131"  # бр. 25 and бр. 71, both in ZPFI's version of 2026-08-07; both change § 2

    def adding(material_id, words):
        return [c["heading"] for c in act_changes("ZPFI", material_id) if any(words in t for t in c["added"])]

    assert adding(offer, "2024/2811") == []
    assert adding(funds, "2024/2811") == ["§ 2"]


def test_a_change_made_on_a_day_two_issues_came_into_force_is_shown_once():
    cards = [(c["heading"], c["removed"], c["added"]) for c in law("ZPFI")["changes"]]
    assert [c for c in cards if cards.count(c) > 1] == []
