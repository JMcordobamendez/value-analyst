"""The kind of company (general, property owner, developer): read from the latest balance, answered by
hand with a reason and kept, and the raw figures the later rules and signs need (spec, section B)."""

from __future__ import annotations

import os
import shutil
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from esef_support import LEI, fact, filing_item, page, statements, xbrl_json, year

from valor import realestate, reasons
from valor.chart import load_ifrs
from valor.esef.client import BASE as REGISTER
from valor.esef.client import URL_FILINGS, EsefClient
from valor.esef.pipeline import fetch_esef
from valor.esef.report import read_report
from valor.http import CachedFetcher, seed_cache
from valor.model import Source
from valor.periods import ESEF_FORM
from valor.pipeline import OutOfScope
from valor.realestate import Kind, KindError, kind_in, kind_of, raw_signs
from valor.sec.facts import RawFact
from valor.store import Company, Store

CHART, MAPPING = load_ifrs()
END = date(2025, 12, 31)
GOLDEN = Path(__file__).parent / "golden" / "esef"
INSUR_LEI = "959800WGUAJ7RBWZRY77"
MERLIN_LEI = "959800L8KD863DP30X04"
IP = "ifrs-full:InvestmentProperty"
JV = "ifrs-full:InvestmentAccountedForUsingEquityMethod"
REVALUATION = "ifrs-full:GainsLossesOnFairValueAdjustmentInvestmentProperty"
DISPOSALS = "ifrs-full:GainsLossesOnDisposalsOfInvestmentProperties"
BARGAIN = "ifrs-full:GainRecognisedInBargainPurchaseTransaction"
OTHER_DISTRIBUTIONS = "ifrs-full:PaymentsOfOtherEquityInstruments"


def f(concept, value, *, start=None, end=END, filed=END, unit="EUR"):
    return RawFact(concept, unit, start, end, Decimal(value), "r", ESEF_FORM, filed, 2025, "FY")


def balance(*, assets="10000", owned="0", inventories="0", jv="0", end=END):
    named = (("ifrs-full:Assets", assets), (IP, owned), ("ifrs-full:Inventories", inventories), (JV, jv))
    return [f(concept, value, end=end) for concept, value in named if value != "0"]


def told(found: Kind) -> tuple:
    return found.kind, found.also, found.candidate


DEVELOPER_TOO = {"also": "developer"}
MIXED = {"kind": "property_owner", "also": "developer"}


@pytest.mark.parametrize(("owned", "inventories", "jv", "expected"), [
    ("8400", "410", "0", ("property_owner", None, None)),  # Merlin's shares, spec B2
    ("5880", "790", "440", ("property_owner", None, DEVELOPER_TOO)),  # Insur FY2025
    ("3830", "2430", "380", ("general", None, MIXED)),  # Insur FY2024, at cost
    ("5000", "999", "0", ("property_owner", None, None)),
    ("5000", "1000", "0", ("property_owner", None, DEVELOPER_TOO)),
    ("4999", "1", "0", ("general", None, MIXED)),  # owned just under a half: no longer an owner by rule
    ("999", "4500", "0", ("general", None, None)),
    ("1000", "4000", "0", ("general", None, MIXED)),
    ("1000", "3999", "0", ("general", None, None)),
    ("5000", "0", "1000", ("property_owner", None, DEVELOPER_TOO)),  # joint ventures are development
    ("1000", "2000", "2000", ("general", None, MIXED)),
    ("0", "6000", "0", ("general", None, None))])
def test_the_rules_of_the_kind_and_their_edges(owned, inventories, jv, expected):
    assert told(kind_of(balance(owned=owned, inventories=inventories, jv=jv))) == expected


def test_inventories_total_counts_and_is_not_added_to_inventories():
    total = f("ifrs-full:InventoriesTotal", "1000")
    assert kind_of([*balance(owned="5000"), total]).candidate == DEVELOPER_TOO
    both = [*balance(owned="5000", inventories="600"), f("ifrs-full:InventoriesTotal", "600")]
    assert kind_of(both).candidate is None


