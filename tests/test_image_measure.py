import hashlib
import io
import json
import shutil
import sys
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from image_support import BALANCE, DEFINITION, YIELDS, Sheet, Table, image_pdf, reader
from test_printed import LEI, facts

from valor import cli, docmarks
from valor.chart import load_ifrs, load_us_gaap
from valor.cli import main
from valor.imagemeasure import figure_in_text
from valor.imagetable import ImageError, cut
from valor.model import Fact, Source, Status
from valor.store import Company, Store

FILLER = "Every figure of this report is made up and stands for no company at all"
PAGES = [Sheet(lines=(DEFINITION, FILLER)), Sheet(lines=("Our yields",), table=YIELDS),
         Sheet(lines=("Balance sheet by scope",), table=BALANCE)]


def cash(year, value):
    return Fact(LEI, "cash", year, f"{year}-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(value),
                unit="EUR", currency="EUR")


@pytest.fixture
def world(tmp_path):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    chart = load_us_gaap()[0]
    s.upsert_company(Company(company_id=LEI, name="Merlin", ticker="MRL", currency="EUR",
                             accounting_standard="ifrs-full",
                             detail={"source": Source.ESEF_XBRL.value, "chart_version": chart.version,
                                     "mapping_version": load_ifrs(chart)[1].version}))
    s.replace_facts(LEI, Source.ESEF_XBRL, [*facts(), cash(2025, "150391000"), cash(2024, "542717000")])
    s.close()
    return {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}, image_pdf(tmp_path / "annual.pdf", PAGES)


def run(env, *argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv), env=env)
    return code, json.loads(out.getvalue())


def readers(tmp_path, env, pdf, page, table, one=None, two=None, tag="r"):
    return [str(reader(tmp_path, run, env, pdf, page, f"{tag}-{model}", model, answer or table.reading()))
            for model, answer in (("sonnet", one), ("opus", two))]


SUM = "Group as reported 2025; Share of associates; Non controlling interest = Combined 2025"
CELL = "Investment properties at fair value|Non controlling interest"
ANCHOR = "Cash and cash equivalents|Group as reported 2025=cash"


def minority(pdf, folders, value="986", scale="millions", anchor=ANCHOR, cell=CELL, check=SUM):
    return ["printed-measure", "MRL", "--measure", "minority_property", "--fiscal-year", "2025", "--value",
            value, "--scale", scale, "--pdf", str(pdf), "--page", "3", "--readings", *folders, "--cell", cell,
            "--sum-row", check, *(["--anchor", anchor] if anchor else []), "--reason", "the minorities"]


def niy(pdf, folders, value="3.75", year="2025", cell="Net initial yield|2025"):
    return ["printed-measure", "MRL", "--measure", "net_initial_yield", "--fiscal-year", year, "--value",
            value, "--pdf", str(pdf), "--page", "2", "--readings", *folders, "--cell", cell, "--ratio",
            "Annualised net rents / Grossed up property", "--definition", DEFINITION, "--definition-page",
            "1", "--reason", "the yield, not the topped-up one"]


def returns_again(tmp_path, env, pdf):
    """The code a new reader of page 3 gets when it saves its answer."""
    code, out = run(env, "image-table", str(pdf), "--page", "3", "--image", "1", "--out",
                    str(tmp_path / "late"))
    assert code == 0, out
    old = sys.stdin
    sys.stdin = io.TextIOWrapper(io.BytesIO(json.dumps(BALANCE.reading()).encode()))
    try:
        return run(env, "image-return", "--copy", out["folder"], "--model", "sonnet")[1].get("error")
    finally:
        sys.stdin = old


def test_the_two_figures_are_recorded(world, tmp_path):
    env, pdf = world
    code, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE)))
    assert code == 0, out
    assert out["value"] == "986000000" and out["image"]["range"] == ["984", "988"]
    assert out["image"]["equations"] == ["11.392 + 387 − 986 = 10.793"]
    assert out["image"]["close"] == "2025-12-31" and out["image"]["heading_differs"] == []
    assert [(r["model"], r["png_sha256"]) for r in out["image"]["readings"]] == [
        (model, out["image"]["png_sha256"]) for model in ("sonnet", "opus")]
    taken = cut(pdf, 3, 1)  # what was read, and what the document holds
    assert out["image"]["picture_sha256"] == taken.picture_sha256
    assert out["image"]["pixels_sha256"] == taken.pixels_sha256
    stored = Path(out["image"]["path"]).read_bytes()
    assert hashlib.sha256(stored).hexdigest() == out["image"]["png_sha256"]
    code, out = run(env, *niy(pdf, readers(tmp_path, env, pdf, 2, YIELDS, tag="y")))
    assert code == 0, out
    assert out["value"] == "0.0375" and out["image"]["anchor"] is None
    assert out["image"]["range"] == ["3.74", "3.75"]


