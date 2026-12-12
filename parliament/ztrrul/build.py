"""Build laws/ZTRRUL/acts.json, votes/*.json and reports/*.md from parliament.bg and the State Gazette."""
import html
import re

from parliament import bills as sittings
from parliament import bill_votes, fetch, gazette, naming, transcript
from parliament.ztrrul import acts, enacted

LAW = fetch.REPO / "laws/ZTRRUL"
MENTIONS_ZTR = re.compile(r"търговския\s+регистър", re.I)
AMENDS_ZTR = re.compile(r"В\s+Закона\s+за\s+търговския\s+регистър", re.I)


def digits(numbers):
    return {re.match(r"\d+", n)[0] for n in numbers if n[0].isdigit()}


def relevant(reading, vote, ztr, direct):
    if bill_votes.procedural(vote):
        return False
    if reading == "first" or direct:
        return True
    rapporteur = vote["said"]["rapporteur"] if vote["said"] else ""
    return bool(digits(bill_votes.covered(vote)) & digits(ztr)) or bool(AMENDS_ZTR.search(rapporteur)) or (not vote["topic"] and bool(MENTIONS_ZTR.search(vote["said"]["chair"])))


def vote_record(ctx, sten, reading, vote):
    scope = {"kind": "bill" if reading == "first" else "provisions", "law_code": "ZTRRUL", "gazette_material_id": ctx["material_id"],
             "provisions": bill_votes.by_number(bill_votes.covered(vote) & set(ctx["ztr"]))}
    act = {"gazette_issue": ctx["issue"], "material_id": ctx["material_id"]}
    return bill_votes.vote_record(sten, ctx["assembly"], reading, vote, ctx["bill"], scope, act)


def report_text(r):
    body = r.get("A_Cm_Stan_text") or ""
    body = re.sub(r"<br\s*/?>|</p>", "\n", body)
    return html.unescape(re.sub(r"<[^>]+>", "", body)).replace("\r", "").strip()


def reports(family):
    out = []
    for b in family:
        for key in ("stan_list", "stan_list2", "stan_list2_1", "stan_list_veto"):
            for s in b.get(key) or []:
                if "второ" not in (s.get("L_Act_St_name") or "") and key != "stan_list_veto":
                    continue
                r = fetch.report(s["A_ns_C_id"], s["A_Cm_Stanid"])
                out.append({"id": s["A_Cm_Stanid"], "date": s["A_Cm_Stan_date"], "committee": s.get("A_ns_CL_value"), "stage": s.get("L_Act_St_name"), "text": report_text(r)})
    return out


def stages(family):
    return [{"bill_id": b["L_Act_id"], "date": a["L_Act_St_date"], "stage": a["L_Act_St2_name"] or a["L_Act_St_name"], "sitting_id": a["Pl_Sten_id"] or None}
            for b in family for a in b["activity"]]


ASSEMBLIES = [("2005-07-11", 40), ("2009-07-14", 41)]


def assembly_on(day):
    return [n for start, n in ASSEMBLIES if start <= day][-1]


def build_act(issue, id_mat, title, bill_id):
    meta, body = enacted.material(issue, id_mat)
    _, _, ztr = enacted.ztr_paragraphs(issue, id_mat, title)
    direct = bool(enacted.DIRECT.match(title))
    record = {"gazette": {"issue": int(issue.split("/")[0]), "year": int(issue.split("/")[1]), "material_id": id_mat, "url": meta["url"], "path": f"../../dv/{issue.split('/')[1]}/{int(issue.split('/')[0]):03d}/{meta['path']}"},
              "title": title, "adopted_on": gazette.adopted_on(body), "direct": direct, "ztrrul_paragraphs": ztr, "bill": None, "votes": [], "reports": []}
    family = sittings.bill_family(bill_id) if bill_id else []
    pattern = naming.any_of([title] + [b["L_ActL_title"] for b in family] + acts.ALIASES.get(id_mat, []))
    if family:
        main = family[0]
        record["bill"] = {**bill_votes.bill_ref(main), "title": main["L_ActL_title"], "assembly": int(main["A_ns_folder"]), "merged": [bill_votes.bill_ref(b) for b in family[1:]], "stages": stages(family)}
        plenary = sittings.plenary(bill_id)
    else:
        plenary = sittings.discover(record["adopted_on"], pattern)
    ctx = {"assembly": record["bill"]["assembly"] if family else assembly_on(record["adopted_on"]), "bill": bill_votes.bill_ref(family[0]) if family else None, "material_id": id_mat, "issue": issue, "ztr": ztr}
    votes = []
    for sten_id, reading in sorted(plenary.items(), key=lambda kv: transcript.day(fetch.sten(kv[0]))):
        sten = fetch.sten(sten_id)
        for vote, reading_ in bill_votes.sitting_votes(sten_id, reading, pattern):
            if relevant(reading_, vote, ztr, direct) and not (reading_ == "first" and bill_votes.foreign(vote, family)):
                votes.append(vote_record(ctx, sten, reading_, vote))
    texts = reports(family)
    record["votes"] = [v["id"] for v in votes]
    record["reports"] = [{k: r[k] for k in ("id", "date", "committee", "stage")} | {"path": f"reports/{r['id']}.md"} for r in texts]
    return record, votes, texts
