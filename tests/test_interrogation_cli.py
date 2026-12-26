"""``valor interrogation``: the record checked against the note and the run, and section 11 written into
the run as a table of the engine that the note pastes and ``check-note`` compares (Task 9)."""

import json

import pytest
from interrogation_support import THESES, backed, question, record, sha, write_record
from run_support import World

from valor.cli import main
from valor.http import seed_cache
from valor.interrogation import (
    audited_path,
    check_record,
    interrogation_tables,
    record_path,
)

NOTE = """# Apple (AAPL)

## Resumen

{{valor-table:summary_figures}}

Las ventas de 2023 fueron {{valor:line.revenue:2023}}.

## 6. Fosos (Dorsey)

Se dice mucho de ella. Apple tiene un foso amplio por su marca. Otra frase que nadie toca.

## 10. Lo que no sé

La cuota de mercado en servicios no la sé.

## 11. Interrogatorio

{{valor-table:interrogation}}
"""
ENV = {"VALOR_OFFLINE": "1"}


def prepared(world: World, tmp_path, capsys, questions=None, note_text=NOTE):
    """A copy of the run, the note as it was audited (rendered, without section 11's table yet), the kept
    audited copy and the record."""
    run = world.copy_to(tmp_path)
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    audited = note_text.replace("{{valor-table:interrogation}}\n", "")
    note.write_text(audited, encoding="utf-8")
    assert main(["render-note", str(note), str(run)], env=ENV) == 0
    audited = note.read_text(encoding="utf-8")
    audited_path(note).write_text(audited, encoding="utf-8")
    note.write_text(audited + "\n{{valor-table:interrogation}}\n", encoding="utf-8")
    write_record(note, record(audited, questions))
    capsys.readouterr()
    return note, run


def interrogate(note, run, capsys):
    code = main(["interrogation", str(note), str(run)], env=ENV)
    return code, json.loads(capsys.readouterr().out)


def test_a_sound_record_becomes_section_eleven_and_the_note_passes_with_it(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys)
    code, out = interrogate(note, run, capsys)
    assert code == 0 and out["ok"] and out["tables"] == ["interrogation"] and out["questions"] == 1
    assert out["outcomes"] == {"sostenida": 1} and out["verdicts"] == {"respaldada": 1}
    saved = json.loads(run.read_text(encoding="utf-8"))
    table = saved["tables"]["interrogation"]
    assert "| N.º | Pregunta | Tipo | Quién | Resultado | Veredicto |" in table
    assert "| 1 | ¿Qué prueba sostiene el foso amplio y qué cifra lo contradiría? | juicio | auditor 1 " \
           "| sostenida | respaldada |" in table
    assert f"- Tesis contraria del auditor 2: {THESES['B']}" in table
    assert "- Pregunta 1, prueba: Ingresos, ejercicio 2023" in table
    assert "interrogation" in saved["required"] and saved["order"][-2:] == ["interrogation", "sources"]
    assert saved["interrogation"]["record_sha256"] == sha(record_path(note).read_text(encoding="utf-8"))
    assert main(["render-note", str(note), str(run)], env=ENV) == 0
    assert main(["check-note", str(note), str(run)], env=ENV) == 0
    capsys.readouterr()


def test_a_note_without_section_eleven_does_not_pass_once_it_is_written(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys)
    assert interrogate(note, run, capsys)[0] == 0
    note.write_text(note.read_text(encoding="utf-8").replace("{{valor-table:interrogation}}\n", ""),
                    encoding="utf-8")
    assert main(["check-note", str(note), str(run)], env=ENV) == 1
    found = json.loads(capsys.readouterr().out)["findings"]
    assert ("table_required", "interrogation") in [(f["code"], f["token"]) for f in found]


def test_a_record_that_breaks_a_rule_writes_nothing_and_lists_every_problem(aapl_world, tmp_path, capsys):
    bad = [question("q1", ["A"], anchor="no está en la nota"),
           question("q2", ["B"], rounds=[backed(evidence=[])])]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=bad)
    before = run.read_bytes()
    code, out = interrogate(note, run, capsys)
    assert code == 1 and out["error"] == "interrogation_invalid"
    assert [p["code"] for p in out["problems"]] == ["anchor_not_in_note"]  # the shape first, then the rest
    assert run.read_bytes() == before


def test_a_withdrawn_claim_must_be_in_section_ten(aapl_world, tmp_path, capsys):
    gone = [question("q1", ["A"], rounds=[backed("no_lo_se", None)], withdrawn="Si el foso es amplio.")]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone)
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["withdrawn_not_in_section_10",
                                                                  "withdrawn_still_in_note"]
    note.write_text(note.read_text(encoding="utf-8").replace(
        "La cuota de mercado en servicios no la sé.", "La cuota de mercado en servicios no la sé. Si el "
        "foso es amplio."), encoding="utf-8")
    code, out = interrogate(note, run, capsys)  # in section 10, but the claim is still in section 6
    assert code == 1 and [p["code"] for p in out["problems"]] == ["withdrawn_still_in_note"]
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida."), encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 0 and out["outcomes"] == {"no_lo_se": 1} and out["verdicts"] == {"none": 1}
    table = json.loads(run.read_text(encoding="utf-8"))["tables"]["interrogation"]
    assert "| no lo sé | — (sin juez: retirada) |" in table
    assert "- Pregunta 1, a «Lo que no sé»: Si el foso es amplio." in table


