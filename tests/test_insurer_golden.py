"""The acceptance figures of the insurers phase 1 on frozen ESEF filings (spec of insurers, «Acceptance»).

The page values below were read in the reports and pages of «Acceptance figures and where they come from» of
the plan of the insurers; every expected figure was worked out by hand from the same pages and is never moved
to what the engine gives. Without the fixtures (``tools/capture_esef.py``) the tests are skipped, and with
``VALOR_REQUIRE_ESEF_GOLDEN=1`` they fail.
"""

from __future__ import annotations

import json
import os
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from insurer_support import record
from realestate_support import printed

from valor import cli, kinds, realestate, report
from valor import insurer as filed
from valor.analysis import analyse
from valor.calc import Grid
from valor.chart import load_ifrs
from valor.esef.client import EsefClient
from valor.esef.pipeline import fetch_esef
from valor.fx import FxBook
from valor.http import CachedFetcher
from valor.metrics import equity
from valor.metrics.insurer import acceptance
from valor.store import QuoteRow, Store

GOLDEN = Path(__file__).parent / "golden" / "esef"
TODAY = date(2026, 12, 27)
LDA = "95980079E2NBJT967T79"
ALM = "549300H4TGLJVZ6VTA48"


def fetched(folder: str, lei: str, root: Path, monkeypatch):
    """The store and the company as ``fetch --kind insurer`` leaves them from the frozen filings."""
    cache = GOLDEN / folder / "cache"
    if not cache.is_dir():
        message = f"no frozen ESEF fixture for {folder} (tools/capture_esef.py)"
        if os.environ.get("VALOR_REQUIRE_ESEF_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    fetcher = CachedFetcher(cache, offline=True)
    store = Store(root / "valor.sqlite")
    chart, mapping = load_ifrs()
    fetch_esef(store, EsefClient(fetcher), fetcher, root / "docs", chart, mapping, lei, fetched_on=TODAY,
               kind=kinds.INSURER, kind_reason="writes non-life business only")
    return store, store.company(f"lei:{lei}")


def recorded(company, entries):
    return replace(company, detail={**company.detail, "printed_measures": printed(*entries)})


def missing_of(store, company):
    g = Grid(store.facts(company.company_id), printed=company.detail.get("printed_measures"),
             insurance=company.detail.get("insurance"))
    return acceptance(g)


def analysed(store, company, price: str | None = None):
    kind = replace(realestate.kind_in(company), kind=kinds.INSURER, candidate=None).as_dict()
    company = replace(company, detail={**company.detail, "kind": kind})
    quote = None if price is None else QuoteRow(company.company_id, "2026-12-21T10:00:00", "agreed",
                                                Decimal(price), "EUR", "2026-12-21", None, {"reason": None})
    return analyse(company, store.facts(company.company_id), quote, FxBook({}), today=TODAY)


def near(cell, expected: str, *, points: bool = False) -> None:
    """The tolerance of the spec: 0.5 % of an amount, 0.1 points of a ratio."""
    assert cell["value"] is not None, cell["reason"]
    value, want = Decimal(cell["value"]), Decimal(expected)
    allowed = Decimal("0.001") if points else abs(want) * Decimal("0.005")
    assert abs(value - want) <= allowed, (value, want)


# ---- Línea Directa: thousands of euros, from the pages of SOURCES.md ---------------------------------------

SOLO = {"perimeter": "solo", "model": "standard_usp"}
YEARS = (2022, 2023, 2024, 2025)


def thousands(measure, year, figure, **given):
    return record(measure, year, figure * 1000, **given)


def percent(measure, year, figure, **qualifiers):
    return record(measure, year, Decimal(figure) / 100, figure=figure, **qualifiers)


def lda_records():
    rows = {  # reinsurance assets, finance, ceded, past claims, risk adjustment, written, combined, solvency
        2022: (21956, 425, 25865, 3866, -166, 946679, "95.9", "188"),
        2023: (31939, -4646, 23489, -30634, -6977, 973281, "104.1", "180"),
        2024: (34097, -8683, 24230, -2124, -88, 1019606, "94.7", "185"),
        2025: (29151, -4998, 27799, 18750, -1756, 1134670, "92.6", "183")}
    # the service result is before reinsurance: its sign is read on the page (ruling 27)
    reinsurance = {2022: -9404, 2023: -2914, 2024: -5399, 2025: -14163}
    out = []
    for y, (assets, finance, ceded, past, adjustment, written, combined, solvency) in rows.items():
        out += [
            thousands("reinsurance_assets", y, assets),
            record("insurance_assets", y, effect="absent"),
            record("reinsurance_liabilities", y, effect="absent"),
            thousands("insurance_finance_result", y, finance, rates="excluded"),
            thousands("reinsurance_expense", y, ceded),
            thousands("reinsurance_result", y, reinsurance[y]),
            thousands("past_claims_estimate", y, abs(past), effect="raises" if past > 0 else "lowers",
                      reinsurance="gross", reinsurers_part="not_given"),
            thousands("risk_adjustment_service_change", y, abs(adjustment), effect="lowers"),
            thousands("gross_written_premiums", y, written),
            percent("combined_ratio", y, combined, reinsurance="net", discounted="no", accounts="ifrs17",
                    denominator="accounts", other_expenses="out"),
            percent("risk_adjustment_confidence", y, "85"),
            percent("solvency_ratio", y, solvency, as_of=f"{y}-12-31", **SOLO),
            record("hybrid_capital", y, effect="absent"), record("hybrid_coupon", y, effect="absent"),
            record("non_attributable_expenses", y, effect="absent")]
    year_end = {"as_of": "2025-12-31", **SOLO}
    return [*out,
            thousands("insurance_liabilities", 2022, 610282),
            thousands("paa_liabilities", 2025, 853522),
            percent("loss_ratio", 2024, "72.6"), percent("expense_ratio", 2024, "22.1"),
            percent("loss_ratio", 2025, "71.6"), percent("expense_ratio", 2025, "21.0"),
            thousands("invested_assets", 2024, 1081421), thousands("invested_assets", 2025, 1217320),
            thousands("investment_result", 2025, 41785),
            record("shares_outstanding", 2024, 1088222647), record("shares_outstanding", 2025, 1087234079),
            record("share_repurchases", 2025, effect="absent"),
            thousands("own_funds", 2025, 440389, **year_end),
            thousands("solvency_requirement", 2025, 241191, **year_end),
            thousands("scr_deferred_tax_adjustment", 2025, 80397),
            thousands("valuation_adjustments", 2025, -3846)]


@pytest.fixture
def lda(tmp_path, monkeypatch):
    store, company = fetched("LINEADIRECTA", LDA, tmp_path, monkeypatch)
    return store, company


def test_linea_directa_fetched_alone_is_pending_and_recorded_is_accepted(lda):
    store, company = lda
    assert realestate.kind_in(company).candidate == {"kind": "insurer"}
    assert company.detail["sector"]["financial"] is True
    missing, refusal = missing_of(store, company)
    assert refusal is None and "los pasivos de 2025 medidos por el método" in missing[0]
    assert missing_of(store, recorded(company, lda_records())) == ([], None)


def test_linea_directa_figures(lda):
    store, company = lda
    found = analysed(store, recorded(company, lda_records()))
    block = found["insurer"]
    assert found["fiscal_years"] == list(YEARS)
    series = block["series"]
    ratios = {"2022": ("0.0401", "0.0042", None), "2023": ("-0.0398", "-0.0319", "-0.014"),
              "2024": ("0.0517", "-0.0021", "0.191"), "2025": ("0.0719", "0.0174", "0.225")}
    for y, (margin, points, roe) in ratios.items():
        near(series["underwriting_margin"][y], margin, points=True)
        near(series["past_claims_points"][y], points, points=True)
        if roe is None:
            assert series["insurer_roe"][y]["reason"].startswith("first_year_of_standard")
        else:
            near(series["insurer_roe"][y], roe, points=True)
    amounts = {"2022": (37130, 588326, 300331), "2023": (-38225, 683372, 313035),
               "2024": (51226, 733369, 358317), "2025": (77422, 824371, 404455)}
    for y, (result, held, capital) in amounts.items():
        near(series["underwriting_result"][y], str(result * 1000))
        near(series["float"][y], str(held * 1000))
        near(series["owners_equity"][y], str(capital * 1000))
    for y, cost in (("2023", "0.0674"), ("2024", "-0.0601"), ("2025", "-0.0930")):
        near(series["float_cost"][y], cost, points=True)
    assert series["float_cost"]["2022"]["reason"].startswith("first_year_of_standard")
    assert series["insurance_revenue_growth"]["2022"]["value"] is None
    near(series["insurance_revenue_growth"]["2023"], "0.0376", points=True)
    near(block["span"]["margin"], "0.0323", points=True)
    assert block["span"]["worst_year"] == "2023"
    near(series["investment_yield"]["2025"], "0.0364", points=True)
    near(series["insurer_payout"]["2025"], "0.525", points=True)
    near(series["book_per_share"]["2025"], "0.372")
    near(series["tbv_per_share"]["2025"], "0.322")
    near(series["solvency_without_deferred_tax"]["2025"], "1.369", points=True)
    assert block["confidence_fall"] is None and block["comparable_years"] == 4
    assert block["old_standard"], "the years before 2022 stay in their own table"


def percents(series: dict, years=YEARS) -> list[str | None]:
    """A ratio of each year as a percentage with one decimal; None where it has no figure."""
    found = (series.get(str(y), {}).get("value") for y in years)
    return [None if value is None else f"{Decimal(value) * 100:.1f}" for value in found]


def test_linea_directa_printed_figures(lda):
    store, company = lda
    block = analysed(store, recorded(company, lda_records()))["insurer"]
    series = block["series"]
    # the printed ratio comes out net of reinsurance on both sides, in the four years and in that way only
    ceded = {e["fiscal_year"]: Decimal(e["value"]) for e in lda_records()
             if e["measure"] == "reinsurance_expense"}
    formulas = []
    for y in YEARS:
        assert block["combined_checks"][str(y)]["reproduce"] == [filed.NET], y
        result = Decimal(series["underwriting_result"][str(y)]["value"])
        revenue = Decimal(series["insurance_revenue"][str(y)]["value"])
        formulas.append(f"{(1 - result / (revenue - ceded[y])) * 100:.2f}")
    assert formulas == ["95.87", "104.08", "94.70", "92.62"]
    assert percents(series["combined_ratio"]) == ["95.9", "104.1", "94.7", "92.6"]
    assert percents(series["loss_ratio"]) == [None, None, "72.6", "71.6"]
    assert percents(series["expense_ratio"]) == [None, None, "22.1", "21.0"]
    assert {y: check["agrees"] for y, check in block["parts_checks"].items()} == {"2024": True, "2025": True}
    assert percents(series["written_premiums_growth"]) == [None, "2.8", "4.8", "11.3"]
    assert percents(series["insurance_revenue_growth"]) == [None, "3.8", "3.2", "8.6"]
    assert percents(series["solvency_ratio"]) == ["188.0", "180.0", "185.0", "183.0"]
    g = Grid(store.facts(company.company_id))
    for y, profit in zip(YEARS, (63126, -4390, 64217, 85710), strict=True):
        near(equity.owners_profit(g, y).as_dict(), str(profit * 1000))


def test_the_tables_of_linea_directa_never_miss_its_sales(lda, monkeypatch, capsys):
    store, company = lda
    monkeypatch.setattr(cli, "with_printed", lambda company, rows: recorded(company, lda_records()))
    monkeypatch.setattr(cli, "printed_measures_for", lambda *args, **kwargs: [])
    env = {"VALOR_DATA_DIR": str(Path(store.path).parent), "VALOR_OFFLINE": "1"}
    assert cli.main(["report-tables", company.company_id], env=env) == 0
    out = json.loads(capsys.readouterr().out)
    tables = out.get("tables", out)
    assert report.NO_SALES_NOTE in tables["accounts_is"] and "Ingresos;" not in tables["accounts_is"]
    assert "en una aseguradora pueden recoger" in tables["accounts_bs"]
    everything = "".join(text for text in tables.values() if isinstance(text, str))
    for absent in ("Ventas (M", "en una inmobiliaria", "Restado del VE"):
        assert absent not in everything, absent


# ---- Alm. Brand: millions of Danish kroner, annual report 2024 ---------------------------------------------

GROUP = {"perimeter": "group", "model": "partial", "as_of": "2024-12-31"}


def millions(measure, year, figure, **given):
    return record(measure, year, figure * 10**6, **given)


def alm_records(*, base: bool = True):
    out = [millions("insurance_liabilities", 2024, 15410), millions("paa_liabilities", 2024, 15410),
           millions("insurance_service_expenses", 2024, 10980),
           millions("insurance_service_result", 2024, 1417), millions("reinsurance_result", 2024, -472),
           millions("reinsurance_assets", 2024, 296), record("insurance_assets", 2024, effect="absent"),
           record("reinsurance_liabilities", 2024, effect="absent"),
           millions("insurance_finance_result", 2024, -418, rates="joined"),
           percent("combined_ratio", 2024, "87.2", reinsurance="costs", discounted="yes", accounts="ifrs17",
                   denominator="own", other_expenses="out"),
           millions("reinsurance_expense", 2024, 1202),
           millions("past_claims_estimate", 2024, 157, effect="raises", reinsurance="net"),
           millions("risk_adjustment_service_change", 2024, 30, effect="raises"),
           percent("risk_adjustment_confidence", 2023, "71"),
           percent("risk_adjustment_confidence", 2024, "69"),
           millions("hybrid_capital", 2023, 397), millions("hybrid_capital", 2024, 397),
           millions("hybrid_coupon", 2024, 29, effect="raises"),
           record("share_repurchases", 2024, effect="absent"),
           record("shares_outstanding", 2024, 1_504_163_000),  # p. 136, at the year end
           millions("own_funds", 2024, 5650, **GROUP), millions("solvency_requirement", 2024, 3122, **GROUP)]
    return [*out, millions("combined_ratio_base", 2024, 11083)] if base else out


def test_alm_brand_figures(tmp_path, monkeypatch):
    store, company = fetched("ALMBRAND", ALM, tmp_path, monkeypatch)
    missing, refusal = missing_of(store, company)
    assert refusal is None and len(missing) == 2  # its insurance liabilities and the part under the PAA
    company = recorded(company, alm_records())
    assert missing_of(store, company) == ([], None)
    block = analysed(store, company)["insurer"]
    series = block["series"]
    near(series["underwriting_margin"]["2024"], "0.1101", points=True)
    near(series["float"]["2024"], str(15114 * 10**6))
    assert series["float_cost"]["2024"]["reason"] == "finance_result_not_split_and_portfolio_moved"
    near(series["past_claims_points"]["2024"], "0.0122", points=True)
    near(series["insurer_roe"]["2024"], "0.0563", points=True)
    near(series["insurer_payout"]["2024"], "1.134", points=True)
    # (13,403 - 397 hybrid - 9,457 intangibles, tagged as one total) / 1,504.163 million shares
    near(series["book_per_share"]["2024"], "8.647")
    near(series["tbv_per_share"]["2024"], "2.3595")
    assert block["confidence_fall"] == {"from": "0.71", "to": "0.69"}
    assert block["combined_checks"]["2024"]["reproduce"] == [filed.COSTS]
    # without its own base no definition gives 87.2 %: costs only over the revenue gives 89.0 %
    without = analysed(store, recorded(company, alm_records(base=False)))["insurer"]
    check = without["combined_checks"]["2024"]
    assert (check["reproduce"], check["declared_differs"], check["proven"]) == ([], False, False)
    result = Decimal(without["series"]["underwriting_result"]["2024"]["value"])
    revenue = Decimal(without["series"]["insurance_revenue"]["2024"]["value"])
    assert f"{(1 - result / revenue) * 100:.1f}" == "89.0"


# The four that give no analysis. Liabilities under the premium allocation approach: none is recorded but
# Mapfre's, which its filing tags only as two extensions of its own (5,796.2 + 13,548.8 million euros).
MIXED = [("COFACE", "96950025N07LTJYFSN57"), ("GJENSIDIGE", "5967007LIEEXZX6FAO47")]
MAPFRE, MAPFRE_PAA = "95980020140005693107", 19_345_000_000
REVO = "815600BF2EA41687F764"


@pytest.mark.parametrize(("folder", "lei"), MIXED)
def test_a_company_that_is_mostly_not_insurance_is_refused(tmp_path, monkeypatch, folder, lei):
    store, company = fetched(folder, lei, tmp_path, monkeypatch)
    refusal = missing_of(store, company)[1]
    assert refusal is not None and refusal[0] == "kind_refused" and refusal[2] == {"reason": "insurer_mixed"}


def test_mapfre_is_refused_for_the_part_under_the_premium_allocation_approach(tmp_path, monkeypatch):
    store, company = fetched("MAPFRE", MAPFRE, tmp_path, monkeypatch)
    missing, refusal = missing_of(store, company)
    assert refusal is None and len(missing) == 1  # only the part under the approach is not tagged
    company = recorded(company, [record("paa_liabilities", 2025, MAPFRE_PAA)])
    missing, refusal = missing_of(store, company)
    assert refusal is not None and refusal[0] == "kind_not_ready" and "48%" in refusal[1]


def test_revo_is_taken_for_an_insurer_and_waits_for_its_figures(tmp_path, monkeypatch):
    store, company = fetched("REVO", REVO, tmp_path, monkeypatch)
    missing, refusal = missing_of(store, company)
    assert refusal is None and len(missing) == 1  # the liabilities under the premium allocation approach
    g = Grid(store.facts(company.company_id), printed=None, insurance=company.detail.get("insurance"))
    total = g.v("total_liabilities", 2025).value
    issued = "ifrs-full:InsuranceContractsIssuedThatAreLiabilities"
    owed = Decimal(company.detail["insurance"]["2025"][issued])
    near({"value": str(owed / total), "reason": None}, "0.869", points=True)