@pytest.mark.parametrize("argv, code", [
    (dict(value="896"), "image_value_not_cell"),
    (dict(value="968"), "image_value_not_cell"),
    (dict(value="966"), "image_value_not_cell"),
    (dict(scale="thousands"), "image_anchor_differs"),
    (dict(anchor=None), "image_needs_anchor"),
    (dict(value="8", cell="Net debt|Non controlling interest"), "image_check_too_weak"),
])
def test_refused_for_the_minorities(world, tmp_path, argv, code):
    env, pdf = world
    folders = readers(tmp_path, env, pdf, 3, BALANCE)
    status, out = run(env, *minority(pdf, folders, **argv))
    assert (status, out["error"]) == (1, code), out


@pytest.mark.parametrize("argv, code", [
    (dict(value="3.94"), "image_value_not_cell"),
    (dict(value="3.28", cell="Net initial yield|2024"), "image_year_mismatch"),
    (dict(value="3.94", cell="Topped up net initial yield|2025"), "image_row_refused"),
])
def test_refused_for_the_yield(world, tmp_path, argv, code):
    env, pdf = world
    folders = readers(tmp_path, env, pdf, 2, YIELDS)
    status, out = run(env, *niy(pdf, folders, **argv))
    assert (status, out["error"]) == (1, code), out


@pytest.mark.parametrize("cell", ["(985)", "(98?)", "986", "(986) [1]"])
def test_one_return_that_differs_records_nothing_and_has_no_second_try(world, tmp_path, cell):
    env, pdf = world
    other = BALANCE.reading(**{"Investment properties at fair value|Non controlling interest": cell})
    folders = readers(tmp_path, env, pdf, 3, BALANCE, two=other)
    status, out = run(env, *minority(pdf, folders))
    assert out["error"] == "image_readings_differ", out
    # other cells that both read alike give no way round it, nor does a reader of the same picture again
    status, out = run(env, *minority(pdf, folders, check="Group as reported 2025; Share of associates = "
                                     "Combined 2025"))
    assert out["error"] == "image_already_refused", out
    assert returns_again(tmp_path, env, pdf) == "image_already_returned"
    assert run(env, "gaps", "MRL")[1].get("printed_measures") is None


def test_one_model_reading_twice_is_one_reader(world, tmp_path):
    """A model reads a picture once, so two folders of one model are of two pictures."""
    env, pdf = world
    folders = [str(reader(tmp_path, run, env, pdf, page, f"same-{page}", "sonnet", table.reading()))
               for page, table in ((3, BALANCE), (2, YIELDS))]
    for pair in (folders, folders[:1] * 2):
        status, out = run(env, *minority(pdf, pair))
        assert (status, out["error"]) == (1, "image_same_reader"), out


def test_a_negative_percentage_is_no_yield(world, tmp_path):
    env, _ = world
    loss = Table(YIELDS.title, YIELDS.columns,
                 (("Annualised net rents", ("(377)", "330")), *YIELDS.rows[1:2],
                  ("Net initial yield", ("(3.75%)", "3.28%"))))
    pdf = image_pdf(tmp_path / "loss.pdf", [PAGES[0], Sheet(lines=("Our yields",), table=loss)])
    status, out = run(env, *niy(pdf, readers(tmp_path, env, pdf, 2, loss)))
    assert (status, out["error"]) == (1, "image_figure_zero"), out


def test_a_picture_and_a_quotation_exclude_each_other(world, tmp_path):
    env, pdf = world
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE)), "--quote", "986")
    assert (status, out["error"]) == (1, "usage"), out


@pytest.mark.parametrize("line, refused", [
    ("Investment properties of the non controlling interest 986", True),
    ("Employees at the year end 986", False)])
def test_the_figure_printed_as_text_is_taken_from_the_text(world, tmp_path, line, refused):
    env, _ = world
    pdf = image_pdf(tmp_path / "t.pdf", [*PAGES, Sheet(lines=(line,))])
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE)))
    if refused:
        assert out["error"] == "figure_in_text", out
    else:
        assert status == 0 and out["image"]["also_in_text"] == [4], out


