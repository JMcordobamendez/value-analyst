from datetime import date

import pytest

from valor.chart import load_chart
from valor.overrides import Override
from valor.pdf.candidates import STATEMENTS
from valor.pdf.labels import LabelError, LabelTable, Mapped, continuing_to_net, normalise

D = date(2023, 12, 31)


def lookup(table, label, *, language="en", company="c:1", statement="income", period=D, overrides=()):
    return table.lookup(label, language=language, company_id=company, statement=statement,
                        period_end=period, overrides=overrides)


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
# c:1 again, for two statements of its own: a balance sheet line, and the label unmapped in the cash flow
BY_STATEMENT = '''
[[label]]
label = "Total sales"
language = "en"
line = "total_assets"
sign = 1
company = "c:1"
statement = "balance"
[[label]]
label = "Total sales"
language = "en"
unmapped = true
company = "c:1"
statement = "cash_flow"
'''


@pytest.fixture(scope="module")
def chart():
    return load_chart()


@pytest.fixture(scope="module")
def table(chart):
    return LabelTable.load(chart)


def generic(table: LabelTable) -> list:
    """The entries of any company: the companies' own (Task 18b) are judged on their pages, not here."""
    return [e for e in table.entries if not e.company]


def test_a_generic_label_maps_in_its_language(table):
    assert lookup(table, "Revenue") == Mapped("revenue", 1, "generic", None)
    assert lookup(table, "Importe neto de la cifra de negocios", language="es").line == "revenue"


def test_the_same_text_in_another_language_does_not_map(table):
    assert lookup(table, "Importe neto de la cifra de negocios", language="en") is None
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
    assert table.version == "2026.5"
    assert {e.line for e in table.entries if e.line is not None} <= set(chart.ids())
    assert len(generic(table)) > 40
    # an entry with no line is a company's `unmapped = true` (Task 18b seeds a few)
    assert all(e.company and e.sign is None for e in table.entries if e.line is None)


def test_the_sign_of_an_entry_is_one_or_minus_one(table, chart):
    assert {e.sign for e in table.entries if e.line is not None} <= {1, -1}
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


@pytest.mark.parametrize("statement", STATEMENTS)
def test_two_active_overrides_for_one_label_and_period_are_a_conflict_not_a_pick(chart, statement):
    t = LabelTable.load(chart, text=TEXT + BY_STATEMENT)  # whatever the table says on any statement
    a = override(1, key="Total sales", line="ebit")
    b = override(2, key="total sales:", line="cfo", start=date(2023, 1, 1))
    with pytest.raises(LabelError) as err:
        lookup(t, "Total sales", statement=statement, overrides=[a, b])
    assert err.value.code == "label_override_conflict"
    # apart in time, or one of them removed, there is no conflict
    assert lookup(t, "Total sales", statement=statement, period=date(2022, 6, 1),
                  overrides=[a, b]).override_id == 1
    gone = override(2, key="total sales", line="cfo", removed_at="2026-11-16T00:00:00")
    assert lookup(t, "Total sales", statement=statement, overrides=[a, gone]).override_id == 1


def test_the_seed_holds_only_labels_that_are_right_for_every_company(table):
    assert all(e.sign == 1 for e in generic(table))
    seeded = {(e.label, e.language) for e in generic(table)}
    for label in ("finance costs", "gastos de administración", "provisions", "non-controlling interests",
                  "trade and other receivables", "trade and other payables", "intérêts minoritaires"):
        assert not any(lab == label for lab, _ in seeded)
    for label in ("part du groupe", "total pasivo", "net profit", "profit for the year",
                  "resultado del ejercicio", "jahresüberschuss", "intereses minoritarios",
                  "nicht beherrschende anteile", "participations ne donnant pas le contrôle",
                  "dividends per share", "property, plant and equipment", "inmovilizado material"):
        assert not any(lab == label for lab, _ in seeded)
    lines = {e.line for e in generic(table)}
    assert not lines & {"other_finance_costs", "sbc", "capex_ppe", "capex_intangibles",
                        "trade_receivables", "trade_payables", "provisions", "dps", "ppe_net",
                        "net_profit"}
    for entry in generic(table):  # no bare minority label: it prints in two statements
        assert entry.line not in ("minorities_bs", "minorities_pl") or "attributable" in entry.label \
            or "atribuido" in entry.label


