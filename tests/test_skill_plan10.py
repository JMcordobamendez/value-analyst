"""The skill's text of Plan 10, part D: the unread financial assets, what a company with client funds is
quoted on, the guidance, the sign of an outflow and own cash as the basis of the first page."""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "plugin" / "skills" / "value-analyst"
VERBATIM = "quoted verbatim in «...» with its citation, never recomputed, added or divided"


def flat(path: Path, start: str = "", end: str = "") -> str:
    """The file, or the part from ``start`` up to ``end``, on one line."""
    text = path.read_text(encoding="utf-8")
    if start:
        text = text[text.index(start):text.index(end)]
    return " ".join(text.split())


def test_step_three_reads_the_note_of_the_unread_financial_assets_before_any_override():
    step = flat(SKILL / "SKILL.md", "3. **Resolve the gaps.**", "4. **Classify")
    for words in (
        "`other_current_financial_assets`", "the `concept` of its cell",
        "`ifrs-full:OtherCurrentFinancialAssets`",
        "read the note of the report that describes it",
        "Money held for clients or restricted is `client_funds_assets`, never cash",
        "Override the concept onto a cash line (`valor override ... --semantic`) only when",
        "only when the report shows that the whole line is the company's own deposits, bills, short-term "
        "government bonds or money-market funds",
        "an override replaces the figure of its line, it does not add to it",
        "onto `liquid_investments` when that line has no figure in those years, onto `marketable_current` "
        "when it has one; if both have one, leave it",
        "One concept per line and year: if `client_funds_assets` already has a figure in those years, do "
        "not override this one onto it; leave it and say so in «Lo que no sé».",
        "`ifrs-full:CurrentFinancialAssets` is never moved: that total usually includes the cash.",
        "Otherwise leave it and say in «Lo que no sé» what it is.",
        "stays in the whole-cash basis: that is what that basis means, and own cash is the figure that sets "
        "it apart.",
    ):
        assert words in step, words
    contract = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))
    assert "lines.values.concept" in contract["commands"]["accounts"]["reads"]


def test_a_company_with_client_funds_is_quoted_on_the_three_figures_of_its_float_and_cash():
    section = flat(SKILL / "references" / "esef.md", "## Client funds", "## Own cash")
    assert ("The paragraph on leverage and EV quotes, when the report gives them, the income from the "
            "clients' money, the gross borrowing cost and the income from its own cash, each " + VERBATIM
            + ".") in section


def test_the_latest_period_quotes_the_current_guidance_with_no_multiple_on_it():
    writing = flat(SKILL / "references" / "writing.md")
    assert ("The subsection «Último periodo» of section 4 carries the company's own current guidance, when "
            "it has published one, " + VERBATIM + ", and with no multiple on it.") in writing
    hole = flat(SKILL / "templates" / "note.md", "### Último periodo", "## 5. Graham")
    assert "las previsiones vigentes que la empresa haya publicado, citadas, y cualquier cambio" in hole
    research = flat(SKILL / "references" / "research.md")
    assert "the company's own current guidance" in research


def test_an_outflow_is_named_as_one_beside_its_minus_sign():
    figures = flat(SKILL / "references" / "writing.md", "## Figures", "## No recommendation")
    assert "An outflow prints with its minus sign" in figures
    assert "never «recompras de {{valor:line.buybacks:2025}}»" in figures
    assert "«salida de caja por recompras: {{valor:line.buybacks:2025}}»" in figures


def test_the_summary_argues_from_own_cash_and_no_text_calls_it_a_second_basis():
    summary = flat(SKILL / "references" / "writing.md", "## The summary", "«Dos lecturas» is a reading")
    assert "the key-figures table (8 rows)" in summary
    writing = flat(SKILL / "references" / "writing.md")
    assert ("A company with own cash for its latest fiscal year: the summary argues from own cash and never "
            "from the whole-cash rows" in writing)
    both = "the tables show both bases, and the first page and the prose of the summary use own cash"
    assert both in flat(SKILL / "SKILL.md")
    assert both in flat(SKILL / "references" / "esef.md", "## Own cash", "## The share count")
    for path in [ROOT / "README.md", ROOT / "docs/engine.md", *sorted((ROOT / "plugin").rglob("*.md"))]:
        text = flat(path).lower()
        assert "second basis" not in text and "never a replacement" not in text, path.name
