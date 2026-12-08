"""A figure whose adjustments the filing may tag with a concept nobody reads is judged and says which."""

from datetime import date
from decimal import Decimal

import pytest
from metric_support import C, facts_of, grid

import valor.analysis
import valor.compare
from valor.analysis import analyse
from valor.calc import Grid
from valor.compare import Entry, compare
from valor.fx import FxBook
from valor.metrics.normalised import (
    POSSIBLE_NOTE,
    bridge,
    fcf_normalised,
    fcf_normalised_before_leases,
    fcf_normalised_total_capex,
    fcf_normalised_total_capex_before_leases,
    possible_untagged,
)
from valor.model import Flag
from valor.reasons import FAMILIES, JUDGEMENT_TEXT, cell_sentence, explain
from valor.store import Company

D = Decimal
Y = [2022, 2023]
FOUR = (fcf_normalised, fcf_normalised_before_leases, fcf_normalised_total_capex,
        fcf_normalised_total_capex_before_leases)
BUSINESS = {"concept": "GainLossOnSaleOfBusinessUnit", "term": "disposal_investments"}
SENTENCE = ("la empresa etiqueta un concepto que el motor no lee y que puede ser una plusvalía o un "
            "deterioro: el FCF normalizado de ese año puede incluirlo sin corregir")


BASE_DA = {"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
           "dep_ppe": [45, 50], "net_profit": [90, 100], "lease_principal_paid": [-10, -12]}


def world(possible=None, **lines):
    base = {"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
            "dep_ppe": [45, 50], "net_profit": [90, 100], "da_total": [48, 50],
            "lease_principal_paid": [-10, -12]}
    return grid({**base, **lines}, years=Y, possible=possible)


def test_a_figure_without_a_possible_adjustment_is_not_judged():
    out = fcf_normalised(world(), 2023)
    assert out.value == D(109) and Flag.JUDGEMENT not in out.flags
    assert not [n for n in out.notes if n.startswith(POSSIBLE_NOTE)]


def test_the_four_figures_are_judged_and_name_the_concept_and_no_value_moves():
    g = world({"2023": [BUSINESS]})
    assert [f(g, 2023).value for f in FOUR] == [D(109), D(121), D(38), D(50)]
    for fn in FOUR:
        out = fn(g, 2023)
        assert Flag.JUDGEMENT in out.flags
        assert f"{POSSIBLE_NOTE}GainLossOnSaleOfBusinessUnit" in out.notes


def test_a_term_the_filer_does_tag_is_not_a_possible_adjustment():
    g = world({"2023": [BUSINESS]}, disposal_gains_investments=[0, 30])
    assert possible_untagged(g, 2023) == []


def test_the_term_must_be_an_assumed_zero_in_every_line_it_reads():
    impairment = {"concept": "ImpairmentOfOtherAssets", "term": "impairment"}
    assert possible_untagged(world({"2023": [impairment]}), 2023) == [
        f"{POSSIBLE_NOTE}ImpairmentOfOtherAssets"]
    tagged = world({"2023": [impairment]}, impairment_goodwill=[0, 10])
    assert possible_untagged(tagged, 2023) == []


def test_a_discontinued_term_is_checked_against_its_own_line():
    found = {"concept": "IncomeLossFromDiscontinuedOperationsOther", "term": "discontinued"}
    assert possible_untagged(world({"2023": [found]}), 2023) == [
        f"{POSSIBLE_NOTE}IncomeLossFromDiscontinuedOperationsOther"]
    assert possible_untagged(world({"2023": [found]}, discontinued_ops=[0, -5]), 2023) == []


def test_only_the_adjustments_of_the_year_count():
    assert possible_untagged(world({"2022": [BUSINESS]}), 2023) == []


