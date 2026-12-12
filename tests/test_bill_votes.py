from parliament.bill_votes import foreign, procedural, reading_of

TREATY = "Ратификация на Изменение №1 към Рамковото споразумение относно Програмата за индустриално сътрудничество F-16 блок 70"


def roll_call(topic):
    return {"topic": topic, "said": None}


def test_a_procedure_word_in_the_bills_own_title_is_not_a_procedure():
    assert not procedural(roll_call(TREATY + " - второ гласуване"))


def test_a_procedure_after_the_reading_is_one():
    assert procedural(roll_call(TREATY + " - първо гласуване - процедура за второ гласуване"))


def test_a_bill_signature_ending_in_one_digit_is_our_bill():
    vote = {"topic": "ЗИД на Закона за управление на отпадъците – първо гласуване",
            "said": {"motion": "поставям на първо гласуване Законопроект ..., с регистрационен № 52-654-01-8."}}
    assert not foreign(vote, [{"L_Act_sign": "52-654-01-8", "imp_list": []}])


def test_a_roll_call_states_its_reading_whatever_the_sitting_was_listed_for():
    assert reading_of("Ратификация на Меморандума - второ гласуване", "first") == "second"
    assert reading_of("Ратификация на Меморандума - първо гласуване - процедура за второ гласуване", "second") == "first"
    assert reading_of("ЗИД на Закона за акцизите", "second") == "second"


def test_a_procedure_to_move_to_second_reading_is_one():
    assert procedural(roll_call("Ратификация на Споразумението за МБИС - процедура за второ гласуване"))
