import json
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pdf_support import Page, make_pdf

from valor import printed
from valor.model import Fact, Source, Status
from valor.printed import (
    PrintedMeasureError,
    add_printed_measure,
    catalogue,
    printed_measures_for,
    remove_printed_measure,
    signed,
    with_printed,
)
from valor.store import Company, Store

LEI = "lei:959800TESTMERLIN0001"
TODAY = date(2026, 12, 22)
NOTE = "Amounts as presented in the consolidated annual accounts of the group."


def page(title, *rows):
    return Page(title=title, years=None, note=NOTE, rows=tuple((label, value, None) for label, value in rows))


# page 1: loans by year in thousands; 2: bonds in millions; 3: a second calendar; 4: ratios and others;
# 5: passages of words
PAGES = [
    page("Borrowings in thousands",
         ("Loans falling due in the first year", "42,462"),
         ("Loans falling due in the second year", "1,313"),
         ("Loans falling due in the third year", "726,500"),
         ("Total financial debt of the group", "4,967,543"),
         ("Total debt equal to the maturities", "2,070,275")),
    page("Bonds in millions",
         ("Bonds falling due in the first year", "800"),
         ("Bonds falling due in the second year", "500")),
    page("Maturities in thousands",
         ("Loans maturing within three years", "94,172"),
         ("Notes falling due shortly after", "16,958"),
         ("Other debts falling due then", "11,947"),
         ("Bond extended after the close", "28,310")),
    page("Key figures",
         ("Average cost of the debt", "2.69%"),
         ("Occupancy of the office portfolio", "96,23%"),
         ("Loan to value of the group", "57,6 %"),
         ("Weighted average diluted shares", "18.335.482"),
         ("Change in value of the properties", "(406)"),
         ("Revaluation of the investment property", "-493,846"),
         ("Net asset value per share", "15.36"),
         ("Net tangible assets of the shareholders", "8,660"),
         ("A cost nobody can pay", "269%"),
         ("Development margin of the year", "(2.5%)"),
         ("The same loss printed without its sign", "406"),
         ("Result after an empty cell -", "77"),
         ("A rate below nothing", "-269%")),
    page("Events and definitions",
         ("On 4 February the bond was extended to December 2030", None),
         ("On 4 February the bond was extended to December 2028", None),
         ("On 4 February the bond was extended to December 2029", None),
         ("The average cost is interest over mean debt", None),
         ("Joint ventures are shown below the operating result", None),
         ("On 4 February the bond was extended for longer", None)),
]
LOANS = ["Loans falling due in the first year 42,462", "Loans falling due in the second year 1,313",
         "Loans falling due in the third year 726,500"]
BONDS = ["Bonds falling due in the first year 800", "Bonds falling due in the second year 500"]
CALENDAR = ["Loans maturing within three years 94,172", "Notes falling due shortly after 16,958",
            "Other debts falling due then 11,947"]
EXTENDED = "Bond extended after the close 28,310"
EVENT = "On 4 February the bond was extended to December 2030"
DEFINITION = "The average cost is interest over mean debt"
COST = "Average cost of the debt 2.69%"
TOTAL = "Total financial debt of the group 4,967,543"


def facts(years=(2024, 2025)):
    return [Fact(LEI, "revenue", y, f"{y}-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(1))
            for y in years]


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Merlin", ticker="MRL", currency="EUR"))
    yield s
    s.close()


@pytest.fixture(scope="module")
def pdf(tmp_path_factory):
    return make_pdf(tmp_path_factory.mktemp("pdf") / "annual.pdf", PAGES)


def add(store, pdf, measure="total_debt", **changes):
    args = dict(company_id=LEI, measure=measure, fiscal_year=2025, pdf=pdf, facts=facts(), today=TODAY,
                reporting_currency="EUR", reason="printed in the accounts")
    if measure == "total_debt":
        args |= dict(value="4967543", scale="thousands", page=1, quotes=[TOTAL])
    return add_printed_measure(store, **(args | changes))


def accepted(store, pdf, measure="total_debt", **changes):
    """``add`` where a refusal is the failure of the test."""
    try:
        return add(store, pdf, measure, **changes)
    except PrintedMeasureError as exc:
        pytest.fail(f"refused: {exc.code}: {exc}")


def refused(store, pdf, code, measure="total_debt", **changes):
    before = printed_measures_for(store, LEI, include_removed=True)
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, measure, **changes)
    assert caught.value.code == code, str(caught.value)
    assert printed_measures_for(store, LEI, include_removed=True) == before
    return str(caught.value)


def cost(**changes):
    return dict(value="2.69", page=4, quotes=[COST], definition=DEFINITION, definition_page=5) | changes


# ---- the catalogue -----------------------------------------------------------------------------------

GROUPS = {
    "debt": ["total_debt", "total_leases", "company_net_debt", "debt_due_3y", "average_debt_cost", "ltv",
             "jv_net_debt_share"],
    "result": ["fair_value_change", "jv_result_in_operating_result", "disposal_and_bargain_gains",
               "epra_earnings", "shareholder_distributions", "rent_result", "development_result",
               "development_one_off_sales", "development_margin", "impairments", "financial_value_change",
               "tax_on_adjustments", "jv_adjustments", "minority_adjustments", "hybrid_coupon",
               "trading_margin", "trading_sales", "trading_cost", "company_ffo", "dividends_paid",
               "share_repurchases", "net_interest_income", "gross_income", "loan_impairment",
               "operating_costs", "regulatory_charges", "rote_printed", "efficiency_printed"],
    "value": ["nav", "nav_per_share", "minority_property", "net_initial_yield", "diluted_shares", "occupancy",
              "development_inventory", "order_book", "insurance_liabilities", "hybrid_capital",
              "shares_outstanding",
              "customer_loans", "bad_loans", "bad_loan_base", "bad_loan_ratio", "credit_provisions",
              "coverage_printed", "refinanced_loans", "foreclosed_net", "cet1_capital",
              "risk_weighted_assets", "cet1_ratio_printed", "cet1_requirement", "lcr", "nsfr",
              "insured_deposits", "bonds_book", "bonds_fair_value", "bond_hedges"],
    "underwriting": ["insurance_service_expenses", "insurance_service_result", "reinsurance_result",
                     "reinsurance_assets", "insurance_assets", "reinsurance_liabilities", "paa_liabilities",
                     "non_attributable_expenses", "insurance_finance_result", "combined_ratio",
                     "reinsurance_expense", "combined_ratio_base", "loss_ratio", "expense_ratio",
                     "gross_written_premiums"],
    "reserves": ["past_claims_estimate", "risk_adjustment_confidence", "risk_adjustment_service_change"],
    "capital": ["invested_assets", "investment_result", "solvency_ratio", "own_funds", "solvency_requirement",
                "solvency_ratio_unadjusted", "scr_deferred_tax_adjustment", "valuation_adjustments"]}