def test_an_override_the_interrogation_did_not_support_must_be_removed_first(aapl_world, tmp_path, capsys):
    no = backed("sostenida", "no_respaldada", reason="El concepto no es esa línea.")
    asked = [question("o1", ["A"], mandatory={"kind": "override", "id": 1}, rounds=[no, no],
                      withdrawn="La línea que daba el override.")]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=asked,
                         note_text=NOTE.replace("no la sé.", "no la sé. La línea que daba el override."))
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida."), encoding="utf-8")
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["overrides"] = [{"id": 1, "effect": "applied"}]
    run.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["override_not_removed"]
    assert "valor override remove 1" in out["problems"][0]["message"]
    saved["judgements"]["overrides"] = [{"id": 1, "effect": "removed", "figures": 3}]  # removed, not fetched
    run.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, run, capsys)  # the figures still carry it: fetch and report-tables first
    assert code == 1 and [p["code"] for p in out["problems"]] == ["override_not_removed"]
    assert "valor fetch" in out["problems"][0]["message"]
    saved["judgements"]["overrides"] = []  # fetched again: the entry is gone
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


def test_a_removed_override_fetched_again_does_not_stay_unremoved_for_the_interrogation(
        aapl_world, tmp_path, capsys):
    """The loop of a real run: the gaps a removal leaves are not figures carrying the override."""
    from test_overrides import _rows, fact, new

    from valor.chart import load_chart
    from valor.overrides import remove_override
    from valor.store import Company, Store

    s, chart = Store(":memory:"), load_chart()
    s.upsert_company(Company("sec:1", "Acme"))
    o = remove_override(s, new(s, chart).id)
    gaps = [fact(o.id, removed=True, concept=o.key)] * 4
    no = backed("sostenida", "no_respaldada", reason="El concepto no es esa línea.")
    asked = [question("o1", ["A"], mandatory={"kind": "override", "id": o.id}, rounds=[no, no],
                      withdrawn="La línea que daba el override.")]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=asked,
                         note_text=NOTE.replace("no la sé.", "no la sé. La línea que daba el override."))
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida."), encoding="utf-8")
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["overrides"] = _rows(s, chart, [fact(o.id)] * 4)  # removed, not fetched
    run.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["override_not_removed"]
    saved["judgements"]["overrides"] = _rows(s, chart, gaps)  # removed and fetched again
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0
    s.close()


def test_a_new_run_of_report_tables_drops_section_eleven(aapl_world, tmp_path, capsys):
    from run_support import report_tables

    note, run = prepared(aapl_world, tmp_path, capsys)
    assert interrogate(note, run, capsys)[0] == 0
    fresh = tmp_path / "again" / run.name
    fresh.parent.mkdir()
    fresh.write_bytes(run.read_bytes())
    report_tables(aapl_world.data_dir, "--run", str(fresh))
    assert "interrogation" not in json.loads(fresh.read_text(encoding="utf-8"))["tables"]


