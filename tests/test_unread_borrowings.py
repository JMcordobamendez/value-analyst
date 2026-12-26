"""Borrowings an IFRS filing tags in concepts no line reads are a gap, never a zero and never net cash.
All through ``fetch`` and the read commands, on synthetic companies (the shape is that of a real ESEF filing,
with invented amounts)."""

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


@pytest.mark.parametrize("concept", [CURRENT, LOANS, BONDS, PAPER])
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
