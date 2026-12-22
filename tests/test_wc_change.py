"""Plan 10, part C: the change in working capital the statement proves, and the simple FCF without it."""

from datetime import date
from decimal import Decimal

import pytest
from metric_support import facts_of, grid
from test_analysis import YEARS, company, facts, quote
from test_pluxee_golden import FLOAT, M, Pluxee, run

from valor.analysis import analyse
from valor.chart import load_ifrs, load_us_gaap
from valor.fx import FxBook
from valor.labels import label_es
from valor.metrics import capex
from valor.reasons import cell_sentence
from valor.references import build_references
from valor.report import metrics_tables, unknowns_tables

D = Decimal
ROWS = ("Variación del circulante (entrada de caja +)", "FCF simple sin la variación del circulante")
NOT_RECONCILED = ("el flujo de explotación antes del circulante y su variación no cuadran con el flujo de "
                  "explotación")


def year(cfo, before, tagged):
    lines = {"cfo": {2023: cfo}, "cfo_before_wc": {2023: before}, "wc_change_tagged": {2023: tagged},
             "capex_ppe": {2023: "-10"}}
    return grid({line: values for line, values in lines.items() if values[2023] is not None}
                | {"revenue": {2023: 1}})


def test_the_two_lines_are_flows_of_the_cash_flow_read_under_ifrs_only():
    chart, us = load_us_gaap()
    _, ifrs = load_ifrs()
    ids = [line.id for line in chart.lines]
    assert ids[ids.index("cfo") + 1:ids.index("cfo") + 3] == ["cfo_before_wc", "wc_change_tagged"]
    for line, concept, label in (
            ("cfo_before_wc", "ifrs-full:CashFlowsFromUsedInOperationsBeforeChangesInWorkingCapital",
             "Flujo de explotación antes del circulante"),
            ("wc_change_tagged", "ifrs-full:IncreaseDecreaseInWorkingCapital",
             "Variación del circulante (como la etiqueta la empresa)")):
        got = chart.line(line)
        assert (got.statement, got.kind, got.unit) == ("cf", "flow", "currency")
        assert [(c.concept, c.sign, c.judgement) for c in ifrs.for_line(line)] == [(concept, 1, False)]
        assert us.for_line(line) == ()
        assert label_es(line, got.label) == label


@pytest.mark.parametrize("cfo, before, tagged, change", [
    ("100", "70", "-30", "30"), ("100", "70", "30", "30"),  # filers tag the change with either sign
    ("70", "100", "30", "-30"), ("70", "100", "-30", "-30")])
def test_the_change_takes_its_sign_from_the_two_cash_flows_never_from_the_tag(cfo, before, tagged, change):
    got = capex.wc_change(year(cfo, before, tagged), 2023)
    assert got.value == D(change)


@pytest.mark.parametrize("tagged, holds", [("31.2", True), ("-31.2", True), ("28.8", True),
                                           ("31.3", False), ("28.7", False), ("10", False)])
def test_the_change_must_reconcile_with_the_tag_within_the_rounding_of_the_identities(tagged, holds):
    # the identities' tolerance: one unit of the last digit of each figure, here 1 + 0.1 + 0.1
    got = capex.wc_change(year("100", "70", tagged), 2023)
    assert (got.value == 30) is holds
    if not holds:  # a filer whose subtotal is before tax lands here
        assert got.value is None and got.reason == "wc_change_does_not_reconcile"
        assert cell_sentence(got.reason) == NOT_RECONCILED


@pytest.mark.parametrize("cfo, before, tagged, line", [
    (None, "70", "30", "cfo"), ("100", None, "30", "cfo_before_wc"),
    ("100", "70", None, "wc_change_tagged")])
def test_a_missing_line_is_the_ordinary_missing_input(cfo, before, tagged, line):
    got = capex.wc_change(year(cfo, before, tagged), 2023)
    assert got.value is None and got.reason == f"missing_input:{line}@2023(not_tagged)"


def test_the_simple_fcf_without_the_change_takes_it_out():
    assert capex.fcf_simple_ex_wc(year("100", "70", "-30"), 2023).value == 100 - 10 - 30
    assert capex.fcf_simple_ex_wc(year("70", "100", "30"), 2023).value == 70 - 10 + 30
    gap = capex.fcf_simple_ex_wc(year("100", "70", "10"), 2023)
    assert gap.value is None and gap.reason == "missing_input:wc_change@2023(wc_change_does_not_reconcile)"
    assert cell_sentence(gap.reason).endswith(NOT_RECONCILED)


def analysed(years=(), tagged="-5"):
    """The synthetic company of ``test_analysis`` with the two lines in ``years``: its cfo less 5 before the
    working capital, and ``tagged``."""
    base = facts()
    cfo = {f.fiscal_year: f.value for f in base if f.line_item == "cfo"}
    extra = facts_of({"cfo_before_wc": {y: cfo[y] - 5 for y in years},
                      "wc_change_tagged": {y: tagged for y in years}}, years=YEARS) if years else []
    return analyse(company(), [*base, *extra], quote(), FxBook({}), today=date(2024, 4, 5))


def labels_of(tables):
    return [line.split("|")[1].strip() for name, text in tables.items() if name.startswith("metrics_cash")
            for line in text.splitlines() if line.startswith("| ")]


def refs(analysis):
    accounts = {"currency": "USD", "fiscal_years": [], "lines": []}
    graham = dict.fromkeys(("passed", "covered", "failed", "unknown", "of"), 0)
    return build_references(analysis, accounts, graham, {"available": False})


def unknowns(analysis):
    return "".join(unknowns_tables(analysis, {"lines": []}).values())


def test_the_two_rows_follow_the_simple_fcf_rows_of_the_cash_table():
    out = analysed([2023])
    labels = labels_of(metrics_tables(out))
    at = labels.index("FCF simple antes de arrendamientos")
    assert tuple(labels[at + 1:at + 3]) == ROWS
    assert {"metric.wc_change", "metric.fcf_simple_ex_wc"} <= set(refs(out))
    assert D(refs(out)["metric.wc_change"]["values"]["2023"]["value"]) == 5
    assert ROWS[0] in unknowns(out) and ROWS[1] in unknowns(out)  # the years without a figure are unknowns


@pytest.mark.parametrize("out", [analysed(), analysed([2023], tagged="999")], ids=["untagged", "unproven"])
def test_with_no_figure_in_any_year_the_rows_are_nowhere(out):
    assert not set(ROWS) & set(labels_of(metrics_tables(out)))
    assert not {"metric.wc_change", "metric.fcf_simple_ex_wc"} & set(refs(out))
    text = unknowns(out)
    assert "circulante" not in text


def test_pluxee_gives_the_four_figures_of_the_spec(tmp_path_factory):
    firm = Pluxee(tmp_path_factory.mktemp("wc"), FLOAT)
    code, out = run(firm.env, "metrics", "PLX")
    assert code == 0, out
    cash = out["series"]["cash"]
    for key, expected in (("wc_change", (127, 72)), ("fcf_simple_ex_wc", (270, 252))):
        assert [D(cash[key][y]["value"]) / M for y in ("2025", "2026")] == list(expected), key
