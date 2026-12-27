"""Each answer of the interrogation is backed by the run, each ruling follows the rounds of the spec, and
the outcome of every question is computed, never typed (Task 8)."""

import hashlib
import json

import pytest
from interrogation_support import backed, question, record, run_with

from valor.interrogation import check_answers, check_finals, final_outcome


def codes(rec, run, folder):
    return [p.code for p in check_answers(rec, run, folder)]


def one(*rounds, **kw):
    return record(questions=[question("q1", ["A"], rounds=list(rounds), **kw)])


def test_an_answer_backed_by_a_figure_of_the_run_passes(aapl_world, tmp_path):
    assert codes(one(backed()), aapl_world.run, tmp_path) == []


@pytest.mark.parametrize("evidence, why", [
    ({"kind": "valor", "ref": "line.revenue", "year": "1999"}, "has no column for 1999"),
    ({"kind": "valor", "ref": "line.no_such_line", "year": "2023"}, "is not a figure of this run"),
    ({"kind": "cita", "quote": "a quotation of five words or more", "source": "web-000000000000",
      "locator": ""}, "neither a document nor a snapshot"),
    ({"kind": "command", "argv": ["valor", "fetch", "AAPL"], "output": "x.json", "sha256": ""}, "read-only"),
    ({"kind": "command", "argv": ["valor", "report-tables", "AAPL", "--run", "r.json"], "output": "x.json",
      "sha256": ""}, "without --run"),
    ({"kind": "command", "argv": ["valor", "gaps", "AAPL"], "output": "../x.json", "sha256": ""}, "beside"),
    ({"kind": "command", "argv": ["valor", "gaps", "AAPL"], "output": "missing.json", "sha256": ""},
     "not a saved"),
    ({"kind": "opinion"}, "not a kind of evidence"),
])
def test_evidence_the_run_does_not_back_is_refused(aapl_world, tmp_path, evidence, why):
    (problem,) = check_answers(one(backed(evidence=[evidence])), aapl_world.run, tmp_path)
    assert problem.code == "evidence_not_backed" and why in problem.message


def test_a_saved_command_output_backs_an_answer_while_it_is_the_one_saved(aapl_world, tmp_path):
    saved = tmp_path / "evidence" / "q1-gaps.json"
    saved.parent.mkdir()
    saved.write_text(json.dumps({"company": "Apple Inc."}), encoding="utf-8")
    item = {"kind": "command", "argv": ["valor", "gaps", "AAPL"], "output": "evidence/q1-gaps.json",
            "sha256": hashlib.sha256(saved.read_bytes()).hexdigest()}
    assert codes(one(backed(evidence=[item])), aapl_world.run, tmp_path) == []
    saved.write_text(json.dumps({"company": "Other"}), encoding="utf-8")
    assert codes(one(backed(evidence=[item])), aapl_world.run, tmp_path) == ["evidence_not_backed"]


@pytest.mark.parametrize("rnd, code", [
    (backed(evidence=[]), "evidence_missing"),  # «sostenida» is never prose alone
    (backed("disputada", "disputada", positions={"nota": "amplio", "contraria": "estrecho"}, evidence=[]),
     "evidence_missing"),
    (backed("corregida", "respaldada"), "change_missing"),
    (backed("disputada", "disputada"), "positions_missing"),
    (backed("sostenida", "disputada"), "positions_missing"),  # a disputed ruling keeps both positions
    (backed("sostenida", None), "verdict_missing"),
    (backed("no_lo_se", "respaldada"), "verdict_not_allowed"),
    (backed("ganada", "respaldada"), "outcome_unknown"),
    (backed("sostenida", "aprobada"), "verdict_missing"),
])
def test_a_round_that_breaks_a_rule_says_which(aapl_world, tmp_path, rnd, code):
    assert codes(one(rnd), aapl_world.run, tmp_path) == [code]


def test_an_unsupported_answer_needs_its_second_round_and_there_is_no_third(aapl_world, tmp_path):
    first = backed("sostenida", "no_respaldada", reason="La cita no dice lo que la nota afirma.")
    assert codes(one(first), aapl_world.run, tmp_path) == ["second_round_missing"]
    assert codes(one(first, backed()), aapl_world.run, tmp_path) == []
    assert codes(one(backed(), backed()), aapl_world.run, tmp_path) == ["second_round_not_allowed"]
    assert codes(one(backed("sostenida", "no_respaldada")), aapl_world.run, tmp_path) == [
        "reason_missing", "second_round_missing"]


