"""The skill's text for European property companies (spec of real estate, A to F): what it reads once the
kind is known, how each printed figure is typed, and the pieces a note takes."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import pytest
from test_report_real_estate import MIXED_KIND, done, insur_store, record_totals, report_run
from test_skill_plan10 import SKILL, flat
from test_skill_template import fill

from valor.delivery import Delivery, check_template
from valor.judgements import BUSINESS_KEYS
from valor.pagequote import check_typed
from valor.printed import PLACED, catalogue

ROOT = Path(__file__).resolve().parent.parent
REFERENCES = {name: SKILL / "references" / f"{name}.md"
              for name in ("property-owner", "homebuilder", "printed-measures")}
PIECES = {name: SKILL / "templates" / f"{name}.md" for name in ("note-property-owner", "note-homebuilder")}
MOVED = [*REFERENCES.values(), *PIECES.values()]
STEP_TWO = ("2. **Fetch twelve years.**", "3. **Resolve the gaps.**")
STEP_THREE = ("3. **Resolve the gaps.**", "4. **Classify")


def test_the_five_files_of_the_drafts_are_in_the_skill_and_none_says_it_is_a_draft():
    for path in MOVED:
        assert path.is_file(), path
        assert "DRAFT" not in path.read_text(encoding="utf-8"), path
    assert not list((ROOT / "docs" / "superpowers" / "drafts" / "real-estate").glob("*/*.md"))


def test_step_two_says_what_to_do_with_the_kind_of_a_european_company():
    step = flat(SKILL / "SKILL.md", *STEP_TWO)
    for words in ("`kind.candidate`", "--kind <main> --also <second> --kind-reason", "--also none",
                  "--kind general", "`kind_undecided`", "`kind_not_ready`", "--kind auto",
                  "references/property-owner.md", "references/homebuilder.md",
                  "references/printed-measures.md"):
        assert words in step, words


def test_step_three_asks_for_the_total_debt_and_the_three_items_before_the_tables():
    step = flat(SKILL / "SKILL.md", *STEP_THREE)
    for words in ("without lease liabilities", "`total_debt`", "an ordinary company",
                  "`fair_value_change`", "`jv_result_in_operating_result`",
                  "`disposal_and_bargain_gains`", "`absent`", "before `valor report-tables`"):
        assert words in step, words
    measures = flat(REFERENCES["printed-measures"])
    assert "without lease liabilities" in measures
    assert "a missing one is a gap, never zero" in measures


def test_a_figure_is_typed_without_marks_of_thousands_and_no_file_says_to_type_it_as_printed():
    for path in (SKILL / "SKILL.md", SKILL / "references" / "esef.md", REFERENCES["printed-measures"]):
        text = flat(path)
        assert "without marks of thousands" in text and "`42462@70`" in text, path
        assert "<figure as printed>" not in text and "digits are as printed" not in text, path
        assert "digits as printed" not in text and "figure as the page prints it" not in text, path


def test_every_figure_the_guide_types_on_a_command_line_is_one_the_engine_takes():
    text = REFERENCES["printed-measures"].read_text(encoding="utf-8")
    typed = [m for m in re.findall(r'"([^"\s]+@[^"\s]+)"', text) if "<" not in m]
    typed += [m for m in re.findall(r"`([0-9][^`\s]*@[^`\s]+)`", text)]
    assert len(typed) >= 3
    for part in typed:
        found = PLACED.fullmatch(part)
        assert found, part
        check_typed(found[1], "the figure")  # raises on a figure that reads two ways


def test_the_guide_names_every_measure_of_the_catalogue_and_the_answer_of_the_checks():
    text = flat(REFERENCES["printed-measures"])
    for measure in catalogue():
        assert f"`{measure}`" in text, measure
    for words in ("`checks`", "`total_debt_below_tags`", "`tag_sign_differs`", "`tag_amount_differs`",
                  "--negative", "--effect raises|lowers|absent"):
        assert words in text, words
    assert "cross_check" not in text  # that is the 20-F of `fetch`, another thing


def test_the_guide_says_how_to_quote_a_row_the_engine_refuses_alone():
    """Found on the real accounts of both companies: a row of figures has no three words, and the number of a
    note before a figure («7 493,846») reads as one figure grouped with a space."""
    text = flat(REFERENCES["printed-measures"])
    assert "fewer than three words" in text and "number of a note" in text


def test_shares_across_a_split_are_not_mixed():
    text = flat(REFERENCES["property-owner"])
    assert "split" in text and "comparative" in text and "never mix" in text


@pytest.mark.parametrize("path", [SKILL / "SKILL.md", ROOT / "plugin" / ".claude-plugin" / "plugin.json",
                                  ROOT / ".claude-plugin" / "marketplace.json"])
def test_the_description_covers_european_property_companies(path):
    text = flat(path)
    assert "non-financial company" not in text, path
    assert "European property companies (SOCIMIs, owners, developers with rented property)" in text, path


def test_the_versions_moved():
    contract = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))
    plugin = json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert contract["version"] == "2026.9"
    assert plugin["version"] == "0.2.0"


def test_step_one_no_longer_refuses_a_property_company():
    step = flat(SKILL / "SKILL.md", "1. **Resolve the company.**", STEP_TWO[0])
    assert "property elements" not in step and "US property companies" in step


def test_the_words_of_the_property_group_of_the_vocabulary_are_the_engines():
    words = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))["vocabulary"]["real_estate"]
    source = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "valor").rglob("*.py"))
    assert set(catalogue()) <= set(words)
    missing = [w for w in words if w not in catalogue() and not w.startswith("kind.") and w not in source]
    assert not missing, missing


def sentences(path: Path) -> set[str]:
    """The sentences of twelve words or more, each block of the file read on its own."""
    found = set()
    for block in re.split(r"\n\s*\n|\n(?=\s*(?:[-*|#]|\d+\. ))", path.read_text(encoding="utf-8")):
        for sentence in re.split(r"(?<=[.!?])\s+", " ".join(block.split())):
            sentence = sentence.strip(" -*>")
            if len(sentence.split()) >= 12:
                found.add(sentence)
    return found


def test_no_long_sentence_of_a_new_file_is_in_another_file_of_the_skill():
    for new in MOVED:
        for other in SKILL.rglob("*.md"):
            if other != new:
                assert not sentences(new) & sentences(other), (new.name, other.name)


# ---- the pieces of the note -----------------------------------------------------------------------

HEAD = re.compile(r"^\*\*(Resumen|Section (\d+))\*\*.*$", re.M)


def with_pieces(note: str, pieces: str) -> str:
    """``note.md`` with the pieces where their own headings say: «Resumen» replaces the line «De qué
    depende», and «Section N» goes at the end of that section."""
    marks = list(HEAD.finditer(pieces))
    for mark, after in zip(marks, [*marks[1:], None], strict=True):
        body = pieces[mark.end():after.start() if after else len(pieces)].strip()
        if mark[1] == "Resumen":
            note, found = re.subn(r"(?m)^De qué depende:.*$", lambda _, body=body: body, note)
            assert found == 1
            continue
        parts = re.split(r"(?m)^(?=## )", note)
        at = next(i for i, part in enumerate(parts) if part.startswith(f"## {mark[2]}. "))
        parts[at] = f"{parts[at].rstrip()}\n\n{body}\n\n"
        note = "".join(parts)
    return note


def test_a_note_made_of_the_template_and_its_pieces_passes_the_checks_of_a_mixed_company(tmp_path):
    insur_store(tmp_path, *MIXED_KIND)
    record_totals(tmp_path)
    run = report_run(tmp_path)
    run["judgements"]["restatements"] = []  # their filings are not in the frozen cache: nothing to cite
    path = tmp_path / "insur.json"
    path.write_text(json.dumps(run, ensure_ascii=False), encoding="utf-8")
    note = (SKILL / "templates" / "note.md").read_text(encoding="utf-8")
    for piece in PIECES.values():
        note = with_pieces(note, piece.read_text(encoding="utf-8"))
    written = fill(note, run)
    for key in [k for keys in BUSINESS_KEYS.values() for k in keys]:
        assert f"[juicio: {key}=no_lo_se]" in written, key
    for table in ("metrics_real_estate", "printed_measures"):
        assert written.count(f"{{{{valor-table:{table}}}}}") == 1, table
    note_path = path.with_suffix(".md")
    note_path.write_text(written, encoding="utf-8")
    done(tmp_path, "render-note", str(note_path), str(path))
    done(tmp_path, "check-note", str(note_path), str(path))
    result = Delivery()
    check_template(note_path.read_text(encoding="utf-8"), run, result)
    assert [f["code"] for f in result.findings] == ["interrogation_not_written"]