@pytest.mark.parametrize("statement", STATEMENTS)
def test_two_overrides_that_differ_only_in_sign_are_a_conflict(chart, statement):
    t = LabelTable.load(chart, text=TEXT + BY_STATEMENT)
    a = override(1, key="Total sales", line="ebit", sign=1)
    b = override(2, key="Total sales", line="ebit", sign=-1)
    with pytest.raises(LabelError) as err:
        lookup(t, "Total sales", statement=statement, overrides=[a, b])
    assert err.value.code == "label_override_conflict"
    same = override(3, key="Total sales", line="ebit", sign=1)
    assert lookup(t, "Total sales", statement=statement, overrides=[a, same]).override_id == 1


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


# ---- the statement key (Task 18a) -------------------------------------------------------------------

TWO_STATEMENTS = '''
version = "t"
[[label]]
label = "Non-controlling interests"
language = "en"
line = "minorities_pl"
sign = 1
company = "c:1"
statement = "income"
[[label]]
label = "Non-controlling interests"
language = "en"
line = "minorities_bs"
sign = 1
company = "c:1"
statement = "balance"
[[label]]
label = "Amortisation and depreciation"
language = "en"
line = "da_total"
sign = -1
company = "c:1"
statement = "income"
[[label]]
label = "Amortisation and depreciation"
language = "en"
line = "da_total"
sign = 1
company = "c:1"
[[label]]
label = "Financial debt"
language = "en"
line = "lt_debt"
sign = 1
statement = "balance"
[[label]]
label = "Financial debt"
language = "en"
line = "st_debt"
sign = 1
'''


def test_one_label_maps_to_two_lines_on_two_statements(chart):
    t = LabelTable.load(chart, text=TWO_STATEMENTS)
    nci = "Non-controlling interests"
    assert lookup(t, nci, statement="income") == Mapped("minorities_pl", 1, "company")
    assert lookup(t, nci, statement="balance") == Mapped("minorities_bs", 1, "company")


def _raw(label, line, *, sign=1, company="", statement=""):
    return (f'[[label]]\nlabel = "{label}"\nlanguage = "en"\nline = "{line}"\nsign = {sign}\n'
            + (f'company = "{company}"\n' if company else "")
            + (f'statement = "{statement}"\n' if statement else ""))


NCI = "Non-controlling interests"


# a label is statement-scoped when ANY tier, taken on its own, answers differently on two statements (a line,
# a sign, or no line on one): a statement-free answer of a higher tier does not hide it (fix round 3)
@pytest.mark.parametrize("name, entries, overrides, scoped", [
    ("one company entry with no statement", [_raw(NCI, "minorities_pl", company="c:1")], (), False),
    ("a generic and a company entry, neither keyed", [_raw(NCI, "minorities_bs"),
                                                      _raw(NCI, "minorities_pl", company="c:1")], (), False),
    ("an override alone", [], ("minorities_pl",), False),
    ("the company keyed on two statements", [_raw(NCI, "minorities_pl", company="c:1", statement="income"),
                                            _raw(NCI, "minorities_bs", company="c:1", statement="balance")],
     (), True),
    ("the company keyed on one statement only",
     [_raw(NCI, "minorities_pl", company="c:1", statement="income")], (), True),
    ("the sign alone differs", [_raw(NCI, "minorities_pl", company="c:1"),
                                _raw(NCI, "minorities_pl", sign=-1, company="c:1", statement="notes")],
     (), True),
    ("the generic keyed on two statements", [_raw(NCI, "minorities_pl", statement="income"),
                                            _raw(NCI, "minorities_bs", statement="balance")], (), True),
    ("an override over a company keyed on two statements",
     [_raw(NCI, "minorities_pl", company="c:1", statement="income"),
      _raw(NCI, "minorities_bs", company="c:1", statement="balance")], ("minorities_pl",), True),
    ("a company entry with no statement over a generic keyed on two",
     [_raw(NCI, "minorities_pl", statement="income"), _raw(NCI, "minorities_bs", statement="balance"),
      _raw(NCI, "minorities_pl", company="c:1")], (), True),
])
def test_a_label_is_scoped_by_statement_when_any_tier_on_its_own_answers_differently(chart, name, entries,
                                                                                       overrides, scoped):
    t = LabelTable.load(chart, text='version = "t"\n' + "".join(entries))
    found = t.by_statement(NCI, language="en", company_id="c:1", period_end=D,
                           overrides=[override(key=NCI, line=line) for line in overrides])
    assert found is scoped, name