@pytest.mark.parametrize("hidden", [False, True])
def test_a_picture_with_text_over_it_is_refused(world, tmp_path, hidden):
    env, _ = world
    over = Sheet(table=BALANCE, over=("986 of the minorities",), hidden=hidden)
    pdf = image_pdf(tmp_path / "over.pdf", [over])
    status, out = run(env, "image-table", str(pdf), "--page", "1")
    assert [p["refused"] for p in out["pictures"]] == ["image_has_text"]
    status, out = run(env, "image-table", str(pdf), "--page", "1", "--image", "1", "--out",
                      str(tmp_path / "f"))
    assert out["error"] == "image_has_text"


@pytest.mark.parametrize("width, refused", [(90, "image_size_out_of_range"), (500, None)])
def test_only_a_picture_of_a_table_size_is_cut(world, tmp_path, width, refused):
    env, _ = world
    pdf = image_pdf(tmp_path / "size.pdf", [Sheet(table=BALANCE, width=width)])
    status, out = run(env, "image-table", str(pdf), "--page", "1")
    assert [p["refused"] for p in out["pictures"]] == [refused], out


@pytest.mark.parametrize("rotate", [0, 90])
def test_the_box_is_the_one_the_reader_sees(world, tmp_path, rotate):
    env, _ = world
    pdf = image_pdf(tmp_path / "rot.pdf", [Sheet(table=BALANCE, over=("986",), rotate=rotate)])
    status, out = run(env, "image-table", str(pdf), "--page", "1")
    assert [p["refused"] for p in out["pictures"]] == ["image_has_text"], out
    turned = Sheet(lines=("A heading far from it",), table=BALANCE, rotate=rotate)
    pdf = image_pdf(tmp_path / "rot2.pdf", [turned])
    folder = tmp_path / "f"
    status, out = run(env, "image-table", str(pdf), "--page", "1", "--image", "1", "--out", str(folder))
    assert status == 0, out
    made = Path(out["folder"])
    assert [p.name for p in folder.iterdir()] == [made.name]
    assert [p.name for p in made.iterdir()] == ["table.png"]
    import pymupdf

    pix = pymupdf.Pixmap(str(made / "table.png"))
    assert any(pix.samples[i] < 100 for i in range(0, len(pix.samples), pix.n)), "the cut is blank"


def test_a_figure_printed_as_text_elsewhere_is_taken_from_the_text(tmp_path):
    words = ["Investment properties of the minorities: 986 million euros at the close"]
    report = image_pdf(tmp_path / "r.pdf", [Sheet(table=BALANCE), Sheet(lines=words)])
    with pytest.raises(ImageError) as found:
        figure_in_text(report, [Decimal(986)], "Investment properties at fair value")
    assert found.value.code == "figure_in_text"
    other = image_pdf(tmp_path / "o.pdf", [Sheet(table=BALANCE),
                                           Sheet(lines=["We opened 986 parking places this spring"])])
    assert figure_in_text(other, [Decimal(986)], "Investment properties at fair value") == [2]
    assert figure_in_text(other, [Decimal(98)], "Investment properties at fair value") == []  # whole numbers


YIELDS_ES = Table("Rentabilidades EPRA", ("2025", "2024"),
                  (("Rentas netas anualizadas", ("377", "330")), ("Patrimonio bruto", ("10.056", "9.500")),
                   ("Rentabilidad inicial neta", ("3,75%", "3,28%"))))


def test_a_spanish_edition_prints_a_decimal_comma_and_the_value_is_typed_with_a_point(world, tmp_path):
    env, _ = world
    pdf = image_pdf(tmp_path / "es.pdf", [PAGES[0], Sheet(lines=("Our yields",), table=YIELDS_ES)])
    command = niy(pdf, readers(tmp_path, env, pdf, 2, YIELDS_ES), cell="Rentabilidad inicial neta|2025")
    command[command.index("--ratio") + 1] = "Rentas netas anualizadas / Patrimonio bruto"
    status, out = run(env, *command)
    assert status == 0, out
    assert out["value"] == "0.0375" and out["image"]["decimal"] == ","
    assert out["image"]["equations"] == ["377 / 10.056 = 3,749 %"]


