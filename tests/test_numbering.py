from parliament import numbering

REPORT = """§ 3. В чл. 11 се създава нова ал. 3:
Комисията не подкрепя текста на вносителя и предлага § 3 да бъде отхвърлен.
Комисията подкрепя текста на вносителя за § 2.
Комисията подкрепя по принцип текста на вносителя за Вариант 1 и подкрепя текста на вносителя за Вариант 2 на § 4, който става § 3.
Комисията подкрепя по принцип текста на вносителя, но предлага § 6 да бъде отхвърлен, тъй като е отразен на систематичното му място в § 4 относно чл. 14.
Комисията не подкрепя текста на вносителя за § 8 и предлага той да бъде отхвърлен.
Комисията подкрепя по принцип текста на вносителя и предлага следната редакция на § 12, който става § 9:
§ 9. Член 28 се изменя така:
Да се създаде нов § …. относно чл. 52.
Комисията предлага да се създаде нов § 11:
Комисията предлага § 13 да бъде отхвърлен, тъй като е отразен систематично като нов § 15.
Комисията подкрепя по принцип текста на вносителя и предлага следната редакция на § 14, който става нов § 12:
Комисията  подкрепя текста на вносителя за чл. 5, който става чл. 6.
Комисията предлага да се създадат нови § 20 – 22:
Комисията подкрепя / не подкрепя текста на вносителя за § 30.
Комисията подкрепя/не подкрепя текста на вносителя за § 47, който става § 48, като в т. 1:
"""


def test_report_maps_bill_numbers_to_final():
    moved, created = numbering.from_report(REPORT)
    assert moved == {
        "§ 2": "§ 2",
        "§ 3": None,
        "§ 4": "§ 3",
        "§ 6": None,
        "§ 8": None,
        "§ 12": "§ 9",
        "§ 13": None,
        "§ 14": "§ 12",
        "чл. 5": "чл. 6",
        "§ 30": "§ 30",
        "§ 47": "§ 48",
    }
    assert created == {"§ 11", "§ 20", "§ 21", "§ 22"}


def test_topic_refs_are_bill_numbers_unless_new():
    topic = "ЗИД на Закона за подпомагане на земеделските производители - второ гласуване - параграф 13, параграф 11 - нов, параграф 14 и 15"
    assert numbering.refs(topic) == [
        ("§ 13", False, None),
        ("§ 11", True, None),
        ("§ 14", False, None),
        ("§ 15", False, None),
    ]


def test_topic_refs_plural_new_and_ranges():
    assert numbering.refs("ЗИД - второ гласуване - параграф 9 и 10 - нови") == [
        ("§ 9", True, None),
        ("§ 10", True, None),
    ]
    assert numbering.refs("ЗИД - второ гласуване - параграф 9 - 12") == [
        ("§ 9", False, None),
        ("§ 10", False, None),
        ("§ 11", False, None),
        ("§ 12", False, None),
    ]
    assert numbering.refs(
        "ЗИД - второ гласуване - наименование, параграф 1 до параграф 4"
    ) == [
        ("§ 1", False, None),
        ("§ 2", False, None),
        ("§ 3", False, None),
        ("§ 4", False, None),
    ]


def test_topic_states_renumbering_even_with_a_typo():
    assert numbering.refs("ЗИД - второ гласуване - параграф 11 (става парагрф 10)") == [
        ("§ 11", False, "§ 10")
    ]


def test_topic_ignores_points_and_articles_inside_a_paragraph():
    assert numbering.refs(
        "ЗИД на ГПК - второ гласуване - параграф 1 - чл.388у, ал.3,т.2"
    ) == [("§ 1", False, None)]
    assert numbering.refs("ЗИД - второ гласуване - параграф 26, т.2") == [
        ("§ 26", False, None)
    ]


def test_topic_ignores_the_bill_title():
    assert numbering.refs(
        "Законопроект за изменение на чл. 5 от Закона - второ гласуване - параграф 2"
    ) == [("§ 2", False, None)]


def test_translate_through_the_report():
    moved, created = {"§ 4": "§ 3", "§ 3": None}, {"§ 11"}
    assert numbering.translate(
        [("§ 4", False, None), ("§ 11", True, None), ("§ 3", False, None)],
        moved,
        created,
    ) == (
        [
            {"bill": "§ 4", "plenary": "§ 3"},
            {"bill": None, "plenary": "§ 11"},
            {"bill": "§ 3", "plenary": None},
        ],
        [],
    )


