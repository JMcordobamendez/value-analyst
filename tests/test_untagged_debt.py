"""A long-term debt tagged with a concept no line reads is a gap that names the concept, never a zero and
never a partial figure. All through ``fetch`` and the read commands, on synthetic companies."""

import json
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from valor import latest
from valor.chart import load_us_gaap
from valor.cli import main
from valor.debtsigns import DETAIL_KEY, NOTE_KEY, OTHER_DEBT_NOTE
from valor.metrics.blocks import other_debt_concepts
from valor.model import Fact, Flag, Source, Status
from valor.report import override_why
from valor.store import Store

from factories import ACME_CIK, facts_payload, seed_sec, seed_tickers

M = 1_000_000
YEARS = (2020, 2021)
FLOWS = {"us-gaap": {"Revenues": 1000, "NetIncomeLoss": 50},
         "ifrs-full": {"Revenue": 1000, "ProfitLoss": 50}}
BALANCE = {"us-gaap": {"Assets": 5000, "LiabilitiesAndStockholdersEquity": 5000,
                       "CashAndCashEquivalentsAtCarryingValue": 100},
           "ifrs-full": {"Assets": 5000, "EquityAndLiabilities": 5000, "CashAndCashEquivalents": 100}}


def row(concept, value, year, *, flow=False, taxonomy="us-gaap", form=None, end=None, start=None):
    form = form or ("10-K" if taxonomy == "us-gaap" else "20-F")
    out = dict(taxonomy=taxonomy, concept=concept, unit="USD", val=value * M, fy=year, form=form,
               end=end or f"{year}-12-31", accn=f"0000999999-{year - 2000:02d}-{len(form):06d}",
               filed=f"{year + 1}-03-01")
    if flow:
        out["start"] = start or f"{year}-01-01"
    return out


def company(balance=None, flows=None, *, taxonomy="us-gaap", extra=()):
    """Two annual reports; ``balance`` and ``flows`` (concept -> millions) are tagged in both years."""
    rows = []
    for year in YEARS:
        for concept, value in {**FLOWS[taxonomy], **(flows or {})}.items():
            rows.append(row(concept, value, year, flow=True, taxonomy=taxonomy))
        for concept, value in {**BALANCE[taxonomy], **(balance or {})}.items():
            rows.append(row(concept, value, year, taxonomy=taxonomy))
    return [*rows, *extra]


def fetch(capsys, tmp_path, rows):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "DEBT", "Debt Co")])
    seed_sec(cache, cik=ACME_CIK, name="Debt Co", ticker="DEBT", sic="1531",
             facts=facts_payload(ACME_CIK, "Debt Co", rows), filings=[])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}

    def run(*argv):
        code = main(list(argv), env=env)
        out = json.loads(capsys.readouterr().out)
        assert code == 0, out
        return out

    run("fetch", "DEBT")
    return run


def figure(run, name, year="2021"):
    return run("metrics", "DEBT")["series"]["solidity"][name][year]


REPAID = {"RepaymentsOfLongTermDebt": 400}  # a borrowing flow, without which interest paid says nothing


def assert_unread(cell, *concepts):
    """Balance concepts are one reason; interest alone is another."""
    assert cell["value"] is None, cell
    assert "_unread:" in cell["reason"], cell
    interest = all("Interest" in c for c in concepts)
    head = "not_tagged_but_debt_interest_unread:" if interest else "not_tagged_but_debt_concept_unread:"
    assert head in cell["reason"], cell
    assert set(cell["reason"].split("unread:")[1].rstrip(")").split("+")) == set(concepts), cell


CASES = {
    # a homebuilder that capitalises its interest: the whole debt in one concept no line reads
    "kb_home": ({"NotesAndLoansPayable": 1893}, None, ("us-gaap:NotesAndLoansPayable",)),
    # a tagged zero of interest, a warehouse line short and the rest unread
    "tri_pointe": ({"LoansPayable": 500, "SeniorNotes": 603, "DebtCurrent": 90}, {"InterestExpense": 0},
                   ("us-gaap:LoansPayable", "us-gaap:SeniorNotes")),
    # only the total, beside the commercial paper that is read
    "total_only": ({"LongTermDebt": 5000, "CommercialPaper": 300}, None, ("us-gaap:LongTermDebt",)),
    # something short and interest reported: the old guard did not fire
    "notes_and_interest": ({"SeniorNotes": 5000, "DebtCurrent": 90}, {"InterestExpense": 200},
                           ("us-gaap:SeniorNotes",)),
}


@pytest.mark.parametrize("name", CASES)
def test_debt_in_a_concept_no_line_reads_is_a_gap_that_names_it(capsys, tmp_path, name):
    balance, flows, concepts = CASES[name]
    run = fetch(capsys, tmp_path, company(balance, flows))
    assert_unread(figure(run, "financial_debt"), *concepts)
    assert figure(run, "net_debt")["value"] is None


def test_an_ifrs_filer_with_its_debt_as_total_borrowings_is_a_gap(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"Borrowings": 800, "ShorttermBorrowings": 90},
                                          taxonomy="ifrs-full"))
    assert_unread(figure(run, "financial_debt"), "ifrs-full:Borrowings")


