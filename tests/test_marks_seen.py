"""A figure copied from a marked document says so under every table that uses it, not only in the table of
what was copied. The uses are found by changing what was copied: a table that moves reads it."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import insurer_support as insurer
import pytest
import test_bank_report as bank
import test_keyfigures_real_estate as owner
from metric_support import facts_of
from realestate_support import GENERAL, INSUR_PRINTED, MERLIN_PRINTED, MIXED, of_kind

from valor.analysis import analyse
from valor.docmarks import MARKS_ES, PARENT_ONLY, REPLACED, said
from valor.fx import FxBook
from valor.labels import measure_labels_es
from valor.metrics.graham import graham
from valor.reasons import name_es
from valor.report import report_tables
from valor.store import QuoteRow

TODAY = owner.TODAY
# the copies themselves and the list of what is not known, which names the mark as one of its reasons
LISTS = ("printed_measures", "unknowns")
# the bank checks these against each other: one of them moved alone is a gap, with no figure to name a mark on
CROSS_CHECKED = {"bad_loan_base", "bad_loan_ratio", "bad_loans", "cet1_ratio_printed", "risk_weighted_assets"}
NO_LATEST = {"available": False, "reason": "x"}
PRICE = QuoteRow("x", "2026-12-27T09:00:00", "manual", Decimal("12"), "EUR", "2026-12-23")
insur = owner.insur


def marked(entries, *marks, times=None, proven=False):
    out = []
    for e in entries:
        e = {**e, "marks": list(marks)} if marks else dict(e)
        if proven:  # the passage that says the figure in the parent's document is the group's
            e["group_page"] = 1
        if times and e["value"] is not None:
            e["value"] = str(Decimal(e["value"]) * Decimal(times))
        out.append(e)
    return out


def built(company, facts, price=PRICE, years=()):
    company.detail["share_count_check"] = "ok"
    found = analyse(company, facts, price, FxBook({}), today=TODAY)
    checked = graham(company, facts, price, FxBook({}), today=TODAY)
    accounts = {"currency": "EUR", "fiscal_years": list(years) or sorted({f.fiscal_year for f in facts}),
                "lines": []}
    return report_tables(found, accounts, checked, NO_LATEST, None)


def general(entries, _):
    return built(owner.merlin_company(entries, kind=GENERAL), facts_of(owner.MERLIN_LINES))


def property_owner(entries, _):
    return built(owner.merlin_company(entries), facts_of(owner.FFO_LINES))


def mixed(entries, stored):
    company, facts = stored
    kind = replace(MIXED, evidence=company.detail["kind"]["evidence"])
    return built(of_kind(company, kind, entries), facts,
                 replace(PRICE, currency=company.currency or "EUR"))


def a_bank(entries, _):
    return built(bank.company(entries=entries), facts_of(bank.lines(), years=bank.YEARS))


def an_insurer(entries, _):
    return built(insurer.company(entries=entries), insurer.facts())


CASES = {"general": (general, lambda: MERLIN_PRINTED, "summary_figures"),
         "property_owner": (property_owner, lambda: owner.FFO_PRINTED, "summary_figures"),
         "mixed": (mixed, lambda: INSUR_PRINTED, "summary_figures"),
         "bank": (a_bank, bank.records, "summary_figures"),
         "insurer": (an_insurer, insurer.records, "summary_figures")}


@pytest.mark.parametrize("mark", [PARENT_ONLY, REPLACED])
@pytest.mark.parametrize("case", CASES)
def test_every_table_that_reads_a_marked_figure_says_so(case, mark, insur):
    make, entries, first_page = CASES[case]
    # nothing is read of the parent's document without the passage of the group
    proven = mark == PARENT_ONLY
    tables = make(marked(entries(), mark, proven=proven), insur)
    moved = make(marked(entries(), mark, proven=proven, times="1.07"), insur)
    phrase = said(mark, proven)
    reads = {name for name in tables if tables[name] != moved.get(name)}
    assert first_page in reads or "market" in reads or case == "bank", reads
    silent = sorted(name for name in reads if not name.startswith("unknowns") and phrase not in tables[name])
    assert not silent, silent


@pytest.mark.parametrize("case", CASES)
def test_with_no_marked_document_nothing_is_said(case, insur):
    make, entries, _ = CASES[case]
    said = "\n".join(make(marked(entries()), insur).values())
    assert not [phrase for phrase in MARKS_ES.values() if phrase in said]


def test_the_first_page_says_which_figure_and_of_what_year(insur):
    first = general(marked(MERLIN_PRINTED, PARENT_ONLY, proven=True), insur)["summary_figures"]
    assert f"«Deuda financiera total» de 2025, {said(PARENT_ONLY, True)}" in first


def one_marked(entries, measure, proven, times=None):
    return [marked([e], PARENT_ONLY, proven=proven, times=times)[0] if e["measure"] == measure else dict(e)
            for e in entries]


@pytest.mark.parametrize("case", CASES)
def test_each_marked_figure_is_named_under_every_table_it_moves(case, insur):
    """One measure marked and changed at a time: a table that says the mark of another one is not enough."""
    make, entries, _ = CASES[case]
    proven = True
    silent = []
    for measure in sorted({e["measure"] for e in entries()} - CROSS_CHECKED):
        tables = make(one_marked(entries(), measure, proven), insur)
        moved = make(one_marked(entries(), measure, proven, times="1.07"), insur)
        named = f"«{measure_labels_es().get(measure) or name_es(measure)}» de "
        # the changed table is read: a footnote may quote the figure only once it would look different
        silent += [(measure, name) for name in tables
                   if tables[name] != moved.get(name) and not name.startswith(LISTS)
                   and named not in moved[name]]
    assert not silent, silent


def moved_cells(a, b, path=""):
    """``(path, notes)`` of every figure of an analysis that changed with what was copied."""
    if isinstance(a, dict) and isinstance(b, dict):
        if "notes" in a and a.get("value") is not None and a["value"] != b.get("value"):
            yield path, a["notes"]
        for key in a.keys() & b.keys():
            yield from moved_cells(a[key], b[key], f"{path}.{key}")
    elif isinstance(a, list) and isinstance(b, list):
        for i, (x, y) in enumerate(zip(a, b, strict=False)):
            yield from moved_cells(x, y, f"{path}.{i}")


def analysed(company, facts):
    company.detail["share_count_check"] = "ok"
    return analyse(company, facts, PRICE, FxBook({}), today=TODAY)


ANALYSES = {"bank": (lambda e: analysed(bank.company(entries=e), facts_of(bank.lines(), years=bank.YEARS)),
                     bank.records),
            "insurer": (lambda e: analysed(insurer.company(entries=e), insurer.facts()), insurer.records)}


@pytest.mark.parametrize("case", ANALYSES)
def test_every_figure_of_a_bank_or_an_insurer_that_reads_a_marked_one_carries_the_mark(case):
    """Their blocks have no table yet: the mark is asked of the figure, which every table reads it from."""
    make, entries = ANALYSES[case]
    before, after = (make(marked(entries(), REPLACED, times=times)) for times in (None, "1.07"))
    cells = list(moved_cells(before, after))
    assert len(cells) > 5, cells
    assert not [path for path, notes in cells if not any(n.startswith("doc_mark:") for n in notes)]


@pytest.mark.parametrize("make", [general, property_owner])
def test_a_report_is_drawn_when_a_marked_document_leaves_its_figures_out(make, insur):
    """Parent only and no passage of the group, as when the document is marked after its records."""
    entries = CASES["property_owner"][1]()
    assert make(marked(entries, PARENT_ONLY), insur)["summary_figures"]
