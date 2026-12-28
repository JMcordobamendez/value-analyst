"""What a cell read in a picture must be called (spec, printed images §4). The arithmetic proves that the
cell exists and that the sums hold, never that it is the figure of the measure: the words of its row and
column do. The tables are those of the acceptance on a real report, with every figure made up."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from image_support import DEFINITION, Sheet, Table, image_pdf
from test_image_measure import PAGES, readers, run, world  # noqa: F401  (fixture)
from test_printed import LEI

from valor import printed
from valor.cli import build_context
from valor.config import load_config
from valor.imagemeasure import asked, judge, recheck
from valor.imageread import parse_reading
from valor.imagetable import ImageError
from valor.printed import MeasureDef, catalogue

# the rows of the yield table that are another figure, each with its own true ratio over 10,000
OTHERS = {"Net Initial Yield 100% Occupancy": "418", "Net Initial Yield Total Reversion (1)": "426",
          "Gross Initial Yield Total Reversion (1)": "467", "Gross Initial Yield 100% Occupancy": "459"}
YIELDS = Table(
    "EPRA Net Initial Yield and 'topped-up' NIY", ("2025", "2024"),
    (("Grossed up property", ("10,000", "9,000")), ("Annualised net rents", ("377", "330")),
     ("Net initial yield", ("3.77%", "3.67%")),
     *((f"Rents of {name}", (rents, "300")) for name, rents in OTHERS.items()),
     *((name, (f"{Decimal(rents) / 100}%", "3.33%")) for name, rents in OTHERS.items())))
SUM = "Group as reported 2025; Share of material associates; Non controlling interest = Combined 2025"
SCOPES = ("Group as reported 2025", "Share of joint venture", "Share of material associates",
          "Non controlling interest", "Combined 2025")
BALANCE = Table(
    "Balance sheet by scope, December 2025", SCOPES,
    (("Investment properties at fair value", ("11,392", "-", "387", "(986)", "10,793")),
     ("Total Property Value (b)", ("11,392", "-", "387", "(986)", "10,793")),
     ("Cash and cash equivalents", ("150", "-", "12", "(8)", "154"))), unit_text="In million euros")


def gate(measure, table, cell, typed, checks, anchor=None, definition=None):
    """The one gate a record passes and is checked against again, on two readings that agree."""
    reading = parse_reading(table.reading())
    money = anchor is not None
    want = asked(cell, checks if money else [], [], [] if money else checks, anchor)
    return judge(definition or catalogue()[measure], reading, reading, want, typed=Decimal(typed),
                 scale=10**6 if money else 1, fiscal_year=2025, close=date(2025, 12, 31),
                 tagged=lambda line, year: Decimal(150_000_000 if year == 2025 else 542_000_000))


def yields(row, typed, table=YIELDS, rents="Annualised net rents"):
    return gate("net_initial_yield", table, f"{row}|2025", typed, [f"{rents} / Grossed up property"])


def minority(column, typed, table=BALANCE, row="Investment properties at fair value", definition=None,
             anchor="Cash and cash equivalents|Group as reported 2025=cash"):
    return gate("minority_property", table, f"{row}|{column}", typed, [SUM], anchor, definition)


def refused(call) -> str:
    with pytest.raises(ImageError) as failed:
        call()
    assert failed.value.code == "image_row_refused", failed.value
    return str(failed.value)


def test_the_two_figures_of_the_measures_enter():
    assert yields("Net initial yield", "3.77").value == Decimal("3.77")
    assert minority("Non controlling interest", "986").value == Decimal(986)


@pytest.mark.parametrize("row", OTHERS)
def test_another_yield_with_its_own_true_ratio_is_refused(row):
    typed = str(Decimal(OTHERS[row]) / 100)
    refused(lambda: yields(row, typed, rents=f"Rents of {row}"))


@pytest.mark.parametrize("column, typed", [
    ("Group as reported 2025", "11392"), ("Share of material associates", "387"), ("Combined 2025", "10793")])
def test_another_column_of_the_row_is_not_the_minorities(column, typed):
    said = refused(lambda: minority(column, typed))
    assert "non controlling" in said and "investment propert" not in said  # the words that are missing
    assert "another cell is not tried" in said


def test_a_row_that_is_not_investment_property_is_refused():
    said = refused(lambda: minority("Non controlling interest", "986", row="Total Property Value (b)"))
    assert "investment property" in said and "non controlling" not in said


@pytest.mark.parametrize("column", ["Group excluding non-controlling interest",
                                    "Net of minority interests"])
def test_a_column_without_the_minorities_is_not_theirs(column):
    columns = (*SCOPES[:3], column, SCOPES[4])
    table = Table(BALANCE.title, columns, BALANCE.rows, unit_text=BALANCE.unit_text)
    total = SUM.replace("Non controlling interest", column)
    refused(lambda: gate("minority_property", table, f"Investment properties at fair value|{column}", "986",
                         [total], "Cash and cash equivalents|Group as reported 2025=cash"))


@pytest.mark.parametrize("row", [
    "Change in fair value of investment properties", "Investment properties under construction",
    "Investment properties under development", "Investment properties held for sale",
    "Deferred tax on investment properties", "Disposals of investment properties",
    "Rental income from investment properties", "Revaluation of investment properties",
    "Inversiones inmobiliarias en curso", "Altas de inversiones inmobiliarias"])
def test_another_figure_of_the_minorities_property_is_refused(row):
    table = Table(BALANCE.title, SCOPES, ((row, BALANCE.rows[0][1]), BALANCE.rows[2]),
                  unit_text=BALANCE.unit_text)
    refused(lambda: minority("Non controlling interest", "986", table, row=row))


@pytest.mark.parametrize("row", [
    "Rentabilidad inicial neta", "EPRA NIY", "Taux de rendement initial net EPRA", "Nettoanfangsrendite",
    "Net-initial-yield (1)", "Rentabilidad neta inicial EPRA"])
def test_the_names_the_plain_yield_is_printed_with(row):
    assert yields(row, "3.77", renamed(row)).value == Decimal("3.77")


def renamed(row, title=YIELDS.title, unit="", over=()):
    """The yields table with its plain row renamed, and ``over`` (heading rows) right above it."""
    rows = list(YIELDS.rows[:2])
    rows += [(label, cells) for label, cells in over]
    rows.append((row, ("3.77%", "3.67%")))
    return Table(title, YIELDS.columns, tuple(rows), unit_text=unit)


@pytest.mark.parametrize("row", [
    "Net initial yield potential", "Net initial yield at ERV", "Equivalent net initial yield",
    "Net initial yield, fully let", "Net initial yield at market rent", "Rentabilidad inicial neta bruta",
    "Rentabilidad inicial neta ajustada", "Rendement initial net à la réversion", "NIY 100 %",
    "Rentabilidad inicial neta potencial"])
def test_a_yield_on_another_basis_is_refused(row):
    refused(lambda: yields(row, "3.77", renamed(row)))


BLANK, PERCENT = ("", ""), ("%", "%")


@pytest.mark.parametrize("over", [
    [("Total reversion", BLANK)],
    [("Gross yields", BLANK)],
    [("At 100% occupancy", PERCENT)],  # a heading whose cells hold the unit
    [("Total reversion", BLANK), ("December 2025", BLANK)],  # over the heading that dates the block
    [("Total reversion", BLANK), ("Offices", ("4.10%", "4.00%"))],  # rows of the block in between
], ids=["reversion", "gross", "unit cells", "over the date", "over other rows"])
def test_a_heading_over_the_block_makes_a_good_row_another_figure(over):
    refused(lambda: yields("Net initial yield", "3.77", renamed("Net initial yield", over=over)))


@pytest.mark.parametrize("title, unit", [
    ("Yields at 100% occupancy", ""), ("Total reversion yields", ""), ("EPRA yields", "At market rent"),
    ("Topped-up net initial yield", ""), ("EPRA 'topped-up' NIY", ""), ("Gross initial yield", ""),
    ("Net initial yield, topped-up", ""), ("Change in net initial yield", "")])
def test_the_title_of_the_table_makes_a_good_row_another_figure(title, unit):
    refused(lambda: yields("Net initial yield", "3.77", renamed("Net initial yield", title, unit)))


@pytest.mark.parametrize("title", [
    "EPRA Net Initial Yield and 'topped-up' NIY", "Gross and net initial yield", "EPRA yields",
    "EPRA NIY and EPRA topped-up NIY", "Rentabilidad inicial neta y bruta", "EPRA NIY & topped-up",
    "EPRA Net Initial Yield (NIY) and 'topped-up' NIY", "NIY / topped-up NIY"])
def test_a_title_that_lists_the_plain_yield_beside_the_others_takes_nothing_away(title):
    assert yields("Net initial yield", "3.77", renamed("Net initial yield", title)).value == Decimal("3.77")


def test_a_word_is_a_whole_word():
    row = "Net initial yield on grossed up value"  # «gross» is another word
    assert yields(row, "3.77", renamed(row)).value == Decimal("3.77")


def test_a_measure_read_in_a_picture_says_what_its_cell_must_carry():
    plain = dict(id="x", label_es="x", unit="fraction", group="value", needs_definition=False, effect=False,
                 read_by="x")
    MeasureDef(**plain)
    for needs in ((), [[]]):
        with pytest.raises(ValueError, match="image_needs"):
            MeasureDef(**plain, image=True, image_needs=needs)
    assert all(m.image_needs for m in catalogue().values() if m.image)


def combined(pdf, folders):
    """The command that asks for the combined column as the property of the minorities."""
    return ["printed-measure", "MRL", "--measure", "minority_property", "--fiscal-year", "2025", "--value",
            "10793", "--scale", "millions", "--pdf", str(pdf), "--page", "3", "--readings", *folders,
            "--cell", "Investment properties at fair value|Combined 2025", "--sum-row", SUM, "--anchor",
            "Cash and cash equivalents|Group as reported 2025=cash", "--reason", "r"]


def test_the_command_refuses_a_column_that_is_not_the_minorities(world, tmp_path):  # noqa: F811
    env, _ = world
    pdf = image_pdf(tmp_path / "scopes.pdf", [PAGES[0], Sheet(lines=(DEFINITION,)), Sheet(table=BALANCE)])
    status, out = run(env, *combined(pdf, readers(tmp_path, env, pdf, 3, BALANCE)))
    assert (status, out["error"]) == (1, "image_row_refused"), out


def test_a_record_made_before_the_rule_is_judged_by_it(world, tmp_path, monkeypatch):  # noqa: F811
    env, _ = world
    pdf = image_pdf(tmp_path / "scopes.pdf", [PAGES[0], Sheet(lines=(DEFINITION,)), Sheet(table=BALANCE)])
    loose = dict(catalogue())
    loose["minority_property"] = replace(loose["minority_property"], image_needs=(("investment",),))
    with monkeypatch.context() as patched:
        patched.setattr(printed, "catalogue", lambda: loose)
        status, out = run(env, *combined(pdf, readers(tmp_path, env, pdf, 3, BALANCE)))
        assert status == 0, out
    ctx = build_context(load_config(env))
    try:
        entry = printed.printed_measures_for(ctx.store, LEI)[0].as_entry()
    finally:
        ctx.store.close()
    assert [code for code, _ in recheck(entry)] == ["image_row_refused"]


# the two blocks of one table, as both readers wrote it: «Exclude:» heads the debt and says nothing below
BLOCKS = [
    ("Include:", ("", "", "", "", "")),
    ("Borrowings from Financial Institutions", ("300", "-", "163", "-", "463")),
    ("Commercial paper", ("-", "-", "-", "-", "-")),
    ("Hybrids", ("-", "-", "-", "-", "-")),
    ("Bond Loans", ("4,823", "-", "-", "-", "4,823")),
    ("Foreign Currency Derivatives", ("-", "-", "-", "-", "-")),
    ("Net Payables", ("180", "-", "0", "(16)", "164")),
    ("Owner-occupied property (debt)", ("-", "-", "-", "-", "-")),
    ("Current accounts (Equity characteristic)", ("-", "-", "-", "-", "-")),
    ("Exclude:", ("-", "-", "-", "-", "-")),
    ("Cash and cash equivalents", ("150", "-", "11", "(23)", "138")),
    ("Net Debt (a)", ("5,152", "-", "152", "8", "5,312")),
    ("Include:", ("", "", "", "", "")),
    ("Owner-occupied property", ("89", "-", "-", "-", "89")),
    ("Investment properties at fair value", ("11,392", "-", "387", "(986)", "10,793")),
    ("Properties held for sale", ("458", "-", "-", "-", "458")),
    ("Properties under development", ("-", "-", "-", "-", "-")),
    ("Intangibles", ("6", "-", "-", "-", "6")),
    ("Net Receivables", ("-", "-", "-", "-", "-")),
    ("Financial assets", ("-", "-", "-", "-", "-")),
    ("Total Property Value (b)", ("11,945", "-", "387", "(986)", "11,345")),
    ("LTV (a/b)", ("43.1%", "", "", "", "46.8%")),
    ("Proforma LTV (a/b) 1", ("41.7%", "", "", "", "45.4%")),
    ("LTV Droits Inclus (DI)", ("40.8%", "", "", "", "44.2%")),
    ("Proforma LTV Droits Inclus (DI) 1", ("39.5%", "", "", "", "42.8%")),
]


def two_blocks(rows=BLOCKS):
    return Table("December 2025", SCOPES, tuple(rows), unit_text="In million euros")


@pytest.mark.parametrize("second", [("", "", "", "", ""), ("-", "-", "-", "-", "-")], ids=["empty", "dashes"])
def test_the_heading_of_another_block_says_nothing_of_a_row(second):
    rows = [*BLOCKS[:12], ("Include:", second), *BLOCKS[13:]]
    assert minority("Non controlling interest", "986", two_blocks(rows)).value == Decimal(986)


@pytest.mark.parametrize("row, column, typed", [
    ("Investment properties at fair value", "Group as reported 2025", "11392"),
    ("Investment properties at fair value", "Share of material associates", "387"),
    ("Investment properties at fair value", "Combined 2025", "10793"),
    ("Cash and cash equivalents", "Non controlling interest", "23"),
    ("Total Property Value (b)", "Non controlling interest", "986")])
def test_the_other_cells_of_the_two_blocks_stay_out(row, column, typed):
    refused(lambda: minority(column, typed, two_blocks(), row=row))


@pytest.mark.parametrize("over", [
    [("Exclude:", ("-", "-", "-", "-", "-"))],
    [("Exclude:", ("", "", "", "", "")), ("Property", ("", "", "", "", ""))],  # one under another
    [("Exclude:", ("", "", "", "", "")), ("Other property", ("89", "-", "-", "-", "89"))],
    # a row of dashes is no new block: what heads it still heads the rows below
    [("Exclude:", ("", "", "", "", "")), ("Land", ("89", "-", "-", "-", "89")),
     ("Hybrids", ("-", "-", "-", "-", "-")), ("Offices", ("6", "-", "-", "-", "6"))],
], ids=["nearest", "stacked", "over a row", "past a row of dashes"])
def test_the_heading_of_its_own_block_still_counts(over):
    rows = [*BLOCKS[:12], *over, *BLOCKS[14:]]
    said = refused(lambda: minority("Non controlling interest", "986", two_blocks(rows)))
    assert "'Exclude:'" in said