def test_a_quotation_of_a_snapshot_backs_an_answer(aapl_world, tmp_path, capsys):
    from test_citation_cli import PAGE, QUOTE

    url = "https://example.com/r"
    seed_cache(tmp_path / "data" / "cache", url, PAGE.encode(), "2026-10-22")
    note, run = prepared(aapl_world, tmp_path, capsys)
    assert main(["snapshot", url, "--run", str(run), "--tier", "C"],
                env={"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}) == 0
    ident = json.loads(capsys.readouterr().out)["id"]
    cited = [question("q1", ["A"], rounds=[backed(evidence=[
        {"kind": "cita", "quote": QUOTE, "source": ident, "locator": ""}])])]
    write_record(note, record(audited_path(note).read_text(encoding="utf-8"), cited))
    code, out = interrogate(note, run, capsys)
    assert code == 0
    table = json.loads(run.read_text(encoding="utf-8"))["tables"]["interrogation"]
    assert f"prueba: cita en {ident}\n" in table  # the page names it, as any source
    wrong = [question("q1", ["A"], rounds=[backed(evidence=[
        {"kind": "cita", "quote": QUOTE.replace("recompra", "venta"), "source": ident, "locator": ""}])])]
    write_record(note, record(audited_path(note).read_text(encoding="utf-8"), wrong))
    code, out = interrogate(note, run, capsys)
    assert code == 1 and "citation_quote_not_found" in out["problems"][0]["message"]


def test_a_missing_or_broken_record_is_an_error_with_its_code(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys)
    record_path(note).unlink()
    assert interrogate(note, run, capsys)[1]["error"] == "interrogation_missing"
    record_path(note).write_text("{not json", encoding="utf-8")
    assert interrogate(note, run, capsys)[1]["error"] == "interrogation_record"


def test_a_long_interrogation_is_cut_into_parts_and_render_note_pastes_them_all(aapl_world, tmp_path, capsys):
    many = [question(f"q{i}", [("A", "B", "C")[i % 3]]) for i in range(30)]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=many)
    code, out = interrogate(note, run, capsys)
    assert code == 0 and len(out["tables"]) > 1 and out["tables"][0] == "interrogation_1"
    assert main(["render-note", str(note), str(run)], env=ENV) == 0
    assert main(["check-note", str(note), str(run)], env=ENV) == 0
    text = note.read_text(encoding="utf-8")
    assert all(f"<!-- valor-table:{name} -->" in text for name in out["tables"])
    capsys.readouterr()


def long_questions(count=27):
    """Questions each with lines of their own: a disputed one, with both positions, and its evidence."""
    disputed = backed("disputada", "disputada", positions={"nota": "La nota dice que el foso es amplio. " * 3,
                                                           "contraria": "La contraria dice que no. " * 3})
    return [question(f"q{i}", [("A", "B", "C")[i % 3]], rounds=[disputed]) for i in range(count)]


def finals_of(rec):
    return {q["id"]: ("disputada", "disputada") for q in rec["questions"]}


def test_a_long_record_pages_with_the_lines_of_each_question_in_the_part_of_its_row():
    rec = record(questions=long_questions())
    tables = interrogation_tables(rec, finals_of(rec), {})
    assert len(tables) >= 2 and list(tables) == [f"interrogation_{i}" for i in range(1, len(tables) + 1)]
    for n in range(1, 28):
        holders = [name for name, block in tables.items() if f"\n| {n} | " in block]
        mentions = [name for name, block in tables.items() if f"- Pregunta {n}, disputada." in block]
        assert len(holders) == 1 and mentions == holders


def test_the_parts_of_the_interrogation_are_as_long_as_its_own_budget_not_the_landscape_one():
    from valor.interrogation import INTERROGATION_BUDGET, INTERROGATION_WRAP
    from valor.report import BLOCK_BUDGET, block_lines
    rec = record(questions=long_questions())
    tables = interrogation_tables(rec, finals_of(rec), {})
    sizes = [block_lines(b, INTERROGATION_WRAP) for b in tables.values()]
    assert INTERROGATION_BUDGET > BLOCK_BUDGET and max(sizes) <= INTERROGATION_BUDGET
    assert max(sizes) > BLOCK_BUDGET  # a part uses the room a portrait page has


def test_a_record_without_questions_still_prints_the_theses_and_the_judge():
    rec = record(questions=[])
    (block,) = interrogation_tables(rec, {}, {}).values()
    assert all(f"- Tesis contraria del auditor {n}: " in block for n in (1, 2, 3))
    assert "- Juez: dicta el veredicto de cada respuesta" in block


def test_the_theses_and_the_judge_close_only_the_first_part_of_a_paged_interrogation():
    rec = record(questions=long_questions())
    tables = interrogation_tables(rec, finals_of(rec), {})
    assert len(tables) >= 2
    for n in (1, 2, 3):
        assert [name for name, b in tables.items() if f"- Tesis contraria del auditor {n}: " in b] == [
            "interrogation_1"]
    assert [name for name, b in tables.items() if "- Juez: " in b] == ["interrogation_1"]


def test_the_theses_come_before_the_lines_of_the_first_question_and_each_question_keeps_its_order():
    rec = record(questions=[question("q1", ["A"], rounds=[
        backed("sostenida", "no_respaldada", reason="El concepto no es esa línea."),
        backed("corregida", "respaldada", change="Rebajado el foso.")])])
    (block,) = interrogation_tables(rec, {"q1": ("corregida", "respaldada")}, {}).values()
    order = ["- Tesis contraria del auditor 1", "- Juez: ", "- Pregunta 1, no respaldada:",
             "- Pregunta 1, corregida:", "- Pregunta 1, prueba:"]
    assert [block.index(x) for x in order] == sorted(block.index(x) for x in order)


def test_many_long_questions_write_several_parts_into_section_eleven_and_check_note_accepts_it(
        aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys, questions=long_questions())
    code, out = interrogate(note, run, capsys)
    assert code == 0 and out["tables"] == [f"interrogation_{i}" for i in range(1, len(out["tables"]) + 1)]
    assert len(out["tables"]) >= 3
    assert main(["render-note", str(note), str(run)], env=ENV) == 0
    capsys.readouterr()
    assert main(["check-note", str(note), str(run)], env=ENV) == 0
    text = note.read_text(encoding="utf-8")
    assert all(f"<!-- valor-table:{name} -->" in text for name in out["tables"])
    assert text.count("- Tesis contraria del auditor 1") == 1  # the theses are in the first part only
    capsys.readouterr()


def test_the_table_carries_no_figure_the_record_did_not_get_from_the_engine():
    finals = {"q1": ("disputada", "disputada")}
    both = {"nota": "El foso es amplio.", "contraria": "El foso es estrecho."}
    rec = record(questions=[question("q1", ["C"], rounds=[backed("disputada", "disputada", positions=both)])])
    (block,) = interrogation_tables(rec, finals, {}).values()
    assert "- Pregunta 1, disputada. La nota: El foso es amplio. La contraria: El foso es estrecho." in block
    assert check_record is not None


def test_a_correction_must_change_the_note(aapl_world, tmp_path, capsys):
    fixed = [question("q1", ["A"], rounds=[backed("corregida", "respaldada", change="Rebajado el foso.")])]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=fixed)
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["correction_not_made"]
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene un foso estrecho por su marca."),
        encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