def test_the_evidence_gives_the_date_the_shares_and_the_concepts_read():
    found = kind_of(balance(owned="5880", inventories="790", jv="440"))
    assert found.evidence == {
        "date": "2025-12-31", "owned": "0.5880", "development": "0.1230",
        "concepts": {"ifrs-full:Assets": "10000", IP: "5880", "ifrs-full:Inventories": "790", JV: "440"}}
    assert found.set_by_hand is None
    # a share is cut, never rounded up: the evidence never shows a threshold that was not reached
    assert kind_of(balance(assets="100000", owned="49999")).evidence["owned"] == "0.4999"


def test_only_the_latest_balance_sheet_counts():
    old = balance(owned="9000", end=date(2024, 12, 31))
    assert told(kind_of([*old, *balance(owned="100")])) == ("general", None, None)


def test_no_total_of_assets_proves_nothing():
    assert told(kind_of([f(IP, "900")])) == ("general", None, None)
    assert told(kind_of([])) == ("general", None, None)


@pytest.mark.parametrize(("owned", "inventories", "candidate"), [
    ("9000", "0", {"kind": "property_owner"}),  # over either total: the rule would say owner
    ("9000", "2000", MIXED),
    ("6000", "0", {"kind": "property_owner"}),  # reaches its edge only over the smaller total
    ("3000", "3000", MIXED)])
def test_two_totals_of_assets_give_a_candidate_when_the_smaller_one_reaches_an_edge(owned, inventories,
                                                                                    candidate):
    two = [f("ifrs-full:Assets", "17000"), *balance(owned=owned, inventories=inventories)]
    found = kind_of(two)
    assert told(found) == ("general", None, candidate)
    assert found.evidence["two_totals_of_assets"] == ["10000", "17000"]
    assert found.evidence["concepts"]["ifrs-full:Assets"] == "10000"  # the smaller: the larger shares


@pytest.mark.parametrize("owned", ["0", "900"])  # no property, or some that reaches no edge over either
def test_two_totals_of_assets_alone_stop_nobody(owned):
    two = [f("ifrs-full:Assets", "17000"), *balance(owned=owned)]
    assert told(kind_of(two)) == ("general", None, None)


def test_the_same_total_given_twice_is_one_total():
    two = [f("ifrs-full:Assets", "10000"), *balance(owned="9000")]
    assert told(kind_of(two)) == ("property_owner", None, None)
    assert "two_totals_of_assets" not in kind_of(two).evidence


@pytest.mark.parametrize("first", [True, False])
def test_only_the_currency_of_the_report_counts_for_the_shares(first):
    dollars = [f("ifrs-full:Assets", "11000", unit="USD")]
    forints = [f(IP, "160000", unit="HUF"), f("ifrs-full:Inventories", "90000", unit="HUF")]
    euros = balance(owned="400", jv="10")
    facts = [*dollars, *forints, *euros] if first else [*euros, *forints, *dollars]
    found = kind_of(facts)
    assert told(found) == ("general", None, None)
    assert (found.evidence["owned"], found.evidence["development"]) == ("0.0400", "0.0010")
    assert "two_totals_of_assets" not in found.evidence


def test_a_concept_given_two_values_counts_with_the_largest():
    for values in (("100", "6000"), ("6000", "100")):
        facts = [*balance(), *(f(IP, v) for v in values)]
        assert told(kind_of(facts)) == ("property_owner", None, None)


@pytest.mark.parametrize(("inventories", "total"), [("200", "4000"), ("4000", "200")])
def test_the_larger_of_the_two_inventories_counts(inventories, total):
    facts = [*balance(owned="6000", inventories=inventories), f("ifrs-full:InventoriesTotal", total)]
    found = kind_of(facts)
    assert found.candidate == DEVELOPER_TOO and found.evidence["development"] == "0.4000"


def test_an_inventories_line_of_zero_does_not_hide_the_total():
    facts = [*balance(owned="1500"), f("ifrs-full:Inventories", "0"), f("ifrs-full:InventoriesTotal", "4000")]
    assert told(kind_of(facts)) == ("general", None, MIXED)


# ---------------------------------------------------------------- the raw figures (B6)

