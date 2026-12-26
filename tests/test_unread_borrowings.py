"""Borrowings an IFRS filing tags in concepts no line reads are a gap, never a zero and never net cash; so
are the leases of a filing that shows them and tags no lease liability. All through ``fetch`` and the read
commands, on synthetic companies (the shapes are those of two real ESEF filings, with invented amounts)."""

from dataclasses import replace

import pytest
from test_untagged_debt import M, company, fetch, figure, override, q1_balance, row

from valor.store import Store

NONCURRENT = "NoncurrentPortionOfOtherNoncurrentBorrowings"
CURRENT = "OtherCurrentBorrowingsAndCurrentPortionOfOtherNoncurrentBorrowings"
LOANS = "CurrentLoansReceivedAndCurrentPortionOfNoncurrentLoansReceived"
BONDS = "CurrentBondsIssuedAndCurrentPortionOfNoncurrentBondsIssued"
PAPER = "CommercialPapersIssued"
LEASES = {"NoncurrentLeaseLiabilities": 1700, "CurrentLeaseLiabilities": 300}
# The sibling families, by the names of the IFRS taxonomy of 2024.
CURRENT_SIBLINGS = [
    "CurrentSecuredBankLoansReceivedAndCurrentPortionOfNoncurrentSecuredBankLoansReceived",
    "CurrentUnsecuredBankLoansReceivedAndCurrentPortionOfNoncurrentUnsecuredBankLoansReceived",
    "CurrentNotesAndDebenturesIssuedAndCurrentPortionOfNoncurrentNotesAndDebenturesIssued",
    "CurrentCommercialPapersIssuedAndCurrentPortionOfNoncurrentCommercialPapersIssued",
    "CurrentDebtInstrumentsIssued"]
SPLIT_SIBLINGS = [
    *CURRENT_SIBLINGS,
    "NoncurrentPortionOfNoncurrentSecuredBankLoansReceived",
    "NoncurrentPortionOfNoncurrentUnsecuredBankLoansReceived",
    "NoncurrentPortionOfNoncurrentNotesAndDebenturesIssued",
    "NoncurrentPortionOfNoncurrentCommercialPapersIssued",
    "NoncurrentDebtInstrumentsIssued", "OtherBorrowings"]
TOTAL_SIBLINGS = ["SecuredBankLoansReceived", "UnsecuredBankLoansReceived", "NotesAndDebenturesIssued", PAPER]


def ifrs(balance=None, flows=None, **kwargs):
    return company(balance, flows, taxonomy="ifrs-full", **kwargs)


def assert_gap(cell, line, *concepts):
    assert cell["value"] is None, cell
    head = f"missing_input:{line}@2021(debt_borrowings_unread:"
    assert cell["reason"].startswith(head), cell
    named = set(cell["reason"][len(head):].rstrip(")").split("+"))
    assert named == {f"ifrs-full:{c}" for c in concepts}, cell


def test_borrowings_split_by_type_are_a_gap_and_never_net_cash(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({NONCURRENT: 1286, CURRENT: 189, **LEASES}))
    for name in ("financial_debt", "net_debt"):
        assert_gap(figure(run, name), "lt_debt", NONCURRENT, CURRENT)


@pytest.mark.parametrize("concept", [NONCURRENT, CURRENT])
def test_each_of_them_alone_is_a_gap(capsys, tmp_path, concept):
    run = fetch(capsys, tmp_path, ifrs({concept: 189}))
    assert_gap(figure(run, "financial_debt"), "lt_debt", concept)


def test_an_unread_long_term_borrowing_beside_a_read_short_term_debt_is_a_gap(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({NONCURRENT: 1286, "ShorttermBorrowings": 90}))
    assert_gap(figure(run, "financial_debt"), "lt_debt", NONCURRENT)


@pytest.mark.parametrize("concept", SPLIT_SIBLINGS + TOTAL_SIBLINGS)
def test_each_sibling_alone_is_a_gap_and_never_net_cash(capsys, tmp_path, concept):
    run = fetch(capsys, tmp_path, ifrs({concept: 189}))
    why = "debt_borrowings_unread" if concept in SPLIT_SIBLINGS else "not_tagged_but_debt_concept_unread"
    for name in ("financial_debt", "net_debt"):
        cell = figure(run, name)
        assert cell["value"] is None, cell
        assert cell["reason"] == f"missing_input:lt_debt@2021({why}:ifrs-full:{concept})", cell