@pytest.mark.parametrize("flow", ["InterestCostsIncurred", "InterestCostsCapitalized"])
def test_interest_alone_beside_no_debt_line_is_a_gap_even_if_the_debt_was_repaid(capsys, tmp_path, flow):
    run = fetch(capsys, tmp_path, company(flows={flow: 30}))
    assert_unread(figure(run, "financial_debt"), f"us-gaap:{flow}")


@pytest.mark.parametrize("borrowing", ["RepaymentsOfLongTermDebt", "ProceedsFromIssuanceOfLongTermDebt"])
def test_interest_paid_is_a_sign_beside_a_borrowing_flow(capsys, tmp_path, borrowing):
    run = fetch(capsys, tmp_path, company(flows={"InterestPaidNet": 30, borrowing: 400}))
    assert_unread(figure(run, "financial_debt"), "us-gaap:InterestPaidNet")


@pytest.mark.parametrize("flows", [{"InterestPaidNet": 1}, {"InterestPaidNet": 1, **{k: 0 for k in REPAID}}])
def test_interest_paid_with_no_borrowing_flow_leaves_a_debt_free_company_at_zero(capsys, tmp_path, flows):
    run = fetch(capsys, tmp_path, company(flows=flows))
    assert figure(run, "financial_debt")["value"] == "0"


def test_an_ifrs_company_with_only_leases_stays_at_zero(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"NoncurrentLeaseLiabilities": 120},
                                          {"InterestPaidClassifiedAsFinancingActivities": 5},
                                          taxonomy="ifrs-full"))
    assert figure(run, "financial_debt")["value"] == "0"


def test_interest_is_explained_by_the_short_term_debt_that_is_read(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"DebtCurrent": 90}, {"InterestPaidNet": 5, **REPAID}))
    assert figure(run, "financial_debt")["value"] == str(90 * M)
    assert "debt_concepts_unread" not in run("gaps", "DEBT")


def test_interest_incurred_is_explained_by_the_short_term_debt_that_is_read(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"DebtCurrent": 90}, {"InterestCostsIncurred": 5}))
    assert figure(run, "financial_debt")["value"] == str(90 * M)


def test_a_short_term_debt_tagged_zero_explains_no_interest(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"DebtCurrent": 0}, {"InterestCostsIncurred": 30}))
    assert_unread(figure(run, "financial_debt"), "us-gaap:InterestCostsIncurred")


def test_interest_paid_equal_to_the_lease_interest_is_explained(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company(flows={"InterestPaidNet": 7,
                                                 "FinanceLeaseInterestExpense": 7, **REPAID}))
    assert figure(run, "financial_debt")["value"] == "0"


@pytest.mark.parametrize("concept", [
    "LongTermLineOfCredit", "ConvertibleDebtNoncurrent", "ConvertibleLongTermNotesPayable",
    "LongTermNotesPayable", "LongTermNotesAndLoans", "UnsecuredLongTermDebt",
    "OtherLongTermDebtNoncurrent"])
def test_a_long_term_concept_beside_a_current_part_is_a_gap(capsys, tmp_path, concept):
    run = fetch(capsys, tmp_path, company({"LongTermDebtCurrent": 100, concept: 5000},
                                          {"InterestExpense": 300}))
    assert_unread(figure(run, "financial_debt"), f"us-gaap:{concept}")


def test_the_principal_of_the_instruments_says_nothing_beside_a_short_term_debt(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"DebtCurrent": 498, "DebtInstrumentCarryingAmount": 500}))
    assert figure(run, "financial_debt")["value"] == str(498 * M)


def test_the_principal_of_the_instruments_alone_is_a_sign(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"DebtInstrumentCarryingAmount": 500}))
    assert_unread(figure(run, "financial_debt"), "us-gaap:DebtInstrumentCarryingAmount")


def test_a_balance_sign_equal_to_a_component_of_the_short_term_debt_is_that_line(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"CommercialPaper": 300, "LongTermDebtCurrent": 90,
                                           "NotesPayable": 300}))
    assert figure(run, "financial_debt")["value"] == str(390 * M)


def test_a_sign_in_another_currency_is_not_read(capsys, tmp_path):
    other = [{**row("SeniorNotes", 400, year), "unit": "EUR"} for year in YEARS]
    run = fetch(capsys, tmp_path, company(extra=other))
    assert figure(run, "financial_debt")["value"] == "0"


def test_a_later_quarterly_comparative_does_not_replace_the_annual_sign(capsys, tmp_path):
    later = {**row("SeniorNotes", 0, 2022, form="10-Q", end="2021-12-31"), "filed": "2022-05-01"}
    run = fetch(capsys, tmp_path, company(extra=[row("SeniorNotes", 400, 2021), later]))
    assert_unread(figure(run, "financial_debt"), "us-gaap:SeniorNotes")


def test_a_year_with_no_balance_figure_at_all_is_a_gap(capsys, tmp_path):
    flows_only = [row(c, v, 2019, flow=True) for c, v in FLOWS["us-gaap"].items()]
    run = fetch(capsys, tmp_path, company(extra=flows_only))
    cell = figure(run, "financial_debt", "2019")
    assert cell["value"] is None and "no_balance_sheet_figures" in cell["reason"], cell
    assert figure(run, "financial_debt")["value"] == "0"


