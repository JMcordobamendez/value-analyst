"""``valor interrogation``: the record checked against the note and the run, and section 11 written into
the run as a table of the engine that the note pastes and ``check-note`` compares (Task 9)."""

import json

from interrogation_support import THESES, backed, question, record, sha
from run_support import World

from valor.cli import main
from valor.http import seed_cache
from valor.interrogation import audited_path, check_record, interrogation_tables, record_path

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
    record_path(note).write_text(json.dumps(record(audited, questions)), encoding="utf-8")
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
    assert "| 1 | ¿Qué prueba sostiene el foso amplio y qué cifra lo contradiría? | juicio | A (sonnet) " \
           "| sostenida | respaldada |" in table
    assert f"- Tesis contraria de B (opus): {THESES['B']}" in table
    assert "- Pregunta 1, prueba: valor line.revenue 2023" in table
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
    saved["judgements"]["overrides"] = [{"id": 1, "effect": "removed"}]  # removed, not fetched yet
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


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
    record_path(note).write_text(json.dumps(record(audited_path(note).read_text(encoding="utf-8"), cited)),
                                 encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 0
    assert f"prueba: cita {ident}" in json.loads(run.read_text(encoding="utf-8"))["tables"]["interrogation"]
    wrong = [question("q1", ["A"], rounds=[backed(evidence=[
        {"kind": "cita", "quote": QUOTE.replace("recompra", "venta"), "source": ident, "locator": ""}])])]
    record_path(note).write_text(json.dumps(record(audited_path(note).read_text(encoding="utf-8"), wrong)),
                                 encoding="utf-8")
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


def test_the_table_carries_no_figure_the_record_did_not_get_from_the_engine():
    finals = {"q1": ("disputada", "disputada")}
    both = {"nota": "El foso es amplio.", "contraria": "El foso es estrecho."}
    rec = record(questions=[question("q1", ["C"], rounds=[backed("disputada", "disputada", positions=both)])])
    (block,) = interrogation_tables(rec, finals).values()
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
    saved["judgements"]["overrides"] = [{"id": 1, "effect": "removed"}]
    run.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, run, capsys)  # removed from the run, but the note still says it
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
    from valor.interrogation import _anchor_left

    assert _anchor_left("La STRASSE es larga hoy.", "la straße es larga") is False
    assert _anchor_left("La calle es larga hoy.", "la straße es larga") is True