def test_raw_signs_keep_by_year_the_property_and_the_listed_tags_that_are_not_zero():
    last, this = (year(2024), year(2025))
    facts = [f(IP, "900", end=this[1]), f(IP, "800", end=last[1]),
             f(REVALUATION, "-50", start=this[0], end=this[1]),
             f(DISPOSALS, "3", start=this[0], end=this[1]),
             f("ifrs-full:GainsOnDisposalsOfInvestmentProperties", "4", start=last[0], end=last[1]),
             f(BARGAIN, "7", start=last[0], end=last[1]),
             f(OTHER_DISTRIBUTIONS, "0", start=this[0], end=this[1]),
             f("ifrs-full:Revenue", "100", start=this[0], end=this[1]),
             f(DISPOSALS, "1", start=date(2025, 1, 1), end=date(2025, 6, 30))]  # half a year: no
    assert raw_signs(facts, "EUR") == {
        "2024": {IP: "800", "ifrs-full:GainsOnDisposalsOfInvestmentProperties": "4", BARGAIN: "7"},
        "2025": {IP: "900", REVALUATION: "-50", DISPOSALS: "3"}}


@pytest.mark.parametrize("euros_first", [True, False])
def test_raw_signs_keep_only_the_currency_of_the_report(euros_first):
    start, end = year(2025)
    euros = [f(IP, "900"), f(DISPOSALS, "3", start=start, end=end)]
    forints = [f(IP, "360000", unit="HUF"), f(DISPOSALS, "1200", start=start, end=end, unit="HUF"),
               f(BARGAIN, "5", start=start, end=end, unit="HUF")]
    facts = [*euros, *forints] if euros_first else [*forints, *euros]
    assert raw_signs(facts, "EUR") == {"2025": {IP: "900", DISPOSALS: "3"}}


@pytest.mark.parametrize("close_first", [True, False])
def test_the_property_of_a_year_is_that_of_its_close_not_of_an_interim_balance(close_first):
    both = [f(IP, "900"), f(IP, "100", end=date(2025, 6, 30))]
    assert raw_signs(both if close_first else both[::-1], "EUR") == {"2025": {IP: "900"}}


def test_an_interim_balance_of_a_newer_report_does_not_replace_the_close_of_an_older_one():
    close = f(IP, "800", end=date(2024, 12, 31), filed=date(2024, 12, 31))
    interim = f(IP, "100", end=date(2024, 6, 30))
    assert raw_signs([close, interim], "EUR") == {"2024": {IP: "800"}}


def test_the_newest_report_gives_the_raw_figure_of_a_year_even_when_it_is_zero():
    start, end = year(2024)
    older = [f(DISPOSALS, "6", start=start, end=end, filed=end), f(IP, "800", end=end, filed=end)]
    newer = [f(DISPOSALS, "0", start=start, end=end, filed=END), f(IP, "850", end=end, filed=END)]
    assert raw_signs([*newer, *older], "EUR") == {"2024": {IP: "850"}}


# ---------------------------------------------------------------- the answer by hand (B3, B4)

@pytest.mark.parametrize(("args", "expected"), [
    ((None, None, None), None),
    (("general", None, "ordinary"), ("general", None, "ordinary")),
    (("property_owner", "none", "r"), ("property_owner", None, "r")),
    (("property_owner", "developer", "r"), ("property_owner", "developer", "r")),
    (("developer", "property_owner", "r"), ("developer", "property_owner", "r")),
    (("auto", None, None), ("auto", None, ""))])
def test_the_answer_of_the_options_of_fetch(args, expected):
    found = realestate.choose(*args)
    assert found == (None if expected is None else realestate.Choice(*expected))


@pytest.mark.parametrize(("args", "code"), [
    (("developer", None, "r"), "kind_not_ready"),
    (("developer", "none", "r"), "kind_not_ready"),
    (("property_owner", None, None), "usage"),
    (("property_owner", None, "  "), "usage"),
    ((None, "developer", None), "usage"),
    ((None, None, "r"), "usage"),
    (("general", "developer", "r"), "kind_refused"),
    (("auto", "developer", None), "kind_refused"),
    (("property_owner", "property_owner", "r"), "kind_refused"),
    (("developer", "developer", "r"), "kind_refused"),
    (("reinsurer", None, "r"), "kind_not_ready"),
    (("composite", None, "r"), "kind_not_ready"),
    (("bank", "developer", "r"), "kind_refused"),
    (("bank", None, ""), "usage"),
    (("property_owner", "insurer", "r"), "kind_refused")])
