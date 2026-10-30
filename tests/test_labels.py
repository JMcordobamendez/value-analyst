"""The report is in Spanish: every line of the chart has its Spanish label, and the PDF prints the
legend of the marks in Spanish. ``valor accounts`` keeps the English ones."""

import tomllib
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
