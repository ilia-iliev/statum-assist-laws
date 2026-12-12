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
