"""The second basis in ``analyse``: its keys, its numbers on Pluxee by hand, and that nothing else moves."""

import hashlib
import json
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from golden_support import fetch_and_read, golden_cache, stored_company, stored_facts
from metric_support import facts_of
from test_analysis import YEARS, company, facts, quote
from test_analysis_fcf_yields import NEW_OWN_KEYS
from test_pluxee_golden import FLOAT, OFFICIAL, QUOTE, M, Pluxee

from valor.analysis import analyse
from valor.fx import FxBook
from valor.store import QuoteRow

D = Decimal
# The digest of Apple's whole analysis (no own cash). Plan 9, Task 8 moved it: the output gained the four
# normalised figures of `series.cash`, the group `series.fcf_bridge` and the growth keys of the normalised
# figure, and lost `fcf_yoy`, `fcf_cagr*` and the old name of the mean; no figure of a key that stays moved.
# Task 9 moved it again (was b8eed6d5...): `market.yields` gained 19 keys (the five yields of the last year,
# the two simple ones of the year and the twelve ends of the six ranges); a key-by-key diff of the two
# outputs showed nothing else added, removed or changed.
# Task 10 moved it again (was 3930fb19...): the output gained the top-level block `fcf_contrast`; a
# key-by-key diff of the two outputs showed no other key added, removed or changed.
# Plan 10, part C moved it (was bf3828ba...): `series.cash` gained `wc_change` and `fcf_simple_ex_wc`;
# without those two keys the digest was the old one.
# The review of the kept price moved it (was 367a85b5...): `market.price.detail` gained `days_old` and
# `later_sessions`; without those two keys the digest was the old one.
# The closed days moved it (was 481c06e4...): only 1 January lies between the price and `today`, so
# `later_sessions` is now false; with that one value back to true the digest was the old one.
APPLE_DIGEST = "41a862cb65c6c2c01f6da1a2e26e248b85643105a864accfcb13876b1bdda01b"


