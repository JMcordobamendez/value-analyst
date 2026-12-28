"""The registry of the kinds of company (``valor.kinds``): every kind answers every question."""

import ast
import json
from collections import Counter
from dataclasses import asdict, fields
from datetime import date
from pathlib import Path

import pytest
import realestate_support as support
from metric_support import facts_of

from valor import kinds
from valor.analysis import AnalysisError, analyse
from valor.calc import Grid
from valor.compare import Entry, compare
from valor.fx import FxBook
from valor.keyfigures import FIRST_PAGES, key_rows
from valor.kinds import PROPERTY_RULE_OUT
from valor.metrics.real_estate import recorded_figures, rule_out_lines
from valor.realestate import Kind
from valor.reasons import explain
from valor.report import _kind_rows
from valor.store import Company


def test_every_kind_the_engine_knows_has_its_entry():
    assert list(kinds.SPECS) == ["general", "property_owner", "developer", "bank", "insurer"]
    assert all(entry.id == key for key, entry in kinds.SPECS.items())
    assert [key for key, entry in kinds.SPECS.items() if entry.plain] == ["general"]
    assert kinds.spec(None) is kinds.spec("general")
    with pytest.raises(KeyError):
        kinds.spec("holding")


PROPERTY = {"plural_es": "empresas inmobiliarias", "plain": False, "tagged_debt": False,
            "block": "real_estate", "all_records": True, "diluted_shares": True, "restates": True,
            "property_signs": True, "interim_from_filings": False, "comparable": False, "has_parts": False,
            "by_pdf": False, "rule_out": kinds.PROPERTY_RULE_OUT,
            "groups": (("debt", "deuda"), ("result", "resultado"), ("value", "valor")),
            "qualifiers": (), "pending_code": None, "takes_perimeter": False, "dividends_from_tag": True,
            "intangibles_total": False, "insurance": False, "bank_tags": False, "capital_names": False,
            "debt_lines_hidden": True, "valued_on_equity": False,
            "rents_are_revenue": True}
FINANCE = {"plain": False, "tagged_debt": False, "all_records": True, "diluted_shares": False,
           "restates": False, "property_signs": False, "interim_from_filings": False, "comparable": False,
           "has_parts": False, "by_pdf": False, "judgement_keys": (),
           "takes_perimeter": True, "capital_names": True, "intangibles_total": True,
           "debt_lines_hidden": False, "rents_are_revenue": False}
# the table of the plan, «Where the engine asks for the kind of a company», every field of every row
TABLE = {
    "general": kinds.KindSpec(
        id="general", name_es="general", plural_es="", plain=True, tagged_debt=True, block=None,
        all_records=False, diluted_shares=False, restates=False, property_signs=False,
        interim_from_filings=True, comparable=True, has_parts=True, by_pdf=True, rule_out=None,
        judgement_keys=(), groups=(("debt", "deuda"), ("result", "resultado"), ("value", "valor")),
        qualifiers=(), pending_code=None, takes_perimeter=False, dividends_from_tag=True,
        capital_names=False, intangibles_total=False, insurance=False, bank_tags=False,
        debt_lines_hidden=False,
        valued_on_equity=False, rents_are_revenue=False),
    "property_owner": kinds.KindSpec(
        id="property_owner", name_es="patrimonialista", **PROPERTY,
        judgement_keys=("inmuebles.valoracion", "inmuebles.deuda", "inmuebles.reparto")),
    "developer": kinds.KindSpec(
        id="developer", name_es="promotora", **PROPERTY,
        judgement_keys=("promotora.ciclo", "promotora.suelo", "promotora.caja")),
    "bank": kinds.KindSpec(
        id="bank", name_es="banco", plural_es="bancos", block="bank",
        **FINANCE | {"judgement_keys": ("banca.provisiones", "banca.depositos")},
        groups=(("check_result", "resultado"), ("credit", "crédito"),
                ("capital_funding", "capital y financiación")),
        qualifiers=("perimeter",), pending_code="bank_check_pending", dividends_from_tag=False,
        bank_tags=True, rule_out=kinds.BANK_RULE_OUT, valued_on_equity=True,
        insurance=False),
    "insurer": kinds.KindSpec(
        id="insurer", name_es="aseguradora", plural_es="aseguradoras", block="insurer",
        **{**FINANCE, "rule_out": kinds.INSURER_RULE_OUT, "debt_lines_hidden": True,
           "judgement_keys": ("seguros.reservas",)},
        groups=(("underwriting", "suscripción"), ("reserves", "reservas"), ("capital", "capital")),
        qualifiers=(), pending_code="insurer_check_pending", dividends_from_tag=True, bank_tags=False,
        valued_on_equity=False, insurance=True),
}


@pytest.mark.parametrize("kind", list(TABLE))
def test_every_field_of_every_row_is_that_of_the_table(kind):
    assert asdict(kinds.SPECS[kind]) == asdict(TABLE[kind])


def test_the_table_of_this_test_writes_every_field():
    written = {"id", "name_es", "judgement_keys", *PROPERTY}
    assert written == {field.name for field in fields(kinds.KindSpec)}