def test_a_company_without_debt_and_an_undrawn_credit_line_stays_at_zero(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({
        "LineOfCreditFacilityRemainingBorrowingCapacity": 500, "DebtSecurities": 40,
        "LineOfCreditFacilityMaximumBorrowingCapacity": 500, "LongTermDebt": 0},
        {"InterestPaidNet": 0}))
    assert figure(run, "financial_debt")["value"] == "0"


def test_a_total_equal_to_the_short_term_part_is_explained(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"LongTermDebt": 90, "LongTermDebtCurrent": 90}))
    assert figure(run, "financial_debt")["value"] == str(90 * M)


def test_a_sign_counts_only_for_its_own_year_and_its_latest_value(capsys, tmp_path):
    old = row("SeniorNotes", 400, 2020)
    withdrawn = [row("LoansPayable", 70, 2021), {**row("LoansPayable", 0, 2021), "filed": "2022-05-01",
                                                  "accn": "0000999999-22-000099", "form": "10-K/A"}]
    run = fetch(capsys, tmp_path, company(extra=[old, *withdrawn]))
    assert_unread(figure(run, "financial_debt", "2020"), "us-gaap:SeniorNotes")
    assert figure(run, "financial_debt", "2021")["value"] == "0"


def test_a_long_term_debt_that_is_read_is_not_touched_by_other_concepts(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"LongTermDebtNoncurrent": 700, "SeniorNotes": 900}))
    assert figure(run, "financial_debt")["value"] == str(700 * M)


def test_graham_liquidity_does_not_take_the_unread_debt_as_zero(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"SeniorNotes": 5000, "AssetsCurrent": 900,
                                           "LiabilitiesCurrent": 100}))
    criteria = run("graham", "DEBT")["criteria"]
    [liquidity] = [c for c in criteria if c["id"] == "liquidity"]
    assert_unread(liquidity["figures"]["long_term_debt"], "us-gaap:SeniorNotes")


def test_gaps_lists_the_concepts_and_an_override_closes_the_gap(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"SeniorNotes": 5000, "DebtCurrent": 90}))
    listed = run("gaps", "DEBT").get("debt_concepts_unread", [None])
    assert listed[-1] == {"fiscal_year": 2021, "period_end": "2021-12-31", "concepts": [
        {"concept": "us-gaap:SeniorNotes", "value": str(5000 * M), "kind": "balance"}]}
    run("override", "DEBT", "us-gaap:SeniorNotes", "lt_debt", "--from", "2020-12-31", "--to", "2021-12-31",
        "--reason", "the whole long-term debt")
    run("fetch", "DEBT")
    assert figure(run, "financial_debt")["value"] == str(5090 * M)
    assert "debt_concepts_unread" not in run("gaps", "DEBT")


def test_a_concept_an_override_moved_to_another_line_is_read_and_no_longer_a_sign(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"SecuredDebt": 40}))
    assert_unread(figure(run, "financial_debt"), "us-gaap:SecuredDebt")
    run("override", "DEBT", "us-gaap:SecuredDebt", "lease_noncurrent", "--from", "2020-12-31", "--to",
        "2021-12-31", "--reason", "it is a lease, not a borrowing")
    run("fetch", "DEBT")
    assert figure(run, "financial_debt")["value"] == "0"


def quarter(concept, value, *, flow=False):
    return row(concept, value, 2022, flow=flow, form="10-Q", end="2022-03-31", start="2022-01-01")


def test_the_interim_balance_sheet_reads_the_signs_of_the_quarterly_report(capsys, tmp_path):
    q1 = [quarter("Revenues", 200, flow=True), quarter("Assets", 5200),
          quarter("CashAndCashEquivalentsAtCarryingValue", 80), quarter("SeniorNotes", 5100),
          quarter("DebtCurrent", 95)]
    run = fetch(capsys, tmp_path, company({"DebtCurrent": 90}, extra=q1))
    assert_unread(run("latest", "DEBT")["balance_sheet"]["financial_debt"], "us-gaap:SeniorNotes")


def test_a_quarterly_report_silent_on_the_unread_debt_does_not_turn_it_into_zero(capsys, tmp_path):
    q1 = [quarter("Revenues", 200, flow=True), quarter("Assets", 5200),
          quarter("CashAndCashEquivalentsAtCarryingValue", 80), quarter("DebtCurrent", 95)]
    run = fetch(capsys, tmp_path, company({"SeniorNotes": 5000, "DebtCurrent": 90}, extra=q1))
    assert_unread(run("latest", "DEBT")["balance_sheet"]["financial_debt"], "us-gaap:SeniorNotes")


@pytest.mark.parametrize("taxonomy,before", [("us-gaap", "2026.6"), ("ifrs-full", "2026.10"),
                                             ("ifrs-full", "2026.11")])  # before the borrowing signs
