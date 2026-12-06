"""``valor report-tables --run`` lists the overrides in force, and a note can paste that table."""

import json
import re

import pytest
from run_support import build_world, report_tables
from test_compare_golden import run_cli

from valor.cli import main
from valor.notecheck import CHECK_FORMAT, note_hash, printed_numbers
from valor.pdfcheck import check_pdf
from valor.pdfreport import build_html, render_pdf
from valor.report import overrides_tables

NO_STORE = "no-store"
RUN_SHA = "a" * 64


def passing(text):
    """What ``check.json`` says of a note that passed ``check-note``, as ``check-pdf`` reads it."""
    return {"format": CHECK_FORMAT, "ok": True, "note_sha256": note_hash(text), "run_sha256": RUN_SHA,
            "printed_numbers": printed_numbers(text), "findings": []}


@pytest.fixture(scope="module")
def with_override(tmp_path_factory):
    """Apple fetched, then an override that no figure uses (the concept does not exist), then its
    run file: built once for the module."""
    root = tmp_path_factory.mktemp("override-world")
    build_world(root)
    run_cli(root, "override", "AAPL", "us-gaap:NoSuchConcept", "revenue", "--from", "2019-09-28",
            "--to", "2023-09-30", "--reason", "Typo | in the concept", "--semantic")
    path = root / "notes" / "with.json"
    answer = report_tables(root, "--run", str(path))
    return answer, json.loads(path.read_text(encoding="utf-8")), path


def test_a_company_without_overrides_has_no_overrides_table(aapl_world):
    assert "overrides" not in aapl_world.run["tables"]
    assert "overrides" not in aapl_world.answer["order"]


def test_the_override_in_force_is_listed_with_its_effect_and_its_justification(with_override):
    answer, run, _ = with_override
    assert answer["order"][:2] == ["summary_figures", "overrides"] == run["order"][:2]
    table = run["tables"]["overrides"]
    assert answer["tables"]["overrides"] == table
    assert "| 1 | us-gaap:NoSuchConcept | Ingresos | 2019-09-28 a 2023-09-30 | sí | sin efecto [1] " \
           "| Typo \\| in the concept |" in table
    assert ("- [1] ninguna cifra lo usa: el concepto no figura en el informe para esta línea, unidad "
            "y rango de años (revisa su ortografía y --from/--to), o la empresa no se ha descargado "
            "desde entonces") in table


def test_a_removed_override_is_no_longer_listed(with_override, tmp_path):
    _, _, path = with_override
    root = path.parent.parent
    run_cli(root, "override", "AAPL", "us-gaap:SecondTry", "revenue", "--from", "2019-09-28",
            "--to", "2023-09-30", "--reason", "A second attempt")
    both = report_tables(root, "--run", str(tmp_path / "both.json"))["tables"]["overrides"]
    assert "us-gaap:SecondTry" in both and "us-gaap:NoSuchConcept" in both
    run_cli(root, "override", "remove", "2")
    one = report_tables(root, "--run", str(tmp_path / "one.json"))["tables"]["overrides"]
    assert "us-gaap:SecondTry" not in one and "us-gaap:NoSuchConcept" in one


