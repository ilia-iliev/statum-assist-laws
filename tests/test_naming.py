from parliament.naming import any_of, pattern


def test_a_law_named_with_commas_matches_its_roll_calls():
    title = "Закон за изменение и допълнение на Закона за оръжията, боеприпасите, взривните вещества и пиротехническите изделия"
    assert pattern(title).search("ЗИД на Закона за оръжията, боеприпасите, взривните вещества и пиротехническите изделия – второ гласуване")


def test_a_ratification_matches_roll_calls_naming_the_treaty():
    title = "Закон за ратифициране на актовете на 28-ия конгрес на Всемирния пощенски съюз"
    assert pattern(title).search("Ратификация на актовете на 28-ия конгрес на Всемирния пощенски съюз - първо гласуване")


def test_a_ratification_matches_however_the_number_sign_is_spaced():
    title = "Закон за ратифициране на Изменение № 1 към Рамковото споразумение между Министерството на икономиката"
    assert pattern(title).search("Ратификация на Изменение №1 към Рамковото споразумение между Министерството на икономиката на Република България")


def test_treaties_with_the_same_opening_words_are_told_apart():
    title = "Закон за ратифициране на Споразумението между правителството на Република България и правителството на Монголия"
    assert not pattern(title).search("Ратификация на Споразумението между правителството на Република България и правителството на Република Корея")


def test_a_combined_bill_title_names_the_law_not_any_combined_bill():
    names = any_of(["Общ законопроект за изменение и допълнение на Закона за управление на отпадъците"])
    assert not names.search("Общ законопроект за изменение на Закона за водите")


def test_a_budget_law_matches_roll_calls_that_leave_out_the_budget():
    title = "Закон за бюджета на държавното обществено осигуряване за 2024 г."
    assert pattern(title).search("Закон за държавното обществено осигуряване за 2024 г. - второ гласуване")
    assert pattern(title).search("Закон за бюджета на държавното обществено осигуряване за 2024 г. - първо гласуване")


def test_a_constitutional_amendment_does_not_match_a_roll_call_citing_the_constitution():
    title = "Закон за изменение и допълнение на Конституцията на Република България"
    assert pattern(title).search("ЗИД на Конституцията на Република България - второ гласуване")
    assert not pattern(title).search("Ново обсъждане на Закона за ратифициране, върнат с Указ № 212 по чл.101 от Конституцията на Република България")


def test_a_ratification_matches_a_roll_call_that_leaves_out_a_short_word():
    title = "Закон за ратифициране на Споразумението между правителството на Република България и правителството на Република Северна Македония за подготовката"
    assert pattern(title).search("Ратификация на Споразумението между правителството на Република България и правителството Република Северна Македония за подготовката - първо гласуване")


def test_a_ratification_matches_a_roll_call_that_abbreviates_an_article():
    title = "Закон за ратифициране на Гаранционното споразумение между Европейската комисия и Република България съгласно член 10 от Решение (ЕС) 2022/1628"
    assert pattern(title).search("Ратифициране на Гаранционното споразумение между Европейската комисия и Република България съгласно чл.10 от Решение (ЕС) 2022/1628 - първо гласуване")


def test_a_ratification_matches_a_roll_call_with_a_typo_in_a_long_word():
    title = "Закон за ратифициране на Споразумението на участващите съдружници към Фонда на НАТО за иновации"
    assert pattern(title).search("Ратификация на Споразуманието на участващите съдружници към Фонда на НАТО за иновации - първо гласуване")
    assert not pattern(title).search("Ратификация на Споразумението на участващите съдружници към Фонда на ООН за иновации")
