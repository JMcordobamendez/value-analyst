"""The guides say what the engine does in the places found wanting with the Colonial note."""

from test_skill_plan10 import SKILL, flat

REFERENCES = SKILL / "references"


def test_the_guide_says_a_row_of_a_table_is_quoted_with_its_page():
    said = flat(REFERENCES / "writing.md", "## Quotations", "A quotation is for what matters")
    assert "a whole row of a table, its label and figure as the page prints them, cited with `p. N`" in said


def test_the_guide_says_a_page_source_is_quoted_with_the_page_of_the_pdf():
    said = flat(REFERENCES / "interrogation.md")
    assert ('`"locator": "p. N"`, the page of the PDF, holds the quotation of any of these page sources '
            "(`share-count-<id>`, "
            "`own-cash-<id>`, `printed-measure-<id>`) to that page; it may be left empty") in said
