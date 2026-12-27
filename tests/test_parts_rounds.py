"""What the parts of a sum leave in the run beside their records, and what an answer about them may stand on
once some of them are gone."""

import json
import shutil

import pytest
import test_parts_acceptance as prosegur
from interrogation_support import backed, question, record, write_record
from pdf_support import make_pdf
from test_parts_acceptance import CASH, CLOSE, MARKS_OF_PARTS, PSG, parts_of_prosegur, run
from test_printed import page as pdf_page

from valor import interrogation
from valor.cli import main
from valor.interrogation import asked_about, audited_path, check_answers, mandatory_items, turn_of
from valor.runfile import sha256_file

ANCHOR = "La filial pesa mucho en la suma de las partes"
WITHDRAWN = "No sé cuánto pesa la filial"
world = prosegur.world  # the fixture of the acceptance test


def written(capsys, root, name="run.json"):
    """The run of ``report-tables`` as it is written, with the folder of the note."""
    folder = root / "analysis"
    out = run(capsys, root, "report-tables", PSG, "--run", str(folder / name))
    return json.loads((folder / name).read_text(encoding="utf-8")), out["tables"]


def their_debt(capsys, root):
    """The total debt of Prosegur Cash read again, in a PDF of its own; the id of the first record."""
    own = str(make_pdf(root / "cash-debt.pdf", [pdf_page(
        "Debt of Prosegur Cash", ("Total financial debt of Prosegur Cash", "1,804,352"),
        ("Maturing in less than one year", "214,006"), ("Maturing in more than one year", "1,590,346"))]))
    run(capsys, root, "printed-measure", CASH, "remove", "2")
    run(capsys, root, "printed-measure", CASH, "--measure", "total_debt", "--fiscal-year", "2025",
        "--value", "1804352", "--scale", "thousands", "--page", "1", "--pdf", own,
        "--quote", "Total financial debt of Prosegur Cash 1,804,352", "--reason", "note on debt")
    return sha256_file(root / "cash-debt.pdf")


# ---- the figures and the overrides of a subsidiary ----------------------------------------------


def test_the_debt_the_sum_takes_from_a_subsidiary_is_in_the_run(capsys, world):
    root, pdf = world
    digest = their_debt(capsys, root)
    parts_of_prosegur(capsys, root, pdf)
    made, _ = written(capsys, root)
    measures = made["judgements"]["printed_measures"]
    assert [(e["id"], e.get("company")) for e in measures] == [(1, None), (3, "Prosegur Cash")]
    assert digest in [d["id"] for d in made["documents"]]  # the auditors can open it
    assert [(e["id"], e["company"]) for e in made["removed_measures"]] == [(2, "Prosegur Cash")]
    lines = asked_about(made, "printed_measures", 1)["listed"]
    assert "de Prosegur Cash" in lines[1] and "de Prosegur" not in lines[0]


def test_with_no_table_the_figure_of_a_subsidiary_is_not_one_in_force(capsys, world):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    for ident in ("1", "2", "3", "4"):
        run(capsys, root, "group-part", PSG, "remove", ident)
    made, _ = written(capsys, root)
    assert [e["id"] for e in made["judgements"]["printed_measures"]] == [1]
    assert [(e["id"], e["company"]) for e in made["removed_measures"]] == [(2, "Prosegur Cash")]


def test_a_company_without_parts_keeps_the_figures_of_no_other(capsys, world):
    root, _ = world
    made, _ = written(capsys, root)
    assert [e["id"] for e in made["judgements"]["printed_measures"]] == [1]
    assert "removed_measures" not in made and made["judgements"]["overrides"] == []


def test_an_override_of_a_subsidiary_is_a_judgement_of_the_run(capsys, world):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    before, _ = written(capsys, root)
    run(capsys, root, "override", CASH, "ifrs-full:CurrentLeaseLiabilities", "cash", "--from", "2025-01-01",
        "--to", "2025-12-31", "--reason", "read as cash")
    run(capsys, root, "fetch", CASH)
    made, _ = written(capsys, root)
    [row] = made["judgements"]["overrides"]
    assert row["company"] == "Prosegur Cash" and row["figures"] > 0
    assert (made["references"]["parts.book_rest"]["values"]["current"]
            != before["references"]["parts.book_rest"]["values"]["current"])
    assert ("override", row["id"]) in mandatory_items(made)


def test_a_figure_of_a_subsidiary_does_not_stand_for_the_one_of_the_company(tmp_path):
    item = {"kind": "valor", "ref": "printed.total_debt", "year": "2025"}
    theirs = {"id": 2, "measure": "total_debt", "fiscal_year": 2025, "company": "Prosegur Cash"}
    mine = {"id": 1, "measure": "total_debt", "fiscal_year": 2025}
    assert interrogation._evidence_problem(item, {"references": {}, "removed_measures": [theirs]}, tmp_path,
                                           {}, removed=True)
    assert interrogation._evidence_problem(item, {"references": {}, "removed_measures": [mine]}, tmp_path,
                                           {}, removed=True) is None


