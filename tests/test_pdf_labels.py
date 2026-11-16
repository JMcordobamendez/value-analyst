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
    assert lookup(table, "Total  assets:").line == lookup(table, "total assets").line == "total_assets"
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


RANGED = '''
version = "t"
[[label]]
label = "Total sales"
language = "en"
line = "revenue"
sign = 1
[[label]]
label = "Total sales"
language = "en"
line = "gross_profit"
sign = 1
company = "c:1"
from = "2022-01-01"
to = 2022-12-31
'''


def test_an_entrys_range_is_honoured_as_an_iso_string_and_as_a_toml_date(chart):
    t = LabelTable.load(chart, text=RANGED)
    assert lookup(t, "Total sales", period=date(2021, 12, 31)).source == "generic"
    assert lookup(t, "Total sales", period=date(2022, 1, 1)).source == "company"
    assert lookup(t, "Total sales", period=date(2022, 12, 31)).source == "company"
    assert lookup(t, "Total sales", period=date(2023, 1, 1)).source == "generic"


@pytest.mark.parametrize("bad", ['from = "2022-13-01"', 'from = "soon"', "from = 2022-01-01T10:00:00"])
def test_an_invalid_date_or_a_datetime_is_refused(chart, bad):
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=RANGED.replace('from = "2022-01-01"', bad))
    assert err.value.code == "label_table_date"


def test_a_missing_sign_or_a_bad_language_is_refused(chart):
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=TEXT.replace("sign = 1\n", "", 1))
    assert err.value.code == "label_table_sign"
    for lang in ("EN", "english", "", "e1"):
        with pytest.raises(LabelError) as err:
            LabelTable.load(chart, text=TEXT.replace('language = "en"', f'language = "{lang}"', 1))
        assert err.value.code == "label_table_language"


def test_an_override_of_another_company_does_not_map(chart):
    t = LabelTable.load(chart, text=TEXT)
    other = override(key="Total sales", line="ebit", company="c:9")
    assert lookup(t, "Total sales", overrides=[other]).source == "company"


def test_two_active_overrides_for_one_label_and_period_are_a_conflict_not_a_pick(chart):
    t = LabelTable.load(chart, text=TEXT)
    a = override(1, key="Total sales", line="ebit")
    b = override(2, key="total sales:", line="cfo", start=date(2023, 1, 1))
    with pytest.raises(LabelError) as err:
        lookup(t, "Total sales", overrides=[a, b])
    assert err.value.code == "label_override_conflict"
    # apart in time, or one of them removed, there is no conflict
    assert lookup(t, "Total sales", period=date(2022, 6, 1), overrides=[a, b]).override_id == 1
    gone = override(2, key="total sales", line="cfo", removed_at="2026-11-16T00:00:00")
    assert lookup(t, "Total sales", overrides=[a, gone]).override_id == 1


def test_the_seed_holds_only_labels_that_are_right_for_every_company(table):
    assert all(e.sign == 1 and e.company == "" for e in table.entries)
    seeded = {(e.label, e.language) for e in table.entries}
    for label in ("finance costs", "gastos de administración", "provisions", "non-controlling interests",
                  "trade and other receivables", "trade and other payables", "intérêts minoritaires"):
        assert not any(lab == label for lab, _ in seeded)
    for label in ("part du groupe", "total pasivo", "net profit", "profit for the year",
                  "resultado del ejercicio", "jahresüberschuss", "intereses minoritarios",
                  "nicht beherrschende anteile", "participations ne donnant pas le contrôle",
                  "dividends per share", "property, plant and equipment", "inmovilizado material"):
        assert not any(lab == label for lab, _ in seeded)
    lines = {e.line for e in table.entries}
    assert not lines & {"other_finance_costs", "sbc", "capex_ppe", "capex_intangibles",
                        "trade_receivables", "trade_payables", "provisions", "dps", "ppe_net",
                        "net_profit"}
    for entry in table.entries:  # no bare minority label: it prints in two statements
        assert entry.line not in ("minorities_bs", "minorities_pl") or "attributable" in entry.label \
            or "atribuido" in entry.label


def test_two_overrides_that_differ_only_in_sign_are_a_conflict(chart):
    t = LabelTable.load(chart, text=TEXT)
    a = override(1, key="Total sales", line="ebit", sign=1)
    b = override(2, key="Total sales", line="ebit", sign=-1)
    with pytest.raises(LabelError) as err:
        lookup(t, "Total sales", overrides=[a, b])
    assert err.value.code == "label_override_conflict"
    same = override(3, key="Total sales", line="ebit", sign=1)
    assert lookup(t, "Total sales", overrides=[a, same]).override_id == 1


@pytest.mark.parametrize("bad", ["sign = 1.0", "sign = true", 'sign = "1"'])
def test_a_sign_that_is_not_an_int_is_refused(chart, bad):
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=TEXT.replace("sign = 1\n", bad + "\n", 1))
    assert err.value.code == "label_table_sign"


@pytest.mark.parametrize("drop", ['line = "revenue"\n', 'label = "Total sales"\n'])
def test_a_missing_line_or_label_is_a_label_error(chart, drop):
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=TEXT.replace(drop, "", 1))
    assert err.value.code == "label_table_missing"


def test_a_missing_version_is_a_label_error(chart):
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=TEXT.replace('version = "t"\n', ""))
    assert err.value.code == "label_table_missing"
