from parliament import pdf


def word(text, x, top, width=6):
    return {"text": text, "x0": x, "x1": x + width, "top": top}


def test_decode_shifted_glyphs():
    assert pdf.decode("(cid:586)(cid:607)(cid:3)(cid:29)") == "Ре :"
    assert pdf.decode("Ɋɟ") == "Ре"


def test_page_rows_reads_wrapped_numbers_names_online_marks_and_skips_the_footer():
    ws = [
        word("Регистрации", 16, 10, 40),
        word("27-11-2020", 160, 10, 40),
        word("1", 200, 30),
        word("10", 220, 30, 8),
        word("0", 222, 37),
        word("АННА", 16, 50, 30),
        word("1465", 100, 50, 20),
        word("ГЕРБ", 125, 50, 20),
        word("П", 198, 50),
        word("+", 221, 50),
        word("ВАСИЛЕВА", 16, 60, 40),
        word("онлайн", 216, 60, 16),
        word("ИВАН", 16, 75, 30),
        word("1300", 100, 75, 20),
        word("ВЪЗРАЖДА", 125, 75, 30),
        word("О", 198, 75),
        word("0", 221, 75),
        word("НЕ", 125, 85, 10),
        word("Изготвил справката:", 16, 100, 60),
        word("1", 110, 100),
    ]
    mps = {}
    numbers, last = pdf.page_rows(ws, [], mps, None)
    assert numbers == [1, 100] and last == "1300"
    assert mps["1465"]["mp"]["name"] == ["АННА", "ВАСИЛЕВА"]
    assert mps["1465"]["marks"] == {1: "П", 100: "онлайн +"}
    assert mps["1300"]["mp"]["group"] == ["ВЪЗРАЖДА", "НЕ"]
    assert "1" not in mps


def test_group_name_joins_soft_hyphen():
    assert pdf.group_name(["ГЕРБ", "\xad", "СДС"]) == "ГЕРБ-СДС"


def test_kind_is_read_from_the_heading_not_the_file_name():
    """2021-05: both lists published under random names."""
    assert pdf.kind("Регистрации и гласувания от: 05-05-2021 1 2 3") == "members"
    assert pdf.kind("Регистрации и гласувания по ПГ Номер (1) РЕГИСТРАЦИЯ") == "groups"