def test_a_record_of_the_wrong_shape_is_a_record_shape_problem_not_an_internal_error(
        aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys)
    before = run.read_bytes()
    for broken in ({"rounds": [1]}, {"anchor": 5}, {"mandatory": {"kind": "override", "id": [1]}},
                   {"askers": "A"}):
        rec = json.loads(record_path(note).read_text(encoding="utf-8"))
        rec["questions"][0].update(broken)
        record_path(note).write_text(json.dumps(rec), encoding="utf-8")
        code, out = interrogate(note, run, capsys)
        assert code == 1 and out["error"] == "interrogation_invalid", broken
        assert {p["code"] for p in out["problems"]} == {"record_shape"}, broken
    assert run.read_bytes() == before


def test_a_fault_of_the_program_is_not_hidden_behind_a_record_error(
        aapl_world, tmp_path, capsys, monkeypatch):
    import valor.cli

    def boom(*args):
        raise TypeError("a bug")

    note, run = prepared(aapl_world, tmp_path, capsys)
    monkeypatch.setattr(valor.cli, "check_record", boom)
    code, out = interrogate(note, run, capsys)
    assert code == 1 and out["error"] == "internal" and "a bug" in out["message"]


def test_a_mandatory_question_that_ends_corrected_must_change_the_note_too(aapl_world, tmp_path, capsys):
    fixed = backed("corregida", "respaldada", change="Rebajada la línea.")
    asked = [question("o1", ["A"], mandatory={"kind": "override", "id": 1}, rounds=[fixed])]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=asked)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["overrides"] = [{"id": 1, "effect": "applied"}]
    run.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["correction_not_made"]
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene un foso estrecho por su marca."),
        encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


def test_a_mandatory_question_that_ends_unknown_leaves_the_body_once_the_run_is_fetched_again(
        aapl_world, tmp_path, capsys):
    no = backed("no_lo_se", None)
    asked = [question("o1", ["A"], mandatory={"kind": "override", "id": 1}, rounds=[no],
                      withdrawn="Si el foso es amplio.")]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=asked,
                         note_text=NOTE.replace("no la sé.", "no la sé. Si el foso es amplio."))
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["overrides"] = []
    run.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, run, capsys)  # gone from the run, but the note still says it
    assert code == 1 and [p["code"] for p in out["problems"]] == ["withdrawn_still_in_note"]


def test_an_unknown_may_stay_in_the_body_if_its_judgement_says_so(aapl_world, tmp_path, capsys):
    gone = [question("q1", ["A"], rounds=[backed("no_lo_se", None)], withdrawn="Si el foso es amplio.")]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone,
                         note_text=NOTE.replace("no la sé.", "no la sé. Si el foso es amplio."))
    marked = ("Apple tiene un foso amplio por su marca. "
              "[juicio: foso.intangibles={}; fuentes: web-aaaaaaaaaaaa]")
    for value, expected in (("presente", 1), ("no_lo_se", 0)):
        text = note.read_text(encoding="utf-8")
        note.write_text(text.replace("Apple tiene un foso amplio por su marca.", marked.format(value)),
                        encoding="utf-8")
        code, out = interrogate(note, run, capsys)
        assert code == expected, value
        if expected:
            assert [p["code"] for p in out["problems"]] == ["withdrawn_still_in_note"]
        note.write_text(text, encoding="utf-8")


def test_a_correction_is_made_in_the_sentence_of_the_anchor_not_elsewhere(aapl_world, tmp_path, capsys):
    fixed = [question("q1", ["A"], rounds=[backed("corregida", "respaldada", change="Matizado el foso.")])]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=fixed)
    text = note.read_text(encoding="utf-8")
    note.write_text(text.replace("La cuota de mercado", "La cuota del mercado"),
                    encoding="utf-8")  # a change in section 10 is no correction
    assert interrogate(note, run, capsys)[1]["problems"][0]["code"] == "correction_not_made"
    note.write_text(text.replace("Apple tiene un foso amplio por su marca.",
                                 "Apple tiene un foso amplio por su marca. Es una marca conocida."),
                    encoding="utf-8")  # the sentence is the same, with one more beside it
    assert interrogate(note, run, capsys)[1]["problems"][0]["code"] == "correction_not_made"
    note.write_text(text.replace("Apple tiene un foso amplio por su marca.",
                                 "Apple tiene un foso amplio por su marca, según la empresa."),
                    encoding="utf-8")  # the anchor stays inside a sentence that changed
    assert interrogate(note, run, capsys)[0] == 0


