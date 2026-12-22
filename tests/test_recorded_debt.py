"""The debt of a company of real estate is the total recorded from the page, never the tagged lines (spec,
C6), and a general company with a recorded total takes it too."""

from __future__ import annotations

import ast
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from metric_support import C, facts_of, grid
from realestate_support import GENERAL, MIXED, OWNER, entry, of_kind, printed
from test_latest import annual, company, quote, run
from test_realestate import INSUR_LEI, _frozen

import valor
from valor.analysis import analyse
from valor.calc import Grid
from valor.cli import main
from valor.debtsigns import DETAIL_KEY
from valor.fx import FxBook
from valor.metrics import blocks
from valor.metrics import market as mk
from valor.metrics.graham import graham
from valor.model import Flag, Status
from valor.printed import catalogue
from valor.store import Company, QuoteRow

D = Decimal
# the four concepts of Merlin that no line reads, 4,972,361 thousand together
MERLIN_SIGNS = [{"concept": f"ifrs-full:{name}", "value": str(value * 1000), "kind": "balance"}
                for name, value in (("LongtermBorrowings", 3_800_000), ("NotesAndDebenturesIssued", 900_000),
                                    ("CurrentPortionOfLongtermBorrowings", 200_000),
                                    ("Borrowings", 72_361))]


@pytest.fixture(scope="module")
def insur(tmp_path_factory):
    store, _, _ = _frozen("INSUR", INSUR_LEI, tmp_path_factory.mktemp("insur"))
    cid = f"lei:{INSUR_LEI}"
    return store.company(cid), store.facts(cid)


def insur_grid(insur, kind=None, *entries):
    stored, facts = insur
    return Grid(facts, stored.detail.get("basis_events", ()), kind=kind,
                printed=printed(*entries) if entries else None)


def merlin_grid(kind=None, *entries):
    lines = {"lt_debt": {2025: C(None, detail={DETAIL_KEY: MERLIN_SIGNS})},
             "interest_expense_debt": {2025: 142_000_000}, "cash": {2025: 1_214_945_000}}
    return Grid(facts_of(lines), kind=kind, printed=printed(*entries) if entries else None)


# ---------------------------------------------------------------- blocks.financial_debt

def test_insur_2024_with_a_record_is_the_record_and_not_the_gap_of_the_guard(insur):
    assert blocks.financial_debt(insur_grid(insur), 2024).reason.startswith("missing_input:lt_debt")
    g = insur_grid(insur, MIXED, entry("total_debt", 2024, 255_305))
    found = blocks.financial_debt(g, 2024)
    assert (found.value, found.reason) == (D(255_305_000), None)
    assert found.status == Status.PDF_CHECKED_PARTIAL and Flag.JUDGEMENT in found.flags
    assert found.inputs == ("total_debt@2024",)
    assert blocks.net_debt(g, 2024).value == D(199_915_000)


@pytest.mark.parametrize("kind", [MIXED, OWNER])
def test_insur_without_a_record_says_so_and_names_no_concept(insur, kind):
    g = insur_grid(insur, kind, entry("total_debt", 2025, 235_110))
    for year in (2021, 2022, 2023, 2024):
        found = blocks.financial_debt(g, year)
        assert (found.value, found.reason) == (None, "total_debt_not_recorded"), year
    assert blocks.net_debt(g, 2024).reason == "missing_input:financial_debt@2024(total_debt_not_recorded)"


def test_merlin_with_a_long_term_debt_no_line_maps(insur):
    assert "not_tagged_but_debt" in blocks.financial_debt(merlin_grid(), 2025).reason
    assert blocks.financial_debt(merlin_grid(OWNER), 2025).reason == "total_debt_not_recorded"
    g = merlin_grid(OWNER, entry("total_debt", 2025, 4_967_543))
    assert blocks.financial_debt(g, 2025).value == D(4_967_543_000)
    assert blocks.net_debt(g, 2025).value == D(3_752_598_000)


@pytest.mark.parametrize("kind", [None, GENERAL])
def test_a_general_company_with_a_record_takes_it_and_one_without_is_as_today(insur, kind):
    g = insur_grid(insur, kind, entry("total_debt", 2024, 255_305))
    assert blocks.financial_debt(g, 2024).value == D(255_305_000)
    assert blocks.financial_debt(g, 2023) == blocks.financial_debt(insur_grid(insur), 2023)
    assert blocks.financial_debt(g, 2023).reason.startswith("missing_input:lt_debt@2023(debt_total_above")


def test_a_general_company_never_says_total_debt_not_recorded():
    g = grid({"st_debt": {2024: 5}, "lt_debt": {2024: 7}, "cash": {2024: 1}})
    assert blocks.financial_debt(g, 2024).value == 12


@pytest.mark.parametrize(("kind", "entries", "value", "reason"), [
    # 3,723 thousand of minorities, which only the restated balance of 2025 brings
    (MIXED, (entry("total_debt", 2025, 235_110),), D(100 + 151_315_000 + 3_723_000), None),
    (MIXED, (), None, "missing_input:financial_debt@2025(total_debt_not_recorded)")])
def test_the_adjusted_ev_reads_the_same_debt(insur, kind, entries, value, reason):
    cap = mk.Val("market_cap", D(100), Status.OFFICIAL)
    m = mk.Market(cap, cap, cap, None, None)
    found = mk.adjusted_ev(insur_grid(insur, kind, *entries), 2025, m)
    assert (found.value, found.reason) == (value, reason)