def test_data_stored_before_the_signs_is_stale(capsys, tmp_path, taxonomy, before):
    run = fetch(capsys, tmp_path, company(taxonomy=taxonomy))
    store = Store(tmp_path / "data" / "valor.sqlite")
    stored = store.company("DEBT")
    store.upsert_company(replace(stored, detail={**stored.detail, "mapping_version": before}))
    store.close()
    with pytest.raises(AssertionError, match="stale_data"):
        run("metrics", "DEBT")


def assert_partial(cell, *concepts):
    assert cell["value"] is None, cell
    assert "debt_total_above_debt_read:" in cell["reason"], cell
    assert set(cell["reason"].split("read:")[1].rstrip(")").split("+")) == set(concepts), cell


def ifrs(balance, **kwargs):
    return company(balance, taxonomy="ifrs-full", **kwargs)


@pytest.mark.parametrize("concept", ["Borrowings", "NotesAndDebenturesIssued"])
def test_a_tagged_long_term_line_that_holds_only_a_part_is_a_gap(capsys, tmp_path, concept):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 61, concept: 141, "AssetsCurrent": 900,
                                        "CurrentLiabilities": 100}))
    assert_partial(figure(run, "financial_debt"), f"ifrs-full:{concept}")
    assert figure(run, "net_debt")["value"] is None
    [liquidity] = [c for c in run("graham", "DEBT")["criteria"] if c["id"] == "liquidity"]
    assert_partial(liquidity["figures"]["long_term_debt"], f"ifrs-full:{concept}")


def test_the_us_total_of_long_term_debt_above_what_is_read_is_a_gap_too(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"LongTermDebtNoncurrent": 60, "LongTermDebt": 141}))
    assert_partial(figure(run, "financial_debt"), "us-gaap:LongTermDebt")


@pytest.mark.parametrize("balance,debt", [
    ({"LongtermBorrowings": 100, "ShorttermBorrowings": 41, "Borrowings": 141}, 141),
    ({"LongtermBorrowings": 100, "Borrowings": 101}, 100),  # under 2 %: principal or rounding
    ({"LongtermBorrowings": 100, "Borrowings": 90}, 100),
])
def test_a_total_the_read_lines_explain_keeps_the_figure(capsys, tmp_path, balance, debt):
    run = fetch(capsys, tmp_path, ifrs(balance))
    assert figure(run, "financial_debt")["value"] == str(debt * M)


def test_a_total_under_two_per_cent_above_is_no_gap_beyond_rounding(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 1003, "Borrowings": 1013}))
    assert figure(run, "financial_debt")["value"] == str(1003 * M)


def test_an_excess_that_is_only_rounding_is_no_judgement_of_the_total(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 100, "Borrowings": 101}))
    assert "debt_total_slightly_above" not in figure(run, "financial_debt")["notes"]


def test_a_total_two_per_cent_above_is_a_gap(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 98, "Borrowings": 100}))
    assert_partial(figure(run, "financial_debt"), "ifrs-full:Borrowings")


@pytest.mark.parametrize("concept", ["DebtInstrumentUnamortizedDiscount", "DeferredFinanceCostsNet"])
def test_a_principal_total_explained_by_discount_or_issue_costs_keeps_the_figure(capsys, tmp_path, concept):
    run = fetch(capsys, tmp_path, company({"LongTermDebtNoncurrent": 1000, "LongTermDebt": 1100,
                                           concept: 100}))
    assert figure(run, "financial_debt")["value"] == str(1000 * M)


def test_leases_that_explain_the_excess_keep_the_figure_as_a_judgement(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 100, "Borrowings": 150,
                                        "NoncurrentLeaseLiabilities": 40, "CurrentLeaseLiabilities": 10}))
    cell = figure(run, "financial_debt")
    assert cell["value"] == str(100 * M)
    assert "judgement" in cell["flags"] and "debt_total_explained_by_leases" in cell["notes"], cell


def test_leases_already_inside_the_debt_are_not_added_again(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"LongTermDebtAndCapitalLeaseObligations": 2000,
                                           "LongTermDebt": 2900, "FinanceLeaseLiabilityNoncurrent": 1000}))
    assert_partial(figure(run, "financial_debt"), "us-gaap:LongTermDebt")


def test_finance_costs_and_financing_flows_do_not_make_a_tagged_debt_partial(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 100},
                                       flows={"FinanceCosts": 90, "ProceedsFromBorrowingsClassifiedAs"
                                              "FinancingActivities": 900}))
    assert figure(run, "financial_debt")["value"] == str(100 * M)


def test_a_short_term_debt_that_is_already_a_gap_keeps_its_reason(capsys, tmp_path):
    other = [{**row("ShorttermBorrowings", 30, year, taxonomy="ifrs-full"), "unit": "EUR"} for year in YEARS]
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 61, "Borrowings": 141}, extra=other))
    assert "st_debt@2021(component_unusable" in figure(run, "financial_debt")["reason"]


def override(run, concept, line="lt_debt", to="2021-12-31", since="2020-12-31"):
    run("override", "DEBT", concept, line, "--from", since, "--to", to, "--reason", "as printed")
    run("fetch", "DEBT")


