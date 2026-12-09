"""Every yield key the engine writes has a label, so that no report command breaks on it."""

from decimal import Decimal

from test_analysis import company
from test_analysis_fcf_yields import ENTRY, run

from valor.report import (
    NORMALISED_YIELD_ES,
    NORMALISED_YIELDS,
    RANGE_SIDES,
    _yield_label,
    drawn_simple,
    note_yields,
    unknowns_tables,
)

D = Decimal
PLAIN = "Rentabilidad FCF"


def test_every_yield_of_the_note_has_a_label_and_the_unknowns_table_builds():
    for out in (run(), run(company=company(own_cash={"2023": ENTRY}))):
        market = out["market"]
        for yields in (market["yields"], (market.get("own_cash") or {}).get("yields") or {}):
            for key, cell in note_yields(yields).items():
                assert _yield_label(key, cell).startswith(PLAIN), key
        assert [k for k in unknowns_tables(out, {"lines": []}) if k.startswith("unknowns")]


def test_the_labels_of_every_new_key_and_of_the_ends_of_its_range():
    assert _yield_label("fcf_normalised_yield_adjusted", None, 2023) == (
        "Rentabilidad FCF normalizado sobre VE ajustado (2023)")
    assert _yield_label("fcf_normalised_total_capex_yield_conservative",
                        {"detail": {"fiscal_year": 2022}}) == (
        "Rentabilidad FCF normalizado con todo el capex sobre VE conservador (2022)")
    assert _yield_label("fcf_normalised_yield_conservative_own_cash_range_low", None, 2023) == (
        "Rentabilidad FCF normalizado sobre VE conservador (2023): extremo bajo del rango")
    assert _yield_label("fcf_yield_adjusted_last5", None) == (
        "Rentabilidad FCF de caja sobre VE ajustado (5 años)")
    assert set(NORMALISED_YIELDS) <= set(run()["market"]["yields"])


def test_only_the_simple_yields_of_five_years_stand_in_for_a_cash_yield():
    yields = {"fcf_yield_adjusted_last5": {"value": None},  # the cash yield it stands in for has no figure
              "fcf_simple_yield_adjusted_last5": {"value": D(1)},
              "fcf_simple_yield_adjusted_year": {"value": D(1)},
              "fcf_simple_yield_adjusted_year_range_low": {"value": D(1)}}
    assert drawn_simple(yields) == {"fcf_simple_yield_adjusted_last5"}


def test_the_simple_yields_of_the_year_and_their_range_are_not_part_of_the_note_and_the_normalised_are():
    shown = note_yields(run()["market"]["yields"])
    assert not [k for k in shown
                if k.startswith("fcf_simple_yield_") and (k.endswith("_year") or "_range_" in k)]
    assert "fcf_normalised_yield_adjusted_range_low" in shown


LABELS = {
    "fcf_normalised_yield_adjusted": "Rentabilidad FCF normalizado sobre VE ajustado",
    "fcf_normalised_yield_adjusted_with_leases":
        "Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos",
    "fcf_normalised_yield_conservative": "Rentabilidad FCF normalizado sobre VE conservador",
    "fcf_normalised_total_capex_yield_adjusted":
        "Rentabilidad FCF normalizado con todo el capex sobre VE ajustado",
    "fcf_normalised_total_capex_yield_conservative":
        "Rentabilidad FCF normalizado con todo el capex sobre VE conservador"}


def test_the_table_of_labels_and_of_range_sides_is_word_for_word():
    assert NORMALISED_YIELD_ES == LABELS
    assert NORMALISED_YIELDS == tuple(LABELS)
    assert RANGE_SIDES == {"_range_low": "extremo bajo del rango", "_range_high": "extremo alto del rango"}


def test_every_label_with_and_without_own_cash_with_the_year_from_the_cell_from_last_or_by_default():
    for key, text in LABELS.items():
        for twin in (key, f"{key}_own_cash"):
            assert _yield_label(twin, {"detail": {"fiscal_year": 2021}}, 2023) == f"{text} (2021)", twin
            assert _yield_label(twin, {"detail": {}}, 2023) == f"{text} (2023)", twin
            assert _yield_label(twin, None, "2022") == f"{text} (2022)", twin
            assert _yield_label(twin, {"detail": {}}) == f"{text} (último ejercicio)", twin
            assert _yield_label(twin, None) == f"{text} (último ejercicio)", twin
            assert _yield_label(twin, {}) == f"{text} (último ejercicio)", twin


def test_the_ends_of_a_range_say_their_side_after_the_label_of_their_yield():
    for key, text in LABELS.items():
        if "with_leases" in key:
            continue
        for twin in (key, f"{key}_own_cash"):
            assert _yield_label(f"{twin}_range_low", None, 2023) == (
                f"{text} (2023): extremo bajo del rango"), twin
            assert _yield_label(f"{twin}_range_high", None) == (
                f"{text} (último ejercicio): extremo alto del rango"), twin


def test_the_year_of_an_end_is_the_year_of_its_own_cell_and_else_the_last_year_given():
    cell = {"detail": {"fiscal_year": 2019}}
    assert _yield_label("fcf_normalised_yield_conservative_range_low", cell, 2023) == (
        "Rentabilidad FCF normalizado sobre VE conservador (2019): extremo bajo del rango")
    assert _yield_label("fcf_normalised_yield_conservative_range_low", None, 2023) == (
        "Rentabilidad FCF normalizado sobre VE conservador (2023): extremo bajo del rango")
    assert _yield_label("fcf_normalised_yield_conservative_range_high", None) == (
        "Rentabilidad FCF normalizado sobre VE conservador (último ejercicio): extremo alto del rango")


def test_the_old_cash_yields_say_cash_and_the_simple_ones_keep_their_label():
    assert _yield_label("fcf_yield_adjusted_own_cash_last5", None) == (
        "Rentabilidad FCF de caja sobre VE ajustado (5 años)")
    assert _yield_label("fcf_simple_yield_conservative_last5", None) == (
        "Rentabilidad FCF simple sobre VE conservador (5 años)")