# read by a later task of the banks plan (the check, the block or the tables of a bank)
READ_LATER = {"rote_printed", "efficiency_printed", "refinanced_loans", "nsfr", "insured_deposits"}
DEFINED = {"company_net_debt", "average_debt_cost", "ltv", "jv_net_debt_share", "rent_result",
           "development_result", "development_one_off_sales", "development_margin", "nav", "nav_per_share",
           "occupancy", "development_inventory", "order_book", "net_initial_yield", "company_ffo"}
DEFINED |= {"combined_ratio", "operating_costs", "regulatory_charges", "rote_printed",
            "efficiency_printed", "bad_loans", "bad_loan_base", "bad_loan_ratio",
            "credit_provisions", "coverage_printed", "insured_deposits"}
# the terms that take the profit to the FFO (spec of 2026-12-27), besides the two of the operating result
FFO_EFFECTS = ["impairments", "financial_value_change", "tax_on_adjustments", "jv_adjustments",
               "minority_adjustments", "hybrid_coupon", "trading_margin"]
EFFECTS = {"fair_value_change", "jv_result_in_operating_result", "disposal_and_bargain_gains",
           "development_one_off_sales", *FFO_EFFECTS,
           "past_claims_estimate", "risk_adjustment_service_change"}
FRACTIONS = {"average_debt_cost", "bad_loan_ratio", "cet1_ratio_printed", "cet1_requirement",
             "combined_ratio", "coverage_printed", "development_margin", "efficiency_printed",
             "expense_ratio", "lcr", "loss_ratio", "ltv",
             "net_initial_yield", "nsfr", "occupancy", "risk_adjustment_confidence",
             "rote_printed", "solvency_ratio", "solvency_ratio_unadjusted"}


def test_the_catalogue_is_the_90_measures_of_the_specs():
    found = catalogue()
    assert len(found) == 90 and sorted(found) == sorted(m for group in GROUPS.values() for m in group)
    for group, ids in GROUPS.items():
        assert [m for m, d in found.items() if d.group == group] == ids
    assert {m for m, d in found.items() if d.needs_definition} == DEFINED
    assert {m for m, d in found.items() if d.effect} == EFFECTS
    assert {m for m, d in found.items() if d.unit == "fraction"} == FRACTIONS
    assert {m for m, d in found.items() if d.unit == "shares"} == {"diluted_shares", "shares_outstanding"}
    assert {m for m, d in found.items() if d.unit == "per_share"} == {"nav_per_share"}
    assert all(d.unit == "money" for m, d in found.items()
               if m not in FRACTIONS | {"diluted_shares", "shares_outstanding", "nav_per_share"})
    assert all(d.id == m and d.label_es and d.read_by for m, d in found.items())


def test_every_measure_of_the_catalogue_is_read_by_the_code():
    src = Path(printed.__file__).parent
    readers = [src / "metrics" / "real_estate.py", src / "metrics" / "blocks.py", src / "metrics" / "ffo.py",
               src / "report.py", src / "keyfigures.py", src / "metrics" / "equity.py",
               src / "metrics" / "insurer.py", src / "metrics" / "bank.py", src / "bank.py"]
    code = "".join(p.read_text(encoding="utf-8") for p in readers if p.is_file())
    assert [m for m in catalogue() if m not in READ_LATER and f'"{m}"' not in code] == []


# ---- one figure --------------------------------------------------------------------------------------

def test_money_is_stored_in_units_of_the_reporting_currency(store, pdf):
    row = add(store, pdf)
    assert row.value == Decimal("4967543000") and str(row.value) == "4967543000"
    assert row.currency == "EUR" and row.effect is None and row.active
    assert row.printed == (printed.Part("4967543", 1, "thousands"),)
    assert printed_measures_for(store, LEI) == [row]


def test_the_entry_has_these_keys(store, pdf):
    row = add(store, pdf)
    assert row.as_entry() == {
        "id": row.id, "measure": "total_debt", "fiscal_year": 2025, "value": "4967543000", "effect": None,
        "currency": "EUR", "printed": [{"figure": "4967543", "page": 1, "scale": "thousands"}],
        "quotes": [TOTAL], "definition": None, "definition_page": None, "basis": None, "appraiser": None,
        "holders": None, "later": None, "pdf_sha256": row.pdf_sha256, "pdf_path": row.pdf_path,
        "reason": "printed in the accounts"}
    assert len(row.pdf_sha256) == 64 and row.pdf_path == str(pdf.resolve())


def test_with_printed_puts_each_entry_under_its_year_and_measure(store, pdf):
    company = store.company("MRL")
    assert with_printed(company, []) is company
    old = add(store, pdf, fiscal_year=2024)
    row = add(store, pdf)
    detail = with_printed(company, printed_measures_for(store, LEI)).detail["printed_measures"]
    assert set(detail) == {"2024", "2025"} and detail["2024"]["total_debt"]["id"] == old.id
    entry = detail["2025"]["total_debt"]
    assert entry["value"] == "4967543000" and "pdf_path" not in entry and entry["id"] == row.id


@pytest.mark.parametrize("measure, value, quote, stored", [
    ("average_debt_cost", "2.69", COST, "0.0269"),
    ("occupancy", "96.23", "Occupancy of the office portfolio 96,23%", "0.9623"),
    ("ltv", "57.6", "Loan to value of the group 57,6 %", "0.576")])
def test_a_percentage_is_typed_as_printed_and_stored_as_a_fraction(store, pdf, measure, value, quote,
                                                                   stored):
    row = add(store, pdf, measure, **cost(value=value, quotes=[quote]))
    assert str(row.value) == stored and row.currency is None
    assert row.printed == (printed.Part(value, 4, None),)


def test_a_percentage_over_100_is_refused(store, pdf):
    refused(store, pdf, "printed_measure_out_of_range", "average_debt_cost",
            **cost(value="269", quotes=["A cost nobody can pay 269%"]))


def test_a_percentage_takes_no_scale(store, pdf):
    refused(store, pdf, "usage", "average_debt_cost", **cost(scale="thousands"))
    assert add(store, pdf, "average_debt_cost", **cost(scale="units")).value == Decimal("0.0269")


def test_diluted_shares_are_read_whole_and_are_whole(store, pdf):
    quote = "Weighted average diluted shares 18.335.482"
    row = add(store, pdf, "diluted_shares", value="18335482", scale="units", page=4, quotes=[quote])
    assert row.value == Decimal("18335482") and row.currency is None
    refused(store, pdf, "usage", "diluted_shares", fiscal_year=2024, value="18335482.5", scale="units",
            page=4, quotes=[quote])