def test_translate_new_number_named_without_new():
    """'създаването на § 12 ..., както и § 13' names committee numbers the bill never had."""
    assert numbering.translate([("§ 12", False, None)], {"§ 8": "§ 11"}, {"§ 12"}) == (
        [{"bill": None, "plenary": "§ 12"}],
        [],
    )


def test_translate_flags_what_the_report_does_not_explain_and_takes_the_number_said_at_the_vote():
    """The plenary can add paragraphs the report never had: the number the chair states then differs from the report's."""
    out, issues = numbering.translate(
        [("§ 9", False, None), ("§ 4", False, "§ 5")], {"§ 4": "§ 3"}, set()
    )
    assert out == [{"bill": "§ 9", "plenary": None}, {"bill": "§ 4", "plenary": "§ 5"}]
    assert issues == ["bill § 9 is not in the report"]


def test_translate_without_a_report_takes_numbers_as_said():
    assert numbering.translate(
        [("§ 2", False, None), ("§ 5", False, "§ 4")], None, None
    ) == ([{"bill": "§ 2", "plenary": "§ 2"}, {"bill": "§ 5", "plenary": "§ 4"}], [])


def test_topic_states_renumbering_of_a_range():
    topic = "ЗИД - второ гласуване - Преходни и заключителни разпоредби, параграф 30 - 31 (става параграф 34 - 35), параграф 36 - нов"
    assert numbering.refs(topic) == [
        ("§ 30", False, "§ 34"),
        ("§ 31", False, "§ 35"),
        ("§ 36", True, None),
    ]


def test_chair_creating_a_paragraph_marks_it_new():
    """The bill's own § 6 was dropped; the topic names the committee's new § 6 without saying so."""
    assert numbering.refs(
        "ЗИД на ГПК - второ гласуване - параграф 6",
        "Поставям на гласуване създаването на § 6 по предложение на Комисията.",
    ) == [("§ 6", True, None)]


def test_a_renumbered_paragraph_is_the_bills_even_when_the_same_number_is_created():
    topic = "ЗИД - второ гласуване - параграф 26 - нов, параграф 25 - 26 (става параграф 29 - 30)"
    motion = "Поставям на гласуване създаване на нов § 26 по предложение на Комисията; § 25 и § 26, които стават § 29 и § 30."
    assert numbering.refs(topic, motion) == [
        ("§ 26", True, None),
        ("§ 25", False, "§ 29"),
        ("§ 26", False, "§ 30"),
    ]


def test_paragraphs_the_chair_split_off_are_not_in_the_vote():
    topic = "ЗИД на КЗ - второ гласуване - Преходни и заключителни разпоредби, параграф 8 (става параграф 11), параграф 12 и 13 - нови"
    motion = "Поставям на гласуване наименованието на подразделението „Заключителна разпоредба“ в редакция на Комисията; „Преходни и заключителни разпоредби“, както § 8, който става § 11 по текст на вносител, заедно с редакционното предложение на Комисията."
    assert numbering.refs(topic, motion) == [("§ 8", False, "§ 11")]


def test_a_motion_naming_no_paragraph_keeps_the_topic():
    assert numbering.refs(
        "ЗИД - второ гласуване - параграф 9 - предложение от Х",
        "Поставям същото на гласуване.",
    ) == [("§ 9", False, None)]
    assert numbering.refs(
        "ЗИД - второ гласуване - наименование, параграф 1 до параграф 4",
        "наименованието; § 1 в редакция на Комисията; § 2 по текст на вносител; параграфи 3 и 4 – и двата в редакция",
    ) == [
        ("§ 1", False, None),
        ("§ 2", False, None),
        ("§ 3", False, None),
        ("§ 4", False, None),
    ]


def test_a_revote_topic_keeps_its_paragraph():
    assert numbering.refs("ЗИД - второ гласуване - параграф 7 - прегласуване", "Подлагам на прегласуване § 7, който става § 5.") == [("§ 7", False, "§ 5")]


def test_report_keeps_the_number_when_a_variant_is_rejected():
    text = """Комисията подкрепя текста на вносителя за Вариант I на § 43, който става § 33.
Комисията не подкрепя текста на вносителя за § 43, Вариант II и предлага да бъде отхвърлен.
Комисията не подкрепя текста на вносителя за § 2, Вариант I и предлага да бъде отхвърлен.
Комисията подкрепя текста на вносителя за § 2, Вариант II.
"""
    assert numbering.from_report(text)[0] == {"§ 43": "§ 33", "§ 2": "§ 2"}


