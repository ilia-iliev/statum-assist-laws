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