def test_an_entry_with_a_statement_is_not_used_on_another_statement(chart):
    t = LabelTable.load(chart, text=TWO_STATEMENTS)
    for statement in ("cash_flow", "notes"):
        assert lookup(t, "Non-controlling interests", statement=statement) is None
    # nor for another company, whose statement it is not either
    assert lookup(t, "Non-controlling interests", company="c:2", statement="income") is None


def test_a_statement_entry_beats_a_no_statement_entry_on_its_own_statement(chart):
    t = LabelTable.load(chart, text=TWO_STATEMENTS)
    dna = "Amortisation and depreciation"
    assert lookup(t, dna, statement="income") == Mapped("da_total", -1, "company")
    for statement in ("cash_flow", "balance", "notes"):  # everywhere else the entry without one
        assert lookup(t, dna, statement=statement) == Mapped("da_total", 1, "company")
    # the same for two generic entries
    assert lookup(t, "Financial debt", company="c:9", statement="balance").line == "lt_debt"
    assert lookup(t, "Financial debt", company="c:9", statement="income").line == "st_debt"


def test_a_company_entry_still_outranks_a_generic_statement_entry(chart):
    company = TWO_STATEMENTS + '''
[[label]]
label = "Financial debt"
language = "en"
line = "lt_debt_current"
sign = 1
company = "c:1"
'''
    t = LabelTable.load(chart, text=company)
    assert lookup(t, "Financial debt", statement="balance") == Mapped("lt_debt_current", 1, "company")


@pytest.mark.parametrize("bad", ['"is"', '"Income"', '"cash flow"', '""', "1", "true"])
def test_a_statement_must_be_one_of_the_candidates_statements(chart, bad):
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=TWO_STATEMENTS.replace('statement = "income"', f"statement = {bad}", 1))
    assert err.value.code == "label_table_statement"


def test_every_statement_of_the_candidates_can_key_an_entry(chart):
    for statement in STATEMENTS:
        text = TEXT.replace('company = "c:2"', f'company = "c:2"\nstatement = "{statement}"')
        t = LabelTable.load(chart, text=text)
        assert lookup(t, "Total sales", company="c:2", statement=statement).line == "net_profit"
        assert {e.statement for e in t.entries} == {"", statement}


def test_two_entries_of_one_statement_that_disagree_are_a_load_error_and_two_statements_are_not(chart):
    try:  # one label, two statements, two lines: loads
        loaded = LabelTable.load(chart, text=TWO_STATEMENTS)
    except LabelError as exc:
        pytest.fail(f"one label keyed by two statements is no duplicate: {exc}")
    assert {(e.statement, e.line) for e in loaded.entries if e.label == "non-controlling interests"} == {
        ("income", "minorities_pl"), ("balance", "minorities_bs")}
    again = TWO_STATEMENTS + '''
[[label]]
label = "Non-controlling interests"
language = "en"
line = "minorities_bs"
sign = 1
company = "c:1"
statement = "income"
'''
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=again)
    assert err.value.code == "label_table_duplicate"


def test_two_entries_of_one_key_that_differ_only_in_sign_are_a_load_error(chart):
    signs = TWO_STATEMENTS + '''
[[label]]
label = "Amortisation and depreciation"
language = "en"
line = "da_total"
sign = 1
company = "c:1"
statement = "income"
'''
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=signs)
    assert err.value.code == "label_table_duplicate"


# ---- a company can unmap a generic label (Task 18a) -----------------------------------------------

UNMAPPED = TEXT + '''
[[label]]
label = "Total sales"
language = "en"
unmapped = true
company = "c:3"
'''


def test_a_company_unmapped_entry_makes_a_generic_label_not_mapped_for_that_company_only(chart):
    t = LabelTable.load(chart, text=UNMAPPED)
    for statement in STATEMENTS:
        assert lookup(t, "Total sales", company="c:3", statement=statement) is None
    assert lookup(t, "Total sales", company="c:4") == Mapped("revenue", 1, "generic")
    assert lookup(t, "Total sales", company="c:1").line == "gross_profit"  # its own entry, as before


def test_an_unmapped_entry_keeps_its_range(chart):
    t = LabelTable.load(chart, text=UNMAPPED + 'from = "2023-01-01"\n')
    assert lookup(t, "Total sales", company="c:3", period=date(2023, 6, 30)) is None
    assert lookup(t, "Total sales", company="c:3", period=date(2022, 12, 31)).source == "generic"