def test_the_final_outcome_is_computed_from_the_rounds_never_typed():
    no = backed("sostenida", "no_respaldada", reason="No basta.")
    assert final_outcome(question("q", ["A"], rounds=[backed()])) == ("sostenida", "respaldada")
    assert final_outcome(question("q", ["A"], rounds=[backed("corregida", "respaldada", change="x")])) == (
        "corregida", "respaldada")
    assert final_outcome(question("q", ["A"], rounds=[no, backed()])) == ("sostenida", "respaldada")
    assert final_outcome(question("q", ["A"], rounds=[no, no])) == ("no_lo_se", "no_respaldada")
    assert final_outcome(question("q", ["A"], rounds=[backed("no_lo_se", None)])) == ("no_lo_se", None)
    assert final_outcome(question("q", ["A"], rounds=[no, backed("no_lo_se", None)])) == ("no_lo_se", None)


def test_a_disputed_verdict_keeps_the_claim_disputed():
    # the judge cannot make a disputed claim «no lo sé», nor a «sostenida» stand against its ruling
    both = {"nota": "amplio", "contraria": "estrecho"}
    assert final_outcome(question("q", ["A"], rounds=[backed("disputada", "disputada", positions=both)])) == (
        "disputada", "disputada")
    assert final_outcome(question("q", ["A"], rounds=[backed("sostenida", "disputada", positions=both)])) == (
        "disputada", "disputada")


def test_a_claim_that_ends_no_lo_se_says_what_moves_to_section_ten(aapl_world):
    no = backed("sostenida", "no_respaldada", reason="No basta.")
    _, problems = check_finals(one(no, no), aapl_world.run)
    assert [p.code for p in problems] == ["withdrawn_missing"]
    _, problems = check_finals(one(no, no, withdrawn="El foso."), aapl_world.run)  # found in any section 10
    assert [p.code for p in problems] == ["withdrawn_missing"]
    finals, problems = check_finals(one(no, no, withdrawn="Si el foso es amplio."), aapl_world.run)
    assert problems == [] and finals == {"q1": ("no_lo_se", "no_respaldada")}


def test_a_question_about_a_judgement_gone_from_the_run_stands_only_if_it_ended_no_lo_se(aapl_world):
    about = {"kind": "override", "id": 7}
    rec = record(questions=[question("o7", ["A"], mandatory=about)])
    _, problems = check_finals(rec, run_with(aapl_world.run))
    assert [p.code for p in problems] == ["mandatory_question_stale"]
    gone = record(questions=[question("o7", ["A"], mandatory=about, rounds=[backed("no_lo_se", None)],
                                      withdrawn="El override no se sostuvo.")])
    assert check_finals(gone, run_with(aapl_world.run))[1] == []
    assert check_finals(rec, run_with(aapl_world.run, overrides=(7,)))[1] == []


# ---- the fix round: the checks the first review showed nothing held ----------------------------------

import copy  # noqa: E402

from valor.interrogation import MAX_ROUNDS, MIN_WITHDRAWN_WORDS  # noqa: E402

NO = {"outcome": "sostenida", "answer": "La cifra de ventas del motor lo muestra.",
      "evidence": [{"kind": "valor", "ref": "line.revenue", "year": "2023"}], "change": None,
      "positions": None, "verdict": "no_respaldada", "reason": "No basta."}
PAGE = ("The company designs and markets smartphones and personal computers for consumers around the "
        "world, and it sells them through its own stores and through resellers in many countries.")


def with_page(run, tmp_path):
    """The run with a stored web page the answers may quote."""
    import hashlib as _h
    text = tmp_path / "page.txt"
    text.write_text(PAGE, encoding="utf-8")
    run = copy.deepcopy(run)
    run["snapshots"] = [{"id": "web-aaaaaaaaaaaa", "text_path": str(text),
                         "text_sha256": _h.sha256(PAGE.encode()).hexdigest()}]
    return run


def cita(quote, source="web-aaaaaaaaaaaa", locator=""):
    return {"kind": "cita", "quote": quote, "source": source, "locator": locator}


