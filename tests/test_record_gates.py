"""Three gates on a record: the passage that says a parent's document speaks of the group, a figure copied at
another scale than the tag, and the name of the equity a ratio could not be taken over."""

from __future__ import annotations

from decimal import Decimal

import pytest
from bank_support import bank_grid, lines, record, records
from insurer_support import grid as insurer_grid
from insurer_support import record as insurer_record
from insurer_support import records as insurer_records
from metric_support import C
from test_bank_marks import add, pdf, store  # noqa: F401 - the fixtures of a parent's document

from valor import banktags, docmarks, printed, reasons
from valor.metrics import bank, blocks, insurer

D = Decimal
WEATHER = "The accounts of the year were drawn up by the board and audited"


@pytest.mark.parametrize("quote", [
    "Cifras del Grupo a 31 de diciembre", "Cuentas anuales consolidadas", "Dividendo consolidado",
    "Figures of the Group", "Consolidated statement of cash flows", "Résultats du groupe",
    "Comptes consolidés", "Exercice consolidé", "Konzern-Kapitalflussrechnung", "Konzernabschluss",
    "Bilancio consolidato", "Dividendi del Gruppo", "Los grupos consolidados"])
def test_a_passage_that_says_it_is_the_groups(quote):
    assert printed.says_group(quote)


@pytest.mark.parametrize("quote", [
    "It rained all week in Bilbao", WEATHER, "La agrupación de interés económico",
    "Cuentas no consolidadas", "Balance no consolidado del grupo", "Non-consolidated figures of the group",
    "The unconsolidated accounts of the group", "Comptes non consolidés", "Bilancio non consolidato",
    "Cuentas individuales de las sociedades del grupo", "Comptes individuels du groupe",
    "Individual accounts of the Group"])
def test_a_passage_that_does_not_say_so_or_denies_it(quote):
    assert not printed.says_group(quote)


@pytest.mark.parametrize("quote", [
    "Cuentas de la sociedad dominante, no del grupo", "Cifras de la matriz y no del grupo",
    "Estas cifras no son las del grupo", "Cuentas de todas las sociedades excepto las del grupo",
    "Balance de la matriz, salvo el grupo", "Resultado excluido el grupo consolidado",
    "Dividendo de la matriz en lugar del grupo", "Cifras que no incluyen al grupo",
    "Accounts of the parent company and not of the group", "Figures that are not those of the group",
    "Accounts of the company rather than the group", "Dividends of the parent, excluding the group",
    "Balance sheet of the parent instead of the consolidated group", "Neither the figures of the group nor",
    "The directors of the group met four times in the year", "El consejo del grupo se reunió cuatro veces",
    "Sociedades dependientes", "The subsidiaries of the company"])
def test_a_denial_or_a_passage_of_no_figures_is_no_proof(quote):
    assert not printed.says_group(quote)


@pytest.mark.parametrize("quote", [
    "Cifras del grupo, no auditadas", "Non-recurring results of the group",
    "Not only the parent: figures of the whole group", "El dividendo del grupo no varía"])
def test_a_no_that_denies_something_else_stays(quote):
    assert printed.says_group(quote)


def test_a_passage_about_something_else_proves_nothing_of_a_parents_document(store, pdf):  # noqa: F811
    docmarks.add_mark(store, printed.sha256_file(pdf), docmarks.PARENT_ONLY)
    with pytest.raises(printed.PrintedMeasureError) as caught:
        add(store, pdf, group_quote=WEATHER, group_page=1)
    assert caught.value.code == "printed_measure_no_group_passage"
    assert printed.printed_measures_for(store, "lei:959800TEST0000000000") == []


# ---- the scale ----------------------------------------------------------------------------------------

def _bank(thousands, *, paid=500_000):
    entries = [e for e in records() if (e["measure"], e["fiscal_year"]) != ("dividends_paid", 2025)]
    entries.append(record("dividends_paid", 2025, thousands=thousands))
    return bank_grid(entries=entries, chart_lines=lines(dividends_paid=[C(None), C(None), D(-paid) * 1000]))


@pytest.mark.parametrize("thousands", [500_000_000, 500, 500_000_000_000, D("0.5"), 560_000_000,
                                       430_000_000])
def test_a_dividend_at_another_scale_than_the_tag_is_no_figure(thousands):
    got = bank.SERIES["payout"](_bank(thousands), 2025)
    assert got.value is None and "record_off_scale:dividends_paid" in got.reason, got


@pytest.mark.parametrize("thousands", [500_000, 650_000, 5_000_000, 50_000_000])
def test_another_difference_from_the_tag_stays_as_it_was(thousands):
    got = bank.SERIES["payout"](_bank(thousands), 2025)
    assert "record_off_scale" not in (got.reason or ""), got
    assert got.value is not None


def test_the_record_of_a_year_with_no_tag_has_nothing_to_compare_with():
    assert bank.SERIES["payout"](_bank(500_000_000, paid=0), 2025).value is not None


def test_the_check_of_the_record_says_the_scale():
    g = _bank(500_000_000)
    assert "record_off_scale:dividends_paid" in printed.cross_checks(g.recorded("dividends_paid", 2025), g)


def test_a_figure_that_stands_in_for_a_tag_of_a_bank():
    g = bank_grid(raw={"2025": {banktags.TAGS["gross_income"][0]: "1000"}})
    entry = record("gross_income", 2025, thousands=1000)
    assert "record_off_scale:gross_income" == printed.off_scale_of(g, entry)


def test_an_insurers_dividend_and_shares_against_their_tags():
    paid = [None, None, None, -45]
    held = [None, None, None, 101]
    for measure, value, series, extra in (
            ("dividends_paid", 45_000, "insurer_payout", {"dividends_paid": paid}),
            ("shares_outstanding", 101_000, "book_per_share", {"shares_diluted": held})):
        extra = {name: [C(None) if v is None else D(v) for v in values] for name, values in extra.items()}
        entries = insurer_records(extra=[insurer_record(measure, 2025, value)])
        got = insurer.SERIES[series](insurer_grid(entries=entries, lines=extra), 2025)
        assert got.value is None and f"record_off_scale:{measure}" in got.reason, got


def test_a_line_of_the_insurance_account_at_another_scale_than_its_tag():
    entries = insurer_records(extra=[insurer_record("reinsurance_result", 2025, -20_000)])
    got = insurer.figure(insurer_grid(entries=entries), "reinsurance_result", 2025)
    assert got.value is None and got.reason == "record_off_scale:reinsurance_result", got


def test_the_reason_is_said_in_spanish():
    text = reasons.cell_text("record_off_scale:dividends_paid")[0]
    assert "factor de escala" in text and reasons.explain("record_off_scale:dividends_paid")


# ---- the name of the equity ---------------------------------------------------------------------------

def test_a_book_under_zero_is_named_and_not_called_the_whole_equity():
    # the hybrid capital is over the owners' equity: the book is negative, the total equity is not
    entries = insurer_records(extra=[insurer_record("hybrid_capital", y, 600) for y in (2024, 2025)])
    got = insurer.SERIES["insurer_roe"](insurer_grid(entries=entries), 2025)
    assert got.value is None
    said = reasons.cell_text(got.reason)[0]
    assert said == "no significativa: «Patrimonio sin el capital híbrido» es cero o negativo"


def test_one_tag_at_the_same_scale_is_enough_and_a_zero_says_nothing():
    assert not blocks.off_scale(D(1000), [D(1000), D(1)])
    assert not blocks.off_scale(D(0), [D(5)]) and not blocks.off_scale(D(5), [D(0)])
    assert blocks.off_scale(D(1000), [D(0), D(1)])
