from parliament import bill_index
from parliament.bill_index import norm, passed_as

ACT = "Закон за изменение и допълнение на Търговския закон"


def test_a_bill_title_abbreviated_zid_matches_the_act():
    assert norm("ЗИД на Търговския закон") == norm(ACT)


def test_a_combined_bill_matches_the_act():
    assert norm("Общ законопроект за изменение и допълнение на Търговския закон") == norm(ACT)


def test_latin_look_alikes_in_a_bill_title_match_the_act():
    assert norm("Законoпроект за изменение и допълнение на Търговския закон") == norm(ACT)


def test_a_bill_names_the_acts_issue_when_number_and_year_agree():
    act = {"issue": 22, "year": 2015, "adopted_on": "2015-03-13"}
    assert passed_as({"L_Act_dv_iss": "22", "L_Act_dv_year": 2015, "L_Act_date2": "2015-03-13 00:00:00"}, act)
    assert not passed_as({"L_Act_dv_iss": "22", "L_Act_dv_year": 2016, "L_Act_date2": "2015-03-13 00:00:00"}, act)


def test_dashes_of_either_kind_match():
    assert norm("Закон за ратифициране на Меморандума 2021 – 2028 г.") == norm("Законопроект за ратифициране на Меморандума 2021 - 2028 г.")


def test_a_bill_title_citing_the_amended_laws_gazette_issue_matches_the_act():
    act = "Закон за допълнение на Закона за ратифициране на Конвенцията, влязъл в сила на 1 юни 2011 г."
    assert norm(act + " (ДВ, бр. 14 от 2016 г.)") == norm(act)


def test_an_amending_bill_matches_its_act_when_the_title_was_narrowed_on_adoption():
    assert norm("Законопроект за изменение и допълнение на Закона за акцизите") == norm("Закон за допълнение на Закона за акцизите")


def test_a_bill_whose_record_names_no_issue_yet_matches_an_act_adopted_the_same_day():
    act = {"issue": 89, "year": 2026, "adopted_on": "2026-09-25"}
    assert passed_as({"L_Act_dv_iss": "", "L_Act_dv_year": None, "L_Act_date2": "2026-09-25 00:00:00"}, act)
    assert not passed_as({"L_Act_dv_iss": "", "L_Act_dv_year": None, "L_Act_date2": "2026-09-18 00:00:00"}, act)
    assert not passed_as({"L_Act_dv_iss": "88", "L_Act_dv_year": 2026, "L_Act_date2": "2026-09-25 00:00:00"}, act)


def test_a_listed_bill_parliament_serves_no_record_for_was_not_passed_as_the_act():
    assert not passed_as({}, {"issue": 30, "year": 2024, "adopted_on": "2024-03-28"})


def test_a_combined_bill_titled_after_the_bills_it_merges_matches_the_act():
    title = (
        "Общ законопроект на приетите на 10.04.2025 г. на първо гласуване законопроект за изменение на Семейния кодекс, "
        "№ 51-454-01-50, внесен от Костадин Тодоров Костадинов и група народни представители на 19.12.2024 г.;законопроект за "
        "изменение и допълнение на Семейния кодекс, № 51-454-01-52, изготвен на основание чл. 77, ал. 2 от ПОДНС"
    )
    assert norm(title) == norm("Закон за изменение и допълнение на Семейния кодекс")
    title = "Общ законопроект на приетите на първо гласуване на 6 март 2024 г. законопроект за изменение и допълнение на Закона за здравето, № 49-354-01-20, внесен от Васил"
    assert norm(title) == norm("Закон за изменение и допълнение на Закона за здравето")


def test_a_listed_bill_parliament_serves_no_record_for_is_a_warning(monkeypatch, capsys):
    monkeypatch.setattr(bill_index.fetch, "bill", lambda bill_id, published: {})
    assert bill_index.record(165221, None) == {}
    assert "warning: bill 165221 is listed, but parliament.bg serves an empty record for it" in capsys.readouterr().err


def test_a_bill_naming_no_issue_yet_was_passed_as_an_act_without_text_published_within_30_days():
    """The president promulgates within 15 days of adoption, the Gazette publishes within 15 more."""
    bill = {"L_Act_dv_iss": "", "L_Act_date2": "2026-03-12 00:00:00"}
    assert passed_as(bill, {"adopted_on": None, "published_on": "2026-03-27"})
    assert not passed_as(bill, {"adopted_on": None, "published_on": "2026-04-27"})
    assert not passed_as(bill, {"adopted_on": None, "published_on": "2026-03-11"})


def test_a_like_titled_bill_adopted_long_before_an_act_without_text_says_so():
    bill = {"L_Act_dv_iss": "", "L_Act_date2": "2026-03-12 00:00:00"}
    assert bill_index.mismatch(bill, {"adopted_on": None, "published_on": "2026-04-27"}) == (
        "it names no Gazette issue yet and was adopted on 2026-03-12, not within 30 days before the act was published on 2026-04-27")


def test_a_like_titled_bill_naming_no_issue_misses_an_act_adopted_another_day():
    bill = {"L_Act_dv_iss": "", "L_Act_date2": "2026-03-12 00:00:00"}
    assert bill_index.mismatch(bill, {"adopted_on": "2026-03-19"}) == "it names no Gazette issue yet and was adopted on 2026-03-12, the act on 2026-03-19"


def test_a_like_titled_bill_with_no_adoption_date_says_so():
    bill = {"L_Act_dv_iss": "", "L_Act_date2": "0001-01-01 00:00:00"}
    assert bill_index.mismatch(bill, {"adopted_on": "2023-12-07"}) == "it names no Gazette issue or adoption date yet"
