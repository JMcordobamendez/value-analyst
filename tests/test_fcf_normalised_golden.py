"""«FCF normalizado» on the frozen data (Plan 9, Task 17).

Every figure below is the one computed by hand from the filed figures of each company (the spec's table of
«Measured on the frozen data», recomputed with the rules of Part A), in millions of the reporting currency.
The one input that is not a filed figure is the maintenance capex: it is the engine's Greenwald estimate on
its own ``revenue`` line (for Walmart, its net sales), reproduced by hand from the same filed figures; the
rest is added up by hand. The engine's figure must agree to the thousandth where the hand figure is written
to the thousandth (the estimate has fractions) and to the unit where it is written as a whole number because
the statements are in whole millions. Micron 2021 (24 of gain on disposal, never read in print) is not
pinned.
"""

from __future__ import annotations

import io
import json
import shutil
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path

import pytest
from golden_support import golden_cache
from test_esef_golden import _cache as esef_cache
from test_pluxee_golden import Pluxee, run

from valor import cli
from valor.metrics.normalised import BRIDGE_ROWS

D = Decimal
M = 10**6
THOUSANDTH = D("0.0006")  # a figure written to the thousandth, as the probe printed it
INDITEX = "lei:549300TTCXZOGZM2EY83"
UNILEVER = "lei:549300MKFYEKVRWML317"

US = {
    "AAPL": {2021: "101214", 2022: "103258.522", 2023: "97555", 2024: "96628.628", 2025: "113964.968"},
    "KO": {2021: "8723", 2022: "9358.5", 2023: "9106.214", 2024: "8281.987", 2025: "11505.556"},
    "WMT": {2022: "13470.119", 2023: "11159.481", 2024: "12687.243", 2025: "14026.768", 2026: "14845.299"},
    "MU": {2022: "7497.144", 2023: "-5708", 2024: "4660", 2025: "12751", 2026: "89703"},
}
# The cash FCF (cash from operations less the lease principal less the maintenance capex), by hand from the
# filed figures: KO 2021 is 12,625 - 631 (half of the 1,262 of depreciation: the floor binds) = 11,994 and
# 2022 is 11,018 - 562.5 = 10,455.5; the other years add the estimate's fraction (growth capex over the
# average of PP&E to revenue times the rise of revenue). Walmart: 24,181 - 538 (finance lease principal)
# - 11,022.881 = 12,620.119 in the year to January 2022, and so on.
CASH = {
    "KO": {2021: "11994", 2022: "10455.5", 2023: "10339.214", 2024: "5015.987", 2025: "5480.556"},
    "WMT": {2022: "12620.119", 2023: "17763.481", 2024: "20290.243", 2025: "17339.768", 2026: "19937.299"},
}
# cash FCF over normalised, as the percent the spec prints to the unit (102, 92, 133, 95 ...), here to a
# tenth: the last five years, the last three, whether they are apart and the window shown. The ratio must be
# within 0.05 of it (Walmart's last three years are 138.518 %: 0.018 from a step of the rounded figure).
CONTRAST = {"AAPL": ("102.4", "100.9", False, "last5"), "KO": ("92.1", "72.1", True, "last3"),
            "WMT": ("132.9", "138.5", True, "last5"), "MU": ("95.3", "96.2", False, "last5")}
PERCENT_BAND = D("0.05")


class Folder:
    """A data folder of its own: a company fetched offline from a frozen cache."""

    def __init__(self, root: Path, cache: Path, *fetch: str):
        self.env = {"VALOR_DATA_DIR": str(root / "data"), "VALOR_OFFLINE": "1"}
        shutil.copytree(cache, root / "data" / "cache")
        code, out = self.run("fetch", *fetch, "--years", "12")
        assert code == 0, out

    def run(self, *argv: str) -> tuple[int, dict]:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(list(argv), env=self.env)
        return code, json.loads(buf.getvalue())

    def metrics(self, ref: str) -> dict:
        code, out = self.run("metrics", ref, "--years", "12")
        assert code == 0, out
        return out


def cell(out: dict, group: str, name: str, year: int) -> dict:
    return out["series"][group][name][str(year)]


def millions(out: dict, group: str, name: str, year: int) -> Decimal | None:
    value = cell(out, group, name, year)["value"]
    return None if value is None else D(value) / M


def assert_figures(out: dict, name: str, expected: dict[int, str], tolerance: Decimal = THOUSANDTH) -> None:
    for year, want in expected.items():
        got = millions(out, "cash", name, year)
        assert got is not None and abs(got - D(want)) <= tolerance, (name, year, got, want)


def bridge(out: dict, row: str, year: int) -> Decimal:
    """A row of the bridge as it enters the sum, in millions."""
    return D(cell(out, "fcf_bridge", row, year)["value"]) / M