@pytest.mark.parametrize("value, quote", [
    ("406", "Change in value of the properties (406)"),
    ("493846", "Revaluation of the investment property -493,846")])
def test_the_minus_and_the_parentheses_are_not_the_sign_the_effect_is(store, pdf, value, quote):
    common = dict(value=value, scale="thousands", page=4, quotes=[quote])
    up = accepted(store, pdf, "fair_value_change", effect="raises", **common)
    down = accepted(store, pdf, "fair_value_change", effect="lowers", fiscal_year=2024, **common)
    assert up.value == down.value == Decimal(value) * 1000
    assert signed(up.as_entry()) == Decimal(value) * 1000
    assert signed(down.as_entry()) == -Decimal(value) * 1000


def test_signed_of_a_figure_without_effect_is_the_figure(store, pdf):
    assert signed(add(store, pdf).as_entry()) == Decimal("4967543000")


def test_absent_has_a_passage_and_no_figure(store, pdf):
    passage = "Joint ventures are shown below the operating result"
    refused(store, pdf, "usage", "jv_result_in_operating_result", effect="absent", page=5, quotes=[])
    refused(store, pdf, "usage", "jv_result_in_operating_result", effect="absent", page=5, quotes=[passage],
            value="5")
    refused(store, pdf, "usage", "jv_result_in_operating_result", effect="absent", page=5, quotes=[passage],
            parts=["1@5", "2@5"])
    row = add(store, pdf, "jv_result_in_operating_result", effect="absent", page=5, quotes=[passage])
    assert row.value is None and row.currency is None and row.printed == (printed.Part(None, 5, None),)
    assert signed(row.as_entry()) == 0


def test_an_absent_defined_measure_needs_no_definition(store, pdf):
    row = add(store, pdf, "development_one_off_sales", effect="absent", page=5,
              quotes=["Joint ventures are shown below the operating result"])
    assert row.definition is None


@pytest.mark.parametrize("measure, changes", [
    ("fair_value_change", dict(value="406", scale="thousands")),                     # no --effect
    ("total_debt", dict(effect="raises")),                                           # an effect nobody asks
    ("total_debt", dict(basis="nta")), ("total_debt", dict(appraiser="CBRE")),
    ("total_debt", dict(holders="parent")),
    ("total_debt", dict(value=None)), ("total_debt", dict(scale=None)), ("total_debt", dict(page=None)),
    ("total_debt", dict(value="-4967543")), ("total_debt", dict(value="0")),
    ("total_debt", dict(value="49,67,543")),
    ("total_debt", dict(value="1.0005", scale="thousands")),
    ("total_debt", dict(reason=" ")), ("total_debt", dict(fiscal_year=1899)),
    ("total_debt", dict(quotes=[])), ("total_debt", dict(quotes=["Total 4,967,543"])),
    ("total_debt", dict(definition="The average cost is interest over mean debt")),
    ("total_debt", dict(later_until=2030)), ("total_debt", dict(scale="lakhs"))])
def test_a_wrong_form_is_a_usage_error(store, pdf, measure, changes):
    if measure == "fair_value_change":
        changes = dict(page=4, quotes=["Change in value of the properties (406)"]) | changes
    refused(store, pdf, "usage", measure, **changes)


@pytest.mark.parametrize("changes, code", [
    (dict(quotes=["Total financial debt of the group 4,967,544"]), "printed_measure_quote_not_on_page"),
    (dict(value="967543"), "printed_measure_figure_not_quoted"),
    (dict(page=9), "printed_measure_pdf_unreadable"),
    (dict(fiscal_year=2020), "printed_measure_year_not_stored"),
    (dict(measure="total_debts"), "printed_measure_unknown"),
    (dict(currency="GBP"), "printed_measure_currency"),
    (dict(reporting_currency=None), "printed_measure_currency"),
    (dict(company_id="lei:nobody"), "printed_measure_unknown_company")])
def test_a_refused_measure_writes_nothing(store, pdf, tmp_path, changes, code):
    folder = tmp_path / "docs"
    folder.mkdir()
    measure = changes.pop("measure", "total_debt")
    changes = dict(value="4967543", scale="thousands", page=1, quotes=[TOTAL],
                   url="https://example.com/r.pdf", folder=folder) | changes
    refused(store, pdf, code, measure, **changes)
    assert store.conn.execute("SELECT count(*) FROM document").fetchone()[0] == 0
    assert list(folder.iterdir()) == []


def test_the_stated_currency_of_the_company_is_accepted(store, pdf):
    assert add(store, pdf, currency="EUR").currency == "EUR"


def test_a_page_with_no_text_layer_is_refused(store, tmp_path):
    scan = make_pdf(tmp_path / "scan.pdf", [replace(PAGES[0], text_layer=False)])
    refused(store, scan, "printed_measure_no_text_layer")


def test_a_defined_measure_needs_its_definition_and_the_passage_on_its_page(store, pdf):
    refused(store, pdf, "printed_measure_no_definition", "average_debt_cost",
            **cost(definition=None, definition_page=None))
    refused(store, pdf, "usage", "average_debt_cost", **cost(definition_page=None))
    refused(store, pdf, "usage", "average_debt_cost", **cost(definition="Cost ... over debt"))
    refused(store, pdf, "printed_measure_quote_not_on_page", "average_debt_cost",
            **cost(definition_page=4))
    row = add(store, pdf, "average_debt_cost", **cost())
    assert row.definition == DEFINITION and row.definition_page == 5


def test_one_active_entry_per_company_measure_and_year(store, pdf):
    first = add(store, pdf)
    refused(store, pdf, "printed_measure_exists")
    removed = remove_printed_measure(store, LEI, first.id)
    assert removed.removed_at and not removed.active and printed_measures_for(store, LEI) == []
    second = add(store, pdf)
    assert second.id != first.id and printed_measures_for(store, LEI) == [second]
    assert [r.id for r in printed_measures_for(store, LEI, include_removed=True)] == [first.id, second.id]
    with pytest.raises(PrintedMeasureError) as caught:
        remove_printed_measure(store, LEI, first.id)
    assert caught.value.code == "printed_measure_not_found"
    with pytest.raises(PrintedMeasureError):
        remove_printed_measure(store, "lei:other", second.id)


# ---- parts -------------------------------------------------------------------------------------------

def due(**changes):
    return dict(parts=["94172@3", "16958@3", "11947@3"], scale="thousands", quotes=CALENDAR) | changes


def test_parts_are_added_and_kept(store, pdf):
    row = add(store, pdf, "debt_due_3y", **due())
    assert row.value == Decimal("123077000")
    assert row.printed == (printed.Part("94172", 3, "thousands"), printed.Part("16958", 3, "thousands"),
                           printed.Part("11947", 3, "thousands"))