def test_two_concepts_give_two_notes_in_order():
    other = {"concept": "GainLossOnSaleOfSubsidiaryStock", "term": "disposal_investments"}
    notes = possible_untagged(world({"2023": [BUSINESS, other]}), 2023)
    assert notes == [f"{POSSIBLE_NOTE}GainLossOnSaleOfBusinessUnit",
                     f"{POSSIBLE_NOTE}GainLossOnSaleOfSubsidiaryStock"]


# ---- the name of the note and its words, typed by hand


def test_the_note_is_named_and_worded_by_hand():
    assert POSSIBLE_NOTE == "possible_untagged_adjustment:"
    code = "possible_untagged_adjustment:GainLossOnSaleOfBusinessUnit"
    assert explain(code) == SENTENCE and cell_sentence(code) == SENTENCE
    family = next(f for f in FAMILIES if f.prefix == "possible_untagged_adjustment")
    assert family.note is True and family.shown is True  # a note, not a gap
    assert ("possible_untagged_adjustment", SENTENCE) in JUDGEMENT_TEXT


def test_the_exact_notes_of_a_figure_are_the_concept_and_nothing_else_of_the_family():
    g = world({"2023": [BUSINESS]})
    assert [n for n in fcf_normalised(g, 2023).notes if n.startswith("possible")] == [
        "possible_untagged_adjustment:GainLossOnSaleOfBusinessUnit"]


# ---- each term fires only when every line it reads is an assumed zero

ONE = {"impairment": ("ImpairmentOfOtherAssets", ("impairments", "impairment_goodwill",
                                                    "impairment_intangibles")),
       "disposal_assets": ("GainLossOnDisposalOfEquipment", ("disposal_gains_assets",)),
       "disposal_investments": ("GainLossOnSaleOfBusinessUnit", ("disposal_gains_investments",)),
       "discontinued": ("IncomeLossFromDiscontinuedOperationsOther", ("discontinued_ops",))}
CASES = [(term, line) for term, (_, lines) in ONE.items() for line in lines]
TAGGED = {"a tagged amount": C(5), "a tagged zero": C(0), "a gap": C(None, reason="unmapped_concept")}


def one_term(term, **lines):
    concept = ONE[term][0]
    return possible_untagged(world({"2023": [{"concept": concept, "term": term}]}, **lines), 2023)


@pytest.mark.parametrize("term", sorted(ONE))
def test_a_term_with_every_line_an_assumed_zero_gives_its_note(term):
    assert one_term(term) == [f"possible_untagged_adjustment:{ONE[term][0]}"]


@pytest.mark.parametrize("how", sorted(TAGGED))
@pytest.mark.parametrize(("term", "line"), CASES)
def test_a_line_the_filer_tags_in_any_way_silences_its_term(term, line, how):
    assert one_term(term, **{line: [0, TAGGED[how]]}) == []


@pytest.mark.parametrize(("term", "line"), CASES)
def test_the_other_terms_lines_do_not_silence_a_term(term, line):
    others = [other for t, other in CASES if t != term]
    tagged = {other: [0, 5] for other in others}
    assert one_term(term, **tagged) == [f"possible_untagged_adjustment:{ONE[term][0]}"]


def test_an_impairment_with_only_one_of_its_three_lines_untagged_is_silenced_by_the_others():
    assert one_term("impairment", impairments=[0, 5], impairment_goodwill=[0, 5]) == []


def test_a_note_of_one_term_is_not_a_note_of_another():
    both = world({"2023": [BUSINESS, {"concept": "ImpairmentOfOtherAssets", "term": "impairment"}]},
                 impairment_goodwill=[0, 10])
    assert possible_untagged(both, 2023) == ["possible_untagged_adjustment:GainLossOnSaleOfBusinessUnit"]


def test_the_notes_come_in_the_order_of_the_terms_of_the_engine():
    found = [{"concept": ONE[t][0], "term": t} for t in ("discontinued", "disposal_investments",
                                                         "disposal_assets", "impairment")]
    assert possible_untagged(world({"2023": found}), 2023) == [
        "possible_untagged_adjustment:ImpairmentOfOtherAssets",
        "possible_untagged_adjustment:GainLossOnDisposalOfEquipment",
        "possible_untagged_adjustment:GainLossOnSaleOfBusinessUnit",
        "possible_untagged_adjustment:IncomeLossFromDiscontinuedOperationsOther"]


