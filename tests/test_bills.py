from parliament import bills


def test_placeholder_sitting_id_is_no_sitting():
    """Some stages carry Pl_Sten_id 1, a sitting that does not exist; the transcript is found by date instead."""
    assert bills.sitting_id({"Pl_Sten_id": 1}) is None
    assert bills.sitting_id({"Pl_Sten_id": 0}) is None
    assert bills.sitting_id({"Pl_Sten_id": 11171}) == 11171


def test_sittings_near_a_reading_are_searched_but_not_past_the_other_reading(monkeypatch):
    """The record lists the sitting a debate began in; the vote may come at the next one."""
    stage = lambda name, day, sten: {"L_Act_St_name": name, "L_Act_St2_name": None, "L_Act_St_date": day, "Pl_Sten_id": sten}
    bill = {"L_Act_id": 1, "union_list": [], "A_ns_folder": "49", "activity": [
        stage("зала първо гласуване", "2024-02-16", 10861), stage("зала второ гласуване", "2024-02-23", 10864)]}
    held = {"2024-02-08": 10858, "2024-02-14": 10859, "2024-02-16": 10861, "2024-02-21": 10862,
            "2024-02-23": 10864, "2024-03-01": 10867, "2024-03-02": 10868}
    monkeypatch.setattr(bills.fetch, "sittings", lambda y, m: [{"t_id": i, "t_date": d} for d, i in held.items() if d.startswith(f"{y}-{m:02}")])
    assert bills.plenary([bill]) == {10861: "first", 10864: "second"}
    assert bills.adjoining([bill]) == {10859: "first", 10861: "first", 10862: "first", 10864: "second", 10867: "second"}