@pytest.mark.parametrize("concept", [CURRENT, LOANS, BONDS, PAPER, *CURRENT_SIBLINGS])
def test_an_unread_short_term_borrowing_beside_a_read_long_term_debt_is_a_gap(capsys, tmp_path, concept):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700, concept: 189}))
    for name in ("financial_debt", "net_debt"):
        assert_gap(figure(run, name), "st_debt", concept)


@pytest.mark.parametrize("short,debt", [(189, 889), (500, 1200)])
def test_a_current_part_that_fits_in_the_short_term_debt_read_is_in_it(capsys, tmp_path, short, debt):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700, "ShorttermBorrowings": short,
                                        LOANS: 100, CURRENT: 89}))
    assert figure(run, "financial_debt")["value"] == str(debt * M)


def test_current_parts_above_the_short_term_debt_read_are_a_gap(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700, "ShorttermBorrowings": 100,
                                        LOANS: 90, CURRENT: 89}))
    assert_gap(figure(run, "financial_debt"), "st_debt", LOANS, CURRENT)


@pytest.mark.parametrize("concept", [CURRENT, LOANS, BONDS, PAPER, *CURRENT_SIBLINGS])
def test_with_no_long_term_debt_a_current_part_that_fits_in_the_short_term_one_makes_no_gap(
        capsys, tmp_path, concept):
    run = fetch(capsys, tmp_path, ifrs({"ShorttermBorrowings": 100, concept: 40}))
    assert figure(run, "financial_debt")["value"] == str(100 * M)


def test_with_no_long_term_debt_a_current_part_above_the_short_term_one_is_a_gap(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"ShorttermBorrowings": 30, CURRENT: 40}))
    assert_gap(figure(run, "financial_debt"), "lt_debt", CURRENT)


@pytest.mark.parametrize("long_,debt", [({"LongtermBorrowings": 700}, 850), ({}, 150)],
                         ids=["long", "no-long"])
def test_two_current_signs_of_one_amount_are_one_borrowing_tagged_twice(capsys, tmp_path, long_, debt):
    run = fetch(capsys, tmp_path, ifrs({"ShorttermBorrowings": 150, PAPER: 100, CURRENT: 100, LOANS: 50,
                                        **long_}))
    assert figure(run, "financial_debt")["value"] == str(debt * M)


SECURED, UNSECURED, NOTES, PAPER_CURRENT, INSTRUMENTS = CURRENT_SIBLINGS
ONE_BORROWING = [(PAPER, CURRENT), (PAPER, NOTES), (PAPER, INSTRUMENTS), (PAPER, PAPER_CURRENT),
                 (PAPER_CURRENT, CURRENT), (PAPER_CURRENT, NOTES), (PAPER_CURRENT, INSTRUMENTS),
                 (LOANS, SECURED), (LOANS, UNSECURED)]
TWO_BORROWINGS = [(LOANS, BONDS), (SECURED, UNSECURED), (SECURED, BONDS), (LOANS, PAPER), (LOANS, CURRENT),
                  (BONDS, PAPER), (CURRENT, NOTES)]


@pytest.mark.parametrize("one,other", ONE_BORROWING)
def test_one_amount_under_two_names_of_one_borrowing_counts_once(capsys, tmp_path, one, other):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700, "ShorttermBorrowings": 100,
                                        one: 60, other: 60}))
    assert figure(run, "financial_debt")["value"] == str(800 * M)


@pytest.mark.parametrize("one,other", TWO_BORROWINGS)
def test_one_amount_in_two_kinds_of_borrowing_is_two_borrowings(capsys, tmp_path, one, other):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700, "ShorttermBorrowings": 100,
                                        one: 60, other: 60}))
    assert_gap(figure(run, "financial_debt"), "st_debt", one, other)


def test_a_sign_is_the_twin_of_one_other_sign_at_most(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700, "ShorttermBorrowings": 100,
                                        LOANS: 60, SECURED: 60, UNSECURED: 60}))
    assert_gap(figure(run, "financial_debt"), "st_debt", LOANS, SECURED, UNSECURED)


def test_a_total_of_borrowings_that_the_read_debt_reaches_holds_the_current_parts(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700, "Borrowings": 700, CURRENT: 189}))
    assert figure(run, "financial_debt")["value"] == str(700 * M)


