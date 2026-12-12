"""The paragraphs of an enacted act that changed ZTRRUL, from the State Gazette material."""
import json
import re
from parliament.fetch import REPO
PARA = re.compile(r"^\s*(?:\*\*)?(?:§\s*(\d+[а-я]?)|Параграф\s+(единствен))\.", re.M)
AMENDS = re.compile(r"^\S*\s*(?:§\s*\d+[а-я]?|Параграф\s+единствен)\.\s+В(?:ъв)?\s+(.{0,60})")
TARGET = re.compile(r"Закона\s+за\s+търговския\s+регистър", re.I)
DIRECT = re.compile(r"^Закон за (?:изменение|допълнение|изменение и допълнение) на Закона за търговския регистър")


def material(issue, id_mat):
    n, y = issue.split("/")
    d = REPO / f"dv/{y}/{int(n):03d}"
    meta = next(m for m in json.loads((d / "issue.json").read_text())["materials"] if m["idMat"] == id_mat)
    return meta, (d / meta["path"]).read_text()


def paragraphs(body):
    """[(number, text)] for each § of the act."""
    marks = list(PARA.finditer(body))
    return [(m[1] or m[2], body[m.start(): n.start() if n else len(body)].strip()) for m, n in zip(marks, marks[1:] + [None])]


def amended_law(text):
    """The law a paragraph amends when it opens with 'В Закона за ... (обн.', else None."""
    m = AMENDS.match(text)
    return m[1] if m and "(обн." in text[:400] else None


def ztr_paragraphs(issue, id_mat, title):
    meta, body = material(issue, id_mat)
    paras = paragraphs(body)
    if DIRECT.match(title):
        return meta, paras, [p for p, t in paras if not amended_law(t) or TARGET.match(amended_law(t))]
    hits = [p for p, t in paras if amended_law(t) and TARGET.match(amended_law(t))]
    return meta, paras, hits