def test_a_quotation_of_a_stored_source_backs_an_answer_only_if_it_is_there(aapl_world, tmp_path):
    run = with_page(aapl_world.run, tmp_path)
    good = "designs and markets smartphones and personal computers for consumers around the world"
    assert codes(one(backed(evidence=[cita(good)])), run, tmp_path) == []
    (problem,) = check_answers(one(backed(evidence=[cita("sells cars and trucks to businesses across "
                                                         "every continent of the planet")])), run, tmp_path)
    assert problem.code == "evidence_not_backed" and "citation_quote_not_found" in problem.message
    # a good quotation next to a bad one is still a problem
    mixed = [cita(good), cita("sells cars and trucks to businesses across every continent of the planet")]
    assert codes(one(backed(evidence=mixed)), run, tmp_path) == ["evidence_not_backed"]


def test_a_third_round_is_refused_once_by_the_shape_of_the_record(aapl_world, tmp_path):
    """Final review m7: the structure refuses it, and the record check returns there: the answers do not
    check it again."""
    from interrogation_support import AUDITED

    from valor.interrogation import check_record

    assert MAX_ROUNDS == 2
    rec = one(NO, NO, backed())
    assert [p.code for p in check_record(rec, aapl_world.run, AUDITED, AUDITED, tmp_path)[1]] == [
        "too_many_rounds"]
    assert "too_many_rounds" not in codes(rec, aapl_world.run, tmp_path)
    assert codes(one(NO, backed()), aapl_world.run, tmp_path) == []


