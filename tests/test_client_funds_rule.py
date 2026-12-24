"""One rule for «this company has client funds» in the report: an own cash, or a figure or a conflict on a
client funds line (``client_funds_years``). ``restricted_cash`` alone is not enough."""

from dataclasses import replace
from datetime import date

import pytest
from metric_support import C, facts_of
from test_analysis import YEARS, company, facts, quote
from test_analysis_own_cash import ENTRY
from test_basis_labels import labels
from test_pluxee_golden import FLOAT, OFFICIAL, QUOTE, Pluxee
from test_pluxee_note import PLX_OWN, ST_DEBT
from test_report import cell, market_world, metrics_stub, summary_stub

from valor import keyfigures as kf
from valor.analysis import analyse
from valor.compare import header
from valor.fx import FxBook
from valor.keyfigures import WHOLE_CASH, has_client_funds, key_rows
from valor.model import Status
from valor.report import market_table, metrics_tables, summary_figures

CONFLICT = C(None, status=Status.CONFLICT, reason="conflict:concepts")


def analysed(**lines):
    return analyse(company(), [*facts(), *facts_of(lines, years=YEARS)], quote(), FxBook({}),
                   today=date(2024, 4, 5))


@pytest.mark.parametrize("line", ["client_funds_assets", "client_funds_obligations"])
@pytest.mark.parametrize("figure", [20, CONFLICT], ids=["figure", "conflict"])
def test_analyse_lists_the_years_with_a_figure_or_a_conflict_on_a_client_funds_line(line, figure):
    out = analysed(**{line: {2021: figure, 2023: figure}})
    assert out.get("client_funds_years") == [2021, 2023]
    assert has_client_funds(out) and has_client_funds(out, 2023) and has_client_funds(out, "2021")
    assert not has_client_funds(out, 2022)


@pytest.mark.parametrize("lines", [{}, {"restricted_cash": {2023: 20}}], ids=["none", "restricted_only"])
def test_analyse_adds_no_key_without_money_on_a_client_funds_line(lines):
    out = analysed(**lines)
    assert "client_funds_years" not in out
    assert not has_client_funds(out) and not has_client_funds(out, 2023)


def test_an_own_cash_of_the_latest_year_speaks_for_that_year_and_for_the_company():
    analysis = {"series": {}, "market": {"own_cash": {"fiscal_year": 2023}}}
    assert has_client_funds(analysis) and has_client_funds(analysis, "2023")
    assert not has_client_funds(analysis, 2022)


def test_an_own_cash_of_an_older_year_says_the_company_has_funds_but_nothing_of_another_year():
    analysis = {"series": {"solidity": {"net_debt_own_cash": {"2021": cell(-1, "P½J")}}}, "market": {}}
    assert has_client_funds(analysis)
    assert not has_client_funds(analysis, 2023)


def test_an_analysis_stored_without_the_list_keeps_the_rule_of_the_float_series():
    stored = {"series": {"solidity": {"client_float": {"2023": cell(-5)}}}}
    assert has_client_funds(stored) and has_client_funds(stored, 2023)
    assert not has_client_funds(stored, 2022) and not has_client_funds({"series": {}})


def test_an_own_cash_of_an_older_year_only_names_the_whole_cash_the_same_on_every_table():
    analysis = market_world()
    analysis["series"]["solidity"] = {"net_debt_own_cash": {"2021": cell(-1, "P½J")}}
    over_an_ev = [n for n in labels(market_table(analysis)) if "VE" in n or n.startswith("Rentabilidad")]
    assert over_an_ev and all(n.endswith(WHOLE_CASH) for n in over_an_ev), over_an_ev
    summary = summary_stub()
    summary["series"]["solidity"] = dict(summary["series"]["solidity"],
                                         net_debt_own_cash={"2021": cell(-1, "P½J")})
    named = [row.label for row in key_rows(summary)[1:5]]
    assert all(label.endswith(WHOLE_CASH) for label in named), named


def named_without_figure(table):
    """The net float is named below the table, with its reason: it has no figure in any year."""
    return any(line.startswith("- Sin dato en ningún año (") and "Float neto" in line.partition("): ")[2]
               for line in table.splitlines())