def test_a_total_of_the_notes_alone_says_nothing_of_the_other_borrowings(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700, "NotesAndDebenturesIssued": 500,
                                        CURRENT: 189}))
    assert_gap(figure(run, "financial_debt"), "st_debt", CURRENT)


def test_a_short_term_debt_that_is_already_a_gap_keeps_its_reason_over_the_borrowings(capsys, tmp_path):
    other = [{**row("ShorttermBorrowings", 30, year, taxonomy="ifrs-full"), "unit": "EUR"}
             for year in (2020, 2021)]
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700, CURRENT: 189}, extra=other))
    assert "st_debt@2021(component_unusable" in figure(run, "financial_debt")["reason"]


def test_an_override_of_the_total_holds_the_current_parts(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"Borrowings": 800, CURRENT: 189}))
    override(run, "ifrs-full:Borrowings")
    assert figure(run, "financial_debt")["value"] == str(800 * M)


def test_an_override_of_the_long_term_part_does_not_hide_the_short_one(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({NONCURRENT: 1286, CURRENT: 189}))
    override(run, f"ifrs-full:{NONCURRENT}")
    assert_gap(figure(run, "financial_debt"), "st_debt", CURRENT)


def test_the_long_term_debt_of_graham_is_not_gapped_by_a_short_term_borrowing(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700, CURRENT: 189, "CurrentAssets": 900,
                                        "CurrentLiabilities": 100}))
    [liquidity] = [c for c in run("graham", "DEBT")["criteria"] if c["id"] == "liquidity"]
    assert liquidity["figures"]["long_term_debt"]["value"] == str(700 * M)


@pytest.mark.parametrize("balance,concepts", [
    ({NONCURRENT: 1286, CURRENT: 189}, [NONCURRENT, CURRENT]),
    ({"LongtermBorrowings": 700, CURRENT: 189}, [CURRENT]),
])
def test_gaps_lists_the_borrowings_that_are_not_read(capsys, tmp_path, balance, concepts):
    run = fetch(capsys, tmp_path, ifrs(balance))
    listed = run("gaps", "DEBT").get("debt_concepts_unread", [{"concepts": []}])[-1]
    assert [c["concept"] for c in listed["concepts"]] == [f"ifrs-full:{c}" for c in concepts], listed


def interim(**lines):
    names = {"Revenues": "Revenue", "CashAndCashEquivalentsAtCarryingValue": "CashAndCashEquivalents"}
    return [{**r, "taxonomy": "ifrs-full", "concept": names.get(r["concept"], r["concept"])}
            for r in q1_balance(**lines)]


def test_a_silent_interim_balance_sheet_keeps_the_short_term_gap_of_the_annual_one(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700, CURRENT: 189},
                                       extra=interim(LongtermBorrowings=710)))
    cell = run("latest", "DEBT")["balance_sheet"]["financial_debt"]
    assert cell["value"] is None and "debt_borrowings_unread:" in cell["reason"], cell


def test_an_interim_balance_sheet_reads_its_own_short_term_borrowings(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"LongtermBorrowings": 700},
                                       extra=interim(LongtermBorrowings=710, **{CURRENT: 90})))
    cell = run("latest", "DEBT")["balance_sheet"]["financial_debt"]
    assert cell["value"] is None and "debt_borrowings_unread:" in cell["reason"], cell


def test_the_reason_says_what_to_record_with_no_xbrl_name_and_no_command():
    from valor.reasons import cell_sentence

    said = cell_sentence(f"missing_input:lt_debt@2021(debt_borrowings_unread:ifrs-full:{NONCURRENT})")
    assert said == ("falta «Deuda financiera a largo plazo» de 2021: el informe da préstamos u otras deudas "
                    "en partidas que el motor no lee, así que la deuda no se toma como cero ni se da a "
                    "medias; se arregla anotando a mano la deuda total que imprime el informe anual, con "
                    "su página")


def test_ifrs_data_stored_by_the_previous_mapping_is_stale(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs())
    store = Store(tmp_path / "data" / "valor.sqlite")
    stored = store.company("DEBT")
    store.upsert_company(replace(stored, detail={**stored.detail, "mapping_version": "2026.11"}))
    store.close()
    with pytest.raises(AssertionError, match="stale_data"):
        run("metrics", "DEBT")


# ---- the leases of a filing that tags no lease liability

