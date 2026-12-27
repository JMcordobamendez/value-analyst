"""The guides say what the engine does in the places found wanting with the Colonial note."""

from test_skill_plan10 import SKILL, flat

REFERENCES = SKILL / "references"


def test_the_guide_says_a_row_of_a_table_is_quoted_with_its_page():
    said = flat(REFERENCES / "writing.md", "## Quotations", "A quotation is for what matters")
    assert "a whole row of a table, its label and figure as the page prints them, cited with `p. N`" in said