def test_a_picture_saved_again_after_a_difference_gets_no_second_try(world, tmp_path):
    env, pdf = world
    other = BALANCE.reading(**{CELL: "(985)"})
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE, two=other)))
    assert out["error"] == "image_readings_differ", out
    again = image_pdf(tmp_path / "again.pdf", [*PAGES, Sheet(lines=("One page more",))])
    assert again.read_bytes() != pdf.read_bytes()
    assert returns_again(tmp_path, env, again) == "image_already_returned"


@pytest.mark.parametrize("turned", [False, True])
def test_the_store_remembers_a_difference_by_the_pixels_and_by_the_picture(world, tmp_path, turned):
    """With the marks of the tries lost, the record still refuses: the same pixels, or the same picture of
    the document shown turned."""
    env, pdf = world
    other = BALANCE.reading(**{CELL: "(985)"})
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE, two=other)))
    assert out["error"] == "image_readings_differ", out
    shutil.rmtree(Path(env["VALOR_DATA_DIR"]) / "images" / "tries")
    sheets = [*PAGES[:2], Sheet(lines=("Balance sheet by scope",), table=BALANCE, rotate=90 * turned)]
    again = image_pdf(tmp_path / "again.pdf", sheets)
    status, out = run(env, *minority(again, readers(tmp_path, env, again, 3, BALANCE, tag="again")))
    assert out["error"] == "image_already_refused", out


def test_a_figure_already_recorded_from_text_leaves_no_picture_behind(world, tmp_path):
    env, pdf = world
    row = "Net initial yield 3.75%"
    text = image_pdf(tmp_path / "text.pdf", [Sheet(lines=(DEFINITION, FILLER, row))])
    status, out = run(env, "printed-measure", "MRL", "--measure", "net_initial_yield", "--fiscal-year",
                      "2025", "--value", "3.75", "--pdf", str(text), "--page", "1", "--quote", row,
                      "--definition", DEFINITION, "--definition-page", "1", "--reason", "the yield")
    assert status == 0, out
    status, out = run(env, *niy(pdf, readers(tmp_path, env, pdf, 2, YIELDS)))
    assert out["error"] == "printed_measure_exists", out
    assert not list((tmp_path / "data").rglob("*.png"))


def test_a_bank_says_its_perimeter_of_a_figure_of_a_picture_too(world, tmp_path, monkeypatch):
    env, pdf = world
    monkeypatch.setattr(cli, "kind_in", lambda company: SimpleNamespace(kind="bank", candidate=None))
    command = minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE))
    status, out = run(env, *command)
    assert (status, out["error"]) == (1, "printed_measure_no_qualifier"), out
    status, out = run(env, *command, "--perimeter", "group")
    assert status == 0, out
    assert out["qualifiers"] == {"perimeter": "group"} and out["image"]["typed"] == "986"


@pytest.mark.parametrize("what, code", [("answer", "image_return_changed"),
                                        ("picture", "image_picture_changed"),
                                        ("empty", "image_picture_changed"),
                                        ("marks", "image_return_changed"),
                                        ("made_up", "image_return_not_a_folder")])
def test_only_what_the_engine_saved_is_recorded(world, tmp_path, what, code):
    env, pdf = world
    folders = readers(tmp_path, env, pdf, 3, BALANCE)
    one = Path(folders[0])
    if what == "answer":
        saved = one / "returned.json"
        saved.write_text(saved.read_text(encoding="utf-8").replace("11,392", "11,391"), encoding="utf-8")
    elif what in ("picture", "empty"):
        with (one / "table.png").open("ab" if what == "picture" else "wb") as handle:
            handle.write(b"x" if what == "picture" else b"")
    elif what == "marks":
        shutil.rmtree(Path(env["VALOR_DATA_DIR"]) / "images" / "tries")
    else:
        made = tmp_path / "read-made-up"
        shutil.copytree(one, made)
        folders[0] = str(made)
    status, out = run(env, *minority(pdf, folders))
    assert (status, out["error"]) == (1, code), out


@pytest.mark.parametrize("extra", [["--absent"], ["--negative"], ["--part", "986@3"], ["--at-most", "1"],
                                   ["--effect", "raises"], ["--unquantified", "a@3"],
                                   ["--group-quote", "the group"], ["--group-page", "3"]])
def test_what_only_the_text_gives_does_not_go_with_readings(world, tmp_path, extra):
    env, pdf = world
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE)), *extra)
    assert (status, out["error"]) == (1, "usage"), out


