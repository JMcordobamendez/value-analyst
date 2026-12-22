"""The rules of the skill on how the note explains a company and how it is attacked: a few phrases of each,
so that a reversal shows (the engine checks none of them)."""

from __future__ import annotations

from test_skill_plan10 import SKILL, flat

TEMPLATE = (SKILL / "templates" / "note.md").read_text(encoding="utf-8")
AGENTS = SKILL.parents[1] / "agents"


def part(start: str, end: str) -> str:
    """The template from ``start`` up to ``end``, on one line."""
    return flat(SKILL / "templates" / "note.md", start, end)


def test_the_guide_says_how_a_section_reads():
    guide = flat(SKILL / "references" / "writing.md", "## How a section reads", "## Figures")
    for words in ("opens with what it concludes", "A figure never stands alone",
                  "is told once, in full", "never a counter-argument, a gap or a citation"):
        assert words in guide, words


def test_the_business_is_told_before_the_identity_table():
    ficha = part("## 1. Ficha", "{{valor-table:identity}}")
    for words in ("qué vende", "quién paga y por qué vuelve", "sale el beneficio"):
        assert words in ficha, words


def test_the_note_says_what_the_tables_tell_and_what_can_break_the_business():
    tables = part("{{valor-table:market}}", "### Último periodo")
    assert "Lo que cuentan las tablas" in tables and "(o «no sé la causa»)" in tables
    risks = part("{{valor-table:compare}}", "## 9.")
    assert "Qué puede romper este negocio" in risks and "Al menos uno que la empresa no destaque." in risks


def test_no_hole_asks_for_a_cost_of_capital_the_note_has_no_figure_for():
    assert "coste de capital" not in TEMPLATE


def test_the_filings_of_a_peer_are_stored_by_snapshot_and_its_figures_have_no_reference():
    research = flat(SKILL / "references" / "research.md")
    assert "The run lists neither the proxy statement, nor Forms 4, nor any filing of a competitor" in (
        research)
    assert "Store each with `valor snapshot <its address>" in research
    assert "las de un competidor no tienen referencia" in part("{{valor-table:compare}}", "## 9.")


def test_the_praise_of_a_company_for_itself_is_no_moat():
    research = flat(SKILL / "references" / "research.md")
    assert "not for the company's praise of itself" in research
    assert "a moat source is not `presente` on them alone" in research


def test_the_fisher_points_left_at_no_lo_se_share_one_paragraph():
    research = flat(SKILL / "references" / "research.md")
    assert "each point answered is its own paragraph, and those left at `no_lo_se` go together" in research
    assert "en un solo párrafo, los que quedan en no_lo_se" in part("### Los quince puntos", "## 8.")


def test_an_omission_is_answered_in_the_note():
    guide = flat(SKILL / "references" / "interrogation.md")
    assert "**An `omision` is answered in the note, not only in the record.**" in guide
    assert "«The anchored sentence is true» does not answer an omission." in guide


def test_every_auditor_asks_by_weight_and_in_spanish():
    for model in ("sonnet", "opus", "fable"):  # test_skill_agents keeps the three bodies identical
        brief = flat(AGENTS / f"value-auditor-{model}.md")
        assert "ordered by weight: first the one whose answer would most change" in brief, model
        assert "your thesis and your questions are written in Spanish" in brief, model
