"""``valor render-pdf`` on Apple: only a checked note is printed, and the tables land whole."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from run_support import World

import valor
from valor.cli import main
from valor.notecheck import note_hash
from valor.pdfmap import read_page_map
from valor.pdfreport import PdfError, render_pdf

NO_STORE = "no-store"
SUMMARY = ("# Apple (AAPL)\n\n## Resumen\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}}.\n\n"
           "{{valor-table:summary_figures}}\n\n## Informe\n\n")


def full_note(world: World) -> str:
    """The summary and then every other table of the run, each under its own heading."""
    names = [name for name in world.run["order"] if name != "summary_figures"]
    return SUMMARY + "\n\n".join(f"### {name}\n\n{{{{valor-table:{name}}}}}" for name in names) + "\n"


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / NO_STORE)}


def prepare(world: World, tmp_path, text=None, *, check=True):
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(full_note(world) if text is None else text, encoding="utf-8")
    run = world.copy_to(tmp_path)
    assert main(["render-note", str(note), str(run)], env=env(tmp_path)) == 0
    if check:
        assert main(["check-note", str(note), str(run)], env=env(tmp_path)) == 0
    return note, run


def render(note, run, tmp_path, capsys):
    capsys.readouterr()
    code = main(["render-pdf", str(note), str(run)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def test_a_checked_note_is_printed_beside_itself_and_the_output_says_where_the_tables_are(
        aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    code, out = render(note, run, tmp_path, capsys)
    pdf = note.with_suffix(".pdf")
    assert code == 0 and out["pdf"] == str(pdf) and pdf.is_file() and not list(tmp_path.glob("*.tmp"))
    assert out["note_sha256"] == note_hash(note.read_text(encoding="utf-8"))
    assert out["tables"]["summary_figures"] == 1 and out["pages"] >= 5
    assert set(out["tables"]) == set(aapl_world.run["order"]) and out["landscape_pages"]
    assert not (tmp_path / NO_STORE).exists()  # the note, the check and the run are enough


def test_printing_again_removes_the_verdict_on_the_pdf_it_replaces(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    old_verdict = note.with_name(note.stem + ".pdfcheck.json")
    # what check-pdf left for the first PDF
    old_verdict.write_text('{"format": "valor-pdfcheck/1", "ok": true}', encoding="utf-8")
    assert render(note, run, tmp_path, capsys)[0] == 0
    assert note.with_suffix(".pdf").is_file() and not old_verdict.exists()


def test_no_table_of_apple_is_cut_across_two_pages(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    assert render(note, run, tmp_path, capsys)[0] == 0
    pages = read_page_map(note.with_suffix(".pdf").read_bytes())
    assert pages.tables() and all(pages.page_of("T", name, "start") == pages.page_of("T", name, "end")
                                  for name in pages.tables())
    for name in ("accounts_is", "accounts_bs", "accounts_cf"):  # ten years: landscape
        assert pages.page_of("T", name, "start") in pages.landscape


def test_a_note_never_checked_is_not_printed(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path, check=False)
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_not_checked" and not note.with_suffix(".pdf").exists()


def test_a_note_whose_check_failed_is_not_printed(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_text(note.read_text(encoding="utf-8") + "\nAdemás ganó 99,9 M USD.\n", encoding="utf-8")
    assert main(["check-note", str(note), str(run)], env=env(tmp_path)) == 1
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_not_checked" and not note.with_suffix(".pdf").exists()


def test_a_note_edited_after_its_check_is_not_printed_even_if_the_edit_is_harmless(
        aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_text(note.read_text(encoding="utf-8") + "\nUna frase más.\n", encoding="utf-8")
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_changed_since_check"
    assert not note.with_suffix(".pdf").exists()


def test_a_run_file_made_again_after_the_check_is_not_printed(aapl_world, tmp_path, capsys):
    """A new `report-tables --run` (other data, other date) or a `snapshot` changes the run file; the
    note would be printed with the footer of the new run and the tables of the old one."""
    note, run = prepare(aapl_world, tmp_path)
    again = json.loads(run.read_text(encoding="utf-8"))
    again["as_of"] = "2026-11-30"
    run.write_text(json.dumps(again, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "run_changed_since_check"
    assert not note.with_suffix(".pdf").exists()


def test_a_check_result_that_is_not_one_is_the_same_as_none(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    (tmp_path / f"{run.stem}.check.json").write_text("[1, 2]", encoding="utf-8")
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_not_checked"


def test_a_note_without_a_summary_or_without_a_report_is_an_error_not_a_crash(
        aapl_world, tmp_path, capsys):
    table = "{{valor-table:summary_figures}}\n"
    note, run = prepare(aapl_world, tmp_path, "# Apple\n\nSolo texto, sin resumen.\n\n" + table)
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_without_summary"
    # a «Resumen» with nothing after it: check-note already refuses it with the printer's code (m8)
    note, run = prepare(aapl_world, tmp_path, "# Apple\n\n## Resumen\n\nSolo el resumen.\n\n" + table,
                        check=False)
    capsys.readouterr()
    assert main(["check-note", str(note), str(run)], env=env(tmp_path)) == 1
    assert "note_without_report" in [f["code"] for f in json.loads(capsys.readouterr().out)["findings"]]
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_not_checked"
    with pytest.raises(PdfError) as raised:  # and the printer refuses it on its own
        render_pdf(note.read_text(encoding="utf-8"), aapl_world.run)
    assert raised.value.code == "note_without_report"


def test_an_empty_note_never_reaches_the_printer(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path, "\n", check=False)
    capsys.readouterr()
    assert main(["check-note", str(note), str(run)], env=env(tmp_path)) == 1  # it lacks the key figures
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_not_checked"
    with pytest.raises(PdfError) as raised:  # and the printer would refuse it on its own
        render_pdf("\n", aapl_world.run)
    assert raised.value.code == "empty_note"


def test_a_run_file_that_is_not_one_is_an_error(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    run.write_text("{}", encoding="utf-8")
    assert render(note, run, tmp_path, capsys)[1]["error"] == "run_file"


def test_the_heavy_libraries_load_only_when_a_pdf_is_made():
    code = ("import sys, valor.cli; "
            "print(*(m in sys.modules for m in ('weasyprint', 'pymupdf', 'markdown_it')))")
    here = {**os.environ, "PYTHONPATH": str(Path(valor.__file__).parents[1])}
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, env=here)
    assert done.stdout.split() == ["False", "False", "False"]


# ---- round 1 of the review: the gate, the output path, the stale PDF --------------------------


def forge_check(run, **change):
    saved = run.with_name(run.stem + ".check.json")
    result = json.loads(saved.read_text(encoding="utf-8"))
    result.update(change)
    saved.write_text(json.dumps(result), encoding="utf-8")


@pytest.mark.parametrize("ok", ["false", "no", 1, [0], {"a": 1}, None])
def test_only_a_json_true_opens_the_gate(aapl_world, tmp_path, capsys, ok):
    note, run = prepare(aapl_world, tmp_path)
    forge_check(run, ok=ok)
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_not_checked" and not note.with_suffix(".pdf").exists()


def test_a_check_result_of_another_format_with_the_right_hashes_is_not_one(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    forge_check(run, format="other")
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_not_checked"


@pytest.mark.parametrize("content", [pytest.param("{no json", id="broken"),
                                     pytest.param("[" * 100000, id="deep"), pytest.param("", id="empty")])
def test_a_check_result_that_is_not_json_is_the_same_as_none(aapl_world, tmp_path, capsys, content):
    note, run = prepare(aapl_world, tmp_path)
    run.with_name(run.stem + ".check.json").write_text(content, encoding="utf-8")
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_not_checked"


def lone(world, tmp_path, name="Informe.md"):
    """A note that never passed any check, and its run: enough for what is decided before the gate."""
    note = tmp_path / name
    note.write_text("# Acme\n\n## Resumen\n\nTexto.\n\n## Informe\n\nMás.\n", encoding="utf-8")
    return note, world.copy_to(tmp_path)


def valor_pdf(path, keywords=f"valor-note-sha256={'0' * 64}"):
    import pymupdf
    with pymupdf.open() as doc:
        doc.new_page()
        doc.set_metadata({"keywords": keywords})
        doc.save(path)


def test_the_pdf_never_replaces_the_note_itself(aapl_world, tmp_path, capsys):
    note, run = lone(aapl_world, tmp_path)
    os.link(note, tmp_path / "Informe.pdf")  # the note under the name of its output
    before = note.read_bytes()
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "output_is_note"
    assert note.read_bytes() == before and (tmp_path / "Informe.pdf").exists()


@pytest.mark.parametrize("kind", ["text", "json", "directory", "link"])
def test_a_verdict_valor_did_not_write_is_left_alone_and_so_is_the_pdf(aapl_world, tmp_path, capsys, kind):
    note, run = lone(aapl_world, tmp_path)
    target = tmp_path / "Informe.pdf"
    valor_pdf(target)
    verdict = tmp_path / "Informe.pdfcheck.json"
    if kind == "link":  # even to a verdict of valor's: the link is not ours to remove
        (tmp_path / "apuntes.json").write_text('{"format": "valor-pdfcheck/1"}', encoding="utf-8")
        verdict.symlink_to(tmp_path / "apuntes.json")
    elif kind == "json":
        verdict.write_text('{"ok": true}', encoding="utf-8")
    else:
        foreign(verdict, kind)
    before = target.read_bytes()
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "output_not_ours"
    assert target.read_bytes() == before and (verdict.is_symlink() or verdict.exists())
    assert (tmp_path / "apuntes.json").exists() or kind != "link"


def test_the_output_name_is_the_name_of_the_note_plus_pdf_unless_it_is_markdown():
    from valor.cli import _pdf_of
    assert _pdf_of(Path("d/Apple Inc. 2026")) == Path("d/Apple Inc. 2026.pdf")
    assert _pdf_of(Path("d/Apple (AAPL) 2026-10-22.md")) == Path("d/Apple (AAPL) 2026-10-22.pdf")
    assert _pdf_of(Path("d/x.MD")) == Path("d/x.pdf") and _pdf_of(Path("d/x.pdf")) == Path("d/x.pdf.pdf")


def foreign(path, kind):
    import pymupdf
    if kind == "other_pdf":
        valor_pdf(path, keywords="informe anual")
    elif kind == "no_keywords":
        with pymupdf.open() as doc:
            doc.new_page()
            doc.save(path)
    elif kind == "corrupt":
        path.write_bytes(b"%PDF-1.7\nnot a pdf at all")
    elif kind == "text":
        path.write_text("mis apuntes", encoding="utf-8")
    elif kind == "directory":
        path.mkdir()
        (path / "dentro.txt").write_text("x", encoding="utf-8")


@pytest.mark.parametrize("kind", ["other_pdf", "no_keywords", "corrupt", "text", "directory"])
def test_a_file_valor_did_not_write_is_never_removed_or_replaced(aapl_world, tmp_path, capsys, kind):
    note, run = lone(aapl_world, tmp_path)
    target = tmp_path / "Informe.pdf"
    foreign(target, kind)
    verdict = tmp_path / "Informe.pdfcheck.json"  # one of valor's: only the PDF is foreign here
    verdict.write_text('{"format": "valor-pdfcheck/1"}', encoding="utf-8")
    snapshot = target.read_bytes() if target.is_file() else sorted(p.name for p in target.iterdir())
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "output_not_ours" and verdict.exists()
    assert (target.read_bytes() if target.is_file() else sorted(p.name for p in target.iterdir())) == snapshot


def test_a_link_in_the_place_of_the_output_is_left_alone(aapl_world, tmp_path, capsys):
    note, run = lone(aapl_world, tmp_path)
    precious = tmp_path / "precious.pdf"
    valor_pdf(precious)  # even one of valor's own: the link is not ours to remove
    (tmp_path / "Informe.pdf").symlink_to(precious)
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "output_not_ours"
    assert (tmp_path / "Informe.pdf").is_symlink() and precious.exists()


def test_a_dangling_link_in_the_place_of_the_output_is_left_alone(aapl_world, tmp_path, capsys):
    note, run = lone(aapl_world, tmp_path)
    (tmp_path / "Informe.pdf").symlink_to(tmp_path / "nowhere.pdf")
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "output_not_ours" and (tmp_path / "Informe.pdf").is_symlink()


def test_a_pdf_valor_wrote_goes_with_its_verdict_when_the_print_is_refused(aapl_world, tmp_path, capsys):
    note, run = lone(aapl_world, tmp_path)
    valor_pdf(tmp_path / "Informe.pdf")
    verdict = tmp_path / "Informe.pdfcheck.json"
    verdict.write_text('{"format": "valor-pdfcheck/1"}', encoding="utf-8")
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_not_checked"
    assert not (tmp_path / "Informe.pdf").exists() and not verdict.exists()


def test_a_refused_reprint_leaves_neither_the_old_pdf_nor_its_verdict(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    assert render(note, run, tmp_path, capsys)[0] == 0
    pdf, verdict = note.with_suffix(".pdf"), note.with_name(note.stem + ".pdfcheck.json")
    verdict.write_text('{"format": "valor-pdfcheck/1", "ok": true}', encoding="utf-8")
    note.write_text(note.read_text(encoding="utf-8") + "\nUna frase más.\n", encoding="utf-8")
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_changed_since_check"
    assert not pdf.exists() and not verdict.exists()



def test_render_pdf_and_check_pdf_do_not_read_the_configuration(aapl_world, tmp_path, capsys):
    """Files only, like render-note and check-note (T10 M6): a broken configuration cannot stop a
    checked report being printed and checked (m7)."""
    note, run = prepare(aapl_world, tmp_path)
    broken = {**env(tmp_path), "VALOR_OFFLINE": "maybe", "VALOR_ALPHAVANTAGE_KEY": "k k"}
    capsys.readouterr()
    assert main(["render-pdf", str(note), str(run)], env=broken) == 0, capsys.readouterr().out
    capsys.readouterr()
    assert main(["check-pdf", str(note.with_suffix(".pdf")), str(run)], env=broken) == 0, \
        capsys.readouterr().out
