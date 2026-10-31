"""The sections of the note as ``template`` reads them."""

from valor.template import INTERROGATION_SECTION, SECTIONS, UNKNOWN_SECTION, section, sections, title

TEXT = """# Nota

## Resumen

Texto.

<!-- valor-table:t -->
## No es una sección
<!-- /valor-table:t -->

## 10. Lo que *no* sé

Lo que no sé.

## 11. Interrogatorio

Fin.
"""


def test_the_title_drops_number_emphasis_and_case():
    assert title("10. Lo que *no* sé") == "lo que no sé"
    assert title("6) **Fosos (Dorsey)**") == "fosos (dorsey)"
    assert SECTIONS[UNKNOWN_SECTION] == "lo que no sé" and SECTIONS[INTERROGATION_SECTION] == "interrogatorio"


def test_a_heading_inside_an_engine_table_is_not_a_section():
    assert [s.title for s in sections(TEXT)] == ["resumen", "lo que no sé", "interrogatorio"]


def test_a_section_runs_to_the_next_heading_and_its_body_has_no_heading():
    unknown = section(TEXT, UNKNOWN_SECTION)
    assert unknown is not None and unknown.body(TEXT) == "\nLo que no sé.\n\n"
    last = section(TEXT, INTERROGATION_SECTION)
    assert last is not None and last.end == len(TEXT) and last.body(TEXT).strip() == "Fin."
    assert section(TEXT, 5) is None