def test_an_override_of_a_total_takes_off_the_current_debt_it_holds(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 61, "ShorttermBorrowings": 30,
                                        "Borrowings": 141}))
    assert_partial(figure(run, "financial_debt"), "ifrs-full:Borrowings")
    assert run("gaps", "DEBT").get("debt_concepts_unread", [None])[-1] == {
        "fiscal_year": 2021, "period_end": "2021-12-31",
        "concepts": [{"concept": "ifrs-full:Borrowings", "value": str(141 * M), "kind": "total"}]}
    override(run, "ifrs-full:Borrowings")
    cell = figure(run, "financial_debt")
    assert cell["value"] == str(141 * M)
    assert "judgement" in cell["flags"] and "total_less_current_debt" in cell["notes"], cell
    assert "debt_concepts_unread" not in run("gaps", "DEBT")


@pytest.mark.parametrize("paper,debt", [({}, 5000), ({"CommercialPaper": 300}, 5300)])
def test_an_override_of_the_us_total_takes_off_its_current_maturities(capsys, tmp_path, paper, debt):
    run = fetch(capsys, tmp_path, company({"LongTermDebt": 5000, "LongTermDebtCurrent": 500, **paper}))
    override(run, "us-gaap:LongTermDebt")
    assert figure(run, "financial_debt")["value"] == str(debt * M)


def assert_figure(cell, debt, note):
    assert cell["value"] == str(debt * M), cell
    assert "judgement" in cell.get("flags", ()) and note in cell.get("notes", ()), cell


@pytest.mark.parametrize("fixture,concept,debt", [
    (lambda: ifrs({"Borrowings": 141}), "ifrs-full:Borrowings", 141),
    (lambda: company({"LongTermDebt": 5000}), "us-gaap:LongTermDebt", 5000),
    (lambda: ifrs({"NotesAndDebenturesIssued": 800}), "ifrs-full:NotesAndDebenturesIssued", 800),
    (lambda: company({"LongTermDebt": 5000, "CommercialPaper": 300}), "us-gaap:LongTermDebt", 5300),
])
def test_a_total_with_no_current_part_tagged_is_taken_whole(capsys, tmp_path, fixture, concept, debt):
    run = fetch(capsys, tmp_path, fixture())
    override(run, concept)
    assert_figure(figure(run, "financial_debt"), debt, "total_without_current_debt")


def test_a_total_below_the_current_debt_is_refused_and_not_counted_as_applied(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"Borrowings": 20, "ShorttermBorrowings": 30}))
    run("override", "DEBT", "ifrs-full:Borrowings", "lt_debt", "--from", "2020-12-31", "--to", "2021-12-31",
        "--reason", "as printed")
    [done] = run("fetch", "DEBT")["overrides"]
    assert done["effect"] == "no_effect" and done["figures"] == 0 and "below" in done["why"], done
    cell = figure(run, "financial_debt")
    assert cell["value"] is None and "override_total_below_current_debt" in cell["reason"], cell


@pytest.mark.parametrize("concept,current,debt", [
    ("DebtLongtermAndShorttermCombinedAmount", {"DebtCurrent": 500}, 5000),
    ("DebtAndCapitalLeaseObligations", {"DebtCurrent": 500}, 5000),
    ("LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities",
     {"LongTermDebtCurrent": 500, "CommercialPaper": 300}, 5300),
])
def test_an_override_of_a_combined_total_takes_off_what_it_holds(capsys, tmp_path, concept, current, debt):
    run = fetch(capsys, tmp_path, company({concept: 5000, **current}))
    override(run, f"us-gaap:{concept}")
    assert_figure(figure(run, "financial_debt"), debt, "total_less_current_debt")


def test_the_notes_total_is_netted_of_its_current_maturities_only(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"NotesAndDebenturesIssued": 800, "ShorttermBorrowings": 100}))
    override(run, "ifrs-full:NotesAndDebenturesIssued")
    assert_figure(figure(run, "financial_debt"), 900, "total_without_current_debt")


SPLIT = {"SeniorNotes": 600, "LoansPayable": 500, "DebtCurrent": 90, "AssetsCurrent": 900,
         "LiabilitiesCurrent": 100, "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearTwo": 40}


def test_an_override_of_a_part_says_that_other_debt_is_not_read(capsys, tmp_path):
    shares = {**row("EntityCommonStockSharesOutstanding", 100, 2021, taxonomy="dei", form="10-K",
                    end="2022-02-15"), "unit": "shares"}  # a cover count, so that there is an EV
    run = fetch(capsys, tmp_path, company(SPLIT, extra=[shares]))
    override(run, "us-gaap:SeniorNotes")
    for name in ("financial_debt", "net_debt"):
        assert "debt_other_concepts_unread" in figure(run, name).get("notes", ()), name
    assert_figure(figure(run, "financial_debt"), 690, "debt_other_concepts_unread")
    [liquidity] = [c for c in run("graham", "DEBT")["criteria"] if c["id"] == "liquidity"]
    assert "debt_other_concepts_unread" in liquidity["figures"]["long_term_debt"]["notes"]
    listed = run("gaps", "DEBT").get("debt_concepts_unread", [{"concepts": []}])[-1]
    assert [c["concept"] for c in listed["concepts"]] == ["us-gaap:LoansPayable"], listed
    run("quote", "DEBT", "--price", "10", "--date", "2022-03-01", "--currency", "USD", "--source", "broker")
    market = run("metrics", "DEBT")["market"]
    assert market["ev"]["adjusted"]["value"] is not None, market["ev"]["adjusted"]
    assert "debt_other_concepts_unread" in market["ev"]["adjusted"]["notes"]


