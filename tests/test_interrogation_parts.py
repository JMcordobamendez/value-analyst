"""The three mandatory questions about the parts (spec of the sum of the parts, F)."""

from interrogation_support import question, record
from pdf_support import make_pdf
from test_printed import page as pdf_page

from valor import interrogation, verbatim
from valor.interrogation import (
    MANDATORY_KINDS,
    MAX_QUESTIONS,
    _evidence_problem,
    asked_about,
    check_structure,
    cited_pages,
    mandatory_items,
    turn_of,
)
from valor.runfile import sha256_file

ASKED = [1, 2]


def entry(ident, **more):
    base = {"id": ident, "name": f"Part {ident}", "method": "market", "value": "100", "currency": "EUR",
            "fiscal_year": 2025, "figures": {"value": {"page": 5}}, "definition_page": None,
            "other_class_page": None, "created_by_group_page": None, "settled_by": None}
    return {**base, **more}


def run_of(*ids):
    return {"judgements": {"group_parts": [entry(i) for i in ids]}}


def parts_question(number, asked=ASKED, qid=None, **kw):
    mandatory = {"kind": "group_parts", "id": number, "asked": list(asked),
                 "listed": [f"id {i}: una parte" for i in asked]}
    return question(qid or f"g{number}", ["ABC"[turn_of("group_parts", number)]], mandatory=mandatory, **kw)


def codes(questions, run):
    return [p.code for p in check_structure(record(questions=questions), run, None)
            if p.code.startswith(("mandatory", "too_many", "group_part"))]


def test_a_run_with_parts_has_three_questions_one_for_each_auditor():
    assert MANDATORY_KINDS["group_parts"] == "group_parts"
    assert mandatory_items(run_of(*ASKED)) == [("group_parts", n) for n in (1, 2, 3)]
    assert mandatory_items(run_of()) == []
    assert [turn_of("group_parts", n) for n in (1, 2, 3)] == [1, 2, 0]
    found = asked_about(run_of(*ASKED), "group_parts", 2)
    assert found["asked"] == ASKED and "PDF p. 5" in found["listed"][0]
    assert asked_about(run_of(), "group_parts", 1) is None


def test_the_line_of_a_part_says_what_it_is_and_the_page_of_its_second_document():
    book = entry(1, method="book", value=None)
    settled = entry(2, settled_by={"page": 9})
    own = entry(3, own=True)
    lines = asked_about({"judgements": {"group_parts": [own, settled, book]}}, "group_parts", 1)["listed"]
    assert [line.split(":")[0] for line in lines] == ["id 1", "id 2", "id 3"]
    assert "en libros, sin valor de fuera" in lines[0]
    assert lines[1].endswith("PDF p. 5; segundo PDF p. 9")
    assert "valor de la propia empresa" in lines[2] and "valor de la propia empresa" not in lines[1]


def test_the_three_are_outside_the_cap_and_each_is_needed():
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]
    every = [parts_question(n) for n in (1, 2, 3)]
    assert codes([*ten, *every], run_of(*ASKED)) == []
    assert codes([*ten, *every[1:]], run_of(*ASKED)) == ["mandatory_missing"]


def test_a_part_recorded_after_the_panel_was_asked_of_nobody():
    every = [parts_question(n) for n in (1, 2, 3)]
    assert codes(every, run_of(1, 2, 3)) == ["group_part_not_asked"] * 3


def test_the_pages_of_a_part_are_all_it_cites_in_the_report():
    part = entry(1, figures={"shares": {"page": 2}, "issued": {"page": 9}, "price": {"page": 2}},
                 definition_page=7, settled_by={"page": 9})
    assert cited_pages(part) == [2, 7]  # «issued» is a page of the second PDF, not of the report


def removal(monkeypatch, tmp_path, questions, run):
    """What ``check_record`` asks of the run: the earlier steps, tested elsewhere, pass."""
    for module, name in ((interrogation, "check_structure"), (interrogation, "check_answers"),
                         (verbatim, "check_verbatim")):
        monkeypatch.setattr(module, name, lambda *a: [])
    note = "## 10. Lo que no sé\n\nLa parte no se sostiene.\n"
    found = interrogation.check_record(record(questions=questions), run, note, "", tmp_path)[1]
    return [p.code for p in found]


def test_a_part_the_judge_does_not_support_is_removed(monkeypatch, tmp_path):
    bad = {"answer": "a", "outcome": "sostenida", "verdict": "no_respaldada", "reason": "r",
           "falls": [2], "evidence": []}
    first = parts_question(1, rounds=[bad, bad], withdrawn="La parte no se sostiene.")
    assert "group_part_not_removed" in removal(monkeypatch, tmp_path, [first], run_of(*ASKED))
    assert "group_part_not_removed" not in removal(monkeypatch, tmp_path, [first], run_of(1))


def test_the_other_two_questions_never_remove_a_part(monkeypatch, tmp_path):
    bad = {"answer": "a", "outcome": "sostenida", "verdict": "no_respaldada", "reason": "r", "evidence": []}
    for number in (2, 3):
        asked = parts_question(number, rounds=[bad, bad], withdrawn="La parte no se sostiene.")
        assert "group_part_not_removed" not in removal(monkeypatch, tmp_path, [asked], run_of(*ASKED))


def test_the_judge_names_the_parts_that_fail_on_the_first_question_only():
    fallen = {"verdict": "no_respaldada", "falls": [2]}

    def found(number, ruled):
        item = parts_question(number)["mandatory"]
        return [p.code for p in interrogation._fallen_problems(item, ruled, "q")]

    assert found(1, fallen) == []
    assert found(1, {"verdict": "no_respaldada"}) == ["falls_missing"]
    assert found(1, {**fallen, "falls": [7]}) == ["fallen_measure_unknown"]
    assert found(2, fallen) == found(3, fallen) == ["falls_not_allowed"]
    assert found(2, {"verdict": "no_respaldada"}) == []