@pytest.fixture(scope="module")
def by_ticker(tmp_path_factory):
    worlds = {}
    for ticker in US:
        folder = Folder(tmp_path_factory.mktemp(f"{ticker.lower()}-b"), golden_cache(ticker), ticker)
        worlds[ticker] = folder.metrics(ticker)
    return worlds


def test_the_figure_of_every_year_is_the_one_computed_by_hand_from_the_statements(by_ticker):
    for ticker, expected in US.items():
        assert_figures(by_ticker[ticker], "fcf_normalised", expected)


def test_the_cash_fcf_of_coca_cola_and_walmart_is_the_figure_of_the_spec_table_year_by_year(by_ticker):
    for ticker, expected in CASH.items():
        assert_figures(by_ticker[ticker], "fcf", expected)


def test_the_rows_of_the_bridge_add_up_to_the_figure_in_every_pinned_year(by_ticker):
    for ticker, expected in US.items():
        out = by_ticker[ticker]
        for year in expected:
            parts = [D(cell(out, "fcf_bridge", row, year)["value"]) for row in BRIDGE_ROWS]
            result = D(cell(out, "fcf_bridge", "result", year)["value"])
            figure = D(cell(out, "cash", "fcf_normalised", year)["value"])
            assert sum(parts) == result == figure, (ticker, year)


def test_the_total_capex_twin_is_never_above_the_figure_with_the_maintenance_capex(by_ticker):
    pairs = 0
    for ticker, out in by_ticker.items():
        for year in out["fiscal_years"]:
            low = millions(out, "cash", "fcf_normalised_total_capex", year)
            high = millions(out, "cash", "fcf_normalised", year)
            if low is not None and high is not None:
                pairs += 1
                assert low <= high, (ticker, year, low, high)
    assert pairs >= 20


def test_apple_has_nothing_to_add_back_and_its_bridge_is_profit_plus_depreciation_less_capex(by_ticker):
    apple = by_ticker["AAPL"]
    for year in (2021, 2023, 2025):
        for row in ("impairments", "disposal_gains", "discontinued_ops", "associates", "lease_principal"):
            assert bridge(apple, row, year) == 0, (row, year)
    assert (bridge(apple, "net_profit", 2023), bridge(apple, "da", 2023)) == (D(96995), D(11519))
    assert bridge(apple, "capex", 2023) == D(-10959)  # the floor is the whole capex that year


def test_coca_cola_2024_takes_the_largest_of_several_impairments_and_the_equity_result_net_of_dividends(
        by_ticker):
    ko = by_ticker["KO"]
    # 10,649 + 1,075 + 886 - 1,737 - 802 - 1,789.013 = 8,281.987
    expected = {"net_profit": D(10649), "da": D(1075), "impairments": D(886), "disposal_gains": D(-1737),
                "associates": D(-802), "lease_principal": D(0)}
    for row, want in expected.items():
        assert bridge(ko, row, 2024) == want, row
    assert abs(bridge(ko, "capex", 2024) + D("1789.013")) <= THOUSANDTH
    impairments = cell(ko, "fcf_bridge", "impairments", 2024)
    assert "impairments_largest_of_several" in impairments["notes"]  # 63, 886 and 6: nothing says nested
    assert "J" in impairments["mark"]


def test_walmart_adds_back_the_loss_on_a_disposal_that_the_statements_print_as_negative(by_ticker):
    wmt = by_ticker["WMT"]
    assert bridge(wmt, "disposal_gains", 2022) == D(433)  # GainLossOnSaleOfBusiness = -433: a loss
    assert bridge(wmt, "disposal_gains", 2023) == D(0)
    assert bridge(wmt, "lease_principal", 2026) == D(-891)  # the lease principal is charged once


def test_micron_adds_back_only_the_tagged_impairment_and_charges_no_principal_inside_its_debt(by_ticker):
    mu = by_ticker["MU"]
    assert bridge(mu, "impairments", 2023) == D(101)  # goodwill; the write-down of inventories is not read
    for year in (2022, 2023, 2024, 2025):
        row = cell(mu, "fcf_bridge", "lease_principal", year)
        assert D(row["value"]) == 0 and "leases_inside_debt" in row["notes"] and "J" in row["mark"], year
    assert bridge(mu, "associates", 2024) == D(11)  # the equity result is a loss of 11 and comes back


def test_the_contrast_of_each_company_is_the_one_of_the_spec_table(by_ticker):
    for ticker, (five, three, apart, shown) in CONTRAST.items():
        block = by_ticker[ticker]["fcf_contrast"]
        assert block["pair"] == "cash_vs_normalised", ticker
        for window, want in (("last5", five), ("last3", three)):
            percent = D(block[window]["ratio"]["value"]) * 100
            assert abs(percent - D(want)) < PERCENT_BAND, (ticker, window, percent)
        assert (block["apart"], block["shown"]) == (apart, shown), ticker
    ko = by_ticker["KO"]["fcf_contrast"]
    assert (ko["last5"]["apart"], ko["last3"]["apart"]) == (False, True)  # apart only by the last three years