def test_the_bench_and_the_engine_share_their_helpers():
    """Final review m7: one paragraph function, and the bench imports no private name of the engine."""
    import ast
    from pathlib import Path

    from valor import interrogation, judgements

    assert interrogation.paragraph_bounds is judgements.paragraph_bounds
    assert not hasattr(judgements, "_paragraph") and not hasattr(interrogation, "_paragraph_bounds")
    tool = Path(__file__).resolve().parent.parent / "tools" / "eval_interrogation.py"
    tree = ast.parse(tool.read_text(encoding="utf-8"))
    imported = [a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module
                and n.module.startswith("valor") for a in n.names]
    assert imported and not [name for name in imported if name.startswith("_")]
    assert not [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_squash"]


def folder_with(tmp_path, name, body=b'{"a": 1}'):
    import hashlib as _h
    folder = tmp_path / "rec"
    folder.mkdir(exist_ok=True)
    target = folder / name if not name.startswith(("/", "..")) else None
    return folder, target, _h.sha256(body).hexdigest()


def command(argv, output, sha):
    return {"kind": "command", "argv": argv, "output": output, "sha256": sha}


def test_an_output_outside_the_folder_of_the_record_is_refused_even_if_it_exists(aapl_world, tmp_path):
    folder = tmp_path / "rec"
    folder.mkdir()
    outside = tmp_path / "x.json"
    outside.write_bytes(b'{"a": 1}')
    sha = hashlib.sha256(b'{"a": 1}').hexdigest()
    for output in ("../x.json", str(outside)):
        (problem,) = check_answers(one(backed(evidence=[command(["valor", "gaps", "AAPL"], output, sha)])),
                                   aapl_world.run, folder)
        assert problem.code == "evidence_not_backed" and "relative path" in problem.message
    link = folder / "link.json"
    link.symlink_to(outside)
    (problem,) = check_answers(one(backed(evidence=[command(["valor", "gaps", "AAPL"], "link.json", sha)])),
                               aapl_world.run, folder)
    assert "relative path" in problem.message


def test_a_saved_output_must_be_json_and_the_command_must_be_valor(aapl_world, tmp_path):
    (tmp_path / "bad.json").write_bytes(b"not json")
    (tmp_path / "ok.json").write_bytes(b"{}")
    sha_bad = hashlib.sha256(b"not json").hexdigest()
    sha_ok = hashlib.sha256(b"{}").hexdigest()
    (p,) = check_answers(one(backed(evidence=[command(["valor", "gaps", "A"], "bad.json", sha_bad)])),
                         aapl_world.run, tmp_path)
    assert "not a saved JSON" in p.message
    for argv in (["other", "gaps", "A"], ["valor"], ["valor", "gaps", "A", "--run=r.json"],
                 ["valor", "report-tables", "A", "--ru", "r.json"]):
        rec = one(backed(evidence=[command(argv, "ok.json", sha_ok)]))
        (p,) = check_answers(rec, aapl_world.run, tmp_path)
        assert "read-only" in p.message, argv


def test_a_disputed_claim_keeps_both_positions_and_a_stated_change(aapl_world, tmp_path):
    one_side = backed("disputada", "disputada", positions={"nota": "amplio", "contraria": ""})
    assert codes(one(one_side), aapl_world.run, tmp_path) == ["positions_missing"]
    only_note = backed("disputada", "disputada", positions={"nota": "amplio"})
    assert codes(one(only_note), aapl_world.run, tmp_path) == ["positions_missing"]
    # the analyst disputes and the judge backs it: the positions are still asked for
    assert codes(one(backed("disputada", "respaldada")), aapl_world.run, tmp_path) == ["positions_missing"]


def test_the_reason_of_the_judge_carries_no_figures(aapl_world, tmp_path):
    from interrogation_support import AUDITED

    from valor.interrogation import check_structure
    no = {**NO, "reason": "La cifra de 2023 no está."}
    rec = one(no, backed())
    assert [p.code for p in check_structure(rec, aapl_world.run, AUDITED)] == ["digits_in_text"]


def test_a_withdrawal_needs_four_words(aapl_world):
    no = {**NO}
    assert MIN_WITHDRAWN_WORDS == 4
    _, problems = check_finals(one(no, no, withdrawn="Si el foso."), aapl_world.run)
    assert [p.code for p in problems] == ["withdrawn_missing"]
    assert check_finals(one(no, no, withdrawn="Si el foso dura."), aapl_world.run)[1] == []


SHAPES = [
    lambda r: r["auditors"].__setitem__(0, "x"),
    lambda r: r["auditors"][0].update(thesis=5),
    lambda r: r["auditors"][0].update(model=["a"]),
    lambda r: r["auditors"][0].update(id=["a"]),
    lambda r: r.update(questions="x"),
    lambda r: r["questions"].__setitem__(0, "x"),
    lambda r: r["questions"][0].update(text=5),
    lambda r: r["questions"][0].update(type=["dato"]),
    lambda r: r["questions"][0].update(askers=[[1]]),
    lambda r: r["questions"][0].update(askers="A"),
    lambda r: r["questions"][0].update(mandatory={"kind": "override", "id": [1]}),
    lambda r: r["questions"][0].update(mandatory="x"),
    lambda r: r["questions"][0].update(rounds="x"),
    lambda r: r["questions"][0]["rounds"].__setitem__(0, "x"),
    lambda r: r["questions"][0]["rounds"][0].update(change=5),
    lambda r: r["questions"][0]["rounds"][0].update(positions=[]),
    lambda r: r["questions"][0]["rounds"][0].update(positions="x"),
    lambda r: r["questions"][0]["rounds"][0].update(positions={"nota": 5}),
    lambda r: r["questions"][0]["rounds"][0].update(verdict="no_respaldada", reason=5),
    lambda r: r["questions"][0]["rounds"][0].update(evidence=3),
    lambda r: r["questions"][0]["rounds"][0].update(evidence=[3]),
    lambda r: r["questions"][0]["rounds"][0].update(outcome=["x"]),
    lambda r: r["questions"][0]["rounds"][0].update(verdict=["x"]),
]


@pytest.mark.parametrize("change", SHAPES)
def test_a_record_of_another_shape_is_a_problem_never_an_exception(aapl_world, tmp_path, change):
    from interrogation_support import AUDITED

    from valor.interrogation import check_structure
    rec = record()
    change(rec)
    assert "record_shape" in [p.code for p in check_structure(rec, aapl_world.run, AUDITED)]
    assert "record_shape" in codes(rec, aapl_world.run, tmp_path)
    finals, problems = check_finals(rec, aapl_world.run)
    assert "record_shape" in [p.code for p in problems]


def test_a_round_without_an_outcome_or_a_question_without_rounds_does_not_break_the_outcome(aapl_world):
    rec = record()
    del rec["questions"][0]["rounds"][0]["outcome"]
    check_finals(rec, aapl_world.run)
    rec = record()
    rec["questions"][0]["rounds"] = []
    check_finals(rec, aapl_world.run)
    rec = record()
    rec["questions"][0]["mandatory"] = {"id": 1}
    check_finals(rec, aapl_world.run)


def _count_run(run, tmp_path, *, copied=False):
    """The run with one share count citing page 1 of a made-up PDF: in the analyst's form (the PDF), or in
    the form of the audit copy (the text of the page)."""
    from pdf_support import Page, make_pdf

    from valor.pdf import text as pdf_text
    from valor.runfile import sha256_file

    cover = Page(title="Consolidated governance statement of the board", years=(2026, 2025),
                 rows=(("Directors present at the meeting", "9", "8"),))
    pdf = make_pdf(tmp_path / "annual.pdf", [cover, Page(
        title="Evolution of stock ownership", years=(2026, 2025),
        rows=(("Ordinary Shares issued", "141,331,634", "1"),))])
    entry = {"id": 1, "pdf_path": str(pdf), "pdf_page": 2, "pdf_sha256": sha256_file(pdf)}
    text = pdf_text.page_text(pdf, 2)
    if copied:
        page = tmp_path / "share-count-1.txt"
        page.write_text(text, encoding="utf-8")
        entry = {k: v for k, v in entry.items() if k != "pdf_path"} | {
            "text_path": str(page), "text_sha256": sha256_file(page)}
    made = run_with(run, share_counts=(1,))
    made["judgements"]["share_counts"] = [entry]
    return made, text


@pytest.mark.parametrize("copied", [False, True])
def test_a_quotation_of_the_page_a_share_count_cites_backs_an_answer(aapl_world, tmp_path, copied):
    run, text = _count_run(aapl_world.run, tmp_path, copied=copied)
    quote = " ".join(text.split()[:10])
    item = cita(quote, source="share-count-1")
    assert codes(one(backed(evidence=[item])), run, tmp_path) == []
    other = cita("sells cars and trucks to businesses across every continent", source="share-count-1")
    (problem,) = check_answers(one(backed(evidence=[other])), run, tmp_path)
    assert problem.code == "evidence_not_backed" and "citation_quote_not_found" in problem.message


def test_a_share_count_page_that_is_gone_or_not_in_the_run_backs_nothing(aapl_world, tmp_path):
    from pathlib import Path

    run, text = _count_run(aapl_world.run, tmp_path)
    quote = " ".join(text.split()[:10])
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="share-count-2")])), run, tmp_path)
    assert problem.code == "evidence_not_backed" and "neither a document nor a snapshot" in problem.message
    other = {**run["judgements"]["share_counts"][0], "pdf_sha256": "0" * 64}  # a PDF that is not that one
    changed = run | {"judgements": {**run["judgements"], "share_counts": [other]}}
    problems = check_answers(one(backed(evidence=[cita(quote, source="share-count-1")])), changed, tmp_path)
    assert [p.code for p in problems] == ["evidence_not_backed"] and "share-count-1" in problems[0].message
    Path(run["judgements"]["share_counts"][0]["pdf_path"]).unlink()
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="share-count-1")])), run, tmp_path)
    assert problem.code == "evidence_not_backed" and "share-count-1" in problem.message
    (tmp_path / "again").mkdir()
    run, text = _count_run(aapl_world.run, tmp_path / "again", copied=True)
    Path(run["judgements"]["share_counts"][0]["text_path"]).unlink()
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="share-count-1")])), run, tmp_path)
    assert problem.code == "evidence_not_backed" and "citation_text_missing" in problem.message