READ_DEBT = {"LongtermBorrowings": 700, "ShorttermBorrowings": 90}
EVIDENCE = [({"RightofuseAssets": 9488}, None), (None, {"InterestExpenseOnLeaseLiabilities": 465}),
            (None, {"PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities": 1944})]


@pytest.mark.parametrize("balance,flows", EVIDENCE, ids=["assets", "interest", "payments"])
def test_leases_the_filing_shows_and_does_not_tag_are_a_gap_not_a_zero(capsys, tmp_path, balance, flows):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, "OtherNoncurrentFinancialLiabilities": 10733,
                                        **(balance or {})}, {"ProfitLossFromOperatingActivities": 300,
                                                             **(flows or {})}))
    for name in ("leases", "net_debt_leases_ebit"):
        cell = figure(run, name)
        assert cell["value"] is None and "lease_liabilities_not_tagged" in cell["reason"], cell
    assert figure(run, "financial_debt")["value"] == str(790 * M)


@pytest.mark.parametrize("balance", [
    {"OtherNoncurrentFinancialLiabilities": 10733, "NoncurrentDerivativeFinancialLiabilities": 40},
    {"OtherNoncurrentFinancialLiabilities": 60, "RightofuseAssets": 0},
])
def test_other_financial_liabilities_alone_show_no_lease(capsys, tmp_path, balance):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, **balance}))
    cell = figure(run, "leases")
    assert cell["value"] == "0" and "judgement" in cell["flags"], cell


def test_tagged_lease_liabilities_are_the_leases_whatever_else_shows_them(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, **LEASES, "RightofuseAssets": 1900}))
    assert figure(run, "leases")["value"] == str(2000 * M)


def test_the_finance_lease_payments_of_before_ifrs_16_are_no_sign(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs(READ_DEBT, {"PaymentsOfFinanceLeaseLiabilitiesClassifiedAs"
                                                   "FinancingActivities": 5}))
    assert figure(run, "leases")["value"] == "0"


def test_lease_interest_of_a_year_before_ifrs_16_is_no_sign(capsys, tmp_path):
    flows = {"Revenue": 1000, "ProfitLoss": 50, "InterestExpenseOnLeaseLiabilities": 7}
    balance = {"Assets": 5000, "EquityAndLiabilities": 5000, "CashAndCashEquivalents": 100,
               "LongtermBorrowings": 700}
    before = [row(concept, value, 2018, taxonomy="ifrs-full", flow=concept in flows)
              for concept, value in {**flows, **balance}.items()]
    run = fetch(capsys, tmp_path, ifrs(READ_DEBT, extra=before))
    assert figure(run, "leases", "2018")["value"] == "0"


def test_a_us_filer_with_finance_lease_assets_and_no_liability_line_is_as_before(capsys, tmp_path):
    run = fetch(capsys, tmp_path, company({"FinanceLeaseRightOfUseAsset": 90, "DebtCurrent": 90}))
    assert figure(run, "leases")["value"] == "0"


def test_an_interim_balance_sheet_with_right_of_use_assets_only_has_no_ev_with_leases(capsys, tmp_path):
    cover = {**row("EntityCommonStockSharesOutstanding", 100, 2021, taxonomy="dei", form="10-K",
                   end="2022-02-15"), "unit": "shares"}
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, "RightofuseAssets": 500},
                                       extra=[*interim(LongtermBorrowings=710, ShorttermBorrowings=80,
                                                       RightofuseAssets=510), cover]))
    run("quote", "DEBT", "--price", "10", "--date", "2022-04-01", "--currency", "USD", "--source",
        "broker")
    market = run("latest", "DEBT")["market"]
    cell = market["ev_with_leases"]
    assert cell["value"] is None and "lease_liabilities_not_tagged" in cell["reason"], market


def test_the_lease_reason_is_plain_spanish():
    from valor.reasons import cell_sentence

    said = cell_sentence("missing_input:lease_noncurrent@2021(lease_liabilities_not_tagged)")
    assert said.endswith(
        ": las cuentas muestran que la empresa tiene arrendamientos y no etiquetan lo que debe por ellos: no "
        "se toma como cero y las cifras que los cuentan como deuda quedan sin calcular; con lo que hay hoy "
        "ese importe no se puede anotar a mano, así que el hueco se queda"), said


PPE_WITH_ROU = "PropertyPlantAndEquipmentIncludingRightofuseAssets"
TOTAL_LEASES = "LeaseLiabilities"