@pytest.fixture(scope="module")
def plx(tmp_path_factory):
    world = Pluxee(tmp_path_factory.mktemp("pluxee-fcf"))
    code, out = run(world.env, "metrics", "PLX", "--years", "12")
    assert code == 0, out
    return out


def test_pluxee_has_the_figure_with_the_whole_capex_and_a_gap_where_the_maintenance_capex_is_needed(plx):
    assert_figures(plx, "fcf_normalised_total_capex", {2024: "105", 2025: "223", 2026: "202"})
    assert_figures(plx, "fcf_normalised_total_capex_before_leases", {2024: "115", 2025: "236", 2026: "218"})
    for year in (2024, 2025, 2026):  # `dep_ppe` is tagged only as a note
        for name in ("fcf_normalised", "fcf_normalised_before_leases"):
            gap = cell(plx, "cash", name, year)
            reason = f"missing_input:dep_ppe@{year}(note_only)"
            assert gap["value"] is None and gap["reason"] == reason, (name, year)


def test_pluxee_2024_bridge_pins_the_da_that_holds_the_impairments_and_the_sign_of_the_disposal(plx):
    assert cell(plx, "fcf_bridge", "result", 2024)["detail"]["which"] == "fcf_normalised_total_capex"
    expected = {"net_profit": D(139), "da": D(89), "impairments": D(0), "disposal_gains": D(3),
                "associates": D(0), "lease_principal": D(-10), "capex": D(-116), "result": D(105)}
    for row, want in expected.items():  # 139 + 89 + 3 - 10 - 116 = 105
        assert bridge(plx, row, 2024) == want, row
    assert "impairments_inside_da" in cell(plx, "fcf_bridge", "impairments", 2024)["notes"]
    assert bridge(plx, "disposal_gains", 2026) == D(-2)  # a gain of 2: the adjustment prints -2
    assert bridge(plx, "result", 2026) == D(202)


def test_pluxee_2024_leaves_the_66_millions_of_the_stake_unread_and_says_so(plx):
    figure = cell(plx, "cash", "fcf_normalised_total_capex", 2024)
    assert "J" in figure["mark"]
    assert any(note.startswith("possible_untagged_adjustment:GainsLossesOnDisposalsOfInvestments")
               for note in figure["notes"])  # the cash received for ePassi, an investing inflow, not a gain
    assert bridge(plx, "disposal_gains", 2024) == D(3)  # only the 3 of the cash-flow adjustment


def test_pluxee_contrast_is_the_simple_fcf_against_the_twin_with_the_whole_capex(plx):
    block = plx["fcf_contrast"]
    assert block["pair"] == "simple_vs_total_capex" and block["apart"] is True
    assert D("1.9") < D(block["last5"]["ratio"]["value"]) < D("2.0")  # 1,033 over 530: 195 %


@pytest.fixture(scope="module")
def inditex(tmp_path_factory):
    folder = Folder(tmp_path_factory.mktemp("inditex"), esef_cache("INDITEX"),
                    "549300TTCXZOGZM2EY83", "--isin", "ES0148396007")
    return folder.metrics(INDITEX)


def test_inditex_has_the_figure_only_with_the_whole_capex_and_before_leases(inditex):
    assert_figures(inditex, "fcf_normalised_total_capex_before_leases",
                   {2021: "5018", 2022: "5606", 2023: "6516", 2024: "6319", 2025: "6689"}, D(0))
    for year in range(2021, 2026):
        for name in ("fcf_normalised", "fcf_normalised_before_leases"):  # no maintenance capex to estimate
            assert cell(inditex, "cash", name, year)["value"] is None, (name, year)
        charged = cell(inditex, "cash", "fcf_normalised_total_capex", year)  # the principal is not tagged
        assert charged["value"] is None
        assert charged["reason"].startswith(f"missing_input:lease_principal_paid@{year}("), year
    assert inditex["fcf_contrast"] is None


FOUR_FIGURES = ("fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
                "fcf_normalised_total_capex_before_leases")


def recur_note(out: dict, year: int) -> dict[str, bool]:
    """For each of the four figures that has a value in ``year``: does it carry the note of habitual
    impairments?"""
    return {name: "impairments_recur" in cell(out, "cash", name, year)["notes"]
            for name in FOUR_FIGURES if cell(out, "cash", name, year)["value"] is not None}