def test_a_part_carries_its_own_scale_and_its_own_page(store, pdf):
    parts = ["42462@1:thousands", "1313@1:thousands", "726500@1:thousands", "800@2:millions",
             "500@2:millions"]
    row = add(store, pdf, "debt_due_3y", parts=parts, quotes=LOANS + BONDS)
    assert row.value == Decimal("2070275000")
    assert [(p.page, p.scale) for p in row.printed] == [(1, "thousands")] * 3 + [(2, "millions")] * 2


@pytest.mark.parametrize("changes, code", [
    # the part of page 2 is printed in no passage of that page
    (dict(parts=["94172@3", "16958@2"]), "printed_measure_figure_not_quoted"),
    (dict(parts=["94172@3", "16959@3"]), "printed_measure_figure_not_quoted"),
    (dict(parts=["94172@3", "16958@3"], quotes=CALENDAR[:2] + ["This is on no page"]),
     "printed_measure_quote_not_on_page"),
    (dict(parts=["94172@3"]), "usage"),
    (dict(parts=["94172@3"] * 9), "usage"),
    (dict(value="5"), "usage"),
    (dict(page=3), "usage"),
    (dict(parts=["94172", "16958@3"]), "usage"),
    (dict(parts=["94172@3:lakhs", "16958@3"]), "usage"),
    (dict(scale=None), "usage")])
def test_parts_that_do_not_hold_are_refused(store, pdf, changes, code):
    refused(store, pdf, code, "debt_due_3y", **due(**changes))


def test_parts_are_not_added_for_a_percentage(store, pdf):
    refused(store, pdf, "usage", "ltv", **cost(value=None, page=None, parts=["2.69@4", "2.69@4"]))


# ---- what happened after the close -------------------------------------------------------------------

def later(**changes):
    return due(quotes=CALENDAR + [EXTENDED], later="28310@3", later_quote=EVENT, later_page=5,
               later_until=2030) | changes


def test_later_is_kept_beside_the_figure_which_does_not_change(store, pdf):
    row = add(store, pdf, "debt_due_3y", **later())
    assert row.value == Decimal("123077000")
    assert row.as_entry()["later"] == {
        "amount": "28310000", "figure": "28310", "page": 3, "scale": "thousands", "quote": EVENT,
        "quote_page": 5, "until": 2030}
    assert printed_measures_for(store, LEI) == [row]


def test_the_new_year_is_after_the_three_years(store, pdf):
    def event(year):
        return f"On 4 February the bond was extended to December {year}"

    refused(store, pdf, "printed_measure_later_too_soon", "debt_due_3y",
            **later(later_until=2028, later_quote=event(2028)))
    assert add(store, pdf, "debt_due_3y",
               **later(later_until=2029, later_quote=event(2029))).later.until == 2029


@pytest.mark.parametrize("changes, code", [
    (dict(later_quote=None), "usage"), (dict(later_page=None), "usage"), (dict(later_until=None), "usage"),
    (dict(later=None), "usage"),
    (dict(later="94172000@3"), "printed_measure_later_exceeds"),
    (dict(later="28311@3"), "printed_measure_figure_not_quoted"),
    (dict(later_quote="On 4 February the bond was extended for longer"), "printed_measure_year_not_quoted"),
    (dict(later_page=4), "printed_measure_quote_not_on_page")])
def test_a_later_that_does_not_hold_is_refused(store, pdf, changes, code):
    if code == "printed_measure_later_exceeds":
        changes |= dict(parts=None, value="11947", page=3, quotes=CALENDAR + [EXTENDED], later="28310@3")
    refused(store, pdf, code, "debt_due_3y", **later(**changes))


def test_later_is_of_debt_due_only(store, pdf):
    refused(store, pdf, "usage", later="4967543@1", later_quote=EVENT, later_page=5, later_until=2030)


# ---- the maturities against the total ----------------------------------------------------------------

def total(value):
    quote = {"2070275": "Total debt equal to the maturities 2,070,275", "4967543": TOTAL,
             "726500": "Loans falling due in the third year 726,500"}[value]
    return dict(value=value, quotes=[quote])


def maturities():
    return dict(parts=["42462@1", "1313@1", "726500@1", "800@2:millions", "500@2:millions"],
                scale="thousands", quotes=LOANS + BONDS)


def test_the_debt_due_is_not_larger_than_the_total_in_either_order(store, pdf):
    small = add(store, pdf, **total("726500"))
    refused(store, pdf, "due_exceeds_total", "debt_due_3y", **maturities())
    remove_printed_measure(store, LEI, small.id)
    add(store, pdf, "debt_due_3y", **maturities())
    refused(store, pdf, "due_exceeds_total", **total("726500"))
    assert accepted(store, pdf, **total("2070275")).value == Decimal("2070275000")  # equal is accepted


def test_the_total_of_another_year_says_nothing(store, pdf):
    add(store, pdf, fiscal_year=2024, **total("726500"))
    assert accepted(store, pdf, "debt_due_3y", **maturities()).value == Decimal("2070275000")


# ---- nav ---------------------------------------------------------------------------------------------

def nav(**changes):
    return dict(value="8660", scale="millions", page=4,
                quotes=["Net tangible assets of the shareholders 8,660"], definition=DEFINITION,
                definition_page=5, basis="nta", appraiser="CBRE", holders="parent") | changes


def test_nav_says_what_it_is(store, pdf):
    row = add(store, pdf, "nav", **nav())
    assert (row.basis, row.appraiser, row.holders) == ("nta", "CBRE", "parent")
    assert row.value == Decimal("8660000000")


@pytest.mark.parametrize("changes", [dict(holders=None), dict(basis=None), dict(appraiser=None),
                                     dict(appraiser=" "), dict(basis="epra"), dict(holders="some")])
def test_nav_without_what_it_is_is_refused(store, pdf, changes):
    refused(store, pdf, "usage", "nav", **nav(**changes))


def per_share(**changes):
    return dict(value="15.36", page=4, quotes=["Net asset value per share 15.36"], definition=DEFINITION,
                definition_page=5, basis="nta", appraiser="CBRE") | changes


def test_nav_per_share_is_in_euros_and_has_no_holders(store, pdf):
    refused(store, pdf, "usage", "nav_per_share", **per_share(holders="parent"))
    refused(store, pdf, "usage", "nav_per_share", **per_share(basis=None))
    refused(store, pdf, "per_share_currency_later", "nav_per_share", **per_share(reporting_currency="GBP"))
    refused(store, pdf, "per_share_currency_later", "nav_per_share", **per_share(currency="GBP"))
    refused(store, pdf, "per_share_currency_later", "nav_per_share",
            **per_share(reporting_currency="GBP", currency="EUR"))  # nothing is converted
    row = add(store, pdf, "nav_per_share", **per_share())
    assert str(row.value) == "15.36" and row.currency == "EUR"


