from parliament import reports

TEXTS = {
    1: "Комисията подкрепя текста на вносителя за § 1.",
    2: "Относно: Указ № 53 на Президента, за връщане за ново обсъждане на Закона за изменение на Изборния кодекс",
}
FAMILY = [{"stan_list2_1": [
    {"A_ns_C_id": 9, "A_Cm_Stanid": 1, "A_Cm_Stan_date": "2026-02-03", "L_Act_St_name": "второ гласуване"},
    {"A_ns_C_id": 9, "A_Cm_Stanid": 2, "A_Cm_Stan_date": "2026-02-24", "L_Act_St_name": "второ гласуване"},
]}]


def test_the_final_report_is_not_the_one_on_a_veto(monkeypatch):
    calls = []

    def fetch_report(committee, report):
        calls.append(report)
        return {"A_Cm_Stan_text": TEXTS[report]}

    monkeypatch.setattr(reports.fetch, "report", fetch_report)
    final, veto = reports.for_family(FAMILY + FAMILY)
    assert final["id"] == 1
    assert veto["id"] == 2
    assert calls == [2, 1]


def test_a_report_filed_in_parts_is_read_whole(monkeypatch):
    texts = {
        5: "ДОКЛАД\nВторо гласуване\nЧаст I\nКомисията подкрепя текста на вносителя за чл. 1.",
        6: "ДОКЛАД\nВторо гласуване\nЧаст II\nКомисията подкрепя текста на вносителя за § 1.",
        7: "ДОКЛАД\nВторо гласуване\nЧаст III\nПриложение № 3",
    }
    family = [{"stan_list2": [
        {"A_ns_C_id": 9, "A_Cm_Stanid": 4, "A_Cm_Stan_date": "2023-12-10", "L_Act_St_name": "второ гласуване"},
        *({"A_ns_C_id": 9, "A_Cm_Stanid": i, "A_Cm_Stan_date": f"2023-12-1{i}", "L_Act_St_name": "второ гласуване"} for i in texts),
    ]}]
    monkeypatch.setattr(reports.fetch, "report", lambda c, s: {"A_Cm_Stan_text": texts.get(s, "Част I\nстар доклад")})
    final, veto = reports.for_family(family)
    assert veto is None
    assert final["id"] == 7
    assert final["text"] == "\n".join(texts.values())
