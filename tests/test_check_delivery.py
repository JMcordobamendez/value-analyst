"""``valor check-delivery``: an analysis is delivered only when every step of the skill has left what it
must, for this note and this run (Task 12). Each seeded gap is seen to block."""

import json
import re
from pathlib import Path

import pytest
from delivery_support import FILING, complete

from valor.cli import main
from valor.delivery import NO_VERDICT, REQUIRED_JUDGEMENTS, Delivery, check_template
from valor.pdfpages import review_path
from valor.report import RUN_ORDER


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
    passage = "[dato: x, p. 1; «See https://example.com/ventas-394328 for more»]"  # the annex prints it
    assert template_codes(text.replace("Datos de la SEC.", f"Datos de la SEC {passage}."), run) == []
    beside = f"Ver https://example.com/ventas {passage}."
    assert template_codes(text.replace("Datos de la SEC.", beside), run) == ["bare_url"]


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
    passage = f"Se reexpresó [dato: {FILING}, Nota 1; «las cifras del año anterior se han reexpresado»]."
    cited = text.replace("Datos de la SEC.", f"Datos de la SEC.\n\n{passage}")
    assert template_codes(cited, run) == []  # the passage of a [dato] cites the filing as a [cita] does
    hidden = text.replace("Datos de la SEC.", f"Datos de la SEC.\n\n<!-- {passage} -->")
    assert template_codes(hidden, run) == ["restatement_not_cited"]