def test_a_correction_to_a_cell_changes_its_row(aapl_world, tmp_path, capsys):
    table = "| Concepto | Valor |\n|---|---|\n| Margen | alto |\n| Deuda | baja |\n"
    fixed = [question("q1", ["A"], anchor="Margen | alto",
                      rounds=[backed("corregida", "respaldada", change="Rebajado el margen.")])]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=fixed,
                         note_text=NOTE.replace("## 10.", table + "\n## 10."))
    text = note.read_text(encoding="utf-8")
    note.write_text(text.replace("| Deuda | baja |", "| Deuda | alta |"), encoding="utf-8")
    assert interrogate(note, run, capsys)[1]["problems"][0]["code"] == "correction_not_made"
    note.write_text(text.replace("| Margen | alto |", "| Margen | medio |"), encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


def test_a_correction_must_change_the_sentence_of_the_anchor_and_not_its_neighbours(
        aapl_world, tmp_path, capsys):
    fixed = [question("q1", ["A"], rounds=[backed("corregida", "respaldada", change="Matizado el foso.")])]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=fixed)
    text = note.read_text(encoding="utf-8")
    for neighbour in ("Se dice mucho de ella.", "Otra frase que nadie toca."):
        note.write_text(text.replace(neighbour, neighbour + " Y más."), encoding="utf-8")
        assert interrogate(note, run, capsys)[1]["problems"][0]["code"] == "correction_not_made", neighbour
    note.write_text(text.replace("amplio por su marca.", "amplio por su marca, según ella."),
                    encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


def test_an_anchor_the_comparison_cannot_place_is_not_taken_as_gone():
    from valor.interrogation import anchor_left

    assert anchor_left("La STRASSE es larga hoy.", "la straße es larga", "") is False
    assert anchor_left("La calle es larga hoy.", "la straße es larga", "") is True


DATO = "[dato: 0000320193-23-000106, p. 2; «Note 5. Net income 289,972 126,592»; 289,972; miles]"


@pytest.mark.parametrize("mark", [DATO, "[cita: 0000320193-23-000106, p. 2]"])
def test_a_full_stop_inside_a_source_mark_does_not_end_the_sentence(mark):
    from valor.interrogation import _corrected, anchor_left

    audited = f"El negocio es sólido. Las oficinas ganan 290,0 M EUR {mark} y su foso es amplio. Fin."
    withdrawn = audited.replace("es amplio.", "es amplio [juicio: foso=no_lo_se].")
    assert anchor_left(withdrawn, "las oficinas ganan", audited) is True
    assert anchor_left(audited, "las oficinas ganan", audited) is False
    other = audited.replace("Fin.", "Fin [juicio: foso=no_lo_se].")  # it closes another sentence
    assert anchor_left(other, "las oficinas ganan", audited) is False
    for anchor in ("las oficinas ganan", "su foso es"):  # before and after the mark
        assert _corrected(audited, audited.replace("es amplio", "parece amplio"), anchor) is True
        assert _corrected(audited, audited.replace("sólido", "frágil"), anchor) is False


SOURCED = "El negocio es sólido. Las oficinas ganan 290,0 M EUR {} y su foso es amplio. Fin."
CITA = "[cita: 0000320193-23-000106, p. 4]"


@pytest.mark.parametrize("anchor", ["las oficinas ganan", "su foso es"])
@pytest.mark.parametrize("old,new,changes", [
    # the page prints the document and the place of a [dato], not its passage
    (DATO, DATO.replace("126,592", "126,592 82,697"), False),
    (DATO, DATO.replace("289,972; miles", "289,972; unidades"), False),
    (DATO, DATO.replace("p. 2", "p. 3"), True),
    (DATO, DATO.replace("23-000106", "22-000108"), True),
    (DATO, "", True), ("", DATO, True), (DATO, CITA, True),
    # a new page of a [cita], or a [cita] where there was none, may be the correction
    (CITA, CITA.replace("p. 4", "p. 5"), True), ("", CITA, True), (CITA, CITA, False)])
def test_what_the_page_prints_of_a_source_is_part_of_the_sentence(anchor, old, new, changes):
    from valor.interrogation import _corrected, anchor_left

    audited = SOURCED.format(old)
    assert _corrected(audited, SOURCED.format(new), anchor) is changes
    assert anchor_left(SOURCED.format(new), anchor, audited) is False  # the words still claim it
    known = audited.replace("es amplio.", "es amplio [juicio: foso=no_lo_se].")  # it was so when they read it
    assert anchor_left(known.replace(old, new) if old else known, anchor, known) is (changes and bool(old))


@pytest.mark.parametrize("anchor", [
    f"290,0 M EUR {DATO} y su foso", "289,972; miles] y su foso", f"290,0 M EUR {DATO[:60]}"])
def test_an_anchor_that_holds_the_mark_is_not_gone_with_its_passage(anchor):
    from valor.interrogation import anchor_left

    audited = SOURCED.format(DATO)
    assert anchor in audited
    assert anchor_left(SOURCED.format(DATO.replace("126,592", "126,592 82,697")), anchor, audited) is False
    assert anchor_left(audited, anchor, audited) is False
    assert anchor_left("El negocio es sólido. Fin.", anchor, audited) is True


def test_an_anchor_cut_inside_the_mark_is_not_withdrawn_by_a_new_passage():
    """The anchor is nowhere in the note, because it holds the end of the old passage: its words still are."""
    from valor.interrogation import anchor_left

    audited, anchor = SOURCED.format(DATO), "126,592»; 289,972; miles] y su foso"
    changed = SOURCED.format(DATO.replace("126,592", "126,592 82,697"))
    assert anchor in audited and anchor not in changed
    assert anchor_left(changed, anchor, audited) is False
    assert anchor_left(changed.replace("es amplio", "es estrecho"), anchor, audited) is True


def test_a_change_beside_an_anchor_that_holds_the_mark_leaves_the_claim():
    """The passage and another word of the sentence changed; the claim is still there."""
    from valor.interrogation import anchor_left

    audited = SOURCED.format(DATO)
    changed = SOURCED.format(DATO.replace("126,592", "126,592 82,697")).replace("Las oficinas", "Hoy todas")
    assert anchor_left(changed, f"290,0 M EUR {DATO} y su foso", audited) is False


# the turn of id 1 of each kind
ASKER = {"override": "A", "basis_reading": "B", "share_count": "C", "own_cash": "B"}


def _unsupported(kind, ident=1):
    no = backed("sostenida", "no_respaldada", reason="El concepto no es esa línea.")
    return question("m1", [ASKER[kind]], mandatory={"kind": kind, "id": ident},
                    rounds=[no, no], withdrawn="La línea que daba el juicio.")


def test_a_basis_reading_the_interrogation_did_not_support_must_be_removed_first(
        aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys, questions=[_unsupported("basis_reading")],
                         note_text=NOTE.replace("no la sé.", "no la sé. La línea que daba el juicio."))
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida."), encoding="utf-8")
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["basis_readings"] = [{"id": 1}]
    run.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["basis_reading_not_removed"]
    saved["judgements"]["basis_readings"] = []
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


def test_the_claim_copied_into_section_ten_is_not_still_in_the_note(aapl_world, tmp_path, capsys):
    # the anchor is in section 10 (and 11 shows it) but gone from the body: the withdrawal is made
    gone = [question("q1", ["A"], rounds=[backed("no_lo_se", None)], withdrawn="Apple tiene un foso amplio.",
                     anchor="un foso amplio por su marca")]
    text = NOTE.replace("no la sé.", "no la sé. Apple tiene un foso amplio.")
    text = text.replace("Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida.")
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone, note_text=text)
    audited_path(note).write_text(audited_path(note).read_text(encoding="utf-8").replace(
        "Apple tiene una marca conocida.", "Apple tiene un foso amplio por su marca."), encoding="utf-8")
    note.write_text(note.read_text(encoding="utf-8").replace(
        "no la sé. Apple tiene un foso amplio.", "no la sé. Apple tiene un foso amplio por su marca."),
        encoding="utf-8")
    gone[0]["withdrawn"] = "Apple tiene un foso amplio por su marca."
    write_record(note, record(audited_path(note).read_text(encoding="utf-8"), gone))
    assert interrogate(note, run, capsys)[0] == 0