def test_an_override_outranks_a_company_unmapped_entry(chart):
    t = LabelTable.load(chart, text=UNMAPPED)
    o = override(key="Total sales", line="ebit", company="c:3")
    assert lookup(t, "Total sales", company="c:3", overrides=[o]) == Mapped("ebit", 1, "override", 7)
    gone = override(key="Total sales", line="ebit", company="c:3", removed_at="2026-11-16T00:00:00")
    assert lookup(t, "Total sales", company="c:3", overrides=[gone]) is None


def test_an_unmapped_entry_with_a_statement_unmaps_only_that_statement(chart):
    t = LabelTable.load(chart, text=UNMAPPED.replace('company = "c:3"',
                                                     'company = "c:3"\nstatement = "income"'))
    assert lookup(t, "Total sales", company="c:3", statement="income") is None
    assert lookup(t, "Total sales", company="c:3", statement="balance") == Mapped("revenue", 1, "generic")
    # and a company statement entry beats its own unmapped entry without one, on that statement
    t = LabelTable.load(chart, text=TEXT + BY_STATEMENT)
    assert lookup(t, "Total sales", statement="cash_flow") is None
    assert lookup(t, "Total sales", statement="balance").line == "total_assets"
    assert lookup(t, "Total sales", statement="income").line == "gross_profit"


@pytest.mark.parametrize("bad", [
    'unmapped = true\nline = "revenue"\n',  # a line too: which is it?
    "unmapped = true\nsign = 1\n",
    "unmapped = false\n",
    'unmapped = "true"\n',
])
def test_an_unmapped_entry_is_unmapped_true_with_no_line_and_no_sign(chart, bad):
    text = TEXT + f'[[label]]\nlabel = "Total sales"\nlanguage = "en"\ncompany = "c:3"\n{bad}'
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=text)
    assert err.value.code == "label_table_unmapped"


def test_a_generic_unmapped_entry_is_a_load_error(chart):
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=UNMAPPED.replace('company = "c:3"\n', ""))
    assert err.value.code == "label_table_unmapped"


def test_an_unmapped_entry_and_a_line_for_one_company_label_and_statement_are_a_load_error(chart):
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=UNMAPPED.replace('company = "c:3"', 'company = "c:1"'))
    assert err.value.code == "label_table_duplicate"


# ---- the generic table holds no ambiguous label (Task 18a) ----------------------------------------

def test_the_generic_table_no_longer_maps_intangible_assets_to_any_intangibles_line(table):
    for statement in STATEMENTS:
        assert lookup(table, "Intangible assets", statement=statement) is None
    assert not [e for e in generic(table) if e.line == "other_intangibles"]
    words = ("intangib", "incorporel", "immateriell")
    assert not [e for e in generic(table) if any(w in e.label for w in words)]


# (label, language) taken out of the generic table, each for the ambiguity docs/decisions/0011 names
REMOVED = [
    ("Net sales", "en"), ("Turnover", "en"), ("Ingresos de explotación", "es"), ("Ingresos", "es"),
    ("Research and development", "en"), ("Investigación y desarrollo", "es"),
    ("Frais de recherche et développement", "fr"), ("Forschung und Entwicklung", "de"),
    ("Share of profit of associates", "en"), ("Participación en el resultado de asociadas", "es"),
    ("Quote-part du résultat des entreprises associées", "fr"),
    ("Ergebnis aus assoziierten Unternehmen", "de"),
    ("Income tax expense", "en"), ("Impuesto sobre beneficios", "es"), ("Impôt sur le résultat", "fr"),
    ("Ertragsteuern", "de"),
    ("Anteil der Aktionäre der Muttergesellschaft", "de"),
    ("Basic earnings per share", "en"), ("Beneficio básico por acción", "es"),
    ("Résultat de base par action", "fr"), ("Unverwässertes Ergebnis je Aktie", "de"),
    ("Diluted earnings per share", "en"), ("Beneficio diluido por acción", "es"),
    ("Résultat dilué par action", "fr"), ("Verwässertes Ergebnis je Aktie", "de"),
    ("Intangible assets", "en"), ("Otros activos intangibles", "es"), ("Immobilisations incorporelles", "fr"),
    ("Immaterielle Vermögenswerte", "de"),
    ("Total du passif", "fr"),
    ("Net cash used in investing activities", "en"),
]


@pytest.mark.parametrize("label, language", REMOVED)
def test_a_label_taken_out_of_the_generic_table_maps_nowhere(table, label, language):
    for statement in STATEMENTS:
        assert lookup(table, label, language=language, statement=statement, company="c:9") is None
    assert not [e for e in generic(table) if e.label == normalise(label)]