def test_report_statement_in_a_table_cell():
    text = "(4) Устройството се урежда с правилник\tКомисията подкрепя текста на вносителя за чл. 6.\n"
    assert numbering.from_report(text)[0] == {"чл. 6": "чл. 6"}


def test_report_ignores_the_law_text_about_a_commission():
    text = "Комисията приема решения за § 40 с мнозинство.\n"
    assert numbering.from_report(text)[0] == {}


def test_topic_range_of_articles():
    topic = "Закон за противодействие на корупцията - второ гласуване - член 8 - член 12"
    assert [r[0] for r in numbering.refs(topic)] == ["чл. 8", "чл. 9", "чл. 10", "чл. 11", "чл. 12"]


def test_topic_of_a_new_law_names_articles_then_paragraphs():
    topic = "Закон за противодействие на корупцията - второ гласуване - член 108 и член 109, Глава единадесета, член 110 - член 112, Допълнителни разпоредби, параграф 1"
    assert [r[0] for r in numbering.refs(topic)] == ["чл. 108", "чл. 109", "чл. 110", "чл. 111", "чл. 112", "§ 1"]


def test_topic_article_after_an_unnumbered_paragraph_is_inside_it():
    topic = "ЗИД на Изборния кодекс - второ гласуване - параграф ... нов - предложение от Халил Летифов и група н.п. чл.114"
    assert numbering.refs(topic) == []


def test_topic_variant_between_paragraph_and_its_new_number():
    topic = "ЗИД на Изборния кодекс - второ гласуване - параграф 80 - Вариант ІІ (става параграф 67)"
    assert numbering.refs(topic) == [("§ 80", False, "§ 67")]
    topic = "ЗИД на Изборния кодекс - второ гласуване - параграф 72 (става параграф 60)- Вариант ІІ, параграф 73 (става параграф 61)"
    assert numbering.refs(topic) == [("§ 72", False, "§ 60"), ("§ 73", False, "§ 61")]


def test_a_motion_naming_paragraphs_keeps_the_articles():
    topic = "Закон за атракционите - второ гласуване - член 39 - член 40, Допълнителна разпоредба, параграф 1"
    motion = "чл. 39; чл. 40; наименованието на подразделението „Допълнителна разпоредба“; § 1."
    assert [r[0] for r in numbering.refs(topic, motion)] == ["чл. 39", "чл. 40", "§ 1"]


def test_a_motion_listing_some_numbers_bare_keeps_the_topic_range():
    topic = "Закон - второ гласуване - параграф 40 - 46"
    motion = "§ 40 по вносител; § 41 по вносител; 42, 43, 44 – всичките по вносител; § 45 по вносител и § 46 по вносител."
    assert [r[0] for r in numbering.refs(topic, motion)] == [f"§ {n}" for n in range(40, 47)]


def test_an_article_the_chair_names_fills_a_gap_in_the_topic():
    topic = "Закон - второ гласуване - член 67, Раздел ІІ, член 68 и член 68, Раздел ІІІ, член 70"
    motion = "чл. 67 по вносител; наименованието на Раздел II; чл. 68 по вносител; чл. 69 по вносител; наименованието на Раздел III; чл. 70 в редакция на Комисията."
    assert [r[0] for r in numbering.refs(topic, motion)] == ["чл. 67", "чл. 68", "чл. 69", "чл. 70"]


def test_topic_range_in_final_numbers_with_the_chair_renumbering():
    topic = "ЗИД на Закона за кредитните институции – второ гласуване - параграф 99 до парагараф 100, Преходни и заключителни разпоредби, параграф 101 до параграф 103"
    motion = "§ 99 и § 100 по текст на вносител; § 101 по текст на вносител; създаването на нов § 102 по предложение на Комисията; и § 102, който става § 103 в редакция на Комисията."
    assert numbering.refs(topic, motion) == [
        ("§ 99", False, None),
        ("§ 100", False, None),
        ("§ 101", False, None),
        ("§ 102", False, "§ 103"),
        ("§ 103", False, None),
        ("§ 102", True, None),
    ]