def test_the_note_of_habitual_impairments_is_on_the_last_year_of_the_companies_that_have_them(
        by_ticker, inditex, plx):
    """A3 on the frozen data. Impairments above zero in three of the last five stored years, by hand from the
    statements: Coca-Cola 2021 to 2025 (78, 57, 46, 886 and 1 033 millions: the largest of the tagged ones
    each year), Micron 2022, 2023 and 2025 (63, 101 and 9: 2024 has none) and Inditex 2021 to 2025 (51, 28,
    24, 39 and 13). Apple, Walmart and Pluxee (whose D&A already holds them) have none. The note is on the
    figures of the last stored year only. Unilever (20-F) is not pinned: its last figure is a gap, and a gap
    carries no note; Diageo (20-F) has one stored figure."""
    for out, last in ((by_ticker["KO"], 2025), (by_ticker["MU"], 2026)):
        shown = recur_note(out, last)
        assert shown and all(shown.values()), (last, shown)
        assert not any(recur_note(out, last - 1).values()), last  # only the last stored year
    shown = recur_note(inditex, 2025)
    assert shown and all(shown.values()), shown  # the figure with the whole capex and before the leases
    assert not any(recur_note(inditex, 2024).values())
    for out, last in ((by_ticker["AAPL"], 2025), (by_ticker["WMT"], 2026), (plx, 2026)):
        shown = recur_note(out, last)
        assert shown and not any(shown.values()), (last, shown)


def test_unilever_and_diageo_20f_have_the_figure_of_2020_and_a_gap_after_it(tmp_path_factory):
    for ticker, want in (("UL", "6452"), ("DEO", "2237")):
        folder = Folder(tmp_path_factory.mktemp(ticker.lower()), golden_cache(ticker), ticker)
        out = folder.metrics(ticker)
        assert_figures(out, "fcf_normalised", {2020: want})
        later = cell(out, "cash", "fcf_normalised", 2021)
        assert later["value"] is None, ticker  # the principal or the capex is not tagged
        for year in (2023, 2024, 2025):  # Diageo's profit of those years has no concept; Unilever's
            assert cell(out, "cash", "fcf_normalised", year)["value"] is None, (ticker, year)


def test_diageo_esef_has_no_figure_in_any_year_because_it_does_not_tag_its_da_total(tmp_path):
    folder = Folder(tmp_path, esef_cache("DIAGEO"), "213800ZVIELEA55JMJ32", "--isin", "GB0002374006")
    out = folder.metrics("lei:213800ZVIELEA55JMJ32")
    for year in range(2022, 2027):  # the only D&A it tags is a combined one the mapping does not read
        for name in ("fcf_normalised", "fcf_normalised_total_capex"):
            gap = cell(out, "cash", name, year)
            assert gap["value"] is None, (name, year)
            assert gap["reason"] == f"missing_input:da_total@{year}(not_tagged)", (name, year)


def test_an_ifrs_filer_that_tags_its_principal_only_with_an_extension_has_a_gap_until_an_override(tmp_path):
    folder = Folder(tmp_path, esef_cache("UNILEVER"), "549300MKFYEKVRWML317", "--isin", "GB00BVZK7T90")
    before = folder.metrics(UNILEVER)
    for year in range(2021, 2026):  # 300 to 500 millions a year of rent that today's figure ignores
        gap = cell(before, "cash", "fcf_simple", year)
        assert gap["value"] is None, year
        assert gap["reason"] == f"missing_input:lease_principal_paid@{year}(not_tagged_ifrs_filer)", year
        assert cell(before, "cash", "fcf_normalised", year)["value"] is None  # `da_total` is not tagged
    extension = "ul:PaymentOfLeaseLiabilitiesIncludingCapitalOnlyClassifiedAsFinancingActivities"
    code, out = folder.run("override", UNILEVER, extension, "lease_principal_paid", "--from", "2021-12-31",
                           "--to", "2025-12-31", "--reason", "the principal of the lease liabilities, paid")
    assert code == 0, out
    code, out = folder.run("fetch", "549300MKFYEKVRWML317", "--isin", "GB00BVZK7T90", "--years", "12")
    assert code == 0, out
    after = folder.metrics(UNILEVER)
    for year in range(2021, 2026):
        assert cell(after, "cash", "fcf_simple", year)["value"] is not None, year
    code, accounts = folder.run("accounts", UNILEVER, "--years", "12")
    principal = {line["line_item"]: line["values"] for line in accounts["lines"]}["lease_principal_paid"]
    # the extension's 464 millions of 2021, paid out: stored negative, as every payment of the chart
    assert principal["2021"]["value"] == str(-464 * M)
    # 2021 by hand: 7,972 of cash from operations - 1,108 of PP&E - 232 of intangibles - 464 of principal
    assert D(cell(after, "cash", "fcf_simple", 2021)["value"]) == 6168 * M