# ---- a D&A that already holds the impairments leaves no impairment to flag

IMP = {"concept": "ImpairmentOfOtherAssets", "term": "impairment"}
INSIDE = "ifrs-full:DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss"


def test_an_impairment_is_not_flagged_where_the_da_already_holds_the_impairments():
    g = grid({**BASE_DA, "da_total": [C(48), C(50, concept=INSIDE)]}, years=Y, possible={"2023": [IMP]})
    assert "impairments_inside_da" in fcf_normalised(g, 2023).notes
    assert possible_untagged(g, 2023) == []
    assert Flag.JUDGEMENT not in fcf_normalised(g, 2023).flags


def test_an_impairment_is_flagged_where_the_da_is_the_plain_one():
    g = grid({**BASE_DA, "da_total": [C(48), C(50, concept="ifrs-full:DepreciationAndAmortisationExpense")]},
             years=Y, possible={"2023": [IMP]})
    assert "impairments_inside_da" not in fcf_normalised(g, 2023).notes
    assert possible_untagged(g, 2023) == ["possible_untagged_adjustment:ImpairmentOfOtherAssets"]


@pytest.mark.parametrize("term", ["discontinued", "disposal_assets", "disposal_investments"])
def test_a_term_that_is_not_an_impairment_is_still_flagged_where_the_da_holds_the_impairments(term):
    concept = {"discontinued": "IncomeLossFromDiscontinuedOperationsOther",
               "disposal_assets": "GainLossOnDisposalOfEquipment",
               "disposal_investments": "GainLossOnSaleOfBusinessUnit"}[term]
    g = grid({**BASE_DA, "da_total": [C(48), C(50, concept=INSIDE)]}, years=Y,
             possible={"2023": [IMP, {"concept": concept, "term": term}]})
    assert possible_untagged(g, 2023) == [f"possible_untagged_adjustment:{concept}"]


# ---- the hint never moves a figure


WORLDS = [{}, {"impairment_goodwill": [0, 10], "disposal_gains_assets": [0, 5]},
          {"disposal_gains_investments": [0, 30]}, {"discontinued_ops": [0, -40]},
          {"associates_undistributed": [0, 25]}]
EVERY = [{"concept": ONE[t][0], "term": t} for t in ONE]


@pytest.mark.parametrize("lines", WORLDS)
def test_no_figure_value_changes_with_or_without_possible_adjustments(lines):
    plain, hinted = world(**lines), world({"2022": EVERY, "2023": EVERY}, **lines)
    for fn in FOUR:
        for y in Y:
            a, b = fn(plain, y), fn(hinted, y)
            assert (a.value, a.status) == (b.value, b.status), (fn.__name__, y, lines)
    for y in Y:
        for row, val in bridge(hinted, y).items():
            assert val.value == bridge(plain, y)[row].value, (row, y, lines)


def test_a_figure_that_is_a_gap_stays_a_gap_with_a_possible_adjustment():
    g = world({"2023": [BUSINESS]}, net_profit=[90, None])
    out = fcf_normalised(g, 2023)
    assert out.value is None


# ---- an older company: no key, nothing possible


def test_a_grid_without_possible_adjustments_has_nothing_possible():
    lines = {"revenue": [800, 1000]}
    for given in (None, {}, {"2022": []}):
        g = Grid(facts_of(lines, years=Y), possible_adjustments=given)
        assert g.possible(2023, "impairment") == [] and g.possible(2022, "disposal_assets") == []
    assert Grid(facts_of(lines, years=Y)).possible(2023, "impairment") == []


