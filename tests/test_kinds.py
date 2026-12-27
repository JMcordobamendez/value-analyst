"""The registry of the kinds of company (``valor.kinds``): every kind answers every question."""

import pytest

from valor import kinds


def test_every_kind_the_engine_knows_has_its_entry():
    assert list(kinds.SPECS) == ["general", "property_owner", "developer", "bank", "insurer"]
    assert all(entry.id == key for key, entry in kinds.SPECS.items())
    assert [key for key, entry in kinds.SPECS.items() if entry.plain] == ["general"]
    assert kinds.spec(None) is kinds.spec("general")
    with pytest.raises(KeyError):
        kinds.spec("holding")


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
