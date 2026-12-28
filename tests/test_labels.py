"""The report is in Spanish: every line of the chart has its Spanish label, and the PDF prints the
legend of the marks in Spanish. ``valor accounts`` keeps the English ones."""

import tomllib
from decimal import Decimal
from importlib import resources

from valor.chart import load_chart
from valor.marks import LEGEND, LEGEND_ES
from valor.report import accounts_tables, in_spanish, label_es, labels_es


def test_every_line_of_the_chart_has_a_spanish_label_and_nothing_else_does():
    assert set(labels_es()) == set(load_chart().ids())
    assert all(text.strip() == text and text for text in labels_es().values())


def test_the_spanish_labels_are_distinct_and_carry_no_digits():
    texts = list(labels_es().values())
    assert len(set(texts)) == len(texts)  # two lines printed alike would be read as one
    assert not [t for t in texts if any(c.isdigit() for c in t)]  # a digit in a label is a number


def test_the_labels_file_is_versioned():
    data = tomllib.loads(resources.files("valor.data").joinpath("labels_es.toml").read_text(encoding="utf-8"))
    assert data["version"] and set(data) == {"version", "labels"}


def test_the_accounts_in_spanish_print_the_spanish_label_and_keep_everything_else():
    accounts = {"currency": "USD", "fiscal_years": [2023], "lines": [
        {"line_item": "revenue", "label": "Revenue", "statement": "is", "unit": "currency",
         "values": {"2023": {"value": "1000000", "mark": "✓", "status": "official"}}}]}
    spanish = in_spanish(accounts)
    assert spanish["lines"][0] == {**accounts["lines"][0], "label": "Ingresos"}
    assert accounts["lines"][0]["label"] == "Revenue"  # a copy: the answer of `accounts` is not touched
    table = accounts_tables(spanish)["accounts_is"]
    assert "| Ingresos | 1,0 ✓ |" in table and "Revenue" not in table


def test_a_line_the_table_does_not_know_keeps_its_label():
    assert label_es("no_such_line", "Hecha a mano") == "Hecha a mano"
    assert label_es("cfo", "Cash from operations") == "Flujo de caja de explotación"


def test_the_report_of_apple_prints_its_lines_in_spanish(aapl_world):
    tables = aapl_world.run["tables"]
    assert "| Ingresos |" in tables["accounts_is"] and "| Revenue |" not in tables["accounts_is"]
    assert "| Total activo |" in tables["accounts_bs"]


def test_the_spanish_legend_has_the_marks_of_the_english_one_in_the_same_order():
    assert list(LEGEND_ES) == list(LEGEND)
    assert all(LEGEND_ES[k] and LEGEND_ES[k] != LEGEND[k] for k in LEGEND)


def test_the_labels_that_are_easy_to_confuse_say_what_their_line_is():
    """Gross/net, operating/net, attributable/total and short/long are the pairs a translation swaps."""
    labels = labels_es()
    assert {k: labels[k] for k in (
        "gross_profit", "ebit", "pretax_profit", "net_profit", "net_profit_attrib", "equity_attrib",
        "total_equity", "st_debt", "lt_debt", "other_investing", "associates_share", "cash_cf")} == {
        "gross_profit": "Beneficio bruto", "ebit": "EBIT (resultado de explotación)",
        "pretax_profit": "Beneficio antes de impuestos", "net_profit": "Beneficio neto consolidado",
        "net_profit_attrib": "Beneficio neto atribuido",
        "equity_attrib": "Patrimonio atribuido a la dominante", "total_equity": "Patrimonio neto total",
        "st_debt": "Deuda financiera a corto plazo", "lt_debt": "Deuda financiera a largo plazo",
        "other_investing": "Otros flujos de inversión",
        "associates_share": "Participación en el resultado de asociadas",
        "cash_cf": "Efectivo al cierre (estado de flujos)"}


def test_the_spanish_legend_explains_every_mark_the_engine_prints():
    from valor.marks import MARKET, NO_VALUE, legend, mark_of, split_mark
    from valor.model import Flag, Status

    flags = [Flag.ESTIMATE, Flag.JUDGEMENT, Flag.IMAGE, Flag.RESTATED, "gate_unchecked", "basis_unknown",
             Flag.NOT_IN_LATEST_PRESENTATION, Flag.BASIS_BREAK, Flag.CARVE_OUT]
    printed = {mark_of(Decimal(1), status, [*extra, flag])
               for status in (Status.OFFICIAL, Status.OFFICIAL_INCONSISTENT, Status.PDF_CHECKED,
                              Status.PDF_CHECKED_PARTIAL, Status.PDF_SINGLE)
               for extra in ([], [MARKET]) for flag in flags} | {NO_VALUE}
    symbols = {part for m in printed for part in split_mark(m)}
    symbols = {"Q" if s == "Q!" else s for s in symbols} | ({"✓!"} if "Q!" in symbols else set())
    assert symbols <= set(LEGEND_ES) and symbols == set(LEGEND_ES)
    assert legend(printed).count(" · ") + 1 == len(LEGEND)
    assert LEGEND_ES["R"] == "reexpresada por un informe posterior"
    assert LEGEND_ES["N"].startswith("no vuelta a informar") and "otra línea" in LEGEND_ES["N"]
    assert LEGEND_ES["M"].startswith("media a caballo de un cambio de base contable")


def test_legend_and_legend_es_keep_the_same_keys_in_the_same_order_with_the_new_marks():
    assert list(LEGEND_ES) == list(LEGEND) == [
        "✓", "✓!", "Q", "P", "P½", "P¹", "E", "J", "I", "R", "G", "S", "N", "M", "C", "—"]
    for key in ("P", "P½", "P¹", "C"):
        assert LEGEND[key] and LEGEND_ES[key] and LEGEND_ES[key] != LEGEND[key]