@pytest.mark.parametrize(("kind", "name", "plural", "block"), [
    ("property_owner", "patrimonialista", "empresas inmobiliarias", "real_estate"),
    ("developer", "promotora", "empresas inmobiliarias", "real_estate"),
    ("bank", "banco", "bancos", "bank"), ("insurer", "aseguradora", "aseguradoras", "insurer")])
def test_a_kind_with_measures_of_its_own_says_its_names_and_three_groups(kind, name, plural, block):
    entry = kinds.spec(kind)
    assert (entry.name_es, entry.plural_es, entry.block) == (name, plural, block)
    assert len(entry.groups) == 3 and len({group for group, _ in entry.groups}) == 3
    assert not (entry.plain or entry.tagged_debt or entry.comparable or entry.has_parts or entry.by_pdf)


def test_the_two_financial_kinds_are_candidates_with_their_own_refusal_and_are_not_open():
    assert kinds.NOT_READY == {"bank", "insurer"} and kinds.FINANCIAL == ("bank", "insurer")
    assert [kinds.spec(k).pending_code for k in kinds.FINANCIAL] == ["bank_check_pending",
                                                                     "insurer_check_pending"]
    assert kinds.spec("bank").qualifiers == ("perimeter",) and not kinds.spec("insurer").qualifiers
    assert all(kinds.spec(k).takes_perimeter for k in kinds.FINANCIAL)
    assert not kinds.spec("bank").dividends_from_tag and kinds.spec("insurer").dividends_from_tag
    assert [k for k, entry in kinds.SPECS.items() if entry.intangibles_total] == list(kinds.FINANCIAL)


def test_a_candidate_records_as_the_kind_it_waits_for():
    assert kinds.record_kind("general", {"kind": "bank"}) == "bank"
    assert kinds.record_kind("general", {"kind": "holding"}) == "general"
    assert kinds.record_kind("property_owner", {"also": "developer"}) == "property_owner"
    assert kinds.pending(None) is None and kinds.pending({"also": "developer"}) is None


@pytest.mark.parametrize(("kind", "candidate", "kept"), [
    ("property_owner", None, True), ("developer", None, True), ("general", None, False),
    ("general", {"kind": "property_owner", "also": "developer"}, True),
    ("general", {"also": "developer"}, True), ("general", {"kind": "holding"}, False),
    ("general", {"kind": "bank"}, False), ("general", {"kind": "insurer"}, False)])
def test_the_property_figures_are_kept_for_a_property_business_only(kind, candidate, kept):
    assert kinds.keeps_property_signs(kind, candidate) is kept


SRC = Path(__file__).resolve().parents[1] / "src" / "valor"
NAMES = {"GENERAL", "PROPERTY_OWNER", "DEVELOPER", "HOLDING", "BANK", "INSURER", "BUSINESSES", "FINANCIAL",
         "NOT_READY", "BUSINESS_KEYS"}
WORDS = {"general", "property_owner", "developer", "bank", "insurer", "holding"}
# the modules that are the rules of the kinds themselves
OWN = ("kinds.py", "realestate.py", "esef/scope.py")
# a rule of one business alone, which no field of the registry stands for
ALLOWED = {("metrics/ffo.py", 'g.kind.kind == "property_owner"'),
           ("metrics/real_estate.py", 'g.kind.kind != "property_owner"')}


def compared(source: str) -> list[str]:
    """The comparisons and ``case`` patterns of ``source`` that name a kind, each as often as it is there."""
    def names_a_kind(node):
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            return any(map(names_a_kind, node.elts))
        called = getattr(node.func, "id", None) if isinstance(node, ast.Call) else None
        if called in ("frozenset", "set", "tuple", "list"):
            return any(map(names_a_kind, node.args))
        if isinstance(node, ast.Name):
            return node.id in NAMES
        if isinstance(node, ast.Attribute):
            return node.attr in NAMES
        return isinstance(node, ast.Constant) and node.value in WORDS

    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Compare) and any(map(names_a_kind, [node.left, *node.comparators])):
            found.append(ast.get_source_segment(source, node))
        elif isinstance(node, ast.MatchValue) and names_a_kind(node.value):
            found.append(ast.get_source_segment(source, node.value))
    return found