def test_an_answer_that_cannot_be_taken(args, code):
    with pytest.raises(KindError) as caught:
        realestate.choose(*args)
    assert caught.value.code == code


def test_a_company_without_the_key_is_general():
    assert told(kind_in(Company("lei:X", "X"))) == ("general", None, None)
    stored = {"kind": "property_owner", "also": None, "candidate": None, "evidence": {"date": "d"},
              "set_by_hand": None}
    assert kind_in(Company("lei:X", "X", detail={"kind": stored})) == Kind(**stored)


# ---------------------------------------------------------------- through the fetch

def register(tmp_path, facts, name="cache"):
    cache = tmp_path / name
    item = filing_item(END)
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page([item]), "2026-10-31")
    seed_cache(cache, REGISTER + item["attributes"]["json_url"], xbrl_json(facts), "2026-10-31")
    return CachedFetcher(cache, offline=True)


def property_company(tmp_path, *, owned=60, inventories=20, extra=(), name="cache"):
    """A synthetic company of 1000 million of assets, ``owned`` and ``inventories`` in per cent of it."""
    start, end = year(2025)
    lines = [fact(IP, owned * 10**7, end), fact("ifrs-full:Inventories", inventories * 10**7, end),
             fact(REVALUATION, -5 * 10**6, end, start=start)]
    return register(tmp_path, statements(2025, revenue=100, assets=1000, extra=[*lines, *extra]), name)


def fetch(fetcher, tmp_path, store=None, lei=LEI, **kw):
    store = store or Store(tmp_path / "v.sqlite")
    report = fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "docs", CHART, MAPPING, lei,
                        fetched_on=date(2026, 12, 22), **kw)
    return store, report


def detail(store, lei=LEI):
    return store.company(f"lei:{lei}").detail


def test_a_property_company_is_accepted_with_its_kind_and_raw_figures(tmp_path):
    store, report = fetch(property_company(tmp_path, inventories=4), tmp_path)
    kind = detail(store)["kind"]
    assert (kind["kind"], kind["also"], kind["candidate"]) == ("property_owner", None, None)
    assert detail(store)["real_estate"]["2025"] == {IP: "600000000", REVALUATION: "-5000000"}
    assert report.as_dict()["kind"] == kind
    assert not [n for n in report.notes if "--kind" in n]


def test_a_candidate_is_said_in_the_answer_of_the_fetch(tmp_path):
    _, report = fetch(property_company(tmp_path), tmp_path)
    assert report.kind["candidate"] == DEVELOPER_TOO
    assert any("--kind" in n for n in report.notes)


def test_a_general_company_leaves_no_new_key(tmp_path):
    store, report = fetch(property_company(tmp_path, owned=5), tmp_path)
    assert "kind" not in detail(store) and "real_estate" not in detail(store)
    assert "kind" not in report.as_dict()


def test_a_general_company_with_a_candidate_keeps_both_keys(tmp_path):
    store, _ = fetch(property_company(tmp_path, owned=30), tmp_path)
    assert detail(store)["kind"]["kind"] == "general" and detail(store)["kind"]["candidate"] == MIXED
    assert detail(store)["real_estate"]["2025"][IP] == "300000000"


@pytest.mark.parametrize("concept", ["ifrs-full:DepositsFromCustomers", "ifrs-full:InsuranceRevenue"])
@pytest.mark.parametrize("options", [{}, {"kind": "property_owner", "kind_reason": "a landlord"}])
def test_a_bank_or_an_insurer_is_refused_before_any_share_with_and_without_the_kind(tmp_path, concept,
                                                                                    options):
    fetcher = property_company(tmp_path, extra=[fact(concept, 5 * 10**6, END)])
    store = Store(tmp_path / "v.sqlite")
    with pytest.raises(OutOfScope, match="financial company"):
        fetch(fetcher, tmp_path, store, **options)
    assert store.companies() == []


