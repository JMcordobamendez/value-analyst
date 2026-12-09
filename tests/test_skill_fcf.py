"""The skill says what the «FCF normalizado» is (Plan 9, D6): one figure per fiscal year, never a mean,
with the contrast said when the two flows are apart, and the window of the cyclical doing what it does now."""

from __future__ import annotations

import re

import pytest
from test_skill_contract import CONTRACT, PLUGIN, SKILL

SKILL_MD = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())


def test_the_skill_defines_the_figure_as_one_per_year_and_calls_a_mean_a_mean():
    assert "The «FCF normalizado» is one figure per fiscal year." in SKILL_MD
    assert "It starts from the consolidated net profit" in SKILL_MD
    assert "It is never a mean: call «FCF normalizado» only that figure" in SKILL_MD
    assert "call any mean «media del FCF de caja»" in SKILL_MD


def test_the_definition_says_what_the_figure_undoes_and_what_it_leaves_as_the_profit_holds_it():
    assert ("It starts from the consolidated net profit; adds back the depreciation and amortisation and the "
            "impairments of non-current assets; takes out the gains on disposals (a loss is added back), the "
            "result of discontinued operations and the equity-method result of associates (the dividends "
            "they paid come in); and takes off the lease principal and the maintenance capex (the engine "
            "estimates the latter).") in SKILL_MD
    assert ("It does not undo share-based pay, the change in working capital, deferred taxes, provisions, "
            "fair-value changes or restructuring: they stay as the profit holds them.") in SKILL_MD
    assert "adds back what the accounts mark as not cash" not in SKILL_MD


def test_the_skill_says_when_the_lease_principal_comes_off_and_what_the_first_page_shows_without_it():
    assert ("The lease principal is taken off only where the added-back depreciation holds the lease and the "
            "debt does not already hold it: IFRS 16 and US finance leases, not US operating leases, and not "
            "in a year noted `leases_inside_debt`, where it is not charged again and the figure carries J. "
            "Where the maintenance capex cannot be estimated the first page shows «FCF normalizado con todo "
            "el capex» or, failing that, the simple FCF of the year, with the qualifier of its "
            "label.") in SKILL_MD
    assert "(IFRS 16, US finance leases)" not in SKILL_MD


def test_the_skill_says_that_an_untagged_finance_lease_principal_is_a_judged_zero_the_note_must_say():
    assert ("Where a US filer with finance leases does not tag their principal, the engine charges zero, "
            "judged (J, note `lease_principal_not_tagged`): the figure is then not net of that principal "
            "and the note must say so.") in SKILL_MD


def test_the_cash_fcf_contrast_names_its_pair_because_it_is_not_always_the_cash_fcf():
    assert ("The cash FCF stays in the tables as the contrast (`fcf_contrast.pair` says which pair is "
            "compared; when it is `simple_vs_total_capex`, the simple FCF against the normalised FCF with "
            "the whole capex).") in SKILL_MD
    reads = CONTRACT["commands"]["metrics"]["reads"]
    assert {"fcf_contrast.pair", "fcf_contrast.last5.years", "fcf_contrast.last3.years"} <= set(reads)


def test_the_contrast_has_no_figure_id_so_the_note_cites_it_in_words_with_the_years_shown():
    assert ("says in the same paragraph, in words and with the years of the window `fcf_contrast.shown` "
            "names (`fcf_contrast.last5.years` or `fcf_contrast.last3.years`), what the contrast line says "
            "(it has no figure id: never type its sums; `fcf_contrast` is null when there is no "
            "contrast).") in SKILL_MD
    assert "fcf_contrast.shown" in CONTRACT["commands"]["metrics"]["reads"]


def test_writing_names_the_total_capex_fallback_and_a_dash_reason_that_is_true():
    text = " ".join((SKILL / "references" / "writing.md").read_text(encoding="utf-8").split())
    assert "«FCF normalizado con todo el capex»" in text
    assert "la empresa no etiqueta el principal de arrendamientos" in text
    assert "la historia es corta" not in text


MEAN_OF_FIVE = re.compile(
    r"(?:media|medio|promedio|mean|average|averag\w*)\W+(?:\w+\W+){0,5}?(?:cinco|five|5)\b"
    r"|(?:cinco|five|5)[- ](?:\w+[- ]){0,3}?(?:media|medio|promedio|mean|average)\b|quinquenal")
