"""The skill says what the «FCF normalizado» is (Plan 9, D6): one figure per fiscal year, never a mean,
with the contrast said when the two flows are apart, and the window of the cyclical doing what it does now."""

from __future__ import annotations

from test_skill_contract import CONTRACT, SKILL, skill_files

SKILL_MD = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())


def test_the_skill_defines_the_figure_as_one_per_year_and_calls_a_mean_a_mean():
    assert "The «FCF normalizado» is one figure per fiscal year." in SKILL_MD
    assert "It starts from the consolidated net profit" in SKILL_MD
    assert "It is never a mean: call «FCF normalizado» only that figure" in SKILL_MD
    assert "call any mean «media del FCF de caja»" in SKILL_MD


def test_a_note_that_leans_on_the_figure_says_what_the_contrast_line_says_when_the_flows_are_apart():
    assert ("When `fcf_contrast.apart` is true, a note that leans on the normalised FCF says in the same "
            "paragraph what the contrast line says.") in SKILL_MD
    reads = set(CONTRACT["commands"]["metrics"]["reads"])
    assert {"fcf_contrast", "fcf_contrast.apart", "fcf_cash_means"} <= reads


def test_the_window_of_a_cyclical_widens_the_range_and_no_longer_chooses_the_figure():
    assert "choose the FCF window" not in SKILL_MD
    assert ("The window widens the range printed beside the yield on the first page, marks that row as "
            "judged and sets the window of `fcf_cash_means`; it no longer chooses the figure the yield is "
            "made of.") in SKILL_MD
    assert "normalised_fcf" not in SKILL_MD
    assert "normalised_fcf" not in CONTRACT["commands"]["metrics"]["reads"]


def test_no_file_of_the_plugin_uses_coca_cola_as_the_example_of_the_figure():
    # its cash-flow statements of 2024 and 2025 hold two payments of about 6 thousand million each, which
    # nobody has read in print yet (Plan 9, spec decision on the contrast)
    assert [p.name for p in skill_files() if "coca" in p.read_text(encoding="utf-8").lower()] == []