def test_a_withdrawal_without_section_ten_is_its_own_problem(aapl_world, tmp_path, capsys):
    gone = [question("q1", ["A"], rounds=[backed("no_lo_se", None)], withdrawn="Si el foso es amplio.")]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone)
    note.write_text(note.read_text(encoding="utf-8").replace("## 10. Lo que no sé", "## 10. Otra cosa"),
                    encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 1 and "section_10_missing" in [p["code"] for p in out["problems"]]
    assert out["error"] == "interrogation_invalid"


def test_running_the_command_again_leaves_one_section_eleven(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys)
    assert interrogate(note, run, capsys)[0] == 0
    assert interrogate(note, run, capsys)[0] == 0
    saved = json.loads(run.read_text(encoding="utf-8"))
    assert [n for n in saved["tables"] if n.startswith("interrogation")] == ["interrogation"]
    assert saved["required"].count("interrogation") == 1 and saved["order"].count("interrogation") == 1


def test_without_the_kept_copy_of_the_audited_note_nothing_is_written(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys)
    audited_path(note).unlink()
    before = run.read_bytes()
    code, out = interrogate(note, run, capsys)
    assert code == 1 and "audited_note_missing" in [p["code"] for p in out["problems"]]
    assert run.read_bytes() == before


def test_a_missing_run_leaves_no_lock_behind(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys)
    ghost = tmp_path / "ghost" / "nope.json"
    ghost.parent.mkdir()
    code, out = interrogate(note, ghost, capsys)
    assert code == 1 and out["error"] == "run_file" and list(ghost.parent.iterdir()) == []


def test_the_table_shows_the_judge_the_rounds_the_reasons_and_what_was_asked(aapl_world, tmp_path, capsys):
    no = backed("sostenida", "no_respaldada", reason="El concepto no es esa línea.")
    again = backed("corregida", "respaldada", change="Rebajado el foso.")
    asked = [question("q1", ["A", "B"], rounds=[no, again]),
             question("o1", ["A"], mandatory={"kind": "override", "id": 1}, rounds=[backed()])]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=asked)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["overrides"] = [{"id": 1, "effect": "applied"}]
    run.write_text(json.dumps(saved), encoding="utf-8")
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene un foso estrecho por su marca."),
        encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0
    table = json.loads(run.read_text(encoding="utf-8"))["tables"]["interrogation"]
    assert "- Juez: dicta el veredicto de cada respuesta" in table
    assert "- Pregunta 1, no respaldada: El concepto no es esa línea." in table
    assert "- Pregunta 1, corregida: Rebajado el foso." in table
    assert "respaldada (segunda ronda) |" in table and "| auditor 1, auditor 2 |" in table
    assert "(obligatoria: clasificación de una partida de las cuentas)" in table
    assert table.count("prueba: Ingresos, ejercicio 2023") == 2  # one line per question, repeated proofs once


