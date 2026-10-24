"""Snapshot, cite, check: the whole path of a web source, offline, on the run file of Apple."""

import json

import pymupdf
from run_support import World

from valor.cli import main
from valor.http import seed_cache

PAGE = ("<html><body><h1>Resultados del trimestre</h1><p>La compañía publicó unos resultados récord "
        "y anunció un programa de recompra de acciones por valor de diez mil millones. "
        "Los ingresos crecieron con fuerza en todas las regiones del grupo.</p></body></html>")
QUOTE = "anunció un programa de recompra de acciones"


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def snapshot(world: World, tmp_path, url, body, run=None):
    seed_cache(tmp_path / "data" / "cache", url, body, "2026-10-22")
    run = run or world.copy_to(tmp_path)
    assert main(["snapshot", url, "--run", str(run), "--tier", "B"], env=env(tmp_path)) == 0
    return run


def check(tmp_path, run, text, capsys):
    note = tmp_path / "nota.md"
    note.write_text("{{valor-table:summary_figures}}\n\n" + text, encoding="utf-8")  # a note carries it
    assert main(["render-note", str(note), str(run)], env=env(tmp_path)) == 0
    capsys.readouterr()
    code = main(["check-note", str(note), str(run)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def snapshot_id(run):
    return json.loads(run.read_text(encoding="utf-8"))["snapshots"][0]["id"]


def test_a_quotation_of_a_stored_page_is_checked_against_the_snapshot(aapl_world, tmp_path, capsys):
    run = snapshot(aapl_world, tmp_path, "https://example.com/r", PAGE.encode())
    ident = snapshot_id(run)
    capsys.readouterr()
    code, out = check(tmp_path, run, f"«{QUOTE}» [cita: {ident}]\n", capsys)
    assert code == 0 and out["ok"] and out["counts"]["citations_verified"] == 1
    code, out = check(tmp_path, run, f"«{QUOTE.replace('recompra', 'venta')}» [cita: {ident}]\n", capsys)
    assert code == 1 and [(f["rule"], f["code"]) for f in out["findings"]] == [
        (3, "citation_quote_not_found")]


def test_a_page_of_a_stored_pdf_is_the_page_of_the_pdf(aapl_world, tmp_path, capsys):
    doc = pymupdf.open()
    for text in ("Primera pagina. La caja neta crecio durante el ejercicio de forma sostenida. " * 3,
                 "Segunda pagina. La deuda financiera bajo durante el ejercicio de forma clara. " * 3):
        doc.new_page().insert_textbox(pymupdf.Rect(40, 40, 555, 800), text, fontsize=9)
    run = snapshot(aapl_world, tmp_path, "https://example.com/r.pdf", doc.tobytes())
    ident = snapshot_id(run)
    where = f"[cita: {ident}, p. "
    code, _ = check(tmp_path, run, f"«La deuda financiera bajo durante el ejercicio» {where}2]\n", capsys)
    assert code == 0
    code, out = check(tmp_path, run, f"«La deuda financiera bajo durante el ejercicio» {where}1]\n", capsys)
    assert code == 1 and out["findings"][0]["code"] == "citation_quote_elsewhere"
    code, out = check(tmp_path, run, f"«La deuda financiera bajo durante el ejercicio» {where}7]\n", capsys)
    assert code == 1 and out["findings"][0]["code"] == "citation_page_missing"


def test_a_snapshot_whose_file_was_edited_after_the_run_is_caught(aapl_world, tmp_path, capsys):
    run = snapshot(aapl_world, tmp_path, "https://example.com/r", PAGE.encode())
    ident = snapshot_id(run)
    text_file = tmp_path / "data" / "snapshots" / ident / "text.txt"
    text_file.write_text(text_file.read_text(encoding="utf-8") + "Un parrafo añadido a mano.\n",
                         encoding="utf-8")
    code, out = check(tmp_path, run, f"«{QUOTE}» [cita: {ident}]\n", capsys)
    assert code == 1 and out["findings"][0]["code"] == "citation_text_changed"