def test_the_grid_reads_the_year_and_the_term_and_gives_the_concept_names():
    g = world({"2023": [BUSINESS, {"concept": "ImpairmentOfOtherAssets", "term": "impairment"}]})
    assert g.possible(2023, "impairment") == ["ImpairmentOfOtherAssets"]
    assert g.possible(2023, "disposal_investments") == ["GainLossOnSaleOfBusinessUnit"]
    assert g.possible(2023, "discontinued") == []
    assert g.possible(2022, "impairment") == []


# ---- the production wiring: analyse and compare hand the stored scan to the Grid


def _company(detail):
    cover = {"status": "ok", "shares": "100", "as_of": "2023-12-15"}
    return Company("c", "C", ticker="C", currency="EUR", accounting_standard="us-gaap",
                   fetched_on="2026-10-21",
                   detail={"cover_count": cover, "share_count_check": "ok",
                           "last_annual": {"filed": "2024-02-15"}, **detail})


def _facts():
    return facts_of({"revenue": [1500] * 3, "cfo": [200] * 3, "capex_ppe": [-50] * 3,
                     "ppe_net": [500] * 3, "dep_ppe": [60] * 3, "lease_principal_paid": [-5] * 3},
                    years=[2021, 2022, 2023])


class Spy(Grid):
    built: list = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        Spy.built.append(self)


TODAY = date(2024, 1, 15)
STORED = {"possible_adjustments": {"2023": [BUSINESS]}}


@pytest.fixture
def spy():
    Spy.built = []
    return Spy


def test_analyse_hands_the_stored_scan_to_the_grid(monkeypatch, spy):
    monkeypatch.setattr(valor.analysis, "Grid", spy)
    analyse(_company(STORED), _facts(), None, FxBook({}), today=TODAY)
    [g] = spy.built
    assert g.possible(2023, "disposal_investments") == ["GainLossOnSaleOfBusinessUnit"]
    assert g.possible(2022, "disposal_investments") == []


def test_compare_hands_the_stored_scan_to_the_grid(monkeypatch, spy):
    monkeypatch.setattr(valor.compare, "Grid", spy)
    compare([Entry(_company(STORED), _facts(), None, FxBook({}))], [], today=TODAY)
    [g] = spy.built
    assert g.possible(2023, "disposal_investments") == ["GainLossOnSaleOfBusinessUnit"]


@pytest.mark.parametrize("detail", [{}, {"possible_adjustments": None}])
def test_an_older_company_without_the_key_is_nothing_possible_and_does_not_crash(monkeypatch, spy, detail):
    monkeypatch.setattr(valor.analysis, "Grid", spy)
    analyse(_company(detail), _facts(), None, FxBook({}), today=TODAY)
    monkeypatch.setattr(valor.analysis, "Grid", Grid)
    monkeypatch.setattr(valor.compare, "Grid", spy)
    compare([Entry(_company(detail), _facts(), None, FxBook({}))], [], today=TODAY)
    assert len(spy.built) == 2
    assert all(g.possible(y, t) == [] for g in spy.built for y in (2021, 2022, 2023)
               for t in ("impairment", "disposal_assets", "disposal_investments", "discontinued"))


def test_the_recurrence_note_comes_before_the_possible_ones_and_the_figure_is_judged_once():
    years = [2019, 2020, 2021, 2022, 2023]
    lines = {"revenue": [800, 850, 900, 950, 1000], "ppe_net": [200, 220, 240, 260, 280],
             "capex_ppe": [-90] * 5, "dep_ppe": [45] * 5, "net_profit": [90] * 5, "da_total": [48] * 5,
             "lease_principal_paid": [-10] * 5, "impairment_goodwill": [0, 0, 5, 6, 7]}
    g = grid(lines, years=years, possible={"2023": [BUSINESS]})
    out = fcf_normalised(g, 2023)
    assert [n for n in out.notes if n.startswith(("impairments_recur", "possible"))] == [
        "impairments_recur", "possible_untagged_adjustment:GainLossOnSaleOfBusinessUnit"]
    assert Flag.JUDGEMENT in out.flags and len(set(out.flags)) == len(out.flags)