def test_translate_drops_a_final_number_named_next_to_its_bill_number():
    found = [("§ 102", False, "§ 103"), ("§ 103", False, None), ("§ 102", True, None)]
    moved = {"§ 102": "§ 103"}
    assert numbering.translate(found, moved, {"§ 102"}) == (
        [{"bill": "§ 102", "plenary": "§ 103"}, {"bill": None, "plenary": "§ 102"}],
        [],
    )


def test_topic_in_final_numbers_is_read_through_the_chairs_renumbering():
    topic = "ЗИД - второ гласуване - параграф 39 - 40, Преходни и заключителни разпоредби, параграф 41 - 42"
    motion = "параграф 32, който става § 39, по вносител; § 33, който става § 40; наименованието; § 34, който става нов § 41, по вносител; § 35, който става § 42."
    assert numbering.refs(topic, motion) == [
        ("§ 32", False, "§ 39"),
        ("§ 33", False, "§ 40"),
        ("§ 34", False, "§ 41"),
        ("§ 35", False, "§ 42"),
    ]


def test_topic_states_renumbering_of_a_list():
    topic = "ЗИД - второ гласуване - параграф 52 и 53 (става параграф 41 и 42)"
    assert numbering.refs(topic) == [("§ 52", False, "§ 41"), ("§ 53", False, "§ 42")]


def test_report_renumbering_after_a_stray_period():
    assert numbering.from_report("Комисията подкрепя текста на вносителя за § 53. който става § 42.\n")[0] == {"§ 53": "§ 42"}


def test_the_chairs_renumbering_is_not_a_new_paragraphs():
    topic = "ЗИД - второ гласуване - параграф 7, параграф 8 - нов, параграф 8 - 9 (става параграф 9 - 10)"
    motion = "§ 7 по текст на вносител; създаването на нов § 8 по предложение на Комисията; § 8, който става § 9; и § 9, който става § 10."
    assert numbering.refs(topic, motion) == [
        ("§ 7", False, None),
        ("§ 8", True, None),
        ("§ 8", False, "§ 9"),
        ("§ 9", False, "§ 10"),
    ]


def test_a_creation_the_chair_mentions_outside_the_topic_is_not_in_the_vote():
    topic = "ЗИД - второ гласуване - предложение от Надежда Йорданова за допустимост"
    motion = "ще подложа на гласуване допускането за обсъждане на предложението за създаването на § 8."
    assert numbering.refs(topic, motion) == []


def test_translate_keeps_a_bill_paragraph_the_report_misses_even_if_another_becomes_its_number():
    found = [("§ 46", False, "§ 47"), ("§ 47", False, "§ 48")]
    moved = {"§ 46": "§ 47", "§ 48": "§ 49"}
    assert numbering.translate(found, moved, set()) == (
        [{"bill": "§ 46", "plenary": "§ 47"}, {"bill": "§ 47", "plenary": None}],
        ["bill § 47 is not in the report"],
    )


def test_translate_keeps_articles_numbered_past_the_last_paragraph():
    found = [("чл. 100", False, None), ("§ 1", False, None)]
    moved = {"чл. 100": "чл. 100", "§ 1": "§ 1"}
    assert numbering.translate(found, moved, set())[0] == [
        {"bill": "чл. 100", "plenary": "чл. 100"},
        {"bill": "§ 1", "plenary": "§ 1"},
    ]


def test_topic_paragraph_number_without_a_space():
    topic = "ЗИД - второ гласуване - параграф14 (става параграф 16), член5"
    assert numbering.refs(topic) == [("§ 14", False, "§ 16")]


def test_report_statement_with_a_stray_letter():
    assert numbering.from_report("Комисията а подкрепя текста на вносителя за § 7, който става § 10.\n")[0] == {"§ 7": "§ 10"}


def test_topic_in_bill_numbers_with_one_final_number():
    topic = "ЗИД - второ гласуване - параграф 13 -14 (става параграф 20 - 21), параграф 22"
    motion = "§ 13, който става § 20; § 14, който става § 21; § 15, който става § 22."
    assert numbering.refs(topic, motion) == [("§ 13", False, "§ 20"), ("§ 14", False, "§ 21"), ("§ 22", False, None)]


def test_topic_with_a_dash_before_the_number():
    topic = "ЗИД - второ гласуване - Преходни и заключителни радзпоредби, параграф - 15 (става параграф 22)"
    assert numbering.refs(topic) == [("§ 15", False, "§ 22")]