def test_without_own_cash_the_analysis_is_what_it_was(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    firm = stored_company(tmp_path, "sec:0000320193")
    quote = QuoteRow(firm.company_id, "2024-01-02T10:00:00", "agreed", D("100"), "USD", "2023-12-31", None,
                     {"reason": None})
    out = analyse(firm, stored_facts(tmp_path, firm.company_id), quote, FxBook({}), today=date(2024, 1, 2))
    out.pop("fetched_on")  # the day of the capture, not a figure
    digest = hashlib.sha256(json.dumps(out, default=str).encode()).hexdigest()
    assert digest == APPLE_DIGEST, digest


ENTRY = {"id": 4, "amount": "30", "printed": "30", "scale": "units", "pdf_sha256": "ab" * 32,
         "pdf_page": 3, "exceeds_liquid": False}
YIELDS = {"fcf_yield_adjusted_own_cash_last5", "fcf_yield_conservative_own_cash_last5",
          "fcf_simple_yield_adjusted_own_cash_last5", "fcf_simple_yield_conservative_own_cash_last5"}


def run(**kw):
    """``test_analysis.run`` on facts that carry client funds in every year: an own cash is read only for a
    year in which the company has them (the record command refuses it otherwise)."""
    kw.setdefault("today", date(2024, 4, 5))
    firm = kw.pop("company", None) or company()
    return analyse(firm, funded(YEARS), kw.pop("quote", quote()), FxBook({}), **kw)


def close(a, b):
    assert abs(D(a) - D(b)) < D("1e-9"), (a, b)


def test_a_company_with_no_own_cash_gets_no_second_basis():
    out = run()
    assert not [k for k in out["series"]["solidity"] if "own_cash" in k]
    assert "own_cash" not in out["market"]


def test_the_net_debt_on_own_cash_is_the_debt_less_it_and_only_where_it_was_recorded():
    out = run(company=company(own_cash={"2023": ENTRY}))
    solidity = out["series"]["solidity"]
    debt, cover = solidity["net_debt_own_cash"], solidity["net_debt_own_cash_ebit"]
    assert D(debt["2023"]["value"]) == 70 and debt["2023"]["mark"] == "P½J"  # 100 of debt less 30
    close(D(cover["2023"]["value"]) * 50, D(solidity["net_debt_ebit"]["2023"]["value"]) * 70)  # same EBIT
    for year in ("2014", "2022"):
        for cells in (debt, cover):
            assert cells[year]["value"] is None and cells[year]["reason"] == "own_cash_not_recorded"
            assert cells[year]["status"] == "missing"
    assert D(solidity["net_debt"]["2023"]["value"]) == 50  # the first basis, untouched


def test_the_second_basis_is_given_for_the_years_shown_only():
    out = run(years=3, company=company(own_cash={"2023": ENTRY}))
    assert set(out["series"]["solidity"]["net_debt_own_cash"]) == {"2021", "2022", "2023"}


def test_the_market_block_on_own_cash_is_the_last_year_and_has_its_four_yields():
    out = run(company=company(own_cash={"2023": ENTRY}))
    assert "own_cash" in out["market"]
    block, market = out["market"]["own_cash"], out["market"]
    assert block["fiscal_year"] == 2023 and block["entry"]["id"] == 4
    assert D(block["cash"]["value"]) == 30 and block["cash"]["mark"] == "P½J"
    adjusted = block["ev"]["adjusted"]
    assert D(adjusted["value"]) == 1070  # 1,000 of market cap + 100 of debt - 30 (the first basis: 1,050)
    assert adjusted["mark"].startswith("Q") and "own_cash" in adjusted["notes"]
    close(D(block["ratios"]["ev_ebit"]["value"]) * 1050, D(market["ratios"]["ev_ebit"]["value"]) * 1070)
    assert set(block["yields"]) == YIELDS | NEW_OWN_KEYS
    close(D(block["yields"]["fcf_yield_adjusted_own_cash_last5"]["value"]) * 1070,
          D(market["yields"]["fcf_yield_adjusted_last5"]["value"]) * 1050)
    assert D(market["ev"]["adjusted"]["value"]) == 1050  # the first basis is still there, unchanged


def test_the_two_normalised_own_cash_yields_use_their_own_flow_and_their_own_ev():
    extra = facts_of({"lease_principal_paid": [-5] * 12, "total_liabilities": [300] * 12,
                      "lease_current": [2] * 12, "lease_noncurrent": [8] * 12}, years=YEARS)
    out = analyse(company(own_cash={"2023": ENTRY}), funded(YEARS) + extra, quote(), FxBook({}),
                  today=date(2024, 4, 5))
    norm, market = out["fcf_cash_means"], out["market"]
    assert D(norm["fcf_before_leases"]["last5"]["value"]) != D(norm["fcf"]["last5"]["value"])  # told apart
    block = market["own_cash"]
    for own_key, first_key, ev in (
            ("fcf_yield_adjusted_own_cash_last5", "fcf_yield_adjusted_last5", "adjusted"),
            ("fcf_yield_conservative_own_cash_last5", "fcf_yield_conservative_last5", "conservative")):
        own_ev, first_ev = D(block["ev"][ev]["value"]), D(market["ev"][ev]["value"])
        assert own_ev != first_ev
        close(D(block["yields"][own_key]["value"]) * own_ev,
              D(market["yields"][first_key]["value"]) * first_ev)


def test_a_record_of_an_older_year_gives_the_cell_but_not_the_market_block():
    out = run(company=company(own_cash={"2022": ENTRY}))
    cells = out["series"]["solidity"]["net_debt_own_cash"]
    assert D(cells["2022"]["value"]) == 70 and cells["2023"]["reason"] == "own_cash_not_recorded"
    assert "own_cash" not in out["market"]


def test_a_record_the_report_could_not_back_carries_the_note_that_says_so():
    out = run(company=company(own_cash={"2023": ENTRY | {"exceeds_liquid": True}}))
    assert out["market"]["own_cash"]["cash"]["notes"] == ["own_cash", "own_cash_exceeds_liquid"]
    assert "own_cash_exceeds_liquid" in out["series"]["solidity"]["net_debt_own_cash"]["2023"]["notes"]


def funded(years):
    """The synthetic facts plus restricted cash (a client funds line) in the given fiscal years only."""
    return [*facts(), *facts_of({"restricted_cash": {y: 20 for y in years}}, years=YEARS)]


def analysed_with(own, funds_years):
    firm = company(own_cash=own) if own else company()
    return analyse(firm, funded(funds_years), quote(), FxBook({}), today=date(2024, 4, 5))


def test_an_own_cash_record_of_a_company_that_has_no_client_funds_draws_nothing():
    from valor.report import market_table, metrics_tables, summary_figures

    out = analysed_with({"2023": ENTRY}, [])
    plain = analysed_with(None, [])
    assert not [k for k in out["series"]["solidity"] if "own_cash" in k]
    assert "own_cash" not in out["market"]
    assert out["series"] == plain["series"] and out["market"] == plain["market"]
    texts = [summary_figures(out), market_table(out), *metrics_tables(out).values()]
    assert not any("solo caja propia" in t or "Caja propia" in t for t in texts)
    assert summary_figures(out) == summary_figures(plain)


def test_a_record_counts_only_for_the_years_in_which_the_company_has_client_funds():
    out = analysed_with({"2022": ENTRY, "2023": ENTRY | {"id": 5}}, [2023])
    cells = out["series"]["solidity"]["net_debt_own_cash"]
    assert D(cells["2023"]["value"]) == 70
    assert cells["2022"]["value"] is None and cells["2022"]["reason"] == "own_cash_not_recorded"
    assert out["market"]["own_cash"]["entry"]["id"] == 5
    gone = analysed_with({"2022": ENTRY, "2023": ENTRY | {"id": 5}}, [2022])  # funds in 2022 only
    assert D(gone["series"]["solidity"]["net_debt_own_cash"]["2022"]["value"]) == 70
    assert gone["series"]["solidity"]["net_debt_own_cash"]["2023"]["reason"] == "own_cash_not_recorded"
    assert "own_cash" not in gone["market"]  # the last year has a record but no client funds
    only_old = analysed_with({"2022": ENTRY}, [2023])
    assert not [k for k in only_old["series"]["solidity"] if "own_cash" in k]
    assert "own_cash" not in only_old["market"]


# ---- Pluxee, by hand from the frozen ESEF reports ------------------------------------------------
ST_DEBT = ["override", "PLX", "plx:CurrentBorrowingsAndFinancialDebts", "st_debt", "--from", "2026-08-31",
           "--to", "2026-08-31", "--reason", "current borrowings: the short-term debt of the balance sheet"]
PLX_OWN = {"2026": {"id": 1, "amount": "548000000", "printed": "548", "scale": "millions",
                    "pdf_sha256": "ab" * 32, "pdf_page": 4, "exceeds_liquid": False}}


@pytest.fixture(scope="module")
def pluxee_full(tmp_path_factory):
    return Pluxee(tmp_path_factory.mktemp("pluxee-own-cash"), [*FLOAT, ST_DEBT])


def test_pluxee_on_own_cash_by_hand(pluxee_full):
    # 2026 (millions of euros, frozen ESEF): st_debt 137 (override) + lt_debt 1,089 = 1,226 of financial debt;
    # EBIT 295; own cash 548 (the figure of the annual report's page, here a stand-in); market cap
    # 137,640,289 shares x 20 = 2,752.805780; minorities 104; no temporary equity; total liabilities
    # 5,938; obligations to clients 3,906; FCF simple 312 / 397 / 324 (2024 to 2026), before leases
    # 322 / 410 / 340 (the lease principal of those years: 10 / 13 / 16).
    company_ = replace(pluxee_full.company, detail={
        **(pluxee_full.company.detail or {}), "official_count": OFFICIAL, "own_cash": PLX_OWN})
    out = analyse(company_, pluxee_full.all_facts, QUOTE, FxBook({}), today=date(2026, 11, 19))
    solidity = out["series"]["solidity"]
    assert D(solidity["net_debt_own_cash"]["2026"]["value"]) == 678 * M  # 1,226 - 548
    assert solidity["net_debt_own_cash"]["2026"]["mark"] == "P½J"
    cover = D(solidity["net_debt_own_cash_ebit"]["2026"]["value"])
    assert cover.quantize(D("0.0001")) == D("2.2983")  # 678 / 295
    assert solidity["net_debt_own_cash"]["2025"]["reason"] == "own_cash_not_recorded"
    assert D(solidity["net_debt"]["2026"]["value"]) == -80 * M  # first basis: 1,226 - 1,306, all its cash
    block = out["market"]["own_cash"]
    assert D(block["ev"]["adjusted"]["value"]) == D("3534805780")  # 2,752.805780 + 1,226 + 104 - 548
    conservative = D(block["ev"]["conservative"]["value"])
    assert conservative == D("4340805780")  # 2,752.805780 + 5,938 - 3,906 + 104 - 548
    assert block["ev"]["adjusted"]["mark"] == "QP½J"
    assert D(block["ratios"]["ev_ebit"]["value"]).quantize(D("0.0001")) == D("11.9824")  # 3,534.805780 / 295
    yields = block["yields"]
    assert yields["fcf_yield_adjusted_own_cash_last5"]["value"] is None  # no maintenance capex to build it
    simple = D(yields["fcf_simple_yield_adjusted_own_cash_last5"]["value"])
    assert simple.quantize(D("0.000001")) == D("0.097412")  # (312 + 397 + 324) / 3 = 344.333 over 3,534.806
    before = D(yields["fcf_simple_yield_conservative_own_cash_last5"]["value"])
    assert before.quantize(D("0.000001")) == D("0.082320")  # (322 + 410 + 340) / 3 = 357.333 over 4,340.806
    assert D(out["market"]["ev"]["adjusted"]["value"]) == D("2776805780")  # the first basis did not move


def test_pluxee_with_no_own_cash_record_gets_no_second_basis_at_all(pluxee_full):
    company_ = replace(pluxee_full.company, detail={
        **(pluxee_full.company.detail or {}), "official_count": OFFICIAL})
    out = analyse(company_, pluxee_full.all_facts, QUOTE, FxBook({}), today=date(2026, 11, 19))
    assert "own_cash" not in out["market"]
    assert not [k for k in out["series"]["solidity"] if "own_cash" in k]
    assert not [k for k in out["market"]["yields"] if "own_cash" in k]
    assert not [k for k in out["market"]["ev"] if "own_cash" in k]