def test_the_decision_lists_every_label_taken_out_of_the_generic_table():
    from pathlib import Path
    text = (Path(__file__).resolve().parent.parent / "docs/decisions/0011-pdf-import.md").read_text(
        encoding="utf-8")
    section = text.split("## Generic label table: what was taken out", 1)[1].split("\n## ", 1)[0]
    section = " ".join(section.split())
    for label, _ in REMOVED:
        assert f"«{label}»" in section, label


def test_the_generic_table_has_no_entry_that_is_a_judgement_of_the_ifrs_mapping(table):
    lines = {e.line for e in generic(table)}
    assert not lines & {"other_intangibles", "income_tax", "associates_share", "eps_basic", "eps_diluted",
                        "rnd", "ppe_net", "lt_debt", "st_debt", "trade_receivables", "trade_payables",
                        "capex_ppe", "capex_intangibles", "net_profit"}
    assert lookup(table, "Revenue").line == "revenue" and len(table.entries) > 40  # the plain ones stay


# ---- a continuing-only profit is never the profit for the year (Task 18a) --------------------------

CONTINUING = [
    ("Profit from continuing operations", "en"), ("Profit for the year from continuing operations", "en"),
    ("Net profit from continued operations", "en"),
    ("Resultado del ejercicio procedente de operaciones continuadas", "es"),
    ("Résultat net des activités poursuivies", "fr"),
    ("Ergebnis aus fortgeführten Geschäftsbereichen", "de"),
    ("Ergebnis nach Steuern aus fortzuführenden Geschäftsbereichen", "de"),
    # fix round 1: the profit before or without the discontinued operations, and the other words for the
    # continuing ones
    ("Profit before discontinued operations", "en"), ("Profit excluding discontinued operations", "en"),
    ("Résultat net hors activités abandonnées", "fr"), ("Résultat net des activités maintenues", "fr"),
    ("Resultado antes de operaciones interrumpidas", "es"),
    ("Resultado de las operaciones que continúan", "es"),
    ("Ergebnis vor aufgegebenen Geschäftsbereichen", "de"), ("Ergebnis fortgeführt", "de"),
    ("Ergebnis aus fortgefuehrten Geschaeftsbereichen", "de"),
    ("Ergebnis aus fortzufuehrenden Geschaeftsbereichen", "de"),
    # fix round 2: any words between, the abbreviations and the other prepositions, the sold operations
    ("Profit excluding the effect of discontinued operations", "en"),
    ("Profit before the impact of discontinued operations", "en"),
    ("Profit for the year before the results of discontinued operations", "en"),
    ("Profit excl. discontinued operations", "en"), ("Profit for the year from ongoing operations", "en"),
    ("Résultat net sans les activités abandonnées", "fr"), ("Résultat avant activités cédées", "fr"),
    ("Résultat hors activités en cours de cession", "fr"),
    ("Gewinn ohne aufgegebene Geschäftsbereiche", "de"), ("Beneficio sin operaciones interrumpidas", "es"),
    # fix round 4: «included», «inclus» are not «including»: the stop is a whole word, not a prefix
    ("Profit for the year excluding amounts included in discontinued operations", "en"),
    ("Résultat net hors éléments inclus dans les activités abandonnées", "fr"),
    ("Profit for the year excluding gains included in income from discontinued operations", "en"),
]


def entry(label, language, line, *, company="", statement=""):
    more = (f'company = "{company}"\n' if company else "")
    more += f'statement = "{statement}"\n' if statement else ""
    return (f'version = "t"\n[[label]]\nlabel = "{label}"\nlanguage = "{language}"\nline = "{line}"\n'
            f"sign = 1\n{more}")


@pytest.mark.parametrize("label, language", CONTINUING)
@pytest.mark.parametrize("line", ["net_profit", "net_profit_attrib", "minorities_pl"])
@pytest.mark.parametrize("company, statement", [("", ""), ("c:1", ""), ("c:1", "income"), ("", "cash_flow")])
def test_a_continuing_only_profit_label_mapped_to_net_profit_refuses_to_load(chart, label, language, line,
                                                                               company, statement):
    with pytest.raises(LabelError) as err:
        LabelTable.load(chart, text=entry(label, language, line, company=company, statement=statement))
    assert err.value.code == "label_table_continuing"


