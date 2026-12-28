"""A figure copied from a marked document says so under every table that uses it, not only in the table of
what was copied. The uses are found by changing what was copied: a table that moves reads it."""

from __future__ import annotations

import re
from dataclasses import replace
from decimal import Decimal

import insurer_support as insurer
import pytest
import test_bank_report as bank
import test_keyfigures_real_estate as owner
from metric_support import facts_of
from realestate_support import GENERAL, INSUR_PRINTED, MERLIN_PRINTED, MIXED, of_kind

from valor import report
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


class Named:
    """Stands for the footnotes: each one is called by the figure it names."""

    def reason(self, code):
        return code.rpartition(":")[2]


def cell(measure, value, year="2025"):
    return {"value": value, "mark": "P", "entry": {}, "notes": [f"doc_mark:replaced:0:{measure}@{year}"]}


def by_year(measure, before, last):
    return {"2024": cell(measure, before, "2024"), "2025": cell(measure, last)}


def test_each_sentence_of_the_first_page_of_a_bank_names_the_marks_of_what_it_quotes():
    facts = {"compares_years": True, "equity_charges": "5000000", "discontinued": None,
             "held_over_limit": False, "hedges": True, "rules": None, "average": None}
    series = {"rote": {"2025": cell("rote", "0.10")}, "efficiency": by_year("efficiency", "0.50", "0.40"),
              "efficiency_without_charges": by_year("without", "0.48", "0.46")}
    held = {"rote_printed": {"2025": cell("rote_printed", "0.20")},
            "regulatory_charges": {"2025": cell("regulatory_charges", "9")},
            "bond_hedges": {"2025": cell("bond_hedges", "3000000")},
            "bonds_book": by_year("bonds_book", "100", "100"),
            "bonds_fair_value": by_year("bonds_fair_value", "80", "90")}
    analysis = {report.BANK_BLOCK: {"series": series, "sentences": facts, "first_year": 2000},
                "latest_balance": {"fiscal_year": 2025}, "currency": "EUR", "recorded": held}
    said = [s for s in report._bank_sentences(analysis, Named()) if "[" in s]
    assert [re.findall(r"\[(\w+)@(\d+)\]", s) for s in said] == [
        [("rote_printed", "2025"), ("rote", "2025")],
        [("efficiency", "2024"), ("efficiency", "2025"), ("without", "2024"), ("without", "2025")],
        [("regulatory_charges", "2025")],
        [("bond_hedges", "2025"), ("bonds_book", "2024"), ("bonds_fair_value", "2024"),
         ("bonds_book", "2025"), ("bonds_fair_value", "2025")]]


def test_each_sentence_of_the_first_page_of_an_insurer_names_the_marks_of_what_it_quotes():
    names = ("solvency_ratio", "solvency_ratio_unadjusted", "solvency_without_deferred_tax",
             "valuation_adjustments")
    series = {name: {"2025": cell(name, value)} for name, value in
              zip(names, ("2.0", "1.8", "1.9", "4000000"), strict=True)}
    series |= {name: {"2025": {"value": None}} for name in ("float_cost", "underwriting_result",
                                                           "tbv_per_share")}
    basis = {"perimeter": "group", "model": "standard_formula", "as_of": "2025-12-31"}
    block = {"series": series, "comparable_years": 9, "old_standard": False, "minorities": False,
             "assets_held_for_sale": False, "confidence_fall": {"from": "0.80", "to": "0.70"},
             "qualifiers": {m: {"2025": basis} for m in (*names[:2], "own_funds")}}
    held = {"risk_adjustment_confidence": by_year("confidence", "0.80", "0.70")}
    analysis = {report.INSURER_BLOCK: block, "latest_balance": {"fiscal_year": 2025}, "currency": "EUR",
                "company": "x", "recorded": held}
    said = [s for s in report._insurer_sentences(analysis, Named()) if "[" in s]
    assert [re.findall(r"\[(\w+)@(\d+)\]", s) for s in said] == [
        [("confidence", "2024"), ("confidence", "2025")], [("solvency_ratio_unadjusted", "2025")],
        [("solvency_without_deferred_tax", "2025")], [("valuation_adjustments", "2025")]]