# ---- the document ------------------------------------------------------------------------------------

def test_the_pdf_is_stored_as_a_document_with_its_address(store, pdf, tmp_path):
    folder, report = tmp_path / "docs", {}
    folder.mkdir()
    row = add(store, pdf, url="https://example.com/r.pdf", published="2026-10-29", folder=folder,
              report=report)
    assert report == {"document": "stored"}
    assert store.conn.execute("SELECT url FROM document").fetchone()["url"] == f"pdf:{row.pdf_sha256}"
    add(store, pdf, fiscal_year=2024, url="https://example.com/r.pdf", folder=folder, report=report)
    assert report == {"document": "already stored"}
    refused(store, pdf, "printed_measure_document_conflict", "debt_due_3y",
            url="https://example.com/other.pdf", folder=folder, **due())


def test_a_url_without_a_folder_is_refused(store, pdf):
    refused(store, pdf, "printed_measure_no_folder", url="https://example.com/r.pdf")


def test_a_refusal_after_the_copy_leaves_no_file(store, pdf, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    add(store, pdf)
    refused(store, pdf, "printed_measure_exists", url="https://example.com/r.pdf", folder=folder)
    assert list(folder.iterdir()) == []
    assert store.conn.execute("SELECT count(*) FROM document").fetchone()[0] == 0


def test_a_total_recorded_meanwhile_is_seen_under_the_write_lock(store, pdf, tmp_path, monkeypatch):
    folder = tmp_path / "docs"
    folder.mkdir()
    real = printed._document

    def racing(*args):  # another command records the total while this one copies its PDF
        add(store, pdf, **total("726500"))
        return real(*args)

    monkeypatch.setattr(printed, "_document", racing)
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, "debt_due_3y", url="https://example.com/r.pdf", folder=folder, **maturities())
    assert caught.value.code == "due_exceeds_total"
    assert [r.measure for r in printed_measures_for(store, LEI)] == ["total_debt"]
    assert store.conn.execute("SELECT count(*) FROM document").fetchone()[0] == 0
    assert list(folder.iterdir()) == []  # the copy this call made is gone


def test_the_stored_row_reads_back_whole(store, pdf):
    row = add(store, pdf, "debt_due_3y", now=datetime(2026, 12, 22, 9, 0), **later())
    assert row.created_at == "2026-12-22T09:00:00"
    raw = store.conn.execute("SELECT * FROM printed_measure").fetchone()
    assert json.loads(raw["quotes"]) == CALENDAR + [EXTENDED] and raw["value"] == "123077000"


# ---- a loss or a net cash ----------------------------------------------------------------------------

LOSS = "Change in value of the properties (406)"
MINUS_LOSS = "Revaluation of the investment property -493,846"
MARGIN = "Development margin of the year (2.5%)"


def loss(**changes):
    return dict(value="406", scale="thousands", page=4, quotes=[LOSS]) | changes


def margin(**changes):
    return dict(value="2.5", page=4, quotes=[MARGIN], definition=DEFINITION, definition_page=5) | changes


def test_the_measures_that_can_be_below_zero():
    assert {m.id for m in catalogue().values() if m.negative} == {
        "company_net_debt", "epra_earnings", "rent_result", "development_result", "development_margin",
        "company_ffo", "insurance_service_result", "reinsurance_result", "insurance_finance_result",
        "investment_result", "valuation_adjustments", "rote_printed", "bond_hedges",
        "loan_impairment", "regulatory_charges"}


@pytest.mark.parametrize("measure", FFO_EFFECTS)
def test_a_term_of_the_ffo_is_recorded_with_its_effect(store, pdf, measure):
    common = dict(value="406", scale="thousands", page=4, quotes=["Change in value of the properties (406)"])
    refused(store, pdf, "usage", measure, **common)  # without --effect the sign would be lost
    row = accepted(store, pdf, measure, effect="lowers", **common)
    assert signed(row.as_entry()) == Decimal("-406000")


def test_a_term_of_the_ffo_the_report_denies_is_absent_with_its_passage(store, pdf):
    passage = "Joint ventures are shown below the operating result"
    row = accepted(store, pdf, "impairments", effect="absent", page=5, quotes=[passage])
    assert row.value is None and signed(row.as_entry()) == 0


@pytest.mark.parametrize("measure, value, quote", [
    ("trading_sales", "406", "The same loss printed without its sign 406"),
    ("trading_cost", "406", "Change in value of the properties (406)")])  # a cost in parentheses is no loss
def test_the_sales_and_the_cost_of_the_buildings_sold_are_plain_figures(store, pdf, measure, value, quote):
    common = dict(value=value, scale="thousands", page=4, quotes=[quote])
    refused(store, pdf, "usage", measure, effect="raises", **common)
    assert accepted(store, pdf, measure, **common).value == Decimal("406000")


def test_the_ffo_of_the_company_needs_its_definition_and_can_be_a_loss(store, pdf):
    refused(store, pdf, "printed_measure_no_definition", "company_ffo", negative=True, **loss())
    row = accepted(store, pdf, "company_ffo", negative=True, definition=DEFINITION, definition_page=5,
                   **loss())
    assert row.value == Decimal("-406000")


def test_a_loss_is_recorded_below_zero(store, pdf):
    row = accepted(store, pdf, "epra_earnings", negative=True, **loss())
    assert row.value == Decimal("-406000") and row.printed == (printed.Part("406", 4, "thousands"),)
    assert row.as_entry()["value"] == "-406000" and signed(row.as_entry()) == Decimal("-406000")
    assert printed_measures_for(store, LEI) == [row]


def test_a_negative_margin_is_a_fraction_below_zero(store, pdf):
    row = accepted(store, pdf, "development_margin", negative=True, **margin())
    assert str(row.value) == "-0.025"


def test_parts_below_zero_are_added_and_negated(store, pdf):
    row = accepted(store, pdf, "company_net_debt", negative=True, parts=["94172@3", "16958@3"],
                   scale="thousands", quotes=CALENDAR[:2], definition=DEFINITION, definition_page=5)
    assert row.value == Decimal("-111130000")


@pytest.mark.parametrize("measure, form", [
    ("epra_earnings", loss()),
    ("epra_earnings", loss(value="493846", quotes=[MINUS_LOSS])),
    ("development_margin", margin())])
def test_a_figure_printed_only_as_negative_asks_for_the_flag(store, pdf, measure, form):
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, measure, **form)
    assert caught.value.code == "printed_measure_negative" and "--negative" in str(caught.value)
    assert printed_measures_for(store, LEI) == []


