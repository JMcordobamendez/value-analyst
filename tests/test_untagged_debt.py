"""A long-term debt tagged with a concept no line reads is a gap that names the concept, never a zero and
never a partial figure. All through ``fetch`` and the read commands, on synthetic companies."""

import json
from dataclasses import replace

import pytest

from valor.cli import main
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


def assert_unread(cell, *concepts):
    assert cell["value"] is None, cell
    assert "not_tagged_but_debt_concept_unread:" in cell["reason"], cell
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


@pytest.mark.parametrize("flow", ["InterestCostsIncurred", "InterestCostsCapitalized", "InterestPaidNet"])
def test_interest_alone_beside_no_debt_line_is_a_gap_even_if_the_debt_was_repaid(capsys, tmp_path, flow):
    run = fetch(capsys, tmp_path, company(flows={flow: 30}))
    assert_unread(figure(run, "financial_debt"), f"us-gaap:{flow}")


def test_interest_is_explained_by_the_short_term_debt_that_is_read(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"DebtCurrent": 90}, {"InterestPaidNet": 5}))
    assert figure(run, "financial_debt")["value"] == str(90 * M)


def test_interest_paid_equal_to_the_lease_interest_is_explained(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company(flows={"InterestPaidNet": 7,
                                                 "FinanceLeaseInterestExpense": 7}))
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


@pytest.mark.parametrize("taxonomy,before", [("us-gaap", "2026.6"), ("ifrs-full", "2026.10")])
def test_data_stored_before_the_signs_is_stale(capsys, tmp_path, taxonomy, before):
    run = fetch(capsys, tmp_path, company(taxonomy=taxonomy))
    store = Store(tmp_path / "data" / "valor.sqlite")
    stored = store.company("DEBT")
    store.upsert_company(replace(stored, detail={**stored.detail, "mapping_version": before}))
    store.close()
    with pytest.raises(AssertionError, match="stale_data"):
        run("metrics", "DEBT")


def test_the_reason_is_said_in_spanish_with_the_concepts():
    from valor.reasons import cell_sentence

    said = cell_sentence("missing_input:lt_debt@2021(not_tagged_but_debt_concept_unread:"
                         "us-gaap:SeniorNotes+us-gaap:LoansPayable)")
    assert said == ("falta «Deuda financiera a largo plazo» de 2021: la empresa muestra deuda en conceptos "
                    "que el motor no lee (us-gaap:SeniorNotes, us-gaap:LoansPayable) y no etiqueta la deuda "
                    "a largo plazo: ni cero ni una cifra parcial")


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
    ({"LongtermBorrowings": 100, "ShorttermBorrowings": 40, "Borrowings": 141}, 140),  # rounding
    # the total holds the leases, which have their own lines
    ({"LongtermBorrowings": 100, "Borrowings": 150, "NoncurrentLeaseLiabilities": 40,
      "CurrentLeaseLiabilities": 10}, 100),
    ({"LongtermBorrowings": 100, "Borrowings": 90}, 100),
])
def test_a_total_the_read_lines_explain_keeps_the_figure(capsys, tmp_path, balance, debt):
    run = fetch(capsys, tmp_path, ifrs(balance))
    assert figure(run, "financial_debt")["value"] == str(debt * M)


def test_finance_costs_and_financing_flows_do_not_make_a_tagged_debt_partial(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 100},
                                       flows={"FinanceCosts": 90, "ProceedsFromBorrowingsClassifiedAs"
                                              "FinancingActivities": 900}))
    assert figure(run, "financial_debt")["value"] == str(100 * M)


def test_a_short_term_debt_that_is_already_a_gap_keeps_its_reason(capsys, tmp_path):
    other = [{**row("ShorttermBorrowings", 30, year, taxonomy="ifrs-full"), "unit": "EUR"} for year in YEARS]
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 61, "Borrowings": 141}, extra=other))
    assert "st_debt@2021(component_unusable" in figure(run, "financial_debt")["reason"]


@pytest.mark.parametrize("concept,value,debt", [("Borrowings", 141, 171),
                                                ("NoncurrentPortionOfNoncurrentBondsIssued", 70, 100)])
def test_an_override_of_the_long_term_line_closes_the_partial_gap(capsys, tmp_path, concept, value, debt):
    balance = {"LongtermBorrowings": 61, "ShorttermBorrowings": 30, "Borrowings": 141, concept: value}
    run = fetch(capsys, tmp_path, ifrs(balance))
    assert_partial(figure(run, "financial_debt"), "ifrs-full:Borrowings")
    assert run("gaps", "DEBT").get("debt_concepts_unread", [None])[-1] == {
        "fiscal_year": 2021, "period_end": "2021-12-31",
        "concepts": [{"concept": "ifrs-full:Borrowings", "value": str(141 * M), "kind": "total"}]}
    run("override", "DEBT", f"ifrs-full:{concept}", "lt_debt", "--from", "2020-12-31", "--to",
        "2021-12-31", "--reason", "all the long-term debt as printed")
    run("fetch", "DEBT")
    assert figure(run, "financial_debt")["value"] == str(debt * M)
    assert "debt_concepts_unread" not in run("gaps", "DEBT")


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


def test_the_partial_reason_is_said_in_spanish_with_the_total():
    from valor.reasons import cell_sentence

    said = cell_sentence("missing_input:lt_debt@2021(debt_total_above_debt_read:ifrs-full:Borrowings)")
    assert said == ("falta «Deuda financiera a largo plazo» de 2021: el total de deuda que etiqueta la "
                    "empresa (ifrs-full:Borrowings) supera la deuda que el motor lee: la cifra sería parcial")


def test_the_list_is_closed_and_holds_no_capacity_or_asset_concept():
    from valor.debtsigns import load_signs

    signs = load_signs()
    assert set(signs.values()) == {"balance", "interest"}
    assert not [c for c in signs if "Capacity" in c or "DebtSecurities" in c or "CreditCarryforward" in c]