def test_an_override_of_the_only_concept_says_nothing_of_other_debt(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({
        "SeniorNotes": 600, "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearTwo": 40}))
    override(run, "us-gaap:SeniorNotes")
    assert "debt_other_concepts_unread" not in figure(run, "financial_debt")["notes"]
    assert "debt_concepts_unread" not in run("gaps", "DEBT")


@pytest.mark.parametrize("code", ["total_less_current_debt", "total_without_current_debt",
                                  "debt_total_explained_by_leases", "debt_total_slightly_above",
                                  "debt_other_concepts_unread"])
def test_the_judgements_of_the_debt_are_printed_under_the_figure(code):
    from valor.reasons import cell_sentence
    from valor.report import Notes
    from valor.report import figure as printed

    notes = Notes()
    cell = {"value": "1000000", "mark": "J", "notes": [code]}
    assert printed(cell, "millions", notes).endswith("J [1]")
    assert notes.items == [cell_sentence(code)] and "_" not in notes.items[0]


@pytest.mark.parametrize("fixture,concept,debt", [
    # a total below the part cannot hold it
    (lambda: company({"LongTermDebt": 800, "LoansPayable": 900}), "us-gaap:LoansPayable", 900),
    (lambda: ifrs({"NotesAndDebenturesIssued": 800, "LoansReceived": 900}), "ifrs-full:LoansReceived", 900),
    # a schedule above the long-term debt read is of more debt
    (lambda: company({"SeniorNotes": 600, "DebtCurrent": 90,
                      "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearTwo": 500,
                      "LongTermDebtMaturitiesRepaymentsOfPrincipalAfterYearFive": 700}),
     "us-gaap:SeniorNotes", 690),
    # the notes are a total of the notes only: the loans beside them are other debt
    (lambda: ifrs({"NotesAndDebenturesIssued": 800, "LoansReceived": 500}),
     "ifrs-full:NotesAndDebenturesIssued", 800),
])
def test_no_unread_debt_larger_than_the_figure_goes_without_a_note(capsys, tmp_path, fixture, concept, debt):
    run = fetch(capsys, tmp_path, fixture())
    override(run, concept)
    assert_figure(figure(run, "financial_debt"), debt, "debt_other_concepts_unread")
    assert run("gaps", "DEBT").get("debt_concepts_unread"), concept


@pytest.mark.parametrize("last", [200, 212])  # principal: up to 2 % above the carrying amount is the same
def test_a_schedule_that_fits_in_the_long_term_debt_is_not_other_debt(capsys, tmp_path, last):
    run = fetch(capsys, tmp_path, company({
        "SeniorNotes": 600, "LongTermDebtMaturitiesRepaymentsOfPrincipalInYearTwo": 400,
        "LongTermDebtMaturitiesRepaymentsOfPrincipalAfterYearFive": last}))
    override(run, "us-gaap:SeniorNotes")
    assert "debt_other_concepts_unread" not in figure(run, "financial_debt").get("notes", [])


def test_the_interim_covered_by_the_override_carries_the_note_of_the_annual(capsys, tmp_path):
    later = q1_balance(SeniorNotes=610, DebtCurrent=90)
    run = fetch(capsys, tmp_path, company({"SeniorNotes": 600, "LoansPayable": 500, "DebtCurrent": 90},
                                          extra=later))
    override(run, "us-gaap:SeniorNotes", to="2022-03-31")
    cell = run("latest", "DEBT")["balance_sheet"]["financial_debt"]
    assert_figure(cell, 700, "debt_other_concepts_unread")


@pytest.mark.parametrize("own", [{}, {NOTE_KEY: "total_without_current_debt"}])
def test_the_interim_takes_the_signs_of_the_annual_with_the_note(own):
    signs = [{"concept": "us-gaap:LoansPayable", "value": "500000000", "kind": "balance"}]
    end = date(2022, 3, 31)

    def debt(year, day, **kwargs):
        return Fact("c", "lt_debt", year, day, Source.SEC_XBRL, Status.OFFICIAL, value=Decimal(M),
                    concept="us-gaap:SeniorNotes", **kwargs)

    annual = debt(2021, "2021-12-31", detail={"override_id": 1, NOTE_KEY: OTHER_DEBT_NOTE, DETAIL_KEY: signs})
    now = debt(2022, end.isoformat(), detail={"override_id": 1, **own})
    grid = latest._balance([now], end, load_us_gaap()[0], 3, {"lt_debt": annual})
    assert other_debt_concepts(grid, latest.SYNTHETIC_YEAR) == signs  # it beats the netting's own note
    assert Flag.JUDGEMENT in grid.v("lt_debt", latest.SYNTHETIC_YEAR).flags


@pytest.mark.parametrize("concept", ["DebtAndCapitalLeaseObligations",
                                     "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"])