@pytest.mark.parametrize(("owned", "given"), [(30, "general"), (30, "property_owner"),
                                              (60, "general"), (60, "property_owner")])
def test_an_answer_clears_the_candidate_and_is_kept_by_the_next_fetch(tmp_path, owned, given):
    fetcher = property_company(tmp_path, owned=owned)
    store, _ = fetch(fetcher, tmp_path)
    assert detail(store)["kind"]["candidate"]
    for options in ({"kind": given, "kind_reason": "it says so"}, {}):
        _, report = fetch(fetcher, tmp_path, store, **options)
        kind = detail(store)["kind"]
        assert (kind["kind"], kind["also"], kind["candidate"]) == (given, None, None)
        assert kind["set_by_hand"] == {"reason": "it says so", "at": "2026-12-22"}
        assert kind["evidence"]["development"] == "0.2000"  # the figures are read again
        assert report.kind == kind
    assert ("real_estate" in detail(store)) == (given != "general")


def test_the_figures_of_a_kept_answer_are_those_of_the_new_report(tmp_path):
    store, _ = fetch(property_company(tmp_path), tmp_path, kind="property_owner", kind_reason="r")
    _, report = fetch(property_company(tmp_path, owned=5, inventories=30, name="next"), tmp_path, store)
    kind = detail(store)["kind"]
    assert kind["kind"] == "property_owner"  # an answer by hand does not move
    assert (kind["evidence"]["owned"], kind["evidence"]["development"]) == ("0.0500", "0.3000")
    assert detail(store)["real_estate"]["2025"][IP] == "50000000"
    assert not [n for n in report.notes if "antes" in n]


@pytest.mark.parametrize(("first", "then", "expected"), [
    (60, 49, ["antes patrimonialista (alquiler 60,0 % y promoción 4,0 % del activo)",
              "ahora sin decidir (alquiler 49,0 % y promoción 4,0 % del activo)"]),
    (60, 0, ["antes patrimonialista (alquiler 60,0 % y promoción 4,0 % del activo)",
             "ahora general (alquiler 0,0 % y promoción 4,0 % del activo)"]),
    (5, 60, ["antes general (sin cifras guardadas)",
             "ahora patrimonialista (alquiler 60,0 % y promoción 4,0 % del activo)"])])
def test_a_kind_that_the_rule_changes_is_said_in_the_answer_of_the_fetch(tmp_path, first, then, expected):
    store, report = fetch(property_company(tmp_path, owned=first, inventories=4), tmp_path)
    assert not [n for n in report.notes if "antes" in n]  # a first fetch has nothing to compare with
    fetcher = property_company(tmp_path, owned=then, inventories=4, name="next")
    _, report = fetch(fetcher, tmp_path, store)
    notes = [n for n in report.notes if "antes" in n]
    assert len(notes) == 1 and all(part in notes[0] for part in expected), report.notes
    assert kind_in(store.company(f"lei:{LEI}")).kind == ("property_owner" if then >= 50 else "general")
    _, report = fetch(fetcher, tmp_path, store)
    assert not [n for n in report.notes if "antes" in n]  # said once: now it is the stored one


@pytest.mark.parametrize("owned", [0, 5])
def test_two_totals_of_assets_and_no_edge_reached_leave_no_new_key(tmp_path, owned):
    second = fact("ifrs-full:Assets", 1001 * 10**6, END)
    store, report = fetch(property_company(tmp_path, owned=owned, extra=[second]), tmp_path)
    assert "kind" not in detail(store) and "real_estate" not in detail(store)
    assert report.kind is None and not [n for n in report.notes if "--kind" in n]


@pytest.mark.parametrize(("first", "then", "before", "now"), [
    ((30, 30), (0, 30), "antes sin decidir", "ahora general"),
    ((60, 20), (60, 0), "antes sin decidir", "ahora patrimonialista"),
    ((60, 20), (5, 0), "antes patrimonialista", "ahora general"),
    ((5, 0), (60, 20), "antes general", "ahora patrimonialista"),
    ((30, 30), (60, 20), "antes sin decidir", "ahora patrimonialista")])