def test_the_parts_that_fell_move_no_share_count():
    fell = [{"answer": "a", "outcome": "sostenida", "verdict": "no_respaldada", "falls": [1],
             "evidence": []}]
    run = {**run_of(2), "removed_measures": [{"id": 1, "group": "debt", "measure": "diluted_shares",
                                              "fiscal_year": 2025}],
           "removed_share_counts": [
               {"id": 4, "cross_check": {"basis": "printed:diluted_shares", "fiscal_year": 2025}}]}
    from valor.interrogation import _counts_of_fallen_shares

    assert _counts_of_fallen_shares({"questions": [parts_question(1, rounds=fell)]}, run) == set()


def test_a_figure_of_the_table_that_went_with_its_parts_still_backs_an_answer(tmp_path):
    item = {"kind": "valor", "ref": "parts.times"}
    run = {"references": {}, "judgements": {}}
    assert _evidence_problem(item, run, tmp_path, {})  # never there: refused
    gone = {**run, "removed_group_parts": [entry(1)]}
    assert _evidence_problem(item, gone, tmp_path, {}, asked_parts={1}) is None
    other = {"kind": "valor", "ref": "revenue", "year": 2025}
    assert _evidence_problem(other, gone, tmp_path, {}, asked_parts={1})


def test_the_page_of_a_removed_part_still_backs_a_quotation(tmp_path):
    page = tmp_path / "group-part-1.txt"
    page.write_text("[PDF p. 5]\nShares of the part in issue at the close of the year 1,000,000\n",
                    encoding="utf-8")
    old = entry(1, text_path=str(page), text_sha256=sha256_file(page))
    item = {"kind": "cita", "source": "group-part-1", "locator": "",
            "quote": "Shares of the part in issue at the close"}
    run = {"references": {}, "judgements": {}, "documents": [], "snapshots": [], "removed_group_parts": [old]}
    assert _evidence_problem(item, run, tmp_path, {"_scratch": str(tmp_path)}, asked_parts={1}) is None


def test_a_second_document_that_is_gone_leaves_the_page_source_with_no_text(tmp_path):
    """Never the raw bytes of the first PDF as the text of the source."""
    report = make_pdf(tmp_path / "report.pdf", [pdf_page("Shares", ("Shares held at the close", "1,000"))])
    part = entry(1, figures={"shares": {"page": 1}}, pdf_path=str(report), pdf_sha256=sha256_file(report),
                 settled_by={"page": 1, "pdf_path": str(tmp_path / "gone.pdf"), "pdf_sha256": "0" * 64})
    item = {"kind": "cita", "source": "group-part-1", "locator": "", "quote": "Shares held at the close"}
    run = {"references": {}, "judgements": {"group_parts": [part]}, "documents": [], "snapshots": []}
    assert "citation_text_missing" in _evidence_problem(item, run, tmp_path, {"_scratch": str(tmp_path)})


def test_the_judge_is_told_the_parts_asked_and_which_question_it_is(tmp_path):
    for number, said in ((1, "Question 1 of the parts: with `no_respaldada`, give `falls`."),
                         (2, "Question 2 of the parts: no `falls`."),
                         (3, "Question 3 of the parts: no `falls`.")):
        found = verbatim.build_brief(record(questions=[parts_question(number)]), f"g{number}", 1, tmp_path)
        assert f"## Parts asked\n\n- id 1: una parte\n- id 2: una parte\n\n{said}\n" in found
        assert "Measures asked" not in found


def test_a_follow_up_asks_only_about_the_part_recorded_later():
    every = [parts_question(n) for n in (1, 2, 3)]
    later = [parts_question(n, asked=[3], qid=f"later{n}") for n in (1, 2, 3)]
    assert codes([*every, *later], run_of(1, 2, 3)) == []
    again = [parts_question(1, qid="again")]
    assert codes([*every, *again], run_of(*ASKED)) == ["mandatory_duplicate"]


def test_section_eleven_says_the_parts_in_words():
    assert interrogation._about({"kind": "group_parts", "id": 2}, run_of(*ASKED)) == "las partes"
    cited = {"kind": "cita", "source": "group-part-1", "locator": ""}
    assert interrogation._evidence_text(cited, {}, set()) == "cita en la página citada para una parte"


def test_the_text_of_another_document_of_a_part_is_on_no_page_of_its_report(tmp_path):
    report = make_pdf(tmp_path / "report.pdf", [pdf_page("Shares", ("Shares held at the close", "1,000"))])
    issued = pdf_page("Issued", ("Shares issued by the subsidiary", "9,000"))
    other = make_pdf(tmp_path / "other.pdf", [issued])
    part = entry(1, figures={"shares": {"page": 1}}, pdf_path=str(report), pdf_sha256=sha256_file(report),
                 settled_by={"page": 1, "pdf_path": str(other), "pdf_sha256": sha256_file(other)})
    run = {"references": {}, "judgements": {"group_parts": [part]}, "documents": [], "snapshots": []}

    def said(quote, locator):
        item = {"kind": "cita", "source": "group-part-1", "locator": locator, "quote": quote}
        return _evidence_problem(item, run, tmp_path, {"_scratch": str(tmp_path)})

    assert said("Shares held at the close", "p. 1") is None
    assert said("Shares issued by the subsidiary", "") is None
    assert "citation_quote_not_found" in said("Shares issued by the subsidiary", "p. 1")