def test_report_renumbering_inside_an_amendment_note():
    text = "Комисията подкрепя текста на вносителя, като в § 19, който става § 20, като думата „открити“ се заменя.\n"
    assert numbering.from_report(text)[0] == {"§ 19": "§ 20"}


def test_topic_range_between_two_renumbered_paragraphs():
    topic = "ЗИД - второ гласуване - параграф 2, параграф 3 - нов, параграф 3 (става параграф 4) до параграф 5 (става параграф 6)"
    assert numbering.refs(topic) == [
        ("§ 2", False, None),
        ("§ 3", True, None),
        ("§ 3", False, "§ 4"),
        ("§ 4", False, "§ 5"),
        ("§ 5", False, "§ 6"),
    ]


def test_report_sole_paragraph_and_a_new_division_with_paragraphs():
    text = """Комисията подкрепя текста на вносителя за параграф единствен, който става § 2.
Комисията предлага да се създаде подразделение с наименование „Заключителни разпоредби“ с § 3 и 4:
Комисията подкрепя текста на вносителя за член единствен.
"""
    assert numbering.from_report(text) == (
        {"параграф единствен": "§ 2", "член единствен": "член единствен"},
        {"§ 3", "§ 4"},
    )


def test_topic_sole_paragraph():
    assert numbering.refs("ЗИД - второ гласуване - параграф единствен става параграф 2") == [("параграф единствен", False, "§ 2")]
    assert numbering.refs("ЗД - първо гласуване - наименование, параграф единствен") == [("параграф единствен", False, None)]
    assert numbering.refs(
        "ЗИД - второ гласуване - параграф единствен", "Подлагам на гласуване параграф единствен, който става § 2 по вносител."
    ) == [("параграф единствен", False, "§ 2")]


def test_report_renumbering_without_the_sign():
    text = "Комисията подкрепя по принцип текста на вносителя и предлага следната редакция на § 35, който става 25:\n"
    assert numbering.from_report(text)[0] == {"§ 35": "§ 25"}


def test_topic_new_without_a_dash():
    assert numbering.refs("ЗИД - второ гласуване - параграф 22 нов - предложение от Николай Денков") == [("§ 22", True, None)]


def test_a_paragraph_the_chair_renames_is_the_bills_though_the_topic_calls_it_new():
    topic = "ЗИД - второ гласуване - параграф 89 до параграф 91 и 92- нови, параграф 92"
    motion = "§ 89, който става § 88; § 90, който става § 89; § 91, който става § 90; създаването на нов § 91; създаването на нов § 92; и § 92, който става § 93."
    assert numbering.refs(topic, motion) == [
        ("§ 89", False, "§ 88"),
        ("§ 90", False, "§ 89"),
        ("§ 91", True, None),
        ("§ 91", False, "§ 90"),
        ("§ 92", True, None),
        ("§ 92", False, "§ 93"),
    ]


def test_chair_creating_paragraphs_named_in_words():
    topic = "ЗИД - второ гласуване - наименование, параграф 1 и 2 - нови, параграф 1 (става параграф 3), параграф 22 - 23 - нови"
    motion = "създаване на нови параграфи 1 и 2 по предложение на Комисията; § 1, който става § 3; създаването на нови параграфи от 22 до 23 по предложение на Комисията"
    assert numbering.refs(topic, motion) == [
        ("§ 1", True, None),
        ("§ 1", False, "§ 3"),
        ("§ 2", True, None),
        ("§ 22", True, None),
        ("§ 23", True, None),
    ]


def test_chair_renaming_with_typos():
    topic = "ЗИД - второ гласуване - параграф 74 до параграф 76 - нови"
    motion = "§ 74, който става 73 по текст на вносител; § 75, който става § 74; § 76, който § 75 по текст на вносител."
    assert numbering.refs(topic, motion) == [("§ 74", False, "§ 73"), ("§ 75", False, "§ 74"), ("§ 76", False, "§ 75")]


def test_topic_bill_number_in_parentheses_before_the_final():
    topic = "ЗИД - второ гласуване - параграф (42) 49, параграф 50 и 51- нов"
    assert numbering.refs(topic) == [("§ 42", False, "§ 49"), ("§ 50", False, None), ("§ 51", True, None)]


