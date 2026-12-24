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
from valor.report import (
    accounts_tables,
    in_spanish,
    metrics_tables,
    restatements_tables,
    unknowns_tables,
)
from valor.runfile import restated_figures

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


def test_a_known_change_stays_and_the_simple_fcf_without_a_figure_is_named_below():
    out = analysed([2023])
    cash = out["series"]["cash"]
    gap = {"value": None, "status": "missing", "reason": "missing_input:capex_ppe@2023(not_tagged)",
           "mark": "—", "flags": []}
    cash["fcf_simple_ex_wc"] = {year: gap for year in cash["fcf_simple_ex_wc"]}
    tables = metrics_tables(out)
    assert ROWS[0] in labels_of(tables) and ROWS[1] not in labels_of(tables)
    # the one with no figure in any year is not drawn as dashes: it is named below, with its reason
    said = "".join(text for name, text in tables.items() if name.startswith("metrics_cash"))
    assert any(ROWS[1] in line.partition("): ")[2]
               for line in said.splitlines() if "Sin dato en ningún año (" in line)


def hand_accounts(tagged):
    """Accounts with the two lines of the working capital, ``tagged`` as the cells of the tagged change."""
    def line(item, values):
        return {"line_item": item, "label": item, "statement": "cf", "unit": "currency", "values": values}

    before = {"value": "70000000", "mark": "✓", "status": "official", "flags": [], "reason": None}
    return {"company": "Synth", "currency": "USD", "fiscal_years": [2022, 2023], "lines": [
        line("cfo_before_wc", {"2023": before}), line("wc_change_tagged", tagged)]}


RESTATED = {"value": "-72000000", "mark": "✓", "status": "official", "flags": ["restated"], "reason": None,
            "detail": {"restated_in": "doc-2", "original_document": "doc-1", "original_value": "-70000000"}}
UNTAGGED = {"value": None, "mark": "—", "status": "missing", "flags": [], "reason": "not_tagged"}


@pytest.mark.parametrize("tagged", [RESTATED, UNTAGGED], ids=["restated", "untagged"])
def test_the_report_never_prints_counts_or_names_the_tagged_change_whose_sign_is_not_proven(tagged):
    raw = hand_accounts({"2023": tagged})
    printed = in_spanish(raw)
    assert [line["line_item"] for line in printed["lines"]] == ["cfo_before_wc"]
    assert [line["line_item"] for line in raw["lines"]] == ["cfo_before_wc", "wc_change_tagged"]
    text = "".join([*accounts_tables(printed).values(), *restatements_tables(printed).values(),
                    *unknowns_tables(analysed(), printed).values()])
    assert "Flujo de explotación antes del circulante" in text
    assert "como la etiqueta la empresa" not in text
    assert restated_figures(printed) == []


def test_a_year_without_the_tag_is_an_unknown_that_does_not_name_the_line_the_report_never_prints():
    extra = facts_of({"cfo_before_wc": {2022: 1, 2023: 1}, "wc_change_tagged": {2023: "999"}}, years=YEARS)
    base = facts()
    cfo = next(f.value for f in base if (f.line_item, f.fiscal_year) == ("cfo", 2023))
    proven = facts_of({"cfo_before_wc": {2022: 1, 2023: cfo - 5}, "wc_change_tagged": {2023: -5}},
                      years=YEARS)
    for added in (extra, proven):
        out = analyse(company(), [*base, *added], quote(), FxBook({}), today=date(2024, 4, 5))
        assert "como la etiqueta la empresa" not in unknowns(out)
    assert set(ROWS) <= set(labels_of(metrics_tables(out)))  # proven in 2023, untagged in 2022
    assert cell_sentence("missing_input:wc_change_tagged@2022(not_tagged)") == (
        "falta la cifra con la que se comprueba la variación del circulante de 2022: el informe no trae "
        "esta línea")


def test_the_report_tables_of_pluxee_leave_the_tagged_change_out_and_the_raw_accounts_keep_it(
        tmp_path_factory, tmp_path):
    firm = Pluxee(tmp_path_factory.mktemp("wc-report"), FLOAT)
    path = tmp_path / "run.json"
    code, out = run(firm.env, "report-tables", "PLX", "--run", str(path))
    assert code == 0, out
    assert "Flujo de explotación antes del circulante" in out["markdown"]
    assert "como la etiqueta la empresa" not in out["markdown"]
    kept = path.read_text(encoding="utf-8")
    assert "line.cfo_before_wc" in kept and "wc_change_tagged\"" not in kept
    assert "line.wc_change_tagged" not in kept
    code, raw = run(firm.env, "accounts", "PLX")
    assert code == 0, raw
    assert {"cfo_before_wc", "wc_change_tagged"} <= {line["line_item"] for line in raw["lines"]}


def test_pluxee_gives_the_four_figures_of_the_spec(tmp_path_factory):
    firm = Pluxee(tmp_path_factory.mktemp("wc"), FLOAT)
    code, out = run(firm.env, "metrics", "PLX")
    assert code == 0, out
    cash = out["series"]["cash"]
    for key, expected in (("wc_change", (127, 72)), ("fcf_simple_ex_wc", (270, 252))):
        assert [D(cash[key][y]["value"]) / M for y in ("2025", "2026")] == list(expected), key