def test_what_is_said_of_a_figure_of_a_subsidiary_says_whose_it_is():
    theirs = {"id": 3, "group": "debt", "company": "Prosegur Cash"}
    mandatory = {"kind": "printed_measures", "id": 1, "asked": [3]}
    fell = {"mandatory": mandatory, "id": "q1",
            "rounds": [{"verdict": "no_respaldada", "falls": [3], "outcome": "sostenida"}]}
    [problem] = interrogation._still_recorded(fell, "no_lo_se", [theirs])
    assert "printed measure 3 of Prosegur Cash" in problem.message
    late = {"judgements": {"printed_measures": [{"id": 4, "group": "debt", "company": "Prosegur Cash"}]}}
    [problem] = interrogation._not_asked(late, ("printed_measures", 1), [fell], "A", "record")
    assert "printed measure 4 of Prosegur Cash" in problem.message


# ---- what a figure or a page of a part that is gone backs ---------------------------------------


def part(ident, **more):
    return {"id": ident, "name": f"Part {ident}", "method": "market", "figures": {"value": {"page": 1}},
            **more}


def parts_question(number, asked, rounds=None):
    mandatory = {"kind": "group_parts", "id": number, "asked": list(asked),
                 "listed": [f"id {i}: una parte" for i in asked]}
    return question(f"g{number}", ["ABC"[turn_of("group_parts", number)]], mandatory=mandatory,
                    rounds=rounds)


def unbacked(item, folder, *, asked, gone, references=None):
    """Why one piece of evidence is refused: a record whose question about the parts asked ``asked``, and a
    run whose parts not in the table are ``gone``."""
    run_data = {"references": references or {}, "judgements": {}, "documents": [], "snapshots": [],
                "removed_group_parts": gone}
    given = record(questions=[parts_question(1, asked, [backed(evidence=[item])])])
    return [p.message for p in check_answers(given, run_data, folder) if p.code == "evidence_not_backed"]


@pytest.mark.parametrize("ref", ["parts.sum", "parts.discount", "parts.paid_rest", "parts.book_rest",
                                 "parts.times", "sum", "discount", "paid_rest", "book_rest", "times"])
def test_a_figure_of_the_parts_stands_after_the_removal_of_one_that_was_asked_about(ref, tmp_path):
    item = {"kind": "valor", "ref": ref}
    assert unbacked(item, tmp_path, asked=[1], gone=[part(1)]) == []


@pytest.mark.parametrize("item", [{"kind": "valor", "ref": "parts.nonsense"},
                                  {"kind": "valor", "ref": "nonsense"},
                                  {"kind": "valor", "ref": "parts.times", "year": "1999"}])
def test_only_a_figure_of_the_parts_without_a_year_stands(item, tmp_path):
    assert unbacked(item, tmp_path, asked=[1], gone=[part(1)])


def test_a_part_removed_before_the_panel_backs_nothing(tmp_path):
    page = tmp_path / "group-part-2.txt"
    page.write_text("[PDF p. 1]\nShares of the part in issue at the close\n", encoding="utf-8")
    never = part(2, text_path=str(page), text_sha256=sha256_file(page))
    assert unbacked({"kind": "valor", "ref": "parts.times"}, tmp_path, asked=[1], gone=[never])
    quoted = {"kind": "cita", "source": "group-part-2", "locator": "",
              "quote": "Shares of the part in issue at the close"}
    assert unbacked(quoted, tmp_path, asked=[1], gone=[never])
    assert unbacked(quoted, tmp_path, asked=[2], gone=[never]) == []


def test_section_eleven_says_in_words_a_figure_of_the_parts_that_is_gone():
    for ref, said in (("parts.times", "Veces el resultado del resto"), ("sum", "Suma de las partes"),
                      ("parts.paid_rest", "Lo que el precio paga por el resto")):
        item = {"kind": "valor", "ref": ref}
        assert interrogation._evidence_text(item, {"references": {}}, set()) == said


# ---- a record in force is in one of the two lists -----------------------------------------------


def test_a_record_the_table_leaves_out_stays_in_the_run(capsys, world):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    for ident in ("2", "3", "4"):
        run(capsys, root, "group-part", PSG, "remove", ident)
    made, tables = written(capsys, root)
    assert "sum_of_parts" not in tables and "group_parts" not in made["judgements"]
    assert [e["id"] for e in made["removed_group_parts"]] == [1, 2, 3, 4]  # the own value is in force


# ---- the whole path: run, questions, a part that falls, removal, again ---------------------------


def note_of(capsys, root, *lines):
    """The note with these lines, rendered and checked against the run."""
    folder = root / "analysis"
    note = folder / "note.md"
    if "{{valor-table:sum_of_parts}}" in lines:
        lines = (*lines, MARKS_OF_PARTS)
    note.write_text("{{valor-table:summary_figures}}\n\n### Las partes y lo que paga el precio\n\n"
                    + "\n\n".join(lines) + "\n\n## 10. Lo que no sé\n\n" + WITHDRAWN + ".\n",
                    encoding="utf-8")
    for command in ("render-note", "check-note"):
        run(capsys, root, command, str(note), str(folder / "run.json"))
    return note


