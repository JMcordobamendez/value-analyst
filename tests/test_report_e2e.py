"""The commands the skill calls, one after another on Apple, and the JSON it reads from each."""

import json
import shutil

import pymupdf
from run_support import World
from test_citation_cli import PAGE, QUOTE

from valor.cli import main
from valor.http import seed_cache

URL = "https://example.com/resultados"
NOTE = f"""# Apple (AAPL)

## Resumen

Las ventas de 2023 fueron {{{{valor:line.revenue:2023}}}} y el PER actual es {{{{valor:market.per}}}}.

{{{{valor-table:summary_figures}}}}

## Informe

La dirección dijo que «{QUOTE}» [cita: __ID__].

{{{{valor-table:accounts_is}}}}
"""


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def call(tmp_path, capsys, *argv):
    capsys.readouterr()
    code = main([*map(str, argv)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def flow(world: World, tmp_path, capsys):
    """Snapshot, render, check, print, check the print. Returns the files and each command's answer."""
    seed_cache(tmp_path / "data" / "cache", URL, PAGE.encode(), "2026-10-22")
    run = world.copy_to(tmp_path)
    _, shot = call(tmp_path, capsys, "snapshot", URL, "--run", run, "--tier", "B")
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(NOTE.replace("__ID__", shot["id"]), encoding="utf-8")
    answers = {name: call(tmp_path, capsys, name, note, run)
               for name in ("render-note", "check-note", "render-pdf")}
    pdf = note.with_suffix(".pdf")
    answers["check-pdf"] = call(tmp_path, capsys, "check-pdf", pdf, run)
    return note, run, pdf, answers


def test_a_note_with_a_figure_a_quotation_and_a_table_goes_all_the_way_to_a_checked_pdf(
        aapl_world, tmp_path, capsys):
    note, run, pdf, answers = flow(aapl_world, tmp_path, capsys)
    assert {name: code for name, (code, _) in answers.items()} == {
        "render-note": 0, "check-note": 0, "render-pdf": 0, "check-pdf": 0}
    revenue = aapl_world.run["references"]["line.revenue"]["values"]["2023"]["text"]
    with pymupdf.open(pdf) as doc:
        text = " ".join(" ".join(page.get_text().split()) for page in doc)
    assert revenue in text and QUOTE in text and "Marcas." in text and "pág. 1 de" in text


def test_the_json_the_skill_reads_from_each_command_has_the_fields_it_relies_on(
        aapl_world, tmp_path, capsys):
    note, run, pdf, answers = flow(aapl_world, tmp_path, capsys)
    checked = answers["check-note"][1]
    assert {"ok", "findings", "counts", "tables", "note_sha256", "check"} <= set(checked)
    printed = answers["render-pdf"][1]
    assert {"pdf", "pages", "landscape_pages", "tables", "note_sha256"} <= set(printed)
    assert printed["note_sha256"] == checked["note_sha256"] and printed["pdf"] == str(pdf)
    final = answers["check-pdf"][1]
    assert {"ok", "findings", "pages", "tables", "summary_pages", "report_start", "check"} <= set(final)
    assert final["check"] == str(pdf.with_name(pdf.stem + ".pdfcheck.json"))


def test_the_pdf_is_refused_at_each_step_for_the_note_that_changed(aapl_world, tmp_path, capsys):
    note, run, pdf, _ = flow(aapl_world, tmp_path, capsys)
    kept = tmp_path / "kept" / pdf.name  # a copy somebody kept of the old PDF
    kept.parent.mkdir()
    shutil.copy(pdf, kept)
    note.write_text(note.read_text(encoding="utf-8").replace(QUOTE, QUOTE.replace("recompra", "venta")),
                    encoding="utf-8")
    assert call(tmp_path, capsys, "check-note", note, run)[1]["error"] == "note_check_failed"
    assert call(tmp_path, capsys, "render-pdf", note, run)[1]["error"] == "note_not_checked"
    assert not pdf.exists()  # the refused print took valor's own stale PDF away
    code, out = call(tmp_path, capsys, "check-pdf", kept, run)  # the old PDF, against the failed check
    assert code == 1 and "note_not_checked" in [f["code"] for f in out["findings"]]