def test_a_quotation_of_another_page_of_the_pdf_is_not_in_the_cited_page(aapl_world, tmp_path):
    from valor.pdf import text as pdf_text

    run, text = _count_run(aapl_world.run, tmp_path)
    first = " ".join(pdf_text.page_text(__import__("pathlib").Path(run["judgements"]["share_counts"][0][
        "pdf_path"]), 1).split()[:10])
    (problem,) = check_answers(one(backed(evidence=[cita(first, source="share-count-1")])), run, tmp_path)
    assert problem.code == "evidence_not_backed" and "citation_quote_not_found" in problem.message


@pytest.mark.parametrize("ident", ["share-count-01", "share-count-001", "share-count-\u0661",
                                   "share-count-+1", "Share-Count-1", "share-count-1 "])
def test_the_id_of_a_share_count_source_is_exact(aapl_world, tmp_path, ident):
    run, text = _count_run(aapl_world.run, tmp_path)
    quote = " ".join(text.split()[:10])
    problems = check_answers(one(backed(evidence=[cita(quote, source=ident)])), run, tmp_path)
    assert [p.code for p in problems] == ["evidence_not_backed"]
    assert "neither a document nor a snapshot" in problems[0].message


def test_a_changed_pdf_and_a_missing_one_are_said_as_what_they_are(aapl_world, tmp_path):
    from pathlib import Path

    run, text = _count_run(aapl_world.run, tmp_path)
    quote = " ".join(text.split()[:10])
    pdf = Path(run["judgements"]["share_counts"][0]["pdf_path"])
    pdf.write_bytes(pdf.read_bytes() + b"\n%another download")
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="share-count-1")])), run, tmp_path)
    assert "citation_text_changed" in problem.message
    pdf.unlink()
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="share-count-1")])), run, tmp_path)
    assert "citation_text_missing" in problem.message and "cannot be read" in problem.message


