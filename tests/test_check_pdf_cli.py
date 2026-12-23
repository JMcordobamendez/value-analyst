"""``valor check-pdf`` on Apple: the PDF that ``render-pdf`` makes passes; each way to spoil it is refused."""

import hashlib
import json

from run_support import World
from test_render_pdf_cli import env, prepare, render

from valor.cli import main
from valor.pdfreport import render_pdf


def printed(world: World, tmp_path, capsys, text=None):
    note, run = prepare(world, tmp_path, text)
    assert render(note, run, tmp_path, capsys)[0] == 0
    return note, run, note.with_suffix(".pdf")


def check(pdf, run, tmp_path, capsys):
    capsys.readouterr()
    code = main(["check-pdf", str(pdf), str(run)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def test_the_report_that_render_pdf_made_passes_and_the_page_map_is_saved_beside_it(
        aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    code, out = check(pdf, run, tmp_path, capsys)
    saved = tmp_path / "Apple (AAPL) 2026-10-22.pdfcheck.json"
    assert code == 0 and out["ok"] is True and out["check"] == str(saved) and out["findings"] == []
    assert json.loads(saved.read_text(encoding="utf-8")) == {k: v for k, v in out.items() if k != "check"}
    assert out["format"] == "valor-pdfcheck/1" and out["summary_pages"] == [1, 1] and out["report_start"] == 2
    assert set(out["tables"]) == set(aapl_world.run["order"])
    assert all(start == end for start, end in out["tables"].values())
    for name in ("accounts_is", "accounts_bs", "accounts_cf"):
        assert out["tables"][name][0] in out["landscape_pages"]
    assert not (tmp_path / "no-store").exists()


def test_the_result_names_the_pdf_it_judged(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 0 and out["pdf_sha256"] == hashlib.sha256(pdf.read_bytes()).hexdigest()


def test_a_check_that_does_not_count_the_printed_numbers_blocks_the_delivery(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    check_json = tmp_path / f"{run.stem}.check.json"
    saved = json.loads(check_json.read_text(encoding="utf-8"))
    assert saved["printed_numbers"]  # check-note counted them
    del saved["printed_numbers"]  # a check made by a check-note that did not
    check_json.write_text(json.dumps(saved), encoding="utf-8")
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and [f["code"] for f in out["findings"]] == ["note_not_checked"]


def test_a_pdf_printed_from_another_note_than_the_checked_one_is_refused_and_the_result_is_saved(
        aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    other = note.read_text(encoding="utf-8").replace("## Informe", "## Informe\n\nUna frase añadida.")
    pdf.write_bytes(render_pdf(other, aapl_world.run))  # what the gate of render-pdf would not allow
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "pdf_check_failed"
    assert [f["code"] for f in out["findings"]] == ["note_hash_differs"]
    saved = json.loads(pdf.with_name(pdf.stem + ".pdfcheck.json").read_text(encoding="utf-8"))
    assert saved["ok"] is False and saved["findings"] == out["findings"]


def test_a_run_file_changed_after_the_check_blocks_the_delivery(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    again = json.loads(run.read_text(encoding="utf-8"))
    again["as_of"] = "2026-11-30"
    run.write_text(json.dumps(again, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and "run_changed_since_check" in [f["code"] for f in out["findings"]]


def test_with_the_note_check_failed_or_missing_no_report_is_delivered(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    check_json = tmp_path / f"{run.stem}.check.json"
    good = check_json.read_text(encoding="utf-8")
    check_json.write_text(good.replace('"ok": true', '"ok": false'), encoding="utf-8")
    assert check(pdf, run, tmp_path, capsys)[1]["findings"][0]["code"] == "note_not_checked"
    check_json.unlink()
    assert check(pdf, run, tmp_path, capsys)[1]["findings"][0]["code"] == "note_not_checked"
    check_json.write_text(good, encoding="utf-8")
    assert check(pdf, run, tmp_path, capsys)[0] == 0


def test_a_wide_table_the_run_says_is_wide_must_be_on_a_landscape_page(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    portrait = tmp_path / "portrait.pdf"
    import valor.pdfreport as renderer

    wide = renderer.needs_landscape
    renderer.needs_landscape = lambda block: False
    try:
        portrait.write_bytes(render_pdf(note.read_text(encoding="utf-8"), aapl_world.run))
    finally:
        renderer.needs_landscape = wide
    code, out = check(portrait, run, tmp_path, capsys)
    found = {f["table"] for f in out["findings"] if f["code"] == "wide_table_in_portrait"}
    assert code == 1 and {"accounts_is", "accounts_bs", "accounts_cf"} <= found


def test_a_file_that_is_not_a_pdf_a_missing_file_and_a_bad_run_are_errors_with_a_name(
        aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    junk = tmp_path / "junk.pdf"
    junk.write_bytes(b"this is not a pdf")
    assert check(junk, run, tmp_path, capsys)[1]["error"] == "pdf_unreadable"
    junk.write_bytes(b"%PDF-1.7\nnot really")
    assert check(junk, run, tmp_path, capsys)[1]["error"] == "pdf_unreadable"
    assert check(tmp_path / "nothing.pdf", run, tmp_path, capsys)[1]["error"] == "io"
    run.write_text("[]", encoding="utf-8")
    assert check(pdf, run, tmp_path, capsys)[1]["error"] == "run_file"


def test_the_verdict_check_pdf_wrote_is_one_that_render_pdf_removes_when_it_prints_again(
        aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    assert check(pdf, run, tmp_path, capsys)[0] == 0
    saved = pdf.with_name(pdf.stem + ".pdfcheck.json")
    assert saved.is_file()
    assert render(note, run, tmp_path, capsys)[0] == 0
    assert not saved.exists()  # the verdict never outlives the PDF it judged


def test_a_verdict_valor_did_not_write_is_never_overwritten(aapl_world, tmp_path, capsys):
    """The guard of render-pdf, on check-pdf's own output (m10)."""
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    verdict = pdf.with_name(pdf.stem + ".pdfcheck.json")
    verdict.write_text("mis apuntes\n", encoding="utf-8")
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "output_not_ours"
    assert verdict.read_text(encoding="utf-8") == "mis apuntes\n"


def test_a_link_in_the_place_of_the_verdict_is_left_alone(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    elsewhere = tmp_path / "otro.json"
    elsewhere.write_text('{"format": "valor-pdfcheck/1"}', encoding="utf-8")
    verdict = pdf.with_name(pdf.stem + ".pdfcheck.json")
    verdict.symlink_to(elsewhere)
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "output_not_ours" and verdict.is_symlink()
    assert elsewhere.read_text(encoding="utf-8") == '{"format": "valor-pdfcheck/1"}'


def test_a_verdict_of_valor_is_replaced(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    assert check(pdf, run, tmp_path, capsys)[0] == 0
    assert check(pdf, run, tmp_path, capsys)[0] == 0  # the first verdict is valor's: it is replaced


def test_a_check_result_nested_too_deep_is_no_check_not_a_crash(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    (tmp_path / f"{run.stem}.check.json").write_text("[" * 100000, encoding="utf-8")
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "pdf_check_failed"
    assert [f["code"] for f in out["findings"]] == ["note_not_checked"]


def test_a_verdict_nested_too_deep_is_not_ours_not_a_crash(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    verdict = pdf.with_name(pdf.stem + ".pdfcheck.json")
    verdict.write_text("[" * 100000, encoding="utf-8")
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "output_not_ours"