def test_a_candidate_that_nobody_answered_does_not_go_away_in_silence(tmp_path, first, then, before, now):
    store, _ = fetch(property_company(tmp_path, owned=first[0], inventories=first[1]), tmp_path)
    fetcher = property_company(tmp_path, owned=then[0], inventories=then[1], name="next")
    _, report = fetch(fetcher, tmp_path, store)
    notes = [n for n in report.notes if "antes" in n]
    assert len(notes) == 1 and before in notes[0] and now in notes[0], report.notes
    _, report = fetch(fetcher, tmp_path, store)
    assert not [n for n in report.notes if "antes" in n]


def test_a_candidate_that_is_still_there_is_not_a_change(tmp_path):
    fetcher = property_company(tmp_path, owned=30)
    store, _ = fetch(fetcher, tmp_path)
    _, report = fetch(fetcher, tmp_path, store)
    assert not [n for n in report.notes if "antes" in n]


def test_a_kind_that_becomes_a_candidate_is_said_as_not_settled(tmp_path):
    store, _ = fetch(property_company(tmp_path, inventories=4), tmp_path)
    second = fact("ifrs-full:Assets", 1001 * 10**6, END)
    fetcher = property_company(tmp_path, inventories=4, extra=[second], name="next")
    _, report = fetch(fetcher, tmp_path, store)
    (change,) = [n for n in report.notes if n.startswith("El tipo de empresa")]
    assert "ahora sin decidir" in change and "Se toma" not in change


@pytest.mark.parametrize(("share", "said"), [
    ("0.4999", "49,9 %"), ("0.0999", "9,9 %"), ("0.5000", "50,0 %"), ("0.1000", "10,0 %"),
    ("0.5875", "58,8 %"), ("0.1229", "12,3 %")])
def test_a_share_is_never_rounded_up_to_an_edge_it_did_not_reach(share, said):
    note = reasons.kind_candidate_sentence({"owned": share, "development": share})
    assert note.count(said) == 2, note


def test_the_note_of_more_than_two_totals_of_assets_does_not_say_two():
    evidence = {"owned": "0.6", "development": "0.2", "two_totals_of_assets": ["1000", "1001", "1002"]}
    note = reasons.kind_candidate_sentence(evidence)
    assert "varios totales de activo distintos (1.000, 1.001 y 1.002)" in note and "dos totales" not in note


def test_the_note_of_a_candidate_is_a_sentence_with_the_shares_and_the_answers(tmp_path):
    _, report = fetch(property_company(tmp_path), tmp_path)
    (note,) = [n for n in report.notes if "--kind" in n]
    assert "60,0 %" in note and "20,0 %" in note and "{" not in note and "--kind-reason" in note
    for options in ("--kind property_owner --also none", "--kind property_owner --also developer",
                    "--kind developer --also property_owner", "--kind general"):
        assert options in note
    assert "dos totales" not in note


def test_the_note_of_two_totals_of_assets_says_both(tmp_path):
    second = fact("ifrs-full:Assets", 1001 * 10**6, END)
    _, report = fetch(property_company(tmp_path, extra=[second]), tmp_path)
    (note,) = [n for n in report.notes if "--kind" in n]
    assert "dos totales de activo distintos (1.000.000.000 y 1.001.000.000)" in note


def test_kind_auto_goes_back_to_the_rule(tmp_path):
    fetcher = property_company(tmp_path, owned=30)
    store, _ = fetch(fetcher, tmp_path, kind="developer", also="property_owner", kind_reason="r")
    assert (detail(store)["kind"]["kind"], detail(store)["kind"]["also"]) == ("developer", "property_owner")
    fetch(fetcher, tmp_path, store, kind="auto")
    kind = detail(store)["kind"]
    assert (kind["kind"], kind["candidate"], kind["set_by_hand"]) == ("general", MIXED, None)


def test_developer_alone_is_not_ready_and_the_stored_company_does_not_change(tmp_path):
    fetcher = property_company(tmp_path)
    store, _ = fetch(fetcher, tmp_path)
    before, facts = store.company(f"lei:{LEI}"), store.facts(f"lei:{LEI}", source=Source.ESEF_XBRL)
    with pytest.raises(KindError) as caught:
        fetch(fetcher, tmp_path, store, kind="developer", kind_reason="it builds")
    assert caught.value.code == "kind_not_ready"
    assert store.company(f"lei:{LEI}") == before
    assert store.facts(f"lei:{LEI}", source=Source.ESEF_XBRL) == facts