def differences(found: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """What ``found`` has over the allowances or lacks of them; a second copy of an allowed line counts."""
    have, allowed = Counter(found), Counter(ALLOWED)
    return sorted(((have - allowed) + (allowed - have)).elements())


def test_no_module_compares_a_kind_on_its_own():
    found = [(path.relative_to(SRC).as_posix(), segment)
             for path in SRC.rglob("*.py") if path.relative_to(SRC).as_posix() not in OWN
             for segment in compared(path.read_text(encoding="utf-8"))]
    assert differences(found) == [], "ask a field of valor.kinds.spec(kind) instead"


@pytest.mark.parametrize("source", ["x = kind.kind != GENERAL", 'x = kind == "general"',
                                    "x = kind in realestate.BUSINESSES", 'x = kind not in ("bank", other)',
                                    "x = found.kind == kinds.INSURER", 'x = kind != "holding"',
                                    "x = kind in kinds.NOT_READY", "x = key in BUSINESS_KEYS",
                                    'x = kind in frozenset({"bank"})', "x = kind in set((GENERAL, other))"])
def test_the_scan_sees_each_way_a_kind_is_compared(source):
    assert compared(source) == [source.removeprefix("x = ")]


@pytest.mark.parametrize(("pattern", "seen"), [
    ('"bank"', ['"bank"']), ("kinds.INSURER", ["kinds.INSURER"]),
    ('"general" | "developer"', ['"general"', '"developer"']), ('Kind(kind="holding")', ['"holding"']),
    ('"other"', []), ("_", [])])
def test_the_scan_sees_a_kind_matched(pattern, seen):
    assert compared(f"match kind:\n    case {pattern}:\n        pass") == seen


def test_the_scan_counts_the_same_comparison_twice_in_a_file():
    line = 'kind.kind != "property_owner"'
    assert compared(f"x = {line}\ny = {line}") == [line, line]
    once = sorted(ALLOWED)
    assert differences(once) == [] and differences([*once, once[0]]) == [once[0]]


def of(kind):
    return Kind(kind, None, None, {}, None)


def company(name, kind):
    return Company(f"lei:{name}", name, detail={"kind": of(kind).as_dict()})


def test_the_grid_answers_with_the_entry_of_its_kind():
    assert Grid([]).spec is kinds.spec("general")
    assert Grid([], kind=of("bank")).spec is kinds.spec("bank")


@pytest.mark.parametrize(("kind", "plural"), [("bank", "bancos"), ("insurer", "aseguradoras"),
                                              ("developer", "empresas inmobiliarias")])
def test_compare_refuses_a_company_of_another_kind_by_its_name(kind, plural):
    entries = [Entry(company("Uno", "general"), [], None, None), Entry(company("Dos", kind), [], None, None)]
    with pytest.raises(AnalysisError) as refused:
        compare(entries, [], today=date(2026, 12, 27))
    assert refused.value.code == "kind_not_comparable"
    assert str(refused.value) == f"`valor compare` no compara todavía {plural}: Dos"


def test_compare_names_each_kind_once():
    entries = [Entry(company(name, kind), [], None, None)
               for name, kind in (("A", "bank"), ("B", "property_owner"), ("C", "developer"), ("D", "bank"))]
    with pytest.raises(AnalysisError) as refused:
        compare(entries, [], today=date(2026, 12, 27))
    assert str(refused.value) == ("`valor compare` no compara todavía bancos ni empresas inmobiliarias: "
                                  "A, B, C, D")


def test_the_ficha_names_a_bank():
    assert _kind_rows(of("bank")) == [["Tipo de empresa", "banco"]]
    assert _kind_rows(of("general")) == []


def test_the_first_page_is_chosen_by_the_block_of_the_analysis(monkeypatch):
    assert set(FIRST_PAGES) == {"real_estate", "insurer", "bank"}
    monkeypatch.setitem(FIRST_PAGES, "bank", lambda analysis, money, ratio, shares: ["the bank's page"])
    assert key_rows({"bank": {"rows": 1}}) == ["the bank's page"]


def test_a_rule_table_rules_its_own_measures_with_its_own_reason():
    lines = {name: {"current": {"value": "1"}, "change": {"value": "2"}} for name in ("ebit", "capex", "fcf")}
    table = kinds.RuleOut(frozenset({"capex"}), "kind_rule")
    rule_out_lines(lines, table)
    assert lines["capex"]["current"]["reason"] == "kind_rule" and lines["fcf"]["current"] == {"value": "1"}


def test_an_open_kind_with_a_block_of_its_own_says_what_it_rules_out_and_has_its_first_page():
    for key, entry in kinds.SPECS.items():
        if entry.block and key not in kinds.NOT_READY:
            assert entry.rule_out and entry.rule_out.measures and explain(entry.rule_out.reason), key
            assert entry.block in FIRST_PAGES, key


def test_a_property_company_reads_every_recorded_measure_and_a_general_one_its_debt():
    held = support.printed(support.entry("ltv", 2025, value="0.315"), support.entry("total_debt", 2025, 9))
    for kind, listed in ((support.OWNER, ["ltv", "total_debt"]), (support.GENERAL, ["total_debt"])):
        g = Grid(facts_of({}, years=(2025,)), kind=kind, printed=held)
        assert sorted(recorded_figures(g, held, [2025])) == listed, kind.kind


@pytest.fixture
def bank_analysis():
    lines = {name: [value, value] for name, value in
             (("revenue", 100), ("operating_income", 10), ("total_assets", 1000), ("cfo", 20), ("capex", 5))}
    return analyse(company("Uno", "bank"), facts_of(lines, years=(2024, 2025)), None, FxBook({}),
                   today=date(2026, 12, 27))


def test_nothing_of_a_bank_is_ruled_out_as_of_a_property_company(bank_analysis):
    assert PROPERTY_RULE_OUT.reason not in json.dumps(bank_analysis, default=str)


def test_a_bank_has_no_block_of_a_property_company(bank_analysis):
    assert "real_estate" not in bank_analysis