def test_a_discontinued_or_a_continuing_label_of_another_line_loads(chart):
    for label, language, line in (
            ("Profit from discontinued operations", "en", "discontinued_ops"),
            ("Profit for the year", "en", "net_profit"),
            ("Profit for the year including discontinued operations", "en", "net_profit"),
            ("Profit before tax from continuing operations", "en", "pretax_profit"),
            ("Résultat des activités abandonnées", "fr", "discontinued_ops"),
            ("Resultado de operaciones interrumpidas", "es", "discontinued_ops"),
            ("Ergebnis aus aufgegebenen Geschäftsbereichen", "de", "discontinued_ops"),
            ("Résultat net (y compris activités abandonnées)", "fr", "net_profit"),
            ("Résultat net de l'exercice", "fr", "net_profit"),
            ("Beneficio del ejercicio procedente de operaciones interrumpidas", "es", "discontinued_ops"),
            ("Résultat des activités cédées", "fr", "discontinued_ops"),
            # fix round 3: the words between stop at «including», so a net profit that includes them loads
            ("Net profit excluding exceptional items, including discontinued operations", "en", "net_profit"),
            ("Résultat net avant intérêts minoritaires, y compris activités abandonnées", "fr", "net_profit"),
            ("Beneficio antes de minoritarios, incluidas operaciones interrumpidas", "es", "net_profit"),
            ("Gewinn vor Minderheiten einschließlich aufgegebener Geschäftsbereiche", "de", "net_profit")):
        assert not continuing_to_net(label, line), label  # the guard itself, before the load that applies it
        assert LabelTable.load(chart, text=entry(label, language, line)).entries[0].line == line


@pytest.mark.parametrize("label, language", CONTINUING)
@pytest.mark.parametrize("line", ["net_profit", "net_profit_attrib", "minorities_pl"])
def test_an_override_of_a_continuing_only_profit_label_to_net_profit_is_refused(chart, label, language, line):
    t = LabelTable.load(chart, text=TEXT)
    o = override(key=label, line=line)
    with pytest.raises(LabelError) as err:
        lookup(t, f"{label.lower()}:", language=language, overrides=[o])
    assert err.value.code == "label_override_continuing"
    other = override(key=label, line="ebit")  # another line: no guard
    assert lookup(t, label, language=language, overrides=[other]).line == "ebit"


NESTLE = "pdf:CH0038863350"
INDITEX = "lei:549300TTCXZOGZM2EY83"
EQUITY_METHOD = "Results of companies accounted for using the equity method"


def test_the_pdf_wordings_of_the_new_cash_flow_lines_are_the_companies_own(table):
    assert table.version == "2026.5"
    cash = {"company": NESTLE, "statement": "cash_flow"}
    assert lookup(table, "Impairment", **cash) == Mapped("impairments", 1, "company")
    # printed positive when it is a loss that is added back: the plan stores the gain
    assert lookup(table, "Net result on disposal of businesses", **cash) == Mapped(
        "disposal_gains_investments", -1, "company")
    # the dividends of the associates also carry the interest: no label, so it is read as no line
    assert lookup(table, "Dividends and interest from associates and joint ventures", **cash) is None
    # a wording another company may print for another thing is no one else's
    assert lookup(table, "Impairment", company="c:1", statement="cash_flow") is None


def test_inditex_prints_its_equity_method_result_in_two_statements_with_two_lines(table):
    # the adjustment of the cash flow statement is the result above the dividends (Inditex prints none)
    # and is printed negative; the income statement keeps the result itself
    assert lookup(table, EQUITY_METHOD, company=INDITEX, statement="income") == Mapped(
        "associates_share", 1, "company")
    assert lookup(table, EQUITY_METHOD, company=INDITEX, statement="cash_flow") == Mapped(
        "associates_undistributed", -1, "company")
    # the wording of its 2018 and 2019 reports
    assert lookup(table, "Results from companies consolidated by equity method", company=INDITEX,
                  statement="cash_flow") == Mapped("associates_undistributed", -1, "company")
    assert lookup(table, EQUITY_METHOD, company="c:1", statement="cash_flow") is None


def test_inditex_provisions_for_impairment_is_no_line_of_its_cash_flow_statement(table):
    # the row mixes the provisions on inventories and receivables, which the normalised FCF never adds back
    # (spec A3), with the impairments of the assets: no entry maps it, so it is read as no line at all
    assert lookup(table, "Provisions for impairment", company=INDITEX, statement="cash_flow") is None
