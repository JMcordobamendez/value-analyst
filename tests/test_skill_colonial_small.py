"""The guides say what the engine does in the places found wanting with the Colonial note."""

import pytest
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


def test_the_guides_say_how_to_know_the_page_of_a_passage():
    for name in ("sonnet", "opus", "fable"):
        said = flat(SKILL.parent.parent / "agents" / f"value-auditor-{name}.md")
        assert ("A stored PDF is also in `pages/<id>.txt`, the same text with `[PDF p. N]` before each page: "
                "find a passage there to cite its `p. N`") in said, name
    assert "`pages/<id>.txt`" in flat(REFERENCES / "interrogation.md")
    written = flat(REFERENCES / "writing.md", "## Quotations", "A quotation is for what matters")
    assert """`awk 'BEGIN{RS="\\f"} /words of one line/{print NR}' "<text>"`""" in written


def test_the_skill_says_render_note_writes_a_changed_table_of_sources_again():
    said = flat(SKILL / "SKILL.md")
    assert ("Run it again after storing a source: it writes a pasted table of sources again from the run, "
            "and no other pasted table.") in said


def test_the_review_says_what_to_do_with_a_nearly_empty_second_page_of_the_summary():
    said = flat(REFERENCES / "visual-review.md")
    assert ("`valor check-pdf` also gives `warnings[]`, which block nothing: `summary_page_two_sparse` is a "
            "second page that holds only the last lines of the summary; shorten the summary and print again."
            ) in said


def test_the_skill_says_how_to_ask_for_a_part_of_gaps_and_metrics():
    said = flat(SKILL / "SKILL.md")
    assert ("`valor metrics` and `valor gaps` answer at length: `--only <key>,<key.sub>` gives only those "
            "parts") in said
    assert "`valor gaps <TICKER> --only unmapped_extensions,overrides`" in said


def test_the_guide_says_a_judges_copy_is_one_made_without_the_store():
    said = flat(REFERENCES / "interrogation.md")
    assert ("A judge's copy is the one `audit-copy` makes without `--store`: `judge-brief` refuses any other "
            "(`judge_brief_not_judge_copy`), and it has no read-only commands.") in said


def test_the_help_of_store_says_what_a_copy_without_it_is():
    from valor.cli import build_parser

    sub = next(a for a in build_parser()._actions if a.__class__.__name__ == "_SubParsersAction")
    (store,) = [a for a in sub.choices["audit-copy"]._actions if a.dest == "store"]
    assert "without it, a judge's copy" in store.help


@pytest.mark.parametrize("name", ["SKILL.md", "references/printed-measures.md", "references/esef.md"])
def test_the_guides_say_what_to_give_when_the_pdf_states_no_date(name):
    said = flat(SKILL / name)
    assert ("If the PDF states no date of publication, give `--url` without `--published`, never a guessed "
            "date") in said


def test_the_guides_name_the_identifier_of_a_printed_measure():
    said = flat(REFERENCES / "printed-measures.md", "## Using one", "- The answer of `valor printed-measure`")
    assert ("`<id>` is the one given to `--measure`, and `printed.<id>` exists only for the years "
            "recorded") in said
    evidence = flat(REFERENCES / "interrogation.md")
    assert "a printed measure of the company is `printed.<id>`, with a recorded year" in evidence


def test_the_keys_of_a_round_include_what_falls_for_a_group():
    said = flat(REFERENCES / "interrogation.md")
    assert "a round on a group of printed measures also has `falls`" in said


def test_the_writing_guide_says_what_looks_like_a_row_and_is_not():
    said = flat(REFERENCES / "writing.md")
    assert ("Nor is one that ends in a piece of a figure or in the number of a note, or whose line opens "
            "with a small letter.") in said
    assert "the row is accepted only when the quotation takes that line in too" in said
    assert "What that check does not see, so read the lines around before quoting a row" in said


def test_the_auditors_are_told_to_read_the_lines_around_a_quoted_row():
    for name in ("sonnet", "opus", "fable"):
        said = flat(SKILL.parent.parent / "agents" / f"value-auditor-{name}.md")
        assert ("A whole row quoted in the note may be half a sentence that the engine does not see: "
                "read the lines above and below it.") in said, name