@pytest.mark.parametrize("value, quotes", [
    ("406", [LOSS, "The same loss printed without its sign 406"]),  # one printing has no minus
    ("77", ["Result after an empty cell - 77"])])                    # a dash on its own is an empty cell
def test_a_figure_also_printed_without_a_minus_needs_no_flag(store, pdf, value, quotes):
    assert accepted(store, pdf, "epra_earnings", **loss(value=value, quotes=quotes)).value > 0


@pytest.mark.parametrize("measure, form", [
    ("total_debt", loss()), ("average_debt_cost", cost())])
def test_negative_is_for_the_measures_that_can_be(store, pdf, measure, form):
    refused(store, pdf, "usage", measure, negative=True, **form)


@pytest.mark.parametrize("measure", ["total_debt", "minority_property"])
def test_a_measure_that_cannot_be_negative_takes_a_figure_in_parentheses(store, pdf, measure):
    assert accepted(store, pdf, measure, **loss()).value == Decimal("406000")


def test_a_negative_percentage_keeps_its_range(store, pdf):
    refused(store, pdf, "printed_measure_out_of_range", "development_margin", negative=True,
            **margin(value="269", quotes=["A rate below nothing -269%"]))


# ---- a typed mark that may be of thousands is never guessed ------------------------------------------


@pytest.mark.parametrize("measure, form, ways", [
    ("total_debt", dict(value="4.967.543"), ("4967543",)),
    ("total_debt", dict(value="42.462", quotes=LOANS[:1]), ("42462", "42.4620")),
    ("total_debt", dict(value="42,462", quotes=LOANS[:1]), ("42462", "42.4620")),
    ("average_debt_cost", cost(value="2.690"), ("2690", "2.6900")),
    ("debt_due_3y", dict(parts=["42.462@1", "1313@1"], scale="thousands", quotes=LOANS[:2]),
     ("42462", "42.4620")),
    ("debt_due_3y", dict(value="42462", scale="thousands", page=1, quotes=LOANS[:1], later="42.462@1",
                         later_quote=EVENT, later_page=5, later_until=2030), ("42462", "42.4620"))])
def test_a_typed_mark_that_may_be_of_thousands_is_refused(store, pdf, measure, form, ways):
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, measure, **form)
    assert caught.value.code == "usage" and all(way in str(caught.value) for way in ways)
    assert printed_measures_for(store, LEI) == []


@pytest.mark.parametrize("value, stored", [("4,967,543", "4967543000"), ("42462.0", "42462000")])
def test_what_is_unambiguous_is_typed_as_before(store, pdf, value, stored):
    quotes = [TOTAL] if "," in value else LOANS[:1]
    assert str(accepted(store, pdf, value=value, quotes=quotes).value) == stored


# ---- parts of mixed signs ----------------------------------------------------------------------------

SIGNS = [page("Parts of both signs", ("Borrowings from the banks of the group", "500"),
              ("Cash at the banks of the group", "(120)"), ("Costs of arranging the loans", "(12)"),
              ("Other cash of the group", "(15)"))]
BANKS, CASH = "Borrowings from the banks of the group 500", "Cash at the banks of the group (120)"


@pytest.mark.parametrize("measure, changes", [
    ("company_net_debt", dict(definition=DEFINITION, definition_page=2)),
    ("company_net_debt", dict(definition=DEFINITION, definition_page=2, negative=True)),
    ("total_debt", dict(value=None, page=None)),
    ("fair_value_change", dict(effect="lowers"))])
def test_parts_of_mixed_signs_are_refused(store, tmp_path, measure, changes):
    pdf = make_pdf(tmp_path / "signs.pdf", [*SIGNS, PAGES[4]])
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, measure, parts=["500@1", "120@1"], scale="thousands", quotes=[BANKS, CASH], **changes)
    assert caught.value.code == "printed_measure_negative"
    assert "total the document prints" in str(caught.value) and "leave it out" in str(caught.value)
    assert printed_measures_for(store, LEI) == []


# ---- the sign of a figure whose quotation cuts its bracket -------------------------------------------


@pytest.mark.parametrize("quote", [
    "Change in value of the properties (406",
    "406) Revaluation of the investment property"])
def test_a_quotation_that_cuts_the_bracket_still_asks_for_negative(store, pdf, quote):
    refused(store, pdf, "printed_measure_negative", "epra_earnings", **loss(quotes=[quote]))


# ---- messages ----------------------------------------------------------------------------------------


def message_of(store, pdf, measure="total_debt", **changes):
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, measure, **changes)
    return str(caught.value)


@pytest.mark.parametrize("value", ["-406", "(406)"])
def test_a_typed_sign_names_the_flag_the_measure_takes(store, pdf, value):
    said = message_of(store, pdf, "epra_earnings", **loss(value=value))
    assert "--negative" in said and "--effect" not in said
    said = message_of(store, pdf, "fair_value_change", effect="lowers", **loss(value=value))
    assert "--effect" in said and "--negative" not in said
    said = message_of(store, pdf, **loss(value=value))
    assert "--effect" not in said and "--negative" not in said


def test_a_passage_on_no_page_of_the_parts_names_them_all(store, pdf):
    said = message_of(store, pdf, "debt_due_3y", parts=["42462@1", "800@2"], scale="thousands",
                      quotes=["Loans falling due in the frist year 42,462", BONDS[0]])
    assert "pages 1, 2" in said and "frist" in said


def test_a_figure_not_quoted_says_the_page_and_how_to_type_a_group(store, pdf):
    said = message_of(store, pdf, "debt_due_3y", parts=["42462@1", "800@1"], scale="thousands",
                      quotes=LOANS[:2])
    assert "page 1" in said and "U+00A0" in said


def test_a_company_without_currency_is_told_to_fetch(store, pdf):
    said = message_of(store, pdf, reporting_currency=None)
    assert "no reporting currency" in said and "None" not in said


# ---- refusals that had no test -----------------------------------------------------------------------


@pytest.mark.parametrize("measure, changes", [
    ("average_debt_cost", cost(currency="EUR")),
    ("diluted_shares", dict(value="18335482", scale="units", page=4, currency="EUR",
                            quotes=["Weighted average diluted shares 18.335.482"])),
    ("average_debt_cost", cost(value="0"))])
def test_no_currency_on_a_ratio_and_no_zero_percentage(store, pdf, measure, changes):
    refused(store, pdf, "usage", measure, **changes)


def test_no_more_quotations_than_three_or_the_figures(store, pdf):
    refused(store, pdf, "usage", quotes=[TOTAL, *LOANS])