def assert_lease_gap(cell, why="lease_liabilities_not_tagged"):
    assert cell["value"] is None and f"({why})" in cell["reason"], cell


def test_property_that_includes_the_right_of_use_assets_shows_leases(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, PPE_WITH_ROU: 2000}))
    assert_lease_gap(figure(run, "leases"))


def test_the_lease_signs_are_no_sign_of_borrowings(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({"ShorttermBorrowings": 90, TOTAL_LEASES: 653, PPE_WITH_ROU: 2000}))
    assert figure(run, "financial_debt")["value"] == str(90 * M)


def test_a_total_of_lease_liabilities_is_a_gap_until_it_is_classified_by_hand(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, TOTAL_LEASES: 653, "RightofuseAssets": 600}))
    assert_lease_gap(figure(run, "leases"), "lease_total_not_split")
    override(run, f"ifrs-full:{TOTAL_LEASES}", "lease_noncurrent")
    assert figure(run, "leases")["value"] == str(653 * M)
    assert figure(run, "financial_debt")["value"] == str(790 * M)


def test_the_total_of_lease_liabilities_alone_is_enough(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, TOTAL_LEASES: 653}))
    assert_lease_gap(figure(run, "leases"), "lease_total_not_split")


def test_the_reason_of_a_total_says_to_classify_it():
    from valor.reasons import cell_sentence

    said = cell_sentence("missing_input:lease_noncurrent@2021(lease_total_not_split)")
    assert said.endswith(
        ": las cuentas etiquetan solo el total de lo que se debe por arrendamientos, sin separar la parte a "
        "corto plazo, y el motor no lo lee como total: se arregla clasificando a mano ese total como deuda "
        "por arrendamientos a largo plazo"), said


def test_tagged_lease_liabilities_beside_their_total_are_the_leases(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, **LEASES, TOTAL_LEASES: 2000, PPE_WITH_ROU: 2000}))
    assert figure(run, "leases")["value"] == str(2000 * M)


def test_a_total_of_lease_liabilities_of_before_ifrs_16_is_no_sign(capsys, tmp_path):
    before = [row(concept, value, 2018, taxonomy="ifrs-full", flow=concept in ("Revenue", "ProfitLoss"))
              for concept, value in {"Revenue": 1000, "ProfitLoss": 50, "Assets": 5000,
                                     "EquityAndLiabilities": 5000, "CashAndCashEquivalents": 100,
                                     "LongtermBorrowings": 700, TOTAL_LEASES: 7, PPE_WITH_ROU: 900}.items()]
    run = fetch(capsys, tmp_path, ifrs(READ_DEBT, extra=before))
    assert figure(run, "leases", "2018")["value"] == "0"


# total assets are 5000: 0.1 % of them is 5
@pytest.mark.parametrize("others", [{}, {PPE_WITH_ROU: 900, TOTAL_LEASES: 4}], ids=["alone", "with-others"])
def test_right_of_use_assets_below_a_thousandth_of_the_assets_leave_the_leases_at_zero(
        capsys, tmp_path, others):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, "RightofuseAssets": 4, **others},
                                       {"InterestExpenseOnLeaseLiabilities": 1}))
    cell = figure(run, "leases")
    assert cell["value"] == "0" and "judgement" in cell["flags"], cell


PAID = "PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities"
INTEREST = "InterestExpenseOnLeaseLiabilities"


@pytest.mark.parametrize("asset,flows", [(0, {PAID: 1944, INTEREST: 465}), (4, {PAID: 500}),
                                         (4, {INTEREST: 5})], ids=["zero-asset", "paid", "interest"])
def test_lease_payments_or_interest_above_the_threshold_are_leases_whatever_the_asset_says(
        capsys, tmp_path, asset, flows):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, "RightofuseAssets": asset}, flows))
    assert_lease_gap(figure(run, "leases"))


def test_a_small_total_of_lease_liabilities_with_large_payments_is_still_a_gap(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, "RightofuseAssets": 4, TOTAL_LEASES: 4}, {PAID: 500}))
    assert_lease_gap(figure(run, "leases"), "lease_total_not_split")


def test_lease_payments_and_interest_below_the_threshold_leave_a_small_asset_at_zero(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, "RightofuseAssets": 4}, {PAID: 4, INTEREST: 1}))
    assert figure(run, "leases")["value"] == "0"