def test_the_pages_read_for_an_answer_are_not_left_in_the_temporary_folder(aapl_world, tmp_path):
    import tempfile
    from pathlib import Path

    def leftovers():
        return sorted(p.name for p in Path(tempfile.gettempdir()).glob("valor-answers-*"))

    run, text = _count_run(aapl_world.run, tmp_path)
    before = leftovers()
    assert codes(one(backed(evidence=[cita(" ".join(text.split()[:10]), source="share-count-1")])), run,
                 tmp_path) == []
    assert leftovers() == before


def test_the_guide_says_how_to_quote_the_page_of_a_share_count():
    from pathlib import Path

    guide = " ".join((Path(__file__).parent.parent / "plugin/skills/value-analyst/references/"
                      "interrogation.md").read_text(encoding="utf-8").split())
    assert '"kind": "cita"` with `"source": "share-count-<id>"`' in guide


@pytest.mark.parametrize("copied", [False, True])
def test_the_page_of_a_count_is_quoted_with_its_number(aapl_world, tmp_path, copied):
    run, text = _count_run(aapl_world.run, tmp_path, copied=copied)
    quote = " ".join(text.split()[:10])
    assert codes(one(backed(evidence=[cita(quote, "share-count-1", "p. 2")])), run, tmp_path) == []
    (problem,) = check_answers(one(backed(evidence=[cita(quote, "share-count-1", "p. 1")])), run, tmp_path)
    assert problem.code == "evidence_not_backed" and "citation_quote_elsewhere" in problem.message
    assert "it is on p. 2" in problem.message


@pytest.mark.parametrize("copied", [False, True])
def test_each_page_of_a_printed_measure_is_quoted_with_its_number(aapl_world, tmp_path, copied):
    from pdf_support import Page, make_pdf

    from valor.interrogation import page_source_text
    from valor.runfile import sha256_file

    pages = [Page(title=title, years=None, rows=((row, None, None),)) for title, row in (
        ("Alternative measures of the group", "The net debt takes off all the cash of the group"),
        ("Cover of the annual report", "Nothing of this page is ever cited by the measure"),
        ("Financial debt of the year", "The gross debt of the group is carried at cost"))]
    pdf = make_pdf(tmp_path / "annual.pdf", pages)
    entry = {"id": 1, "printed": [{"page": 3}], "definition_page": 1, "pdf_path": str(pdf),
             "pdf_sha256": sha256_file(pdf)}
    if copied:
        page = tmp_path / "printed-measure-1.txt"
        page.write_text(page_source_text(pdf, entry), encoding="utf-8")
        entry = {k: v for k, v in entry.items() if k != "pdf_path"} | {
            "text_path": str(page), "text_sha256": sha256_file(page)}
    run = run_with(aapl_world.run)
    run["judgements"]["printed_measures"] = [entry]

    def said(quote, locator):
        item = cita(quote, "printed-measure-1", locator)
        return [p.message for p in check_answers(one(backed(evidence=[item])), run, tmp_path)]

    assert said("The gross debt of the group is carried at cost", "p. 3") == []
    assert said("The net debt takes off all the cash of the group", "p. 1") == []
    assert said("The gross debt of the group is carried at cost", "") == []
    assert "citation_quote_elsewhere" in said("The gross debt of the group is carried at cost", "p. 1")[0]
    assert "citation_quote_not_found" in said("Nothing of this page is ever cited by the measure", "p. 2")[0]
    assert "citation_page_missing" in said("The gross debt of the group is carried at cost", "p. 9")[0]