@pytest.mark.parametrize("kind", [None, GENERAL])
def test_a_record_wins_over_a_figure_the_tags_give_and_is_marked_as_read_by_hand(kind):
    lines = {"st_debt": {2024: 100_000}, "lt_debt": {2024: 900_000}}
    tagged = blocks.financial_debt(Grid(facts_of(lines), kind=kind), 2024)
    assert (tagged.value, tagged.mark) == (D(1_000_000), "✓")
    g = Grid(facts_of(lines), kind=kind, printed=printed(entry("total_debt", 2024, 800)))
    found = blocks.financial_debt(g, 2024)
    assert (found.value, found.mark) == (D(800_000), "P½J")


@pytest.mark.parametrize(("entries", "leases", "debt"), [
    ([], 0, 700), ([entry("total_debt", 2024, value=800)], 100, 800)])
def test_a_recorded_debt_has_no_leases_inside_whatever_the_tags_say(entries, leases, debt):
    lines = {"lt_debt": {2024: C(700, concept="us-gaap:DebtAndCapitalLeaseObligations")},
             "lease_current": {2024: 20}, "lease_noncurrent": {2024: 80}, "cash": {2024: 0}}
    g = Grid(facts_of(lines), printed=printed(*entries) if entries else None)
    cap = mk.Val("market_cap", D(1000), Status.OFFICIAL)
    m = mk.Market(cap, cap, cap, None, None)
    assert blocks.leases(g, 2024).value == leases
    assert mk.adjusted_ev(g, 2024, m).value == 1000 + debt
    assert mk.ev_with_leases(g, 2024, m).value == 1000 + debt + leases


def test_the_catalogue_and_the_help_say_the_total_debt_is_without_leases(capsys):
    assert "without lease liabilities" in catalogue()["total_debt"].scope
    with pytest.raises(SystemExit):
        main(["printed-measure", "--help"], env={})
    assert "without lease liabilities" in " ".join(capsys.readouterr().out.split())


# ---------------------------------------------------------------- the grid of the commands

def debt_series(stored, facts):
    out = analyse(stored, facts, None, FxBook({}), today=date(2026, 12, 22))
    return out["series"]["solidity"]["financial_debt"]


def test_the_analysis_takes_the_kind_and_the_records_of_the_company(insur):
    stored, facts = insur
    series = debt_series(of_kind(stored, MIXED, [entry("total_debt", 2025, 235_110)]), facts)
    assert series["2025"]["value"] == D(235_110_000)
    assert series["2024"]["reason"] == "total_debt_not_recorded"


def graham_debt(stored, facts):
    row = QuoteRow(stored.company_id, "2026-12-22T10:00:00", "manual", D(10), "EUR", "2026-12-21", None,
                   {"reason": None})
    out = graham(stored, facts, row, FxBook({}), today=date(2026, 12, 22))
    liquidity = next(c for c in out["criteria"] if c["id"] == "liquidity")
    return liquidity["figures"]["long_term_debt"]


@pytest.mark.parametrize(("entries", "reason"), [
    ([], "total_debt_not_recorded"),
    ([entry("total_debt", 2025, 235_110)], "only_total_debt_recorded")])
def test_the_long_term_debt_of_graham_is_a_gap_for_these_kinds(insur, entries, reason):
    stored, facts = insur
    found = graham_debt(of_kind(stored, MIXED, entries), facts)
    assert (found["value"], found["reason"]) == (None, reason)
    general = graham_debt(of_kind(stored, GENERAL, entries), facts)
    assert general == graham_debt(Company(stored.company_id, stored.name, currency="EUR",
                                          detail={}), facts)


@pytest.mark.parametrize("entries", [[], [entry("total_debt", 2021, 900)]])
def test_the_net_debt_of_an_interim_balance_is_a_gap_for_these_kinds(entries):
    comp = of_kind(company(), OWNER, entries)
    sheet = run(comp=comp, yearly=annual())["balance_sheet"]
    for name in ("financial_debt", "net_debt"):
        assert sheet[name]["value"] is None, name
        assert "total_debt_not_recorded" in sheet[name]["reason"], name
    assert run(comp=comp)["market"]["adjusted_ev"]["value"] is None
    # the control: the same facts as a general company have the figures
    general = run(comp=of_kind(company(), GENERAL))
    assert general["balance_sheet"]["net_debt"]["value"] is not None
    assert general["market"]["adjusted_ev"]["value"] is not None
    assert quote() is not None


# ---------------------------------------------------------------- who reads the tagged debt

# Every module of the engine that names ``lt_debt`` or ``st_debt``, and why it may
NAMES_TAGGED_DEBT = {
    "metrics/blocks.py": "the one reader of the debt: it asks the kind first",
    "metrics/graham.py": "the long-term debt of Graham, which asks the kind first",
    "latest.py": "the interim balance sheet, whose debt is read by blocks with the kind",
    "debtsigns.py": "ingestion: the signs of debt no line reads",
    "derive.py": "ingestion: builds st_debt from its components",
    "pdf/assemble.py": "ingestion: builds lines from a PDF",
    "cli.py": "`valor gaps` lists the concepts no line reads",
    "report.py": "the filter that leaves the tagged debt out of the report (Task 6)",
}


def _names_debt(path: Path) -> bool:
    """A string of the code (not a docstring nor a comment) that names one of the two lines."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    said = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    return any(isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in said
               and re.search(r"\b(lt|st)_debt\b", n.value) for n in ast.walk(tree))


def test_no_other_module_names_the_tagged_debt():
    src = Path(valor.__file__).parent
    found = {p.relative_to(src).as_posix() for p in src.rglob("*.py") if _names_debt(p)}
    assert found <= set(NAMES_TAGGED_DEBT), sorted(found - set(NAMES_TAGGED_DEBT))
    assert set(NAMES_TAGGED_DEBT) - found <= {"report.py"}  # an entry nobody needs is taken out
