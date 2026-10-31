"""``valor check-delivery``: an analysis is delivered only when every step of the skill has left what it
must, for this note and this run (Task 12). Each seeded gap is seen to block."""

import json

import pytest
from delivery_support import FILING, complete

from valor.cli import main
from valor.delivery import Delivery, check_template
from valor.pdfpages import review_path


@pytest.fixture(scope="module")
def analysis(aapl_world, tmp_path_factory):
    class Quiet:  # a module fixture has no capsys: what the commands print is not read here
        def readouterr(self):
            return None
    return complete(aapl_world, tmp_path_factory.mktemp("delivery"), Quiet())


def deliver(note, run, capsys):
    capsys.readouterr()
    code = main(["check-delivery", str(note), str(run)])
    return code, json.loads(capsys.readouterr().out)


def codes(note, run, capsys):
    code, out = deliver(note, run, capsys)
    return [] if code == 0 else [f["code"] for f in out["findings"]]


def test_a_complete_analysis_can_be_delivered(analysis, capsys):
    code, out = deliver(analysis.note, analysis.run, capsys)
    assert code == 0 and out["ok"] is True and out["format"] == "valor-delivery/1"


def template_codes(text, run):
    result = Delivery()
    check_template(text, run, result)
    return [f["code"] for f in result.findings]


@pytest.mark.parametrize("old, new, code", [
    ("## 8. Competencia", "## 8. Rivales", "section_missing"),
    ("[juicio: fisher.p07=no_lo_se]", "", "judgement_missing"),
    ("Datos de la SEC.", "<<escribir la ficha>>", "template_placeholder"),
    ("Datos de la SEC.", "| a | b |\n|---|---|\n| c | d |", "hand_table"),
    ("Datos de la SEC.", "Ver https://example.com/ventas-394328", "bare_url"),
    ("Sin precio objetivo ni veredicto: la decisión es tuya", "La decisión es tuya",
     "no_verdict_line_missing"),
])
def test_a_note_that_departs_from_the_template_is_not_deliverable(analysis, old, new, code):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    assert template_codes(text, run) == []
    assert old in text
    assert code in template_codes(text.replace(old, new, 1), run)


