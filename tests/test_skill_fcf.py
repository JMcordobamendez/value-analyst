"""The skill says what the «FCF normalizado» is (Plan 9, D6): one figure per fiscal year, never a mean,
with the contrast said when the two flows are apart, and the window of the cyclical doing what it does now."""

from __future__ import annotations

import re

from test_skill_contract import CONTRACT, SKILL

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
            "they paid come in); and takes off the lease principal and the maintenance capex, which the "
            "engine estimates.") in SKILL_MD
    assert ("It does not undo share-based pay, the change in working capital, deferred taxes, provisions, "
            "fair-value changes or restructuring: they stay as the profit holds them.") in SKILL_MD
    assert "adds back what the accounts mark as not cash" not in SKILL_MD


def test_the_skill_says_when_the_lease_principal_comes_off_and_what_the_first_page_shows_without_it():
    assert ("The lease principal is taken off only where the added-back depreciation holds the lease (IFRS "
            "16, US finance leases); where the maintenance capex cannot be estimated the first page shows "
            "«FCF normalizado con todo el capex» or, failing that, the simple FCF of the year, with the "
            "qualifier of its label.") in SKILL_MD


def test_the_contrast_has_no_figure_id_so_the_note_cites_it_in_words_with_the_years_shown():
    assert ("says in the same paragraph, in words and with the years of `fcf_contrast.shown`, what the "
            "contrast line says (it has no figure id: never type its sums; `fcf_contrast` is null when "
            "there is no contrast).") in SKILL_MD
    assert "fcf_contrast.shown" in CONTRACT["commands"]["metrics"]["reads"]


def test_writing_names_the_total_capex_fallback_and_a_dash_reason_that_is_true():
    text = " ".join((SKILL / "references" / "writing.md").read_text(encoding="utf-8").split())
    assert "«FCF normalizado con todo el capex»" in text
    assert "la empresa no etiqueta el principal de arrendamientos" in text
    assert "la historia es corta" not in text


FIVE_YEAR_MEANS = ("media de cinco años", "media de 5 años", "five-year mean", "five-year average",
                   "mean of five years", "average of five years", "media a cinco años")


def plugin_text_files():
    from test_skill_contract import PLUGIN
    return sorted(p for p in PLUGIN.rglob("*") if p.is_file() and p.suffix in (".md", ".json", ".toml"))


def test_no_text_of_the_plugin_speaks_of_owner_earnings_or_calls_a_five_year_mean_the_normalised_fcf():
    for path in plugin_text_files():
        text = path.read_text(encoding="utf-8")
        low = text.lower()
        assert "beneficio del propietario" not in low and "owner earnings" not in low, path.name
        for sentence in re.split(r"(?<=[.;:!?])\s+|\n+", text):
            norm = " ".join(sentence.lower().split())
            if "fcf normalizado" in norm or "normalised fcf" in norm:
                assert not any(m in norm for m in FIVE_YEAR_MEANS), (path.name, sentence)


def test_the_guard_reads_the_contract_too_and_finds_the_phrases_it_forbids():
    assert "contract.toml" in [p.name for p in plugin_text_files()]
    tomls = [p for p in plugin_text_files() if p.suffix == ".toml"]
    assert [p.name for p in tomls if "coca" in p.read_text(encoding="utf-8").lower()] == []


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