@pytest.mark.parametrize(("line", "value", "negative"), [
    ("Total financial debt Note 7 493,846", "493846", False),
    ("Value change of the properties Note 7 -493,846", "493846", True),
])
def test_a_figure_after_the_number_of_a_note_is_read_where_the_page_groups_with_that_mark(
        store, tmp_path, line, value, negative):
    noted = make_pdf(tmp_path / "noted.pdf", [Page(title="Debt", years=None, note=NOTE, rows=(
        (line, None, None), ("Total of the group in all", "4,967,543", None)))])
    measure = "fair_value_change" if negative else "total_debt"
    extra = {"effect": "lowers", "negative": False} if negative else {}
    accepted(store, noted, measure, value=value, scale="thousands", page=1, quotes=[line], **extra)


@pytest.mark.parametrize("parts", [False, True])
def test_a_quotation_on_no_page_of_the_figures_names_the_command_that_shows_one(store, pdf, parts):
    extra = {"value": None, "page": None, "parts": ["42462@1", "800@2"]} if parts else {}
    with pytest.raises(PrintedMeasureError) as caught:
        add(store, pdf, quotes=["Words that no page prints"], scale="thousands", **extra)
    assert f'valor pdf-text "{pdf}" --page 1' in str(caught.value)


@pytest.mark.parametrize("definition", [
    COST,                                    # the sentence of the figure itself
    "average cost of the debt 2.69 %.",     # the same, typed otherwise
    "Total financial debt 143.334 130.984",  # a row of figures: four words
])
def test_a_definition_that_tells_nothing_is_refused(store, pdf, definition):
    message = refused(store, pdf, "printed_measure_definition_not_text", "average_debt_cost",
                      **cost(definition=definition))
    assert "what is counted and what is not" in message


def test_a_definition_of_five_words_that_is_no_quotation_is_accepted(store, pdf):
    assert add(store, pdf, "average_debt_cost", **cost()).definition == DEFINITION


TOTALS_PAGE = Page(title="Assets", years=None, note=NOTE,
                   rows=(("Total of the group in all", "4,967,543", None),))


def test_a_figure_after_a_note_number_takes_the_mark_the_document_proves(store, tmp_path):
    line = "Value change of the properties Note 7 493,846"
    noted = make_pdf(tmp_path / "noted.pdf", [
        Page(title="Result", years=None, note=NOTE, rows=((line, None, None),)),
        TOTALS_PAGE])
    accepted(store, noted, "fair_value_change", value="493846", scale="thousands", page=1, quotes=[line],
             effect="raises")


def test_a_negative_printing_does_not_hide_the_positive_one_after_a_note_number(store, tmp_path):
    lines = ["Net debt of the company Note 7 493,846", "Net debt in the cash flow statement (493,846)"]
    definition = "The net debt is the financial debt less the cash"
    noted = make_pdf(tmp_path / "noted.pdf", [
        Page(title="Debt", years=None, note=NOTE, rows=tuple((t, None, None) for t in [*lines, definition])),
        TOTALS_PAGE])
    accepted(store, noted, "company_net_debt", value="493846", scale="thousands", page=1, quotes=lines,
             definition=definition, definition_page=1)


# ---- a definition that is the sentence of the figure cut short (M4) ----------------------------------

FIGURE_SENTENCE = "The average cost of the debt of the group was 2.69% at the close"


@pytest.mark.parametrize(("definition", "refusal"), [
    ("The average cost of the debt of the group was 2.69%", True),
    ("average cost of the debt of the group was 2.69 %", True),
    ("The average cost of the debt of the group", False),  # inside the quotation, without the figure
    ("The average cost counts every loan at 2.69% of them", False),  # the figure, and no part of it
])
def test_a_definition_that_holds_the_figure_and_is_part_of_its_quotation_is_refused(
        store, tmp_path, definition, refusal):
    report = make_pdf(tmp_path / "def.pdf", [Page(title="Debt", years=None, note=NOTE, rows=tuple(
        (line, None, None) for line in (FIGURE_SENTENCE,
                                        "The average cost counts every loan at 2.69% of them",
                                        "The average cost of the debt of the group")))])
    record = dict(value="2.69", page=1, quotes=[FIGURE_SENTENCE], definition=definition, definition_page=1)
    if refusal:
        refused(store, report, "printed_measure_definition_not_text", "average_debt_cost", **record)
    else:
        accepted(store, report, "average_debt_cost", **record)


def test_a_printed_figure_refused_for_a_mark_nobody_proves_says_so(store, tmp_path):
    line = "Value change of the properties Note 7 493,846"
    noted = make_pdf(tmp_path / "noted.pdf", [Page(title="Result", years=None, note=NOTE,
                                                   rows=((line, None, None),))])
    said = refused(store, noted, "printed_measure_figure_not_quoted", "fair_value_change", value="493846",
                   scale="thousands", page=1, quotes=[line], effect="raises")
    assert "neither page 1 nor the rest of the document proves that the comma" in said


def test_a_definition_that_is_a_quotation_without_the_figure_is_refused(store, tmp_path):
    said = "The average cost of the debt of the group"
    report = make_pdf(tmp_path / "two.pdf", [Page(title="Debt", years=None, note=NOTE, rows=(
        (FIGURE_SENTENCE, None, None), (said, None, None)))])
    refused(store, report, "printed_measure_definition_not_text", "average_debt_cost", value="2.69", page=1,
            quotes=[FIGURE_SENTENCE, said], definition=said, definition_page=1)


def _nav(**changes):
    return cost(basis="nta", appraiser="CBRE") | changes


@pytest.mark.parametrize("changes, said", [
    ({"reason": "printed\nin the accounts"}, "--reason is one line"),
    ({"reason": "r" * 1001}, "--reason has 1001 characters"),
    ({"appraiser": "CB\rRE"}, "--appraiser is one line"),
    ({"appraiser": "C" * 121}, "--appraiser has 121 characters"),
    ({"definition": "what the company\u2028says that it measures"}, "--definition is one line"),
    ({"definition": "word " * 300}, "--definition has 1500 characters"),
])
def test_a_free_text_of_a_record_is_one_line_of_a_sane_length(store, pdf, changes, said):
    with pytest.raises(PrintedMeasureError, match=said) as caught:
        add(store, pdf, "nav_per_share", **_nav(**changes))
    assert caught.value.code == "usage"
    assert printed_measures_for(store, LEI, include_removed=True) == []


def test_a_free_text_as_long_as_the_limit_is_recorded(store, pdf):
    assert accepted(store, pdf, reason="r" * 1000).reason == "r" * 1000