OWNER_PHRASES = ("beneficio del propietario", "owner earnings", "owner-earnings", "owner's earnings",
                 "beneficio del dueño")


def plugin_text_files():
    return sorted(p for p in PLUGIN.rglob("*") if p.is_file() and p.suffix in (".md", ".json", ".toml"))


def forbidden_in(text: str) -> list[str]:
    """The owner phrases found and every whole sentence (paragraphs flattened, so a line break does not
    cut it) that calls the normalised FCF a mean of five years."""
    low = " ".join(text.lower().split())  # a line break inside the phrase does not hide it
    found = [phrase for phrase in OWNER_PHRASES if phrase in low]
    for paragraph in re.split(r"\n\s*\n", text):
        flat = " ".join(paragraph.split())
        for sentence in re.split(r"(?<=[.;!?])\s+", flat):
            norm = sentence.lower()
            if (any(name in norm for name in ("fcf normalizado", "normalised fcf", "normalized fcf"))
                    and MEAN_OF_FIVE.search(norm)):
                found.append(sentence)
    return found


def test_no_text_of_the_plugin_speaks_of_owner_earnings_or_calls_a_five_year_mean_the_normalised_fcf():
    for path in plugin_text_files():
        assert forbidden_in(path.read_text(encoding="utf-8")) == [], path.name


@pytest.mark.parametrize("text", [
    "El FCF normalizado es la media de\n  cinco años.",
    "El FCF normalizado es la media de los últimos cinco años.",
    "The normalised FCF is a 5-year mean.",
    "El FCF normalizado es el promedio quinquenal.",
    "Es el FCF normalizado.\n\nPero el cálculo de owner-earnings lo cambia.",
    "Owner-earnings of the year",
    "The owner's earnings",
    "el beneficio del dueño",
    "the Owner\nearnings of the year",
    "el beneficio\ndel propietario",
    "El FCF normalizado es el FCF medio de cinco años.",
    "The normalized FCF is a five-year mean.",
    "El FCF normalizado es la media de 5 años.",
])
def test_the_guard_catches_a_wrapped_or_reworded_mean_and_the_owner_phrasings(text):
    assert forbidden_in(text) != []


def test_the_guard_lets_the_sentence_that_forbids_the_mean_through():
    ok = ("It is never a mean: call «FCF normalizado» only that figure and call any mean «media del FCF "
          "de caja».")
    assert forbidden_in(ok) == []
    assert forbidden_in(SKILL_MD) == []


def test_the_guard_reads_the_contract_and_the_references_too():
    names = [p.name for p in plugin_text_files()]
    assert "contract.toml" in names and "writing.md" in names and "SKILL.md" in names
    assert [p.name for p in plugin_text_files() if "coca" in p.read_text(encoding="utf-8").lower()] == []


def test_a_note_that_leans_on_the_figure_says_what_the_contrast_line_says_when_the_flows_are_apart():
    assert ("When `fcf_contrast.apart` is true, a note that leans on the normalised FCF says in the same "
            "paragraph, in words") in SKILL_MD
    reads = set(CONTRACT["commands"]["metrics"]["reads"])
    assert {"fcf_contrast", "fcf_contrast.apart", "fcf_cash_means"} <= reads


def test_the_window_of_a_cyclical_widens_the_range_and_no_longer_chooses_the_figure():
    assert "choose the FCF window" not in SKILL_MD
    assert ("The window widens the range printed beside the yield on the first page, adds to that row a "
            "note that says the company was analysed as a cyclical (the range cells carry J) and sets the "
            "window of `fcf_cash_means`; it no longer chooses the figure the yield is "
            "made of.") in SKILL_MD
    assert "normalised_fcf" not in SKILL_MD
    assert "normalised_fcf" not in CONTRACT["commands"]["metrics"]["reads"]


def test_no_file_of_the_plugin_uses_coca_cola_as_the_example_of_the_figure():
    # its cash-flow statements of 2024 and 2025 hold two payments of about 6 thousand million each, which
    # nobody has read in print yet (Plan 9, spec decision on the contrast)
    assert [p.name for p in plugin_text_files() if "coca" in p.read_text(encoding="utf-8").lower()] == []