def test_report_rejection_after_but():
    text = "Комисията подкрепя по принцип текста на вносителя за § 82, но предлага да бъде отхвърлен, тъй като е отразен в нов § 79.\n"
    assert numbering.from_report(text)[0] == {"§ 82": None}


def test_report_without_a_space_before_the_sign():
    assert numbering.from_report("Комисията подкрепя по принцип текста на вносителя и предлага следната редакция на§ 23:\n")[0] == {"§ 23": "§ 23"}


def test_topic_points_between_a_paragraph_and_its_new_number():
    topic = "ЗИД - второ гласуване - параграф 30 -т.1 и т. 2, Вариант І, (става параграф 21) и параграф 31(става параграф 22)"
    assert numbering.refs(topic) == [("§ 30", False, "§ 21"), ("§ 31", False, "§ 22")]


def test_chair_creating_an_article_amid_renamed_ones():
    """The topic names bill articles 20 - 22; the chair adds a new чл. 21 and moves the bill's 21 and 22 up."""
    assert numbering.refs(
        "Закон за обществения транспорт - второ гласуване - Раздел ІV, член 20 - 22",
        "Подлагам анблок: чл. 20 в редакция на Комисията; създаването на нов чл. 21 в редакция на Комисията; "
        "чл. 21, който става чл. 22 в редакция на Комисията; чл. 22, който става чл. 23, по вносител.",
    ) == [
        ("чл. 20", False, None),
        ("чл. 21", False, "чл. 22"),
        ("чл. 21", True, None),
        ("чл. 22", False, "чл. 23"),
    ]


def test_a_renumbering_the_chair_misspeaks_out_of_order_is_ignored():
    """'чл. 78, който става чл. 70' between 77 -> 78 and 79 -> 80: the chair meant 79."""
    assert numbering.refs(
        "Закон за обществения транспорт – второ гласуване - чл. 77 - 79",
        "чл. 77, който става чл. 78, по вносител; чл. 78, който става чл. 70, по вносител; "
        "чл. 79, който става чл. 80 в редакция на Комисията.",
    ) == [("чл. 77", False, "чл. 78"), ("чл. 78", False, None), ("чл. 79", False, "чл. 80")]


def test_provisions_the_president_returned():
    text = ("На основание чл. 101, ал. 1 от Конституцията на Република България президентът връща за ново обсъждане "
            "в Народното събрание разпоредбите на § 1, § 2 и § 3 от Закона за изменение на Изборния кодекс, приет на 5 февруари 2026 г.")
    assert numbering.returned(text) == ["§ 1", "§ 2", "§ 3"]


def test_a_whole_law_the_president_returned():
    text = "президентът връща за ново обсъждане Закона за изменение на Изборния кодекс, приет на 5 февруари 2026 г."
    assert numbering.returned(text) == []


def test_report_splits_a_bill_paragraph_in_two():
    note = "но тъй като не съответства на изискванията на чл. 50, ал. 1 от Указ 833 за прилагане на Закона за нормативните актове"
    text = (
        f"Комисията подкрепя по принцип текста на вносителя за § 13, {note} предлага § 13 да се оформи в два нови параграфа 14 и 15 със следната редакция:\n"
        f"Комисията подкрепя по принцип текста на вносителя за § 6, {note} предлага § 6 да се оформи в два параграфа 6 и нов 7 със следната редакция:\n"
    )
    assert numbering.from_report(text) == ({"§ 13": "§ 14", "§ 6": "§ 6"}, {"§ 15", "§ 7"})


def test_report_divides_a_bill_paragraph():
    text = (
        "Комисията подкрепя по принцип текста на вносителя и предлага на основание чл. 50, ал. 1 от Указ 883 за прилагане "
        "на Закона за нормативните актове § 1 да бъде разделен на § 1 и нови § 2-5 със следната редакция:\n"
    )
    assert numbering.from_report(text) == ({"§ 1": "§ 1"}, {"§ 2", "§ 3", "§ 4", "§ 5"})


def test_a_sole_paragraph_the_report_only_prints_stays_the_sole_paragraph():
    text = """Комисията подкрепя по принцип текста на вносителя и предлага следната редакция на наименованието на закона: „Закон за изменение на Кодекса на труда“.

Параграф единствен. В чл. 167б се правят следните изменения и допълнения:"""
    assert numbering.from_report(text) == ({"параграф единствен": "параграф единствен"}, set())