def test_a_count_checked_against_a_tagged_figure_holds_no_diluted_shares(store, pdf):
    row = accepted(store, pdf, "diluted_shares", value="42462", scale="thousands", page=1,
                   quotes=["Loans falling due in the first year 42,462"])
    with store.atomic() as db:
        db.execute("INSERT INTO share_count (company_id, ordinary, treasury, as_of, pdf_sha256, pdf_path,"
                   " pdf_page, quotes, reason, reference, created_at) VALUES (?,1,0,'2025-12-31','0','x',1,"
                   " '[]','r','{\"basis\": \"shares_basic\", \"fiscal_year\": 2025}','x')", (LEI,))
    try:
        removed = remove_printed_measure(store, LEI, row.id)
    except PrintedMeasureError as exc:
        pytest.fail(f"refused: {exc}")
    assert removed.removed_at


# ---- a definition taken from a row of a table ----------------------------------------------------------

APM_NET = "Net financial debt of the group 4,500 4,800"
APM = Page(title="Alternative measures", years=None, note=NOTE, rows=tuple((t, None, None) for t in [
    APM_NET,
    "Gross financial debt of the group 5,100 5,300",
    "Loan to value of all the assets (%) 31.5% 40.3%",
    "Short term deposits of the group (1) - (250)",
    "Net debt means the gross debt less cash at 31 December 2025",
    "Net debt takes off the cash and deposits 4,500 4,800",
    "Average balance of the two years 2025 2024",
    "Reference dates of the balances of the group 31.12.2025 31.12.2024",
    "The measure adds every loan of the group to it",
    "500 1,000",
    "Loans between 500 1,000 thousand are counted in the measure",
    "Bank loans of the group at the year end 3,000",
    "Bonds of the group at the year end 1,500",
    "Total of the group in all 4,967,543",
]))


def net(definition):
    return dict(value="4500", scale="thousands", page=1, quotes=[APM_NET], definition=definition,
                definition_page=1)


@pytest.fixture
def apm(tmp_path):
    return make_pdf(tmp_path / "apm.pdf", [APM, TOTALS_PAGE])


@pytest.mark.parametrize("definition", [
    "Gross financial debt of the group 5,100 5,300",           # another row, typed with its figures
    "Loan to value of all the assets (%) 31.5% 40.3%",
    "Gross financial debt of the group",                       # the label of another row, figures left out
])
def test_a_definition_that_is_another_row_of_a_table_is_refused(store, apm, definition):
    said = refused(store, apm, "printed_measure_definition_not_text", "company_net_debt", **net(definition))
    assert "row of a table" in said


@pytest.mark.parametrize("definition", [
    "Net debt means the gross debt less cash at 31 December 2025",  # a date is no column
    "Net debt takes off the cash and deposits",                # the row of the figure recorded says it
    "Average balance of the two years",                        # a heading of years is no row of figures
    "Reference dates of the balances of the group",            # nor are dates written with points
    "The measure adds every loan of the group to it",          # the figures of the next line are not its own
    "Loans between 500 1,000 thousand are counted in the measure",  # two thresholds inside a sentence
])
def test_a_definition_in_words_or_beside_the_figure_it_defines_is_accepted(store, apm, definition):
    assert add(store, apm, "company_net_debt", **net(definition)).definition == definition


def test_the_row_of_a_measure_recorded_by_parts_prints_their_sum(store, apm):
    definition = "Net debt takes off the cash and deposits"      # followed by 4,500, the sum of the parts
    record = net(definition) | dict(value=None, page=None, parts=["3000@1", "1500@1"], quotes=[
        "Bank loans of the group at the year end 3,000", "Bonds of the group at the year end 1,500"])
    assert accepted(store, apm, "company_net_debt", **record).definition == definition


def test_parts_of_two_scales_have_no_printed_sum(store, apm):
    record = net("Net debt takes off the cash and deposits") | dict(
        value=None, page=None, parts=["3000@1:thousands", "1500@1:millions"], quotes=[
            "Bank loans of the group at the year end 3,000", "Bonds of the group at the year end 1,500"])
    refused(store, apm, "printed_measure_definition_not_text", "company_net_debt", **record)


def test_a_definition_beside_a_figure_typed_with_its_commas_is_checked(store, apm):
    definition = "Net debt takes off the cash and deposits"
    said = refused(store, apm, "printed_measure_definition_not_text", "company_net_debt",
                   **net(definition) | dict(value="4,967,543",
                                            quotes=["Total of the group in all 4,967,543"]))
    assert "row of a table" in said


def test_a_pdf_with_no_date_of_publication_is_stored_with_its_address_and_no_date(store, pdf, tmp_path):
    folder, report = tmp_path / "docs", {}
    folder.mkdir()
    add(store, pdf, url="https://example.com/r.pdf", folder=folder, report=report)
    row = store.conn.execute("SELECT filed, text_path FROM document").fetchone()
    assert report == {"document": "stored"} and row["filed"] is None and Path(row["text_path"]).is_file()


@pytest.mark.parametrize("space", [" ", "\u00a0"])
def test_a_definition_beside_its_own_figure_with_spaced_thousands_is_accepted(store, tmp_path, space):
    said = "Net debt takes off the cash and deposits"
    row = f"Net financial debt of the group 4{space}500 4{space}800"
    pdf = make_pdf(tmp_path / "spaced.pdf", [Page(title="Alternative measures", years=None, note=NOTE, rows=(
        (row, None, None), (said, f"4{space}500", f"4{space}800"),
        ("Gross debt of the whole group", f"5{space}100", f"5{space}300")))])
    record = dict(value="4500", scale="thousands", page=1, definition_page=1,
                  quotes=["Net financial debt of the group 4\u00a0500 4\u00a0800"])
    assert accepted(store, pdf, "company_net_debt", **record, definition=said).definition == said
    refused(store, pdf, "printed_measure_definition_not_text", "company_net_debt", **record,
            definition="Gross debt of the whole group")


@pytest.mark.parametrize("typed", ["", "."])
def test_a_sentence_beside_the_table_of_another_column_is_accepted(store, tmp_path, typed):
    said = "Net debt takes off the cash and deposits"
    pdf = make_pdf(tmp_path / "columns.pdf", [Page(title="Alternative measures", years=None, note=NOTE, rows=(
        (APM_NET, None, None), (said + ".", "5,100", "5,300"),
        ("Gross debt of the whole group", "6,100", "6,300")))])
    definition = said + typed
    assert accepted(store, pdf, "company_net_debt", **net(definition)).definition == definition
    refused(store, pdf, "printed_measure_definition_not_text", "company_net_debt",
            **net("Gross debt of the whole group"))


def test_a_row_the_page_closes_with_a_full_stop_is_no_definition_when_typed(store, tmp_path):
    row = "Other debt of the group 5,100 5,300."
    pdf = make_pdf(tmp_path / "stop.pdf", [Page(title="Alternative measures", years=None, note=NOTE, rows=(
        (APM_NET, None, None), (row, None, None)))])
    refused(store, pdf, "printed_measure_definition_not_text", "company_net_debt", **net(row))