def test_what_only_a_picture_takes_does_not_go_with_a_quotation(world):
    env, pdf = world
    status, out = run(env, "printed-measure", "MRL", "--measure", "net_initial_yield", "--fiscal-year",
                      "2025", "--value", "3.75", "--pdf", str(pdf), "--page", "1", "--quote", DEFINITION,
                      "--cell", "a|b", "--reason", "r")
    assert (status, out["error"]) == (1, "usage"), out


@pytest.mark.parametrize("table, cell", [
    (Table(YIELDS.title, YIELDS.columns, (*YIELDS.rows[:2], ("Topped-up net initial yield",
                                                            ("3.75%", "3.28%")))),
     "Topped-up net initial yield|2025"),
    (Table(YIELDS.title, YIELDS.columns, (*YIELDS.rows[:2], ("Topped up", ("", "")),
                                          ("Net initial yield", ("3.75%", "3.28%")))),
     "Net initial yield|2025"),
])
def test_a_topped_up_yield_under_a_heading_or_a_hyphen_is_refused(world, tmp_path, table, cell):
    env, _ = world
    pdf = image_pdf(tmp_path / "t.pdf", [PAGES[0], Sheet(lines=("Our yields",), table=table)])
    status, out = run(env, *niy(pdf, readers(tmp_path, env, pdf, 2, table), cell=cell))
    assert (status, out["error"]) == (1, "image_row_refused"), out


def test_a_sum_that_leaves_out_a_part_of_the_table_records_nothing(world, tmp_path):
    env, pdf = world
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE),
                                     check="Group as reported 2025; "
                                     "Non controlling interest = Combined 2025"))
    assert (status, out["error"]) == (1, "image_check_invalid"), out


def test_other_words_of_the_heading_that_one_reader_has_are_recorded_and_shown(world, tmp_path):
    env, pdf = world
    other = {**BALANCE.reading(), "title": "Proportionate balance sheet by scope, December 2025"}
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE, two=other)))
    assert status == 0 and out["image"]["heading_differs"] == ["proportionate"], out


def test_the_label_of_a_row_of_a_table_defines_no_figure_of_a_picture(world, tmp_path):
    """As of a figure of the text (``printed._check_not_a_row``)."""
    env, _ = world
    label = "Annualised net rents over the gross property"
    pdf = image_pdf(tmp_path / "rows.pdf", [Sheet(lines=(f"{label} 4,100 3,900", FILLER)), *PAGES[1:]])
    argv = niy(pdf, readers(tmp_path, env, pdf, 2, YIELDS))
    argv[argv.index("--definition") + 1] = label
    status, out = run(env, *argv)
    assert (status, out["error"]) == (1, "printed_measure_definition_not_text"), out
    assert not list((Path(env["VALOR_DATA_DIR"]) / "images").glob("*.png"))  # nothing was left behind


def marked(env, pdf, mark):
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    docmarks.add_mark(store, hashlib.sha256(Path(pdf).read_bytes()).hexdigest(), mark)
    store.close()


def test_a_figure_of_a_picture_says_the_marks_of_its_document(world, tmp_path):
    env, pdf = world
    marked(env, pdf, docmarks.REPLACED)
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE)))
    assert status == 0, out
    assert out["marks"] == ["replaced"]


def test_a_group_figure_of_a_picture_in_the_parents_document_is_refused(world, tmp_path, monkeypatch):
    env, pdf = world
    monkeypatch.setattr(cli, "kind_in", lambda company: SimpleNamespace(kind="bank", candidate=None))
    marked(env, pdf, docmarks.PARENT_ONLY)
    command = minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE))
    status, out = run(env, *command, "--perimeter", "group")
    assert (status, out["error"]) == (1, "printed_measure_no_group_passage"), out
@pytest.mark.parametrize("altered", [b"another picture", b""])
def test_a_stored_picture_that_was_altered_is_written_again(world, tmp_path, altered):
    env, pdf = world
    folders = readers(tmp_path, env, pdf, 3, BALANCE)
    status, out = run(env, *minority(pdf, folders))
    assert status == 0, out
    stored = Path(out["image"]["path"])
    stored.write_bytes(altered)
    assert run(env, "printed-measure", "MRL", "remove", str(out["id"]))[0] == 0
    status, again = run(env, *minority(pdf, folders))
    assert status == 0, again
    assert hashlib.sha256(stored.read_bytes()).hexdigest() == again["image"]["png_sha256"]
