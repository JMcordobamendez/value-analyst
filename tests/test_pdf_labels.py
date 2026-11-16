from datetime import date

import pytest

from valor.chart import load_chart
from valor.overrides import Override
from valor.pdf.labels import LabelError, LabelTable, Mapped, normalise

D = date(2023, 12, 31)


def lookup(table, label, *, language="en", company="c:1", period=D, overrides=()):
    return table.lookup(label, language=language, company_id=company, period_end=period,
                        overrides=overrides)


def override(oid=7, key="Net profit", line="net_profit", sign=1, removed_at=None,
             start=date(2022, 1, 1), end=date(2023, 12, 31), company="c:1", kind="label"):
    return Override(oid, company, kind, key, line, start, end, "why", "2026-11-16T00:00:00",
                    sign=sign, removed_at=removed_at)


TEXT = '''
version = "t"
[[label]]
label = "Total sales"
language = "en"
line = "revenue"
sign = 1
[[label]]
label = "Total sales"
language = "en"
line = "net_profit"
sign = -1
company = "c:2"
[[label]]
label = "Total sales"
language = "en"
line = "gross_profit"
sign = 1
company = "c:1"
'''


@pytest.fixture(scope="module")
def chart():
    return load_chart()


@pytest.fixture(scope="module")
def table(chart):
    return LabelTable.load(chart)


def test_a_generic_label_maps_in_its_language(table):
    assert lookup(table, "Revenue") == Mapped("revenue", 1, "generic", None)
    assert lookup(table, "Ingresos de explotación", language="es").line == "revenue"


def test_the_same_text_in_another_language_does_not_map(table):
    assert lookup(table, "Ingresos de explotación", language="en") is None
    assert lookup(table, "Revenue", language="es") is None


def test_labels_are_compared_normalised(table):
    assert lookup(table, "  REVENUE  ").line == "revenue"
    assert lookup(table, "Net  profit:").line == lookup(table, "net profit").line
    assert normalise("Net profit.") == "net profit" == normalise("NET  PROFIT :")


def test_a_company_entry_outranks_a_generic_one(chart):
    t = LabelTable.load(chart, text=TEXT)
    assert lookup(t, "Total sales") == Mapped("gross_profit", 1, "company", None)
    assert lookup(t, "Total sales", company="c:3") == Mapped("revenue", 1, "generic", None)


def test_an_entry_of_another_company_with_the_same_label_does_not_apply(chart):
    t = LabelTable.load(chart, text=TEXT)
    assert lookup(t, "Total sales", company="c:2") == Mapped("net_profit", -1, "company", None)
    assert lookup(t, "Total sales", company="c:1").line == "gross_profit"


def test_an_active_override_outranks_both_and_carries_its_id(chart):
    t = LabelTable.load(chart, text=TEXT)
    got = lookup(t, "total  sales:", overrides=[override(key="Total sales", line="ebit", sign=-1)])
    assert got == Mapped("ebit", -1, "override", 7)


def test_a_removed_override_no_longer_maps(chart):
    t = LabelTable.load(chart, text=TEXT)
    gone = override(key="Total sales", line="ebit", removed_at="2026-11-16T00:00:00")
    assert lookup(t, "Total sales", overrides=[gone]).source == "company"


def test_an_override_only_covers_its_periods(chart):
    t = LabelTable.load(chart, text=TEXT)
    o = override(key="Total sales", line="ebit")
    assert lookup(t, "Total sales", period=date(2021, 12, 31), overrides=[o]).source == "company"
    assert lookup(t, "Total sales", period=date(2022, 1, 1), overrides=[o]).source == "override"


def test_a_concept_override_is_not_a_label_override(chart):
    t = LabelTable.load(chart, text=TEXT)
    o = override(key="Total sales", line="ebit", kind="concept")
    assert lookup(t, "Total sales", overrides=[o]).source == "company"


def test_an_unknown_label_is_none(table):
    assert lookup(table, "Something nobody prints") is None


def test_two_entries_for_one_label_and_two_lines_are_a_load_error(chart):
    twice = TEXT.replace('company = "c:2"', '').replace('"net_profit"', '"ebit"')
    twice = twice.replace('company = "c:1"', "")
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=twice)
    assert err.value.code == "label_table_duplicate"


def test_an_entry_naming_a_line_outside_the_chart_is_a_load_error(chart):
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=TEXT.replace('"revenue"', '"nonsense"'))
    assert err.value.code == "label_table_line"


def test_every_line_the_table_names_is_in_the_chart(table, chart):
    assert table.version == "2026.1"
    assert {e.line for e in table.entries} <= set(chart.ids())
    assert len(table.entries) > 40


def test_the_sign_of_an_entry_is_one_or_minus_one(table, chart):
    assert {e.sign for e in table.entries} <= {1, -1}
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=TEXT.replace("sign = -1", "sign = 2"))
    assert err.value.code == "label_table_sign"