# ---------------------------------------------------------------- the frozen companies

def _cache(name: str) -> Path:
    cache = GOLDEN / name / "cache"
    if not cache.is_dir():
        message = f"no frozen ESEF fixture for {name} (tools/capture_esef.py)"
        if os.environ.get("VALOR_REQUIRE_ESEF_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return cache


def _frozen(name: str, lei: str, root: Path, **kw):
    shutil.copytree(_cache(name), root / "cache")
    fetcher = CachedFetcher(root / "cache", offline=True)
    return (*fetch(fetcher, root, lei=lei, **kw), fetcher)


def test_merlin_is_a_property_owner_with_no_candidate(tmp_path):
    store, report, _ = _frozen("MERLIN", MERLIN_LEI, tmp_path)
    kind = kind_in(store.company(f"lei:{MERLIN_LEI}"))
    assert told(kind) == ("property_owner", None, None)
    assert abs(Decimal(kind.evidence["owned"]) - Decimal("0.840")) < Decimal("0.001")
    assert abs(Decimal(kind.evidence["development"]) - Decimal("0.041")) < Decimal("0.001")


def test_insur_is_an_owner_with_a_candidate_and_is_answered_as_a_developer(tmp_path):
    store, report, fetcher = _frozen("INSUR", INSUR_LEI, tmp_path)
    kind = kind_in(store.company(f"lei:{INSUR_LEI}"))
    assert told(kind) == ("property_owner", None, DEVELOPER_TOO)
    assert (kind.evidence["date"], kind.evidence["owned"], kind.evidence["development"]) == (
        "2025-12-31", "0.5875", "0.1229")
    signs = detail(store, INSUR_LEI)["real_estate"]
    assert signs["2025"] == {IP: "371170000.0", DISPOSALS: "14322000.0"}
    assert signs["2024"][DISPOSALS] == "8587000.0"  # the newest report's, not the 6504000 of the older one
    assert signs["2020"]["ifrs-full:GainsOnDisposalsOfInvestmentProperties"] == "258000"

    fetch(fetcher, tmp_path, store, INSUR_LEI, kind="developer", also="property_owner",
          kind_reason="47.7 % of the revenue is homes")
    kind = kind_in(store.company(f"lei:{INSUR_LEI}"))
    assert told(kind) == ("developer", "property_owner", None)


def test_insur_as_published_up_to_2024_is_a_candidate_and_not_silently_general():
    reports = []
    for body in _cache("INSUR").glob("*.body"):
        raw = body.read_bytes()
        if raw.lstrip().startswith(b"{") and b'"documentInfo"' in raw:
            reports.append(read_report(raw, filing_id=body.stem))
    newest = max((r for r in reports if r.fiscal_year <= 2024), key=lambda r: r.fiscal_year)
    assert newest.fiscal_year == 2024
    found = kind_of(newest.facts)
    assert told(found) == ("general", None, MIXED)
    assert (found.evidence["owned"], found.evidence["development"]) == ("0.3831", "0.2809")


@pytest.mark.parametrize(("name", "lei"), [("DIAGEO", "213800ZVIELEA55JMJ32"),
                                           ("INDITEX", "549300TTCXZOGZM2EY83")])
def test_an_ordinary_frozen_company_is_general_with_no_candidate_and_no_new_key(tmp_path, name, lei):
    store, report, _ = _frozen(name, lei, tmp_path)
    assert "kind" not in detail(store, lei) and "real_estate" not in detail(store, lei)
    assert report.kind is None


@pytest.mark.parametrize("options", [{}, {"kind": "property_owner", "kind_reason": "a landlord"}])
def test_a_property_owner_with_a_small_captive_enters(tmp_path, options):
    """7 % of its assets owed to the insured, under the name an industrial group tags too."""
    held = fact("ifrs-full:InsuranceContractsThatAreLiabilities", 70 * 10**6, END)
    store, _ = fetch(property_company(tmp_path, extra=[held]), tmp_path, **options)
    assert len(store.companies()) == 1
