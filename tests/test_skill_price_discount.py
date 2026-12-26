"""The skill's text for the table «Qué descuenta el precio» (spec of 2026-12-26, A1)."""

from test_skill_plan10 import flat
from test_skill_real_estate import PIECES, REFERENCES


def test_the_piece_of_the_note_places_the_table_after_the_value_and_says_what_goes_beside_it():
    text = PIECES["note-property-owner"].read_text(encoding="utf-8")
    assert text.index("### Rentas, deuda y valor") < text.index("### Qué descuenta el precio")
    assert text.index("### Qué descuenta el precio") < text.index("**Section 9**")
    block = flat(PIECES["note-property-owner"], "### Qué descuenta el precio", "**Section 9**")
    for words in ("{{valor-table:price_discount}}", "para que el precio esté bien", "tasadores",
                  "la sensibilidad que publica la propia empresa", "con su pasaje y su base",
                  "rentabilidad de salida", "no las presentes como la misma prueba",
                  "ninguna palabra que recomiende"):
        assert words in block, words
    head = flat(PIECES["note-property-owner"], end="**Resumen**")
    assert "no `price_discount` table" in head
    assert ("first look in «Lo que no sé» for the figure it says is missing or copied at another scale. "
            "If the report prints it, record it (again) and run `valor report-tables` again. Only if there "
            "is still no table, delete the heading") in head


def test_the_guides_say_which_yield_is_compared_with_the_appraisers():
    owner = flat(REFERENCES["property-owner"])
    assert "`operating_yield` is not a cap rate nor the appraiser's yield" in owner
    assert "`net_initial_yield` is the one that is compared with a yield of an appraiser" in owner
    assert "`price_discount`" in owner
    assert "with no count of shares (`share-count`) its two rows with the price are gaps" in owner
    measures = flat(REFERENCES["printed-measures"], "## Which figure", "## Before recording")
    for words in ("`net_initial_yield`", "EPRA Net Initial Yield", "never the topped-up"):
        assert words in measures, words


def test_the_guides_say_what_to_record_when_the_yield_is_not_epras_and_when_the_scale_does_not_fit():
    measures = flat(REFERENCES["printed-measures"], "## Which figure", "## Before recording")
    assert ("When the company prints only a net initial yield of its own, record that one, with its "
            "definition.") in measures
    owner = flat(REFERENCES["property-owner"])
    assert "not near the count of shares of the company, the rows are gaps" in owner
    assert "recorded in another scale" in owner


def test_the_guide_says_what_the_table_does_with_the_property_of_the_minorities():
    owner = flat(REFERENCES["property-owner"])
    assert "under a tenth of their equity the rows are gaps" in owner