def test_a_retired_override_is_not_hidden_while_figures_still_carry_it(tmp_path):
    root = tmp_path / "world"
    build_world(root)
    run_cli(root, "override", "AAPL", "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "revenue", "--from", "2019-09-28", "--to", "2023-09-30", "--reason", "Same concept, pinned")
    run_cli(root, "fetch", "AAPL", "--years", "12")  # the figures are read with the override
    run_cli(root, "override", "remove", "1")  # taken back, but nothing has been fetched again
    kept = report_tables(root, "--run", str(tmp_path / "kept.json"))["tables"]["overrides"]
    assert re.search(r"\| retirado: [1-9]\d* cifras lo llevan aún \[1\] \|", kept)
    assert ("- [1] deshecho, pero las cifras guardadas conservan el valor que dio hasta el próximo "
            "`valor fetch`: vuelve a descargar antes de imprimir el informe") in kept
    run_cli(root, "fetch", "AAPL", "--years", "12")  # now the figures are back to the mapped value
    assert "overrides" not in report_tables(root, "--run", str(tmp_path / "gone.json"))["tables"]


def test_the_table_pasted_in_a_note_passes_check_note_and_a_changed_one_does_not(
        with_override, tmp_path, capsys):
    _, run, path = with_override
    env = {"VALOR_DATA_DIR": str(tmp_path / NO_STORE)}
    note, copy = tmp_path / "Apple (AAPL) 2026-10-22.md", tmp_path / "with.json"
    copy.write_bytes(path.read_bytes())
    both = "# Apple\n\n{{valor-table:summary_figures}}\n\n{{valor-table:overrides}}\n"
    note.write_text(both, encoding="utf-8")
    assert main(["render-note", str(note), str(copy)], env=env) == 0
    capsys.readouterr()
    assert main(["check-note", str(note), str(copy)], env=env) == 0
    assert json.loads(capsys.readouterr().out)["tables"]["matched"] == ["summary_figures", "overrides"]
    note.write_text(both.replace("\n\n{{valor-table:overrides}}", ""), encoding="utf-8")
    assert main(["render-note", str(note), str(copy)], env=env) == 0
    capsys.readouterr()
    assert main(["check-note", str(note), str(copy)], env=env) == 1  # the judgements cannot be left out
    (missing,) = json.loads(capsys.readouterr().out)["findings"]
    assert (missing["code"], missing["token"]) == ("table_required", "overrides")
    note.write_text(both, encoding="utf-8")
    assert main(["render-note", str(note), str(copy)], env=env) == 0
    capsys.readouterr()
    note.write_text(note.read_text(encoding="utf-8").replace("2019-09-28", "2019-09-27"), encoding="utf-8")
    assert main(["check-note", str(note), str(copy)], env=env) == 1
    (found,) = json.loads(capsys.readouterr().out)["findings"]
    assert (found["rule"], found["code"]) == (1, "table_changed")


def test_an_override_that_a_figure_uses_says_how_many_after_the_next_fetch(tmp_path):
    root = tmp_path / "world"
    build_world(root)
    run_cli(root, "override", "AAPL", "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "revenue", "--from", "2019-09-28", "--to", "2023-09-30", "--reason", "Same concept, pinned")
    before = report_tables(root, "--run", str(tmp_path / "before.json"))["tables"]["overrides"]
    assert "sin efecto [1]" in before  # stored, but no figure was read with it yet
    run_cli(root, "fetch", "AAPL", "--years", "12")
    after = report_tables(root, "--run", str(tmp_path / "after.json"))["tables"]["overrides"]
    assert re.search(r"\| aplicado en [1-9]\d* cifras? \|", after) and "sin efecto" not in after


def test_long_justifications_are_printed_in_tables_that_each_fit_their_page(with_override):
    _, run, _ = with_override
    long = " ".join(f"palabra{n:03d}" for n in range(140))  # 1.400 characters a justification
    item = {"id": 1, "key": "acme:Revenue", "line": "Revenue", "from": "2019-09-30", "to": "2023-09-30",
            "semantic": True, "reason": long, "figures": 5, "effect": "applied", "why": None}
    tables = overrides_tables([{**item, "id": n} for n in range(1, 4)])
    assert len(tables) == 3
    text = "## Resumen\n\nx\n\n## Ficha\n\n" + "\n\n".join(tables.values()) + "\n"
    printed = {**run, "tables": {**run["tables"], **tables}}
    result = check_pdf(render_pdf(text, printed), passing(text), printed, RUN_SHA)
    assert result.ok, [(f.code, f.message) for f in result.findings]


@pytest.mark.parametrize("count, length", [(1, 100), (12, 200), (6, 600)])
def test_the_real_key_of_the_engine_does_not_take_the_table_off_the_page(with_override, count, length):
    """``us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`` is 59 characters with nowhere to
    cut: it is the key of Apple's revenue, and the tests above only used a short one."""
    _, run, _ = with_override
    reason = " ".join(["Se ajusta la línea de ingresos porque el contrato marco lo pide así."] * 9)[:length]
    item = {"id": 1, "key": "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "line": "Revenue", "from": "2019-09-30", "to": "2023-09-30", "semantic": True,
            "reason": reason, "figures": 5, "effect": "applied", "why": None}
    tables = overrides_tables([{**item, "id": n} for n in range(1, count + 1)])
    text = "## Resumen\n\nx\n\n## Ficha\n\n" + "\n\n".join(tables.values()) + "\n"
    printed = {**run, "tables": {**run["tables"], **tables}}
    result = check_pdf(render_pdf(text, printed), passing(text), printed, RUN_SHA)
    assert result.ok, [(f.code, f.message) for f in result.findings]


def test_a_pipe_in_the_justification_is_one_cell_of_the_printed_page(with_override):
    _, run, _ = with_override
    html = build_html("## Resumen\n\nx\n\n## Ficha\n\n" + run["tables"]["overrides"] + "\n", run)
    assert "<td>Typo | in the concept</td>" in html
    assert html.count("<tr>") == 2  # the header and the one override