def cited(ident, quote):
    return {"kind": "cita", "source": f"group-part-{ident}", "locator": "", "quote": quote}


def asked_of(run_data, falls):
    """The record the panel leaves: every mandatory question of the run, the first about the parts ending in
    a «no respaldada» on those of ``falls``, the other two standing on the figures and pages of the parts."""
    pages = [cited(2, f"Prosegur Cash share price closed {CLOSE} 0.63"),
             cited(3, f"Telefonica stake valued {CLOSE} 172,812")]
    revenue = {"kind": "valor", "ref": "line.revenue", "year": "2025"}
    rounds = {("group_parts", 1): [backed(verdict="no_respaldada", reason="La cifra no es la del cierre.",
                                          falls=falls, evidence=[pages[0]]),
                                   backed("no_lo_se", None, evidence=[])],  # the claim is withdrawn
              ("group_parts", 2): [backed(evidence=[{"kind": "valor", "ref": "parts.times"}, *pages])],
              ("group_parts", 3): [backed(evidence=[{"kind": "valor", "ref": "paid_rest"}, *pages])]}
    questions = []
    for kind, ident in mandatory_items(run_data):
        mandatory = {"kind": kind, "id": ident, **asked_about(run_data, kind, ident)}
        questions.append(question(
            f"{kind}-{ident}", ["ABC"[turn_of(kind, ident)]], mandatory=mandatory, anchor=ANCHOR,
            rounds=rounds.get((kind, ident), [backed(evidence=[revenue])]),
            withdrawn=WITHDRAWN if (kind, ident) == ("group_parts", 1) else None))
    return questions


def interrogated(capsys, root, falls):
    """Own value, Prosegur Cash and Telefónica (ids 1 to 3; the property is removed before the panel), the
    note, and the record saved with what the auditors and the judge left."""
    pdf = str(root / "passages.pdf")
    parts_of_prosegur(capsys, root, pdf, "unknown")
    run(capsys, root, "group-part", PSG, "remove", "4")
    made, _ = written(capsys, root)
    note = note_of(capsys, root, ANCHOR + ".", "{{valor-table:sum_of_parts}}")
    shutil.copyfile(note, audited_path(note))
    write_record(note, record(audited=note.read_text(encoding="utf-8"), questions=asked_of(made, falls)))
    return note


def checked(capsys, root, note):
    """``valor interrogation``: the codes of its problems, or its answer."""
    code = main(["interrogation", str(note), str(root / "analysis" / "run.json")], env={})
    out = json.loads(capsys.readouterr().out)
    return out if code == 0 else sorted((p["code"], p["message"]) for p in out["problems"])


def removed(capsys, root, *idents):
    for ident in idents:
        run(capsys, root, "group-part", PSG, "remove", ident)
    return written(capsys, root)


def test_a_part_that_falls_is_removed_and_the_answers_already_judged_stand(capsys, world):
    root, _ = world
    note = interrogated(capsys, root, falls=[3])
    problems = checked(capsys, root, note)
    assert any(code == "group_part_not_removed" and "part 3" in said for code, said in problems)
    made, tables = removed(capsys, root, "3")
    assert [e["id"] for e in made["judgements"]["group_parts"]] == [1, 2]
    note = note_of(capsys, root, "{{valor-table:sum_of_parts}}")
    out = checked(capsys, root, note)
    assert isinstance(out, dict), out
    assert out["ok"] and out["tables"]


def test_when_every_part_falls_the_table_goes_and_the_answers_stand(capsys, world):
    root, _ = world
    note = interrogated(capsys, root, falls=[1, 2, 3])
    made, tables = removed(capsys, root, "1", "2", "3")
    assert "sum_of_parts" not in tables and "group_parts" not in made["judgements"]
    note = note_of(capsys, root, "La suma de las partes no se sostiene.")
    out = checked(capsys, root, note)
    assert isinstance(out, dict), out
    assert out["ok"]
    section = json.dumps(json.loads((root / "analysis" / "run.json").read_text())["tables"],
                         ensure_ascii=False)
    for said in ("Veces el resultado del resto", "Lo que el precio paga por el resto"):
        assert said in section, said


def test_a_subsidiary_that_is_also_a_peer_lists_its_override_once(capsys, world):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    run(capsys, root, "override", CASH, "ifrs-full:CurrentLeaseLiabilities", "cash", "--from", "2025-01-01",
        "--to", "2025-12-31", "--reason", "read as cash")
    run(capsys, root, "fetch", CASH)
    path = root / "analysis" / "peers.json"
    run(capsys, root, "report-tables", PSG, "--peers", CASH, "--run", str(path))
    made = json.loads(path.read_text(encoding="utf-8"))
    assert [row["company"] for row in made["judgements"]["overrides"]] == ["Prosegur Cash"]