def test_a_combined_total_that_holds_the_leases_does_not_add_them_again(capsys, tmp_path, concept):
    run = fetch(capsys, tmp_path, company({concept: 5000, "FinanceLeaseLiabilityNoncurrent": 1000}))
    override(run, f"us-gaap:{concept}")
    assert_figure(figure(run, "leases"), 0, "leases_inside_debt")


def test_why_a_refused_override_is_printed_in_spanish(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"Borrowings": 20, "ShorttermBorrowings": 30}))
    run("override", "DEBT", "ifrs-full:Borrowings", "lt_debt", "--from", "2020-12-31", "--to", "2021-12-31",
        "--reason", "as printed")
    [done] = run("fetch", "DEBT")["overrides"]
    assert override_why(done["why"]).startswith("rechazado"), override_why(done["why"])


def test_a_total_that_is_judged_on_its_own_is_not_other_debt(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"SeniorNotes": 600, "DebtCurrent": 90, "LongTermDebt": 690}))
    override(run, "us-gaap:SeniorNotes")
    assert "debt_other_concepts_unread" not in figure(run, "financial_debt").get("notes", [])


def test_a_total_slightly_above_what_is_read_is_a_judgement(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({
        "LongTermDebtNoncurrent": 10000, "LongTermDebtCurrent": 100, "LongTermDebt": 10300}))
    assert_figure(figure(run, "financial_debt"), 10100, "debt_total_slightly_above")


@pytest.mark.parametrize("discounts", [
    {"DebtInstrumentUnamortizedDiscount": 60,
     "DebtInstrumentUnamortizedDiscountPremiumAndDebtIssuanceCostsNet": 70},
    {"DebtInstrumentUnamortizedDiscount": 60, "DebtInstrumentUnamortizedDiscountPremiumNet": 60},
    {"DebtInstrumentUnamortizedDiscountPremiumNet": -100},
])
def test_discounts_are_positive_and_counted_once(capsys, tmp_path, discounts):
    run = fetch(capsys, tmp_path, company({"LongTermDebtNoncurrent": 1000, "LongTermDebt": 1100,
                                           **discounts}))
    assert_partial(figure(run, "financial_debt"), "us-gaap:LongTermDebt")


def test_discount_and_issue_costs_add_up(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({
        "LongTermDebtNoncurrent": 1000, "LongTermDebt": 1100, "DebtInstrumentUnamortizedDiscount": 60,
        "DeferredFinanceCostsNet": 40}))
    assert figure(run, "financial_debt")["value"] == str(1000 * M)


def test_gaps_lists_the_concepts_of_an_interim_date(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"SeniorNotes": 5000}, extra=q1_balance(LoansPayable=70)))
    interim = run("gaps", "DEBT")["debt_concepts_unread"][-1]
    assert interim["period_end"] == "2022-03-31", interim
    assert [c["concept"] for c in interim["concepts"]] == ["us-gaap:LoansPayable"], interim


@pytest.mark.parametrize("balance", [{"UnsecuredDebt": 141}, {"SeniorNotes": 5000, "DebtCurrent": 90}])
def test_a_removed_override_leaves_a_mute_interim_as_a_gap(capsys, tmp_path, balance):
    concept = next(iter(balance))
    run = fetch(capsys, tmp_path, company(balance, extra=q1_balance()))
    override(run, f"us-gaap:{concept}")
    run("override", "remove", "1")
    run("fetch", "DEBT")
    sheet = run("latest", "DEBT")["balance_sheet"]
    for name in ("financial_debt", "net_debt"):
        assert sheet[name]["value"] is None, sheet[name]
        assert "debt_override_not_covering_date" not in sheet[name]["reason"], sheet[name]
    short = "DebtCurrent" in balance  # a tagged short debt the interim omits is a gap of its own, named first
    assert ("st_debt" if short else "no_mapping") in sheet["financial_debt"]["reason"], sheet


def test_an_override_of_an_interim_date_is_evidence_of_its_own(capsys, tmp_path):
    later = q1_balance(SeniorNotes=150, DebtCurrent=20)
    run = fetch(capsys, tmp_path, company({"UnsecuredDebt": 141}, extra=later))
    override(run, "us-gaap:UnsecuredDebt")
    override(run, "us-gaap:SeniorNotes", since="2022-01-01", to="2022-03-31")
    assert run("latest", "DEBT")["balance_sheet"]["financial_debt"]["value"] == str(170 * M)


def test_an_override_of_a_part_does_not_close_the_partial_gap(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 61, "ShorttermBorrowings": 30,
                                        "Borrowings": 141,
                                        "NoncurrentPortionOfNoncurrentBondsIssued": 70}))
    override(run, "ifrs-full:NoncurrentPortionOfNoncurrentBondsIssued")
    assert_partial(figure(run, "financial_debt"), "ifrs-full:Borrowings")


ANNUAL_OVERRIDE = {"LongTermDebtNoncurrent": 60, "UnsecuredDebt": 141, "LongTermDebt": 141}