def test_a_link_and_an_external_marker_are_not_bare_urls(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    linked = text.replace("Datos de la SEC.", "Datos de la [SEC](https://www.sec.gov/edgar).")
    assert template_codes(linked, run) == []


def test_sections_out_of_order_and_a_table_left_out_are_findings(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    swapped = (text.replace("## 5. Graham", "## 5. X").replace("## 4. Métricas a 10 años", "## 5. Graham")
               .replace("## 5. X", "## 4. Métricas a 10 años"))
    assert "section_order" in template_codes(swapped, run)
    start = text.index("<!-- valor-table:sources -->")
    end = text.index("<!-- /valor-table:sources -->") + len("<!-- /valor-table:sources -->")
    assert "table_missing" in template_codes(text[:start] + text[end:], run)


def test_a_restating_filing_the_note_does_not_cite_is_a_finding(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    run["judgements"]["restatements"] = [{"line_item": "cfo", "fiscal_year": 2021, "original_document": "x",
                                          "restated_in": FILING}]
    assert template_codes(text, run) == ["restatement_not_cited"]


def test_a_note_edited_after_its_check_or_a_pdf_of_another_note_is_not_deliverable(analysis, tmp_path,
                                                                                   capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name)
    note, run = tmp_path / analysis.note.name, tmp_path / analysis.run.name
    note.write_text(note.read_text(encoding="utf-8").replace("Datos de la SEC.", "Datos de la SEC, leídos."),
                    encoding="utf-8")
    assert {"note_changed_since_check", "pdf_of_another_note"} <= set(codes(note, run, capsys))


def test_a_review_that_skips_a_page_or_is_of_another_pdf_blocks_delivery(analysis, tmp_path, capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name)
    note, run = tmp_path / analysis.note.name, tmp_path / analysis.run.name
    pdf = tmp_path / analysis.pdf.name
    review = json.loads(review_path(pdf).read_text(encoding="utf-8"))
    review["pages"] = review["pages"][:-1]
    review_path(pdf).write_text(json.dumps(review), encoding="utf-8")
    assert codes(note, run, capsys) == ["review_pages"]
    review_path(pdf).unlink()
    assert codes(note, run, capsys) == ["review_missing"]


def test_without_section_eleven_or_the_pdf_it_says_what_is_missing(analysis, tmp_path, capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name)
    note, run = tmp_path / analysis.note.name, tmp_path / analysis.run.name
    (tmp_path / analysis.pdf.name).unlink()
    assert codes(note, run, capsys) == ["pdf_missing"]
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["tables"] = {n: b for n, b in saved["tables"].items() if not n.startswith("interrogation")}
    run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    found = codes(note, run, capsys)
    assert "interrogation_not_written" in found and "run_changed_since_check" in found


def test_a_record_changed_after_section_eleven_was_written_is_a_finding(analysis, tmp_path, capsys):
    import shutil

    from valor.interrogation import record_path

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name)
    note, run = tmp_path / analysis.note.name, tmp_path / analysis.run.name
    record_path(note).write_text(record_path(note).read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert codes(note, run, capsys) == ["interrogation_changed"]


def test_the_name_of_the_note_is_company_ticker_and_date(analysis, tmp_path, capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name.replace(" (AAPL) ", " "))
    note = tmp_path / analysis.note.name.replace(" (AAPL) ", " ")
    run = tmp_path / analysis.run.name.replace(" (AAPL) ", " ")
    assert "file_name" in codes(note, run, capsys)


def copied(analysis, tmp_path):
    import shutil

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name)
    return tmp_path / analysis.note.name, tmp_path / analysis.run.name, tmp_path / analysis.pdf.name


def test_without_a_passing_check_of_the_note_it_is_not_deliverable(analysis, tmp_path, capsys):
    note, run, _ = copied(analysis, tmp_path)
    check = run.with_name(run.stem + ".check.json")
    failed = {**json.loads(check.read_text(encoding="utf-8")), "ok": False}
    check.write_text(json.dumps(failed), encoding="utf-8")
    assert codes(note, run, capsys)[:1] == ["note_not_checked"]
    check.unlink()
    assert codes(note, run, capsys)[:1] == ["note_not_checked"]


def test_an_external_figure_without_a_stored_source_is_not_deliverable(analysis, tmp_path, capsys):
    note, run, _ = copied(analysis, tmp_path)
    saved = run.with_name(run.stem + ".check.json")
    check = json.loads(saved.read_text(encoding="utf-8"))
    check["external_unregistered"] = ["https://example.com/cuota"]
    saved.write_text(json.dumps(check), encoding="utf-8")
    assert codes(note, run, capsys) == ["external_without_tier"]


def test_a_pdf_whose_check_failed_or_is_of_another_print_is_not_deliverable(analysis, tmp_path, capsys):
    note, run, pdf = copied(analysis, tmp_path)
    saved = pdf.with_name(pdf.stem + ".pdfcheck.json")
    verdict = json.loads(saved.read_text(encoding="utf-8"))
    for change in ({"ok": False}, {"pdf_sha256": "0" * 64}):
        saved.write_text(json.dumps({**verdict, **change}), encoding="utf-8")
        assert codes(note, run, capsys) == ["pdf_not_checked"], change


def test_a_restatement_with_no_document_identified_is_said_and_does_not_block(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    run["judgements"]["restatements"] = [{"line_item": "debt", "fiscal_year": 2018,
                                          "original_document": None, "restated_in": None}]
    result = Delivery()
    check_template(text, run, result)
    assert result.findings == []
    assert len(result.notes) == 1 and "documento no identificado" in result.notes[0]


def test_an_external_marker_whose_url_no_snapshot_holds_blocks_delivery(analysis, tmp_path, capsys):
    from valor.cli import main as run_main

    note, run, _ = copied(analysis, tmp_path)
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Datos de la SEC.", "Los pedidos crecieron 7 % [externa, no verificada: https://example.com/cuota]."),
        encoding="utf-8")
    assert run_main(["check-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 0
    found = codes(note, run, capsys)
    assert "external_without_tier" in found and "note_not_checked" not in found