def test_the_missing_obligations_are_only_said_when_it_is_them_that_are_missing():
    stub = metrics_stub()
    stub["client_funds_years"] = [2023]
    stub["series"]["solidity"]["client_float"] = {
        "2023": cell(None, reason="missing_input:client_funds_assets@2023")}
    solidity = metrics_tables(stub)["metrics_solidity"]
    assert "| Float neto" not in solidity and named_without_figure(solidity)  # no figure: it leaves, named
    assert "las obligaciones con clientes no constan" not in solidity


def test_an_own_cash_is_still_read_when_the_only_client_funds_line_is_in_conflict():
    """Else the recorded figure drops out and the hint asks for `valor own-cash`, which refuses it."""
    firm = company(own_cash={"2023": ENTRY})
    out = analyse(firm, [*facts(), *facts_of({"client_funds_assets": {2023: CONFLICT}}, years=YEARS)],
                  quote(), FxBook({}), today=date(2024, 4, 5))
    assert out["market"].get("own_cash", {}).get("fiscal_year") == 2023
    assert "net_debt_own_cash" in out["series"]["solidity"]


def test_client_funds_tagged_zero_still_allow_an_own_cash():
    out = analyse(company(own_cash={"2023": ENTRY}),
                  [*facts(), *facts_of({"restricted_cash": {2023: 0}}, years=YEARS)], quote(), FxBook({}),
                  today=date(2024, 4, 5))
    assert "net_debt_own_cash" in out["series"]["solidity"]


def test_an_own_cash_of_an_older_year_counts_the_later_restricted_cash_as_client_funds():
    facts_ = [*facts(), *facts_of({"restricted_cash": {2021: 20, 2023: 20}}, years=YEARS)]
    out = analyse(company(own_cash={"2021": ENTRY}), facts_, quote(), FxBook({}), today=date(2024, 4, 5))
    assert out.get("client_funds_years") == [2021, 2023]
    assert has_client_funds(out, 2023)


def test_obligations_that_disagree_are_not_said_to_be_absent():
    out = analysed(client_funds_assets={y: 20 for y in (2021, 2022, 2023)},
                   client_funds_obligations={y: CONFLICT for y in YEARS})
    solidity = metrics_tables(out)["metrics_solidity"]
    assert named_without_figure(solidity)
    assert "las obligaciones con clientes no constan" not in solidity


# ---- Pluxee from its frozen reports: the float is read, but its asset line is not mapped -------------
REFUSED = "no se usa ROIC (ejercicio 2026) porque " + kf.REFUSAL_CLIENT_FUNDS_ROIC


ONLY_RESTRICTED = [*FLOAT[1][:3], "restricted_cash", *FLOAT[1][4:]]  # the assets, taken as restricted cash


@pytest.fixture(scope="module", params=[FLOAT[0], ONLY_RESTRICTED], ids=["obligations", "restricted"])
def partial(request, tmp_path_factory):
    world = Pluxee(tmp_path_factory.mktemp("pluxee-partial"), [request.param, ST_DEBT])
    return world, request.param == FLOAT[0]


def pluxee_analysis(world, **detail):
    company_ = replace(world.company, detail={
        **(world.company.detail or {}), "official_count": OFFICIAL, **detail})
    return company_, analyse(company_, world.all_facts, QUOTE, FxBook({}), today=date(2026, 11, 19))


def test_with_an_own_cash_the_first_page_never_shows_the_roic_of_one_year_that_the_float_moves(partial):
    world, _ = partial
    company_, out = pluxee_analysis(world, own_cash=PLX_OWN)
    text = summary_figures(out)
    assert REFUSED in text and "70,6" not in text
    assert kf.CFO_CLIENT_FUNDS_NOTE in text
    entry = type("Entry", (), {"company": company_, "quote": QUOTE, "facts": world.all_facts})
    assert header(entry, out)["client_funds"] is True
    solidity = metrics_tables(out)["metrics_solidity"]
    assert "| Float neto (fondos de clientes − obligaciones) |" in solidity or named_without_figure(solidity)


def test_without_an_own_cash_the_obligations_alone_are_client_funds_and_restricted_cash_is_not(partial):
    world, obligations = partial
    _, out = pluxee_analysis(world)
    assert has_client_funds(out, 2026) is obligations
    assert (REFUSED in summary_figures(out)) is obligations