@pytest.mark.parametrize("to,debt", [("2021-12-31", None), ("2022-03-31", 162)])
def test_an_annual_override_does_not_clear_the_interim_balance_sheet(capsys, tmp_path, to, debt):
    q1 = [quarter("Revenues", 200, flow=True), quarter("Assets", 5200),
          quarter("CashAndCashEquivalentsAtCarryingValue", 80), quarter("LongTermDebtNoncurrent", 62),
          quarter("UnsecuredDebt", 142), quarter("DebtCurrent", 20)]
    run = fetch(capsys, tmp_path, company(ANNUAL_OVERRIDE, extra=q1))
    override(run, "us-gaap:UnsecuredDebt", to=to)
    cell = run("latest", "DEBT")["balance_sheet"]["financial_debt"]
    if debt is None:
        assert cell["value"] is None and "debt_override_not_covering_date" in cell["reason"], cell
    else:
        assert cell["value"] == str(debt * M), cell


def q1_balance(**lines):
    return [quarter("Revenues", 200, flow=True), quarter("Assets", 5200),
            quarter("CashAndCashEquivalentsAtCarryingValue", 80),
            *(quarter(concept, value) for concept, value in lines.items())]


def test_an_interest_gap_of_the_annual_report_carries_to_the_interim_balance_sheet(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company(flows={"InterestPaidNet": 30, **REPAID}, extra=q1_balance()))
    assert_unread(run("latest", "DEBT")["balance_sheet"]["financial_debt"], "us-gaap:InterestPaidNet")


def test_an_annual_override_does_not_clear_a_silent_interim_balance_sheet(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"UnsecuredDebt": 141}, extra=q1_balance()))
    override(run, "us-gaap:UnsecuredDebt")
    cell = run("latest", "DEBT")["balance_sheet"]["financial_debt"]
    assert cell["value"] is None and "debt_override_not_covering_date" in cell["reason"], cell


def test_the_quarterly_signs_are_the_ones_the_interim_names(capsys, tmp_path):
    q1 = [quarter("Revenues", 200, flow=True), quarter("Assets", 5200),
          quarter("CashAndCashEquivalentsAtCarryingValue", 80), quarter("LoansPayable", 70)]
    run = fetch(capsys, tmp_path, company({"SeniorNotes": 5000}, extra=q1))
    assert_unread(run("latest", "DEBT")["balance_sheet"]["financial_debt"], "us-gaap:LoansPayable")


@pytest.mark.parametrize("quarterly_total", [True, False])
def test_the_interim_balance_sheet_does_not_show_a_partial_debt(capsys, tmp_path, quarterly_total):
    q1 = [quarter("Revenues", 200, flow=True), quarter("Assets", 5200),
          quarter("CashAndCashEquivalentsAtCarryingValue", 80), quarter("LongTermDebtNoncurrent", 62),
          quarter("DebtCurrent", 20), *([quarter("LongTermDebt", 150)] if quarterly_total else [])]
    run = fetch(capsys, tmp_path, company({"LongTermDebtNoncurrent": 60, "LongTermDebt": 141}, extra=q1))
    assert_partial(run("latest", "DEBT")["balance_sheet"]["financial_debt"], "us-gaap:LongTermDebt")


def test_a_quarterly_total_that_is_explained_shows_the_interim_debt(capsys, tmp_path):
    q1 = [quarter("Revenues", 200, flow=True), quarter("Assets", 5200),
          quarter("CashAndCashEquivalentsAtCarryingValue", 80), quarter("LongTermDebtNoncurrent", 140),
          quarter("LongTermDebt", 140)]
    run = fetch(capsys, tmp_path, company({"LongTermDebtNoncurrent": 60, "LongTermDebt": 141}, extra=q1))
    assert run("latest", "DEBT")["balance_sheet"]["financial_debt"]["value"] == str(140 * M)


GAP = "falta «Deuda financiera a largo plazo» de 2021: "
SENTENCES = {
    "not_tagged_but_debt_concept_unread:us-gaap:SeniorNotes+us-gaap:LoansPayable":
        "hay deuda que el motor no lee y no se toma como cero; solo se corrige clasificando a mano como "
        "deuda un dato del informe que contenga toda la deuda a largo plazo",
    "not_tagged_but_debt_interest_unread:us-gaap:InterestCostsIncurred":
        "la empresa paga o capitaliza intereses y no etiqueta ninguna deuda que el motor lea; si ningún "
        "concepto del informe la recoge, no se puede corregir",
    "debt_total_above_debt_read:ifrs-full:Borrowings":
        "el total de deuda etiquetado supera la deuda leída; solo se corrige clasificando a mano como "
        "deuda un dato del informe que contenga toda la deuda a largo plazo",
}


@pytest.mark.parametrize("code", SENTENCES)
def test_the_reason_is_plain_spanish_with_no_xbrl_name(code):
    from valor.reasons import cell_sentence

    said = cell_sentence(f"missing_input:lt_debt@2021({code})")
    assert said == GAP + SENTENCES[code]
    assert "gaap" not in said and "ifrs" not in said


def test_the_list_is_closed_and_holds_no_capacity_or_asset_concept():
    from valor.debtsigns import load_signs

    signs = load_signs()
    assert set(signs.values()) == {"balance", "principal", "interest", "interest_paid"}
    assert not [c for c in signs if "Capacity" in c or "DebtSecurities" in c or "CreditCarryforward" in c]