def test_the_evidence_of_a_question_is_listed_once():
    finals = {"q1": ("sostenida", "respaldada")}
    twice = backed(evidence=[{"kind": "valor", "ref": "line.revenue", "year": "2023"}] * 2)
    rec = record(questions=[question("q1", ["A"], rounds=[twice])])
    (block,) = interrogation_tables(rec, finals, {}).values()
    assert block.count("cifra del motor, ejercicio 2023") == 1


def test_render_note_pastes_the_parts_of_a_split_table_in_order_apart(aapl_world, tmp_path, capsys):
    many = [question(f"q{i}", [("A", "B", "C")[i % 3]]) for i in range(30)]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=many)
    out = interrogate(note, run, capsys)[1]
    assert main(["render-note", str(note), str(run)], env=ENV) == 0
    assert len(out["tables"]) > 1
    assert json.loads(capsys.readouterr().out)["tables_inserted"] == out["tables"]
    text = note.read_text(encoding="utf-8")
    cuts = [text.index(f"<!-- valor-table:{name} -->") for name in out["tables"]]
    assert cuts == sorted(cuts)
    assert "<!-- /valor-table:interrogation_1 -->\n\n<!-- valor-table:interrogation_2 -->" in text


def test_running_again_with_a_shorter_record_drops_the_parts_of_the_longer_one(aapl_world, tmp_path, capsys):
    many = [question(f"q{i}", [("A", "B", "C")[i % 3]]) for i in range(30)]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=many)
    assert len(interrogate(note, run, capsys)[1]["tables"]) > 1
    write_record(note, record(audited_path(note).read_text(encoding="utf-8")))
    assert interrogate(note, run, capsys)[1]["tables"] == ["interrogation"]
    saved = json.loads(run.read_text(encoding="utf-8"))
    assert [n for n in saved["tables"] if n.startswith("interrogation")] == ["interrogation"]
    assert [n for n in saved["order"] if n.startswith("interrogation")] == ["interrogation"]


def test_a_correction_in_a_sentence_ended_by_a_question_or_exclamation_mark(aapl_world, tmp_path, capsys):
    base = NOTE.replace("Apple tiene un foso amplio por su marca.",
                        "¿Hay foso? Apple tiene un foso amplio por su marca. ¡Qué marca!")
    fixed = [question("q1", ["A"], rounds=[backed("corregida", "respaldada", change="Matizado el foso.")])]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=fixed, note_text=base)
    text = note.read_text(encoding="utf-8")
    for neighbour in ("¿Hay foso?", "¡Qué marca!"):
        note.write_text(text.replace(neighbour, neighbour + " Y más."), encoding="utf-8")
        assert interrogate(note, run, capsys)[1]["problems"][0]["code"] == "correction_not_made", neighbour