def test_a_note_edited_after_its_check_or_a_pdf_of_another_note_is_not_deliverable(analysis, tmp_path,
                                                                                   capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        if path.is_dir():  # evidence/: the returns of the auditors and the briefs of the judges
            shutil.copytree(path, tmp_path / path.name)
        else:
            shutil.copy(path, tmp_path / path.name)
    note, run = tmp_path / analysis.note.name, tmp_path / analysis.run.name
    note.write_text(note.read_text(encoding="utf-8").replace("Datos de la SEC.", "Datos de la SEC, leídos."),
                    encoding="utf-8")
    assert {"note_changed_since_check", "pdf_of_another_note"} <= set(codes(note, run, capsys))


def test_a_review_that_skips_a_page_or_is_of_another_pdf_blocks_delivery(analysis, tmp_path, capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        if path.is_dir():  # evidence/: the returns of the auditors and the briefs of the judges
            shutil.copytree(path, tmp_path / path.name)
        else:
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
        if path.is_dir():  # evidence/: the returns of the auditors and the briefs of the judges
            shutil.copytree(path, tmp_path / path.name)
        else:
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
        if path.is_dir():  # evidence/: the returns of the auditors and the briefs of the judges
            shutil.copytree(path, tmp_path / path.name)
        else:
            shutil.copy(path, tmp_path / path.name)
    note, run = tmp_path / analysis.note.name, tmp_path / analysis.run.name
    record_path(note).write_text(record_path(note).read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert codes(note, run, capsys) == ["interrogation_changed"]


def test_the_name_of_the_note_is_company_ticker_and_date(analysis, tmp_path, capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        target = tmp_path / path.name.replace(" (AAPL) ", " ")
        if path.is_dir():
            shutil.copytree(path, target)
        else:
            shutil.copy(path, target)
    note = tmp_path / analysis.note.name.replace(" (AAPL) ", " ")
    run = tmp_path / analysis.run.name.replace(" (AAPL) ", " ")
    assert "file_name" in codes(note, run, capsys)


def copied(analysis, tmp_path):
    import shutil

    for path in analysis.note.parent.iterdir():
        if path.is_dir():  # evidence/: the returns of the auditors and the briefs of the judges
            shutil.copytree(path, tmp_path / path.name)
        else:
            shutil.copy(path, tmp_path / path.name)
    return tmp_path / analysis.note.name, tmp_path / analysis.run.name, tmp_path / analysis.pdf.name


def test_without_the_evidence_of_the_interrogation_it_is_not_deliverable(analysis, tmp_path, capsys):
    import shutil

    note, run, _ = copied(analysis, tmp_path)
    assert codes(note, run, capsys) == []
    shutil.rmtree(tmp_path / "evidence")
    findings = deliver(note, run, capsys)[1]["findings"]
    assert {f["code"] for f in findings} == {"interrogation_not_held"}
    assert {f["cause"] for f in findings} == {"auditor_return_missing", "judge_brief_missing"}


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


def reprint(note, run, pdf):
    """The steps after an edit of the note, as a session that redoes everything would: render, check,
    print, check the print, and a review of every page."""
    import hashlib

    from delivery_support import ENV

    from valor.pdfpages import REVIEW_FORMAT

    for argv in (["render-note", str(note), str(run)], ["check-note", str(note), str(run)],
                 ["render-pdf", str(note), str(run)], ["check-pdf", str(pdf), str(run)]):
        assert main(argv, env=ENV) == 0, argv
    pages = json.loads(pdf.with_name(pdf.stem + ".pdfcheck.json").read_text(encoding="utf-8"))["pages"]
    review_path(pdf).write_text(json.dumps({
        "format": REVIEW_FORMAT, "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "contact_sheet_seen": True, "ok": True,
        "pages": [{"page": n, "seen": True, "defects": []} for n in range(1, pages + 1)]}), encoding="utf-8")


CLAIM = "Apple vende teléfonos, ordenadores y servicios."


@pytest.fixture
def withdrawn(analysis, tmp_path, capsys):
    """The analysis again, but the interrogation withdrew the claim about the moat (it ended «no lo sé»):
    the claim is out of the note, written in section 10, and the note is printed and reviewed."""
    from delivery_support import ENV, asked
    from interrogation_support import backed, record, write_record

    from valor.interrogation import audited_path

    note, run, pdf = copied(analysis, tmp_path)
    audited = audited_path(note).read_text(encoding="utf-8")
    gone = [asked("q1", rounds=[backed("no_lo_se", None)],
                  withdrawn="La cuota de mercado en servicios no la sé.")]
    write_record(note, record(audited, gone))
    text = note.read_text(encoding="utf-8")
    assert CLAIM in text
    note.write_text(text.replace(" " + CLAIM, ""), encoding="utf-8")
    assert main(["interrogation", str(note), str(run)], env=ENV) == 0
    stale = re.compile(r"<!-- valor-table:interrogation -->.*?<!-- /valor-table:interrogation -->", re.S)
    note.write_text(stale.sub("{{valor-table:interrogation}}", note.read_text(encoding="utf-8")),
                    encoding="utf-8")
    reprint(note, run, pdf)
    capsys.readouterr()
    assert codes(note, run, capsys) == []
    return note, run, pdf, stale.sub("{{valor-table:interrogation}}", text)


def test_a_claim_the_interrogation_withdrew_and_the_session_put_back_is_not_deliverable(
        withdrawn, capsys):
    note, run, pdf, text = withdrawn
    note.write_text(text, encoding="utf-8")  # the claim is back; everything is checked and printed again
    reprint(note, run, pdf)
    assert codes(note, run, capsys) == ["interrogation_not_held"]
    (finding,) = deliver(note, run, capsys)[1]["findings"]  # final review m3: the rule broken, by code
    assert finding["cause"] == "withdrawn_still_in_note"


def test_the_copy_the_auditors_read_is_needed_and_must_be_the_one_the_record_names(withdrawn, capsys):
    from valor.interrogation import audited_path

    note, run, pdf, _ = withdrawn
    kept = audited_path(note)
    original = kept.read_text(encoding="utf-8")
    kept.write_text(original + "\nOtra cosa.\n", encoding="utf-8")
    assert codes(note, run, capsys) == ["audited_note_changed"]
    kept.unlink()
    assert codes(note, run, capsys) == ["audited_note_missing"]


def test_every_gap_is_reported_together(analysis, tmp_path, capsys):
    note, run, pdf = copied(analysis, tmp_path)
    saved = pdf.with_name(pdf.stem + ".pdfcheck.json")
    verdict = json.loads(saved.read_text(encoding="utf-8"))
    saved.write_text(json.dumps({**verdict, "ok": False}), encoding="utf-8")
    review_path(pdf).unlink()
    assert codes(note, run, capsys) == ["pdf_not_checked", "review_missing"]


def test_a_ticker_that_is_not_the_runs_is_refused(analysis, tmp_path, capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        target = tmp_path / path.name.replace("(AAPL)", "(MSFT)")
        if path.is_dir():
            shutil.copytree(path, target)
        else:
            shutil.copy(path, target)
    note = tmp_path / analysis.note.name.replace("(AAPL)", "(MSFT)")
    run = tmp_path / analysis.run.name.replace("(AAPL)", "(MSFT)")
    assert "file_name" in codes(note, run, capsys)


def template_gap(analysis, change):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    return template_codes(change(text), run)


@pytest.mark.parametrize("key", REQUIRED_JUDGEMENTS)
def test_each_judgement_the_template_asks_for_is_asked_for(analysis, key):
    def drop(text):
        marker = re.compile(rf"\[juicio: {re.escape(key)}=[^\]]*\]")
        assert marker.search(text), key
        return marker.sub("", text, count=1)

    assert template_gap(analysis, drop) == ["judgement_missing"]


@pytest.mark.parametrize("name", RUN_ORDER)
def test_each_table_of_the_run_is_asked_for(analysis, name):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    run["tables"].setdefault(name, "| x |\n|---|\n| 1 |")  # a run with overrides, say, the golden has none
    blocks = re.compile(rf"<!-- valor-table:({name}(?:_\d+)?) -->.*?<!-- /valor-table:\1 -->\n?", re.S)
    text = blocks.sub("", text)
    result = Delivery()
    check_template(text, run, result)
    found = [(f["code"], name in f["message"]) for f in result.findings]  # one per part of the table
    assert found and set(found) == {("table_missing", True)}


def test_a_record_that_is_no_record_is_its_own_finding(analysis, tmp_path, capsys):
    from valor.interrogation import record_path
    from valor.runfile import sha256_file

    note, run, _ = copied(analysis, tmp_path)
    record_path(note).write_text('{"format": "other"}', encoding="utf-8")
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["interrogation"]["record_sha256"] = sha256_file(record_path(note))  # as if it were written so
    run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    assert "interrogation_record" in codes(note, run, capsys)


@pytest.mark.parametrize("phrase", [
    "Recomiendo comprar la acción.", "Recomendamos vender.", "Mi recomendación de compra es firme.",
    "El precio objetivo propio es muy superior.", "Un precio-objetivo razonable.", "A buy rating.",
    "Hold recommendation.", "The price target is high.", "Target price of ours.", "I recommend buying it.",
    "We recommend to sell.", "Strong buy."])
def test_a_recommendation_or_a_price_target_in_the_note_is_not_deliverable(analysis, phrase):
    gap = template_gap(analysis, lambda t: t.replace("Datos de la SEC.", phrase, 1))
    assert gap == ["verdict_in_note"], phrase


@pytest.mark.parametrize("phrase", [
    "El precio de compra de la adquisición fue alto.", "La empresa vende servicios y mantiene su cuota.",
    "Compró acciones propias.", "Según el informe «el precio objetivo del analista subió», dice la fuente.",
    "Sin precio objetivo ni veredicto: la decisión es tuya."])
def test_innocent_uses_of_the_words_are_not_a_verdict(analysis, phrase):
    assert template_gap(analysis, lambda t: t.replace("Datos de la SEC.", phrase, 1)) == []


def test_the_core_tables_of_the_run_cannot_be_dropped(analysis, tmp_path, capsys):
    """Review I-1: a note that drops the accounts, the metrics, Graham and the latest period (to «fix» a
    table the visual review found too wide, say) and is checked and printed again is not deliverable."""
    note, run, pdf = copied(analysis, tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    core = sorted({n for n in saved["order"]
                   if n.split("_")[0] in ("accounts", "metrics", "latest", "graham", "market")})
    assert core and "accounts_is" in core
    text = note.read_text(encoding="utf-8")
    for name in core:
        text = re.sub(rf"<!-- valor-table:{name} -->.*?<!-- /valor-table:{name} -->\n?", "", text, flags=re.S)
    assert "accounts_is" not in text
    note.write_text(text, encoding="utf-8")
    reprint(note, run, pdf)
    found = codes(note, run, capsys)
    assert found and set(found) == {"table_missing"}


def test_every_part_of_a_table_the_engine_cut_is_asked_for(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    parts = [n for n in run["order"] if n.startswith("unknowns_")]
    assert parts, run["order"]
    one = re.compile(rf"<!-- valor-table:{parts[-1]} -->.*?<!-- /valor-table:{parts[-1]} -->\n?", re.S)
    result = Delivery()
    check_template(one.sub("", text), run, result)
    assert [(f["code"], parts[-1] in f["message"]) for f in result.findings] == [("table_missing", True)]


def test_what_a_comment_holds_is_not_in_the_note(analysis):
    """Review I-4: check-delivery reads the note as the printer prints it. Judgements, a citation of the
    restating filing, a heading or the line of no verdict hidden in an HTML comment are not there."""
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    hidden = re.compile(r"\[juicio: (?:fisher|virtud)\.[a-z0-9]+=no_lo_se\]")
    assert len(hidden.findall(text)) == 19
    moved = hidden.sub("", text).replace("Datos de la SEC.", "Datos de la SEC. <!-- "
                                         + " ".join(hidden.findall(text)) + " -->")
    found = template_codes(moved, run)
    assert found and set(found) == {"judgement_missing"} and len(found) == 19
    run["judgements"]["restatements"] = [{"line_item": "cfo", "fiscal_year": 2021, "original_document": "x",
                                          "restated_in": FILING}]
    cited = text.replace("Datos de la SEC.", f"Datos de la SEC.\n<!-- [cita: {FILING}, Nota 1] -->")
    assert template_codes(cited, run) == ["restatement_not_cited"]
    run["judgements"]["restatements"] = []
    heading = text.replace("## 8. Competencia", "<!--\n## 8. Competencia\n-->")
    assert template_codes(heading, run) == ["section_missing"]
    line = text.replace("Sin precio objetivo ni veredicto: la decisión es tuya.",
                        "<!-- Sin precio objetivo ni veredicto: la decisión es tuya. -->")
    assert template_codes(line, run) == ["no_verdict_line_missing"]
    unclosed = text.replace("[juicio: virtud.templanza=no_lo_se]", "<!-- [juicio: virtud.templanza=no_lo_se]")
    assert "judgement_missing" in template_codes(unclosed, run)


def test_a_finding_after_a_comment_keeps_the_line_of_the_note(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    note = text.replace("Datos de la SEC.", "<!-- uno\ndos\ntres -->\nVer https://example.com/x")
    line = note[:note.index("https://example.com/x")].count("\n") + 1
    result = Delivery()
    check_template(note, run, result)
    assert [f["message"].split(":")[0] for f in result.findings] == [f"line {line}"]


def test_the_delivery_reads_the_words_the_printer_prints(analysis):
    from valor.delivery import as_printed
    from valor.pdfreport import strip_comments

    text = analysis.note.read_text(encoding="utf-8").replace(
        "Datos de la SEC.", "Datos <!-- [juicio: foso=amplio] --> de la SEC. <!--\n## 8. Otra\n-->")
    assert "".join(as_printed(text).split()) == "".join(strip_comments(text).split())
    assert as_printed(text).count("\n") == text.count("\n")
    assert "foso=amplio" not in as_printed(text) and "valor-table:accounts_is" in as_printed(text)


def test_a_figure_in_words_added_after_the_interrogation_is_refused_by_check_note(analysis, tmp_path, capsys):
    """Review I-2: «ronda el cuarenta y cuatro por ciento ... cincuenta mil millones de dólares» in the
    summary, after the interrogation: check-note refuses it, so the note cannot be printed or delivered."""
    note, run, _ = copied(analysis, tmp_path)
    phrase = ("El margen bruto ronda el cuarenta y cuatro por ciento y la caja neta supera los cincuenta "
              "mil millones de dólares.")
    note.write_text(note.read_text(encoding="utf-8").replace(NO_VERDICT, phrase + "\n\n" + NO_VERDICT, 1),
                    encoding="utf-8")
    capsys.readouterr()
    assert main(["check-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 1
    found = [f["code"] for f in json.loads(capsys.readouterr().out)["findings"]]
    assert found == ["number_in_words", "number_in_words"]
    assert "note_not_checked" in codes(note, run, capsys)


@pytest.mark.parametrize("phrase", [
    "A este precio Apple está claramente infravalorada y es una oportunidad de compra.",
    "La acción está sobrevalorada.", "Cotiza con un margen de seguridad amplio: cómprala.",
    "Hay margen de seguridad suficiente para entrar.", "Una clara oportunidad de compra.",
    "Yo la compraría.", "A buying opportunity.", "The stock is undervalued.",
    "It trades with a wide margin of safety.", "Apple está infravalorado."])
def test_the_words_of_a_verdict_the_skill_forbids_are_not_deliverable(analysis, phrase):
    """Final review m1: «infravalorada», «oportunidad de compra», a margin of safety as a reason to buy."""
    gap = template_gap(analysis, lambda t: t.replace("Datos de la SEC.", phrase, 1))
    assert gap and set(gap) == {"verdict_in_note"}, phrase


@pytest.mark.parametrize("phrase", [
    "Graham pide un margen de seguridad: el motor no lo calcula y esta nota no lo da.",
    "El margen de seguridad es un concepto de Graham que esta nota no aplica.",
    "La compraría quien la entienda, dice el informe «la compraría de nuevo».",
    "Los activos infravalorados en el balance no se ven.",
    "La empresa vio una oportunidad de adquisición."])
def test_innocent_uses_of_the_words_of_a_verdict_stay_free(analysis, phrase):
    assert template_gap(analysis, lambda t: t.replace("Datos de la SEC.", phrase, 1)) == [], phrase


def test_a_note_that_is_not_there_or_not_utf8_is_an_io_error(analysis, tmp_path, capsys):
    """Final review m2: the codes of check-delivery are the contract's (a missing note was `io`, one that
    is not UTF-8 was `internal`)."""
    note, run, _ = copied(analysis, tmp_path)
    for broken in (tmp_path / "Nada (AAPL) 2026-10-22.md", note):
        if broken == note:
            note.write_bytes(b"\xff\xfe no es UTF-8")
        capsys.readouterr()
        assert main(["check-delivery", str(broken), str(run)]) == 1
        assert json.loads(capsys.readouterr().out)["error"] == "io", broken


# What goes to the vault beside the note, as SKILL.md step 10 lists it (final review m6).
VAULT = (".md", ".json", ".check.json", ".audited.md", ".interrogation.json", ".pdf", ".pdfcheck.json",
         ".review.json")


def test_the_files_skill_md_sends_to_the_vault_are_what_check_delivery_needs(analysis, tmp_path, capsys):
    import shutil

    from valor.interrogation import record_path

    stem = analysis.note.stem
    skill = (Path(__file__).resolve().parent.parent / "plugin" / "skills" / "value-analyst" / "SKILL.md")
    step = skill.read_text(encoding="utf-8").split("10. **PDF.**", 1)[1]
    assert all(f"`<stem>{suffix}`" in step for suffix in VAULT) and "`evidence/`" in step
    for suffix in VAULT:
        shutil.copy(analysis.note.parent / f"{stem}{suffix}", tmp_path / f"{stem}{suffix}")
    evidence = record_path(analysis.note).parent / "evidence"
    if evidence.is_dir():
        shutil.copytree(evidence, tmp_path / "evidence")
    assert codes(tmp_path / f"{stem}.md", tmp_path / f"{stem}.json", capsys) == []
    (tmp_path / f"{stem}.audited.md").unlink()  # one less, and it is not deliverable
    assert codes(tmp_path / f"{stem}.md", tmp_path / f"{stem}.json", capsys) == ["audited_note_missing"]


def test_the_reference_delivery_does_not_teach_a_judgement_without_its_marker(analysis):
    """Final review m9: its summary said «foso amplio» while the marker said no_lo_se."""
    summary = analysis.note.read_text(encoding="utf-8").split("## 1. Ficha", 1)[0]
    assert "foso" not in summary.lower()


@pytest.fixture(scope="module")
def old_analysis(aapl_world, tmp_path_factory):
    """The same analysis written for template version 1: no field in the run, twelve sections."""
    class Quiet:
        def readouterr(self):
            return None
    return complete(aapl_world, tmp_path_factory.mktemp("delivery-v1"), Quiet(), version=1)


def test_an_analysis_of_template_version_1_still_passes_check_delivery(old_analysis, capsys):
    """The frozen deliveries (Pluxee, Golar) were written before the field existed: a run without it is
    version 1, twelve sections and no annex, and it passes as it did."""
    run = json.loads(old_analysis.run.read_text(encoding="utf-8"))
    text = old_analysis.note.read_text(encoding="utf-8")
    assert "template_version" not in run and "## 12." not in text
    code, out = deliver(old_analysis.note, old_analysis.run, capsys)
    assert code == 0 and out["ok"] is True


def test_the_same_note_declared_version_2_lacks_the_annex(old_analysis):
    run = json.loads(old_analysis.run.read_text(encoding="utf-8"))
    text = old_analysis.note.read_text(encoding="utf-8")
    assert template_codes(text, run) == []
    run["template_version"] = 1
    assert template_codes(text, run) == []
    run["template_version"] = 2
    assert template_codes(text, run) == ["section_missing"]


def test_a_version_2_note_needs_the_annex_last_and_in_its_place(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    assert run["template_version"] == 2 and "## 12. Anexo técnico" in text
    assert template_codes(text, run) == []
    assert template_codes(text.replace("## 12. Anexo técnico", "## 12. Apéndice"), run) == ["section_missing"]
    swapped = (text.replace("## 11. Interrogatorio", "## 11. @").replace("## 12. Anexo técnico",
               "## 11. Interrogatorio").replace("## 11. @", "## 12. Anexo técnico"))
    assert template_codes(swapped, run) == ["section_order"]


def test_the_order_message_names_the_last_section_of_each_version(analysis, old_analysis):
    for done, last in ((analysis, "12 «Anexo técnico»"), (old_analysis, "11 «Interrogatorio»")):
        run = json.loads(done.run.read_text(encoding="utf-8"))
        text = done.note.read_text(encoding="utf-8")
        text = (text.replace("## 5. Graham", "## 5. X").replace("## 4. Métricas a 10 años", "## 5. Graham")
                .replace("## 5. X", "## 4. Métricas a 10 años"))
        result = Delivery()
        check_template(text, run, result)
        order = [f["message"] for f in result.findings if f["code"] == "section_order"]
        assert order and order[0].endswith(f"0 «Resumen» to {last}")


@pytest.mark.parametrize("paragraph", [
    "Dos lecturas. A favor: recomiendo comprar mientras el precio no suba.",
    "Dos lecturas. A favor: los servicios pesan más. En contra: la acción está sobrevalorada.",
    "Dos lecturas. A favor: es una oportunidad de compra.",
])
def test_the_paragraph_two_readings_is_under_the_verdict_check(analysis, paragraph):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    said = text.replace(NO_VERDICT, f"{paragraph}\n\n{NO_VERDICT}", 1)
    assert "verdict_in_note" in template_codes(said, run)


def test_a_reading_that_gives_no_verdict_passes(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    reading = ("Dos lecturas. A favor: los servicios ya pesan más que el teléfono. En contra, según el "
               "auditor A: «la cuota de servicios depende de un solo acuerdo»; lo resolvería el contrato.")
    assert template_codes(text.replace(NO_VERDICT, f"{reading}\n\n{NO_VERDICT}", 1), run) == []


def test_the_pdf_of_each_version_carries_the_legend_of_its_run(analysis, old_analysis):
    import pymupdf

    from valor.marks import LEGEND_ES
    from valor.pdfcheck import LEGEND_LINE, legend_line

    for done, version in ((analysis, 2), (old_analysis, 1)):
        run = json.loads(done.run.read_text(encoding="utf-8"))
        with pymupdf.open(done.pdf) as doc:
            printed = " ".join(" ".join(page.get_text().split()) for page in doc)
        wanted = legend_line(run)
        assert " ".join(wanted.split()) in printed
        if version == 1:
            assert wanted == LEGEND_LINE
        else:
            assert 0 < len(run["legend"]) < len(LEGEND_ES) and "P¹ cifra de PDF leída" not in printed


def test_a_version_1_run_ignores_an_annex_the_note_carries(old_analysis):
    """Only the sections of its version count: a note of version 1 with a «Anexo técnico» at the end is
    judged as the twelve it was asked for, the annex being one more title that is not asked for."""
    run = json.loads(old_analysis.run.read_text(encoding="utf-8"))
    text = old_analysis.note.read_text(encoding="utf-8")
    assert "template_version" not in run
    assert template_codes(text + "\n## 12. Anexo técnico\n\nTablas.\n", run) == []


@pytest.mark.parametrize("kind, wanted", [
    (None, []),
    ({"kind": "general", "also": None}, []),
    ({"kind": "property_owner", "also": None},
     ["inmuebles.valoracion", "inmuebles.deuda", "inmuebles.reparto"]),
    ({"kind": "developer", "also": "property_owner"},
     ["inmuebles.valoracion", "inmuebles.deuda", "inmuebles.reparto", "promotora.ciclo", "promotora.suelo",
      "promotora.caja"]),
])
def test_the_judgements_of_its_kind_are_asked_of_a_note_that_says_its_kind(analysis, kind, wanted):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    if kind is not None:  # a note delivered before has no kind in its run
        run["kind"] = kind
    result = Delivery()
    check_template(text, run, result)
    missing = [f["message"].split("judgement ")[1].split(" ")[0] for f in result.findings
               if f["code"] == "judgement_missing"]
    assert missing == wanted
    marked = text.replace("## 6. Fosos (Dorsey)\n", "## 6. Fosos (Dorsey)\n\n" + "".join(
        f"[juicio: {key}=no_lo_se]\n\n" for key in wanted))
    assert template_codes(marked, run) == []


@pytest.mark.parametrize("phrase", [
    "Prosegur valdría 3 € por acción.", "La acción vale 3,50 euros por acción.",
    "Prosegur valdría 3 €/acción.", "La acción vale 3,5 EUR / acción.",
    "El valor razonable de la acción es de 3 €.",
    "Debería valer unos 3 € por acción.", "Hay un potencial alcista.",
    "Un recorrido de revalorización.", "Un potencial del 30 % de revalorización.", "There is upside.",
    "El valor intrínseco de la acción es mayor.", "Su valor justo por acción."])
def test_a_value_per_share_of_the_sum_of_the_parts_is_a_verdict(analysis, phrase):
    gap = template_gap(analysis, lambda t: t.replace("Datos de la SEC.", phrase, 1))
    assert gap and set(gap) == {"verdict_in_note"}, phrase


@pytest.mark.parametrize("phrase", [
    "La marca vale mucho para sus clientes.", "Cada acción vale un voto.",
    "El potencial de la cartera depende de las rentas.", "Las partes no dicen lo que vale la acción.",
    "El dividendo fue de 0,20 €/acción.",
    "El valor razonable de la acción en la fecha de concesión fue de 2,10 €.",
    "En el plan de retribución en acciones se usa un valor razonable de la acción de 2,10 €."])
def test_the_new_phrases_leave_ordinary_prose_alone(analysis, phrase):
    assert template_gap(analysis, lambda t: t.replace("Datos de la SEC.", phrase, 1)) == [], phrase
