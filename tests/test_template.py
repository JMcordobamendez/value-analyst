"""The sections of the note as ``template`` reads them."""

import pytest

from valor.template import (
    ANNEX_SECTION,
    INTERROGATION_SECTION,
    SECTIONS_V1,
    SECTIONS_V2,
    UNKNOWN_SECTION,
    TemplateVersionError,
    section,
    sections,
    sections_of,
    template_version,
    title,
)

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
    assert SECTIONS_V1[UNKNOWN_SECTION] == "lo que no sé"
    assert SECTIONS_V1[INTERROGATION_SECTION] == "interrogatorio"


def test_a_heading_inside_an_engine_table_is_not_a_section():
    assert [s.title for s in sections(TEXT)] == ["resumen", "lo que no sé", "interrogatorio"]


def test_a_section_runs_to_the_next_heading_and_its_body_has_no_heading():
    unknown = section(TEXT, UNKNOWN_SECTION)
    assert unknown is not None and unknown.body(TEXT) == "\nLo que no sé.\n\n"
    last = section(TEXT, INTERROGATION_SECTION)
    assert last is not None and last.end == len(TEXT) and last.body(TEXT).strip() == "Fin."
    assert section(TEXT, 5) is None


def test_the_annex_is_the_thirteenth_section_and_the_first_twelve_do_not_move():
    assert len(SECTIONS_V1) == 12 and len(SECTIONS_V2) == 13
    assert SECTIONS_V2[:12] == SECTIONS_V1 and SECTIONS_V2[ANNEX_SECTION] == "anexo técnico"
    assert sections_of(1) == SECTIONS_V1 and sections_of(2) == SECTIONS_V2


def test_the_annex_is_found_as_a_section_after_the_interrogation():
    text = TEXT + "\n## 12. Anexo técnico\n\nTablas.\n"
    annex = section(text, ANNEX_SECTION)
    assert annex is not None and annex.body(text).strip() == "Tablas."
    assert section(TEXT, ANNEX_SECTION) is None
    last = section(text, INTERROGATION_SECTION)
    assert last is not None and last.end == annex.start


def test_a_run_without_the_field_is_version_1_and_only_1_and_2_are_known():
    assert template_version({}) == 1
    assert template_version({"template_version": 1}) == 1
    assert template_version({"template_version": 2}) == 2


@pytest.mark.parametrize("found", [0, 3, -1, "2", 2.0, True, None, [2], {"v": 2}])
def test_any_other_version_is_refused_with_what_the_run_said(found):
    with pytest.raises(TemplateVersionError) as raised:
        template_version({"template_version": found})
    assert repr(found) in str(raised.value) and "1 and 2" in str(raised.value)
