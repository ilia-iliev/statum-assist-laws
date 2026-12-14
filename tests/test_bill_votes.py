from parliament.bill_votes import foreign, procedural, reading_of, revote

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


def test_a_signature_typed_without_a_dash_is_our_bill():
    vote = {"topic": "Ратификация на Конвенцията на ЮНЕСКО – първо гласуване",
            "said": {"motion": "поставям на първо гласуване законопроекта, № 51-602-024."}}
    assert not foreign(vote, [{"L_Act_sign": "51-602-02-4", "imp_list": []}])


def test_a_roll_call_states_its_reading_whatever_the_sitting_was_listed_for():
    assert reading_of("Ратификация на Меморандума - второ гласуване", "first") == "second"
    assert reading_of("Ратификация на Меморандума - първо гласуване - процедура за второ гласуване", "second") == "first"
    assert reading_of("ЗИД на Закона за акцизите", "second") == "second"


def test_a_procedure_to_move_to_second_reading_is_one():
    assert procedural(roll_call("Ратификация на Споразумението за МБИС - процедура за второ гласуване"))


def test_a_first_reading_topic_naming_paragraphs_is_the_second_reading():
    assert reading_of("ЗД на Закона - първо гласуване - наименование, параграф единствен", "first") == "second"
    assert reading_of("ЗД на Закона - първо гласуване - предложение от Иван Д. Иванов за редакция", "first") == "second"
    assert reading_of("ЗИД на Закона - първо гласуване - вносител Министерски съвет", "first") == "first"


def test_a_revote_is_one_the_roll_call_names_so():
    """The chair only suggests one may ask for a revote."""
    vote = {"topic": "ЗИД на Изборния кодекс – второ гласуване - предложение от Х за допустимост",
            "said": {"motion": "Ако искате, поискайте прегласуване на тази процедура. Моля, режим на гласуване."}}
    assert not revote(vote)
    assert revote({**vote, "topic": vote["topic"] + " - прегласуване"})
    assert revote({"topic": "", "said": {"motion": "Моля, режим на прегласуване."}})