def test_a_withdrawn_claim_is_not_held_by_a_marker_the_audited_note_already_had(aapl_world, tmp_path, capsys):
    """Final review I-3: the audited sentence already carried a «no_lo_se» marker; the question on it ends
    «no lo sé», the withdrawal goes to section 10 and the sentence is left as it was. Not withdrawn."""
    claim = ("Las recompras de Apple se financian solo con caja propia y la dirección invierte con "
             "disciplina.")
    text = NOTE.replace("Otra frase que nadie toca.", f"{claim} [juicio: fisher.p01=no_lo_se]")
    text = text.replace("no la sé.", "no la sé. Si las recompras se financian con caja propia.")
    gone = [question("q2", ["A"], anchor="se financian solo con caja propia",
                     rounds=[backed("no_lo_se", None)],
                     withdrawn="Si las recompras se financian con caja propia.")]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone, note_text=text)
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["withdrawn_still_in_note"]
    note.write_text(note.read_text(encoding="utf-8").replace(
        f"{claim} [juicio: fisher.p01=no_lo_se]", f"{claim} [juicio: fisher.p01=si]"), encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 1  # a marker of another value holds nothing either


def test_a_no_lo_se_marker_holds_only_the_sentence_it_closes(aapl_world, tmp_path, capsys):
    """Final review I-3: a new «no_lo_se» marker on another sentence of the paragraph does not withdraw the
    claim; the same marker on the claim's own sentence does."""
    gone = [question("q1", ["A"], rounds=[backed("no_lo_se", None)], withdrawn="Si el foso es amplio.")]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone,
                         note_text=NOTE.replace("no la sé.", "no la sé. Si el foso es amplio."))
    text = note.read_text(encoding="utf-8")
    marker = " [juicio: foso.intangibles=no_lo_se]"
    elsewhere = text.replace("Otra frase que nadie toca.", "Otra frase que nadie toca." + marker)
    note.write_text(elsewhere, encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["withdrawn_still_in_note"]
    before = text.replace("Se dice mucho de ella.", "Se dice mucho de ella." + marker)
    note.write_text(before, encoding="utf-8")  # the marker of the sentence before the claim: not its own
    assert interrogate(note, run, capsys)[0] == 1
    own = text.replace("por su marca.", "por su marca." + marker)
    note.write_text(own, encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


def engine_unknown(anchor="Cifras clave", withdrawn="Si las cifras clave valen.", prose=None,
                   section_10=True):
    """A question that ends «no lo sé» on ``anchor``, whose text the engine prints in the summary table."""
    text = NOTE.replace("Otra frase que nadie toca.", prose or "Otra frase que nadie toca.")
    if section_10:
        text = text.replace("no la sé.", f"no la sé. {withdrawn}")
    gone = [question("q1", ["A"], anchor=anchor, rounds=[backed("no_lo_se", None)], withdrawn=withdrawn)]
    return gone, text


def test_a_withdrawal_of_text_the_engine_prints_in_a_table_is_written_in_section_ten_only(
        aapl_world, tmp_path, capsys):
    gone, text = engine_unknown()
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone, note_text=text)
    code, out = interrogate(note, run, capsys)  # the table stays as the engine wrote it
    assert code == 0 and out["outcomes"] == {"no_lo_se": 1}
    kept = note.read_text(encoding="utf-8")
    assert "<!-- valor-table:summary_figures -->\n**Cifras clave (ejercicio" in kept


def test_a_withdrawal_of_engine_text_still_has_to_be_written_in_section_ten(aapl_world, tmp_path, capsys):
    gone, text = engine_unknown(section_10=False)
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone, note_text=text)
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["withdrawn_not_in_section_10"]


def test_an_anchor_that_is_also_in_the_prose_is_still_withdrawn_from_the_note(aapl_world, tmp_path, capsys):
    gone, text = engine_unknown(prose="Cifras clave aparte. Otra frase que nadie toca.")
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone, note_text=text)
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["withdrawn_still_in_note"]


def test_text_that_looks_like_a_table_but_has_no_markers_is_prose(aapl_world, tmp_path, capsys):
    gone, text = engine_unknown(anchor="Cifra falsa de la tabla", withdrawn="Si la cifra falsa vale.",
                                prose="| Cifra | Valor |\n|---|---|\n| Cifra falsa de la tabla | 1 |\n\n"
                                      "Otra frase que nadie toca.")
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone, note_text=text)
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["withdrawn_still_in_note"]


def test_an_anchor_in_a_table_and_in_a_sentence_closed_by_an_unknown_marker_is_withdrawn(
        aapl_world, tmp_path, capsys):
    gone, text = engine_unknown(prose="Cifras clave aparte. Otra frase que nadie toca.")
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone, note_text=text)
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Cifras clave aparte.",
        "Cifras clave aparte. [juicio: foso.intangibles=no_lo_se; fuentes: web-aaaaaaaaaaaa]"),
        encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 0 and out["outcomes"] == {"no_lo_se": 1}


def test_crossed_blocks_leave_the_prose_between_their_tags_in_the_note(aapl_world, tmp_path, capsys):
    prose = ("<!-- valor-table:a -->\n<!-- valor-table:b -->\n<!-- /valor-table:a -->\n"
             "Cifras clave en prosa.\n<!-- /valor-table:b -->\nOtra frase que nadie toca.")
    gone, text = engine_unknown(prose=prose)
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone, note_text=text)
    body = note.read_text(encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert "Cifras clave en prosa." in body
    assert code == 1 and "withdrawn_still_in_note" in [p["code"] for p in out["problems"]]


def test_a_correction_of_engine_table_text_is_not_made_by_leaving_the_table_alone(
        aapl_world, tmp_path, capsys):
    fixed = [question("q1", ["A"], anchor="Cifras clave",
                      rounds=[backed("corregida", "respaldada", change="Matizadas las cifras.")])]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=fixed)
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["correction_not_made"]