@pytest.mark.parametrize("flows", [{}, {PAID: 300}], ids=["no-sign", "paid"])
def test_the_leases_of_a_year_with_no_balance_figure_are_a_gap(capsys, tmp_path, flows):
    old = [{**row(c, v, 2019, taxonomy="ifrs-full", flow=True), "unit": "EUR"}
           for c, v in {"Revenue": 1000, "ProfitLoss": 50, **flows}.items()]
    run = fetch(capsys, tmp_path, ifrs(READ_DEBT, extra=old))
    cell = figure(run, "leases", "2019")
    assert cell["value"] is None and cell["reason"] == "no_balance_sheet_figures", cell


def test_right_of_use_assets_of_a_thousandth_of_the_assets_are_leases(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, "RightofuseAssets": 5}))
    assert_lease_gap(figure(run, "leases"))


def test_a_large_total_of_lease_liabilities_is_not_hidden_by_a_small_right_of_use_asset(capsys, tmp_path):
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, "RightofuseAssets": 4, TOTAL_LEASES: 653}))
    assert_lease_gap(figure(run, "leases"), "lease_total_not_split")


def market_of(capsys, tmp_path, annual, overridden=None, **lines):
    cover = {**row("EntityCommonStockSharesOutstanding", 100, 2021, taxonomy="dei", form="10-K",
                   end="2022-02-15"), "unit": "shares"}
    run = fetch(capsys, tmp_path, ifrs({**READ_DEBT, **annual}, extra=[
        *interim(LongtermBorrowings=710, ShorttermBorrowings=80, **lines), cover]))
    if overridden:
        override(run, f"ifrs-full:{overridden}", "lease_noncurrent")
    run("quote", "DEBT", "--price", "10", "--date", "2022-04-01", "--currency", "USD", "--source",
        "broker")
    return run("latest", "DEBT")["market"]


@pytest.mark.parametrize("annual,why", [({"RightofuseAssets": 500}, "lease_liabilities_not_tagged"),
                                        ({TOTAL_LEASES: 500}, "lease_total_not_split")],
                         ids=["not-tagged", "total"])
def test_a_silent_interim_balance_sheet_keeps_the_lease_gap_of_the_annual_one(capsys, tmp_path, annual, why):
    assert_lease_gap(market_of(capsys, tmp_path, annual)["ev_with_leases"], why)


def test_an_interim_balance_sheet_with_its_lease_liabilities_keeps_its_own(capsys, tmp_path):
    market = market_of(capsys, tmp_path, {"RightofuseAssets": 500}, NoncurrentLeaseLiabilities=480)
    assert market["ev_with_leases"]["value"] is not None, market


@pytest.mark.parametrize("annual,overridden", [(LEASES, None), ({TOTAL_LEASES: 1300}, TOTAL_LEASES)],
                         ids=["tagged", "override"])
def test_a_silent_interim_after_a_year_with_leases_has_no_ev_with_leases(capsys, tmp_path, annual,
                                                                         overridden):
    market = market_of(capsys, tmp_path, annual, overridden)
    assert market["adjusted_ev"]["value"] is not None, market
    assert_lease_gap(market["ev_with_leases"], "lease_untagged_in_interim")


@pytest.mark.parametrize("annual", [{"RightofuseAssets": 4},
                                    {"NoncurrentLeaseLiabilities": 0, "CurrentLeaseLiabilities": 0}],
                         ids=["immaterial", "tagged-zero"])
def test_a_silent_interim_after_a_year_with_leases_judged_zero_stays_at_zero(capsys, tmp_path, annual):
    market = market_of(capsys, tmp_path, annual)
    assert market["ev_with_leases"]["value"] == market["adjusted_ev"]["value"] is not None, market


def test_the_reason_of_a_silent_interim_on_leases_is_plain_spanish():
    from valor.reasons import cell_sentence

    said = cell_sentence("missing_input:lease_noncurrent@2021(lease_untagged_in_interim)")
    assert said.endswith(": el informe intermedio no etiqueta los pasivos por arrendamiento"), said


def test_an_interim_total_of_lease_liabilities_is_its_own_sign(capsys, tmp_path):
    market = market_of(capsys, tmp_path, LEASES, LeaseLiabilities=1990)
    assert_lease_gap(market["ev_with_leases"], "lease_total_not_split")
