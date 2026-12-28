"""The skill's text for European property companies (spec of real estate, A to F): what it reads once the
kind is known, how each printed figure is typed, and the pieces a note takes."""

from __future__ import annotations

import json
import re
import shlex
import tomllib
from pathlib import Path

import pytest
from esef_support import LEI
from test_acceptance_real_estate import document
from test_kind_cli import run as kind_run
from test_realestate import property_company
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
BEFORE = ("## Before the tables", "## What the engine gives")  # of the guide of an owner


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
    assert "read first «Before the tables»" in flat(SKILL / "SKILL.md", *STEP_THREE)
    step = flat(SKILL / "SKILL.md", *STEP_THREE)
    for words in ("without lease liabilities", "`total_debt`", "an ordinary company"):
        assert words in step, words
    step = flat(REFERENCES["property-owner"], *BEFORE)
    for words in ("`total_debt`", "`fair_value_change`", "`jv_result_in_operating_result`",
                  "`disposal_and_bargain_gains`", "`absent`", "before `valor report-tables`"):
        assert words in step, words
    measures = flat(REFERENCES["printed-measures"])
    assert "without lease liabilities" in measures
    assert "a missing one is a gap, never zero" in measures


def test_a_figure_is_typed_without_marks_of_thousands_and_no_file_says_to_type_it_as_printed():
    for path in (SKILL / "SKILL.md", SKILL / "references" / "esef.md", REFERENCES["printed-measures"]):
        text = flat(path)
        assert "without marks of thousands" in text and "`31400@42`" in text, path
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


def test_the_guide_says_how_to_quote_what_the_engine_refuses():
    """Found on the real accounts: a row of figures has no three words, and a page of two columns comes
    interleaved. The number of a note before a figure is read now, so no detour is taught for it."""
    text = flat(REFERENCES["printed-measures"])
    for words in ("fewer than three words", 'valor pdf-text "<pdf>" --page <N>', "two columns", "one line"):
        assert words in text, words
    assert "number of a note" not in text


def commands_of(path: Path) -> list[list[str]]:
    """The complete commands a file gives as worked examples, their continued lines joined."""
    joined = re.sub(r"\\\n\s*", "", path.read_text(encoding="utf-8"))
    given = re.findall(r"(?m)^ {4}(valor printed-measure ACME .+)$", joined)
    return [shlex.split(line)[1:] for line in given]


def test_the_worked_examples_of_the_guide_are_taken_by_the_engine(tmp_path, capsys):
    """Each example, on a small PDF that prints its quotations, for a synthetic property company."""
    examples = commands_of(REFERENCES["printed-measures"])
    assert len(examples) == 4 and sum("--part" in e for e in examples) == 1
    property_company(tmp_path)
    assert kind_run(capsys, tmp_path, "fetch", LEI)[0] == 0
    for number, argv in enumerate(examples):
        def given(option, argv=argv):
            return [argv[i + 1] for i, word in enumerate(argv) if word == option]
        pages = [int(part.split("@")[1].split(":")[0]) for part in given("--part")]
        pages += [int(n) for n in given("--page")]
        rows = [row for quote in given("--quote") for row in re.split(r" (?=20\d\d )", quote)]
        sheets = {page: rows for page in pages}
        sheets |= {int(page): [text] for page, text in zip(given("--definition-page"), given("--definition"),
                                                           strict=True)}
        pdf = document(tmp_path / f"example{number}.pdf", sheets)
        argv = [LEI if word == "ACME" else word for word in argv]
        argv[argv.index("--pdf") + 1] = str(pdf)
        code, out = kind_run(capsys, tmp_path, *argv)
        assert code == 0, out


# figures of the two companies the skill was rehearsed on: an example that holds one can be copied into a run
THEIRS = ("42462", "42,462", "235110", "235.110", "726500", "726,500", "493846", "493,846", "2.69", "800@72")


def test_no_example_of_the_skill_holds_a_figure_of_a_company_to_be_analysed():
    for path in SKILL.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        assert not [figure for figure in THEIRS if figure in text], path


def test_the_percentages_of_the_guide_are_the_fractions_of_the_catalogue():
    listed = re.search(r"A percentage \(([^)]*)\)", flat(REFERENCES["printed-measures"]))
    assert listed
    fractions = {m.id for m in catalogue().values() if m.unit == "fraction"}
    assert set(re.findall(r"`([a-z_0-9]+)`", listed[1])) == fractions


def test_the_guide_says_which_of_the_figures_on_the_pages_to_take():
    text = flat(REFERENCES["printed-measures"], "## Which figure", "## Before recording")
    assert "nominal amount goes in `--reason`" in flat(REFERENCES["printed-measures"])
    for words in ("amortised cost", "`--reason`", "by year of maturity", "undiscounted",
                  "includes interest", "a second table", "consolidated", "without changes of value",
                  "after selling costs", "not the gross",
                  "what is counted and what is not"):
        assert words in text, words
    assert "`tag_sign_differs`, when the effect you typed is the one the page shows, change nothing" in flat(
        REFERENCES["printed-measures"])


def test_only_the_two_latest_years_are_closed_and_the_history_is_counted_by_its_data():
    step = flat(REFERENCES["property-owner"], *BEFORE)
    for words in ("the two latest years", "`diluted_shares`", "five years", "as do earlier gaps",
                  "They are said, not closed"):
        assert words in step, words
    assert "shows no gap for a reason" not in step
    assert "years with data" in flat(SKILL / "SKILL.md", *STEP_TWO)
    assert "five years" in flat(REFERENCES["property-owner"])


def test_step_two_settles_the_main_business_and_the_language_of_the_reason():
    step = flat(SKILL / "SKILL.md", *STEP_TWO)
    assert "more profit without changes of value" in step
    assert "printed in the note: write it in Spanish" in step


def test_an_interim_report_of_an_esef_company_is_looked_for_and_not_presumed_missing():
    step = flat(SKILL / "SKILL.md", *STEP_TWO)
    for words in ("investors' page", "later than the last annual report", "`references/pdf.md`",
                  "`latest_note` that, whatever its words, only means that none is stored"):
        assert words in step, words
    assert "no interim report after the last annual one" not in flat(SKILL / "references" / "writing.md")


def test_what_does_not_apply_to_a_property_company_is_said_before_it_is_looked_for():
    four = flat(SKILL / "SKILL.md", "4. **Classify", "5. **The figures.**")
    assert "pass neither `--fcf-window` nor `--lynch`" in four
    head = flat(PIECES["note-property-owner"], end="**Resumen**")
    for words in ("yield on the property against the cost of the debt", "`fcf_bridge`", "left out by rule"):
        assert words in head, words


def test_the_share_count_on_two_pages_and_the_page_commands_have_their_syntax():
    step = flat(SKILL / "SKILL.md", *STEP_THREE)
    for words in ("--treasury-page <N>", 'valor pdf-locate "<pdf>" <printed page>',
                  'valor pdf-rasterise "<pdf>" --pages 60-62 "<folder>"'):
        assert words in step, words
    assert "--treasury-page" in flat(SKILL / "references" / "esef.md")


def test_the_summary_of_a_property_company_and_its_untagged_leases():
    summary = flat(SKILL / "references" / "writing.md", "## The summary", "Three rules for the prose")
    assert "up to thirteen rows" in summary and "only with a quote" in summary
    text = flat(REFERENCES["property-owner"])
    assert "reads no lease liability it counts 0" in text and "note of leases" in text


def test_a_property_company_is_reported_without_peers_and_section_8_is_still_written():
    step = flat(SKILL / "SKILL.md", "5. **The figures.**", "6. **The qualitative part.**")
    for words in ("A bank, an insurer and a property company are not compared yet",
                  "without `--peers`", "no `valor compare`",
                  "`kind_not_comparable`", "three to five competitors",
                  "write section 8 from quoted passages", "delete the `compare` marker",
                  "do not give a property company to `valor report-tables`"):
        assert words in step, words
    head = PIECES["note-property-owner"].read_text(encoding="utf-8").split("**Resumen**")[0]
    assert "`compare` markers are deleted" in " ".join(head.split())


def test_step_three_is_done_without_a_third_year():
    step = flat(REFERENCES["property-owner"], *BEFORE)
    for words in ("no gap in the latest year that a record of this step", "recorded for the two latest years",
                  "a figure that needs a third year stays a gap", "`debt_cost`", "`development_return`",
                  "`diluted_shares_growth`"):
        assert words in step, words
    assert "shows for those two years no gap" not in step


def test_the_recorded_distributions_are_everything_paid_and_not_the_return_alone():
    text = flat(REFERENCES["property-owner"], "## Measures to record", "## What the engine gives")
    for words in ("besides dividends", "**everything** paid to the shareholders", "dividends included",
                  "two `--part`"):
        assert words in text, words


def test_the_guide_says_which_line_of_a_segment_is_each_result():
    text = flat(REFERENCES["printed-measures"], "## Which figure", "## Before recording")
    for words in ("`development_result`: the operating result of the development segment",
                  "not its net margin", "`rent_result`: what the rents leave before financial result and tax",
                  "adjusted EBITDA"):
        assert words in text, words


def test_the_rent_yield_of_a_segment_and_the_yields_beside_the_appraisers_are_qualified():
    developer = flat(REFERENCES["homebuilder"], "## What the engine gives", "## How to read it")
    assert "serves only if they let no property" in developer and "record no `rent_result`" in developer
    owner = flat(REFERENCES["property-owner"], "## What the engine gives", "## How to read it")
    assert "it can come out above it" in owner and "it will be below the yield" not in owner


def test_shares_across_a_split_are_not_mixed():
    text = flat(REFERENCES["property-owner"]).lower()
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
    assert contract["version"] == "2026.10"
    assert plugin["version"] == "0.6.0"


def test_step_one_no_longer_refuses_a_property_company():
    step = flat(SKILL / "SKILL.md", "1. **Resolve the company.**", STEP_TWO[0])
    assert "property elements" not in step and "US property companies" in step


def test_the_words_of_the_property_group_of_the_vocabulary_are_the_engines():
    vocabulary = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))["vocabulary"]
    words = vocabulary["real_estate"]
    source = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "valor").rglob("*.py"))
    assert set(catalogue()) <= set(words) | set(vocabulary["financials"])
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
    for key in [k for kind in ("property_owner", "developer") for k in BUSINESS_KEYS[kind]]:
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


def test_a_property_company_with_no_esef_report_is_out_of_scope_and_the_skill_stops():
    step = flat(SKILL / "SKILL.md", "1. **Resolve the company.**", STEP_TWO[0])
    assert "A property company with no ESEF report is out of scope in this phase" in step
    assert "out of scope in this phase: stop and tell Josemi" in step
    assert "out of scope in this phase: stop and tell Josemi" in flat(SKILL / "references" / "pdf.md")
    for path in (SKILL / "SKILL.md", ROOT / "plugin" / ".claude-plugin" / "plugin.json",
                 ROOT / ".claude-plugin" / "marketplace.json"):
        assert "developers with rented property) with an ESEF report" in flat(path), path


def test_step_three_records_the_diluted_shares_before_the_share_count_of_a_property_company():
    step = flat(REFERENCES["property-owner"], *BEFORE)
    assert "A property company records `diluted_shares` of the latest year before `valor share-count`" in step
    count = flat(SKILL / "references" / "esef.md", "## The share count", "- Record it with one command")
    assert "record `diluted_shares` with `valor printed-measure` first" in count
    assert "`valor share-count` after it" in count
    assert "`printed_measure_backs_share_count`" in flat(REFERENCES["printed-measures"])


def test_step_two_fetches_again_a_european_company_stored_before_the_kinds():
    step = flat(SKILL / "SKILL.md", *STEP_TWO)
    assert "A European company stored before has no kind: run `valor fetch` on it again" in step


# ---- the FFO (spec of 2026-12-27) -----------------------------------------------------------------

NEW_TERMS = ("impairments", "financial_value_change", "tax_on_adjustments", "jv_adjustments",
             "minority_adjustments", "hybrid_coupon", "trading_margin")


def test_the_ffo_is_the_engines_and_never_computed_by_hand():
    text = flat(REFERENCES["property-owner"])
    assert "never by hand, only the engine's" in text and "An FFO of your own" not in text
    assert "`ffo`" in text  # among the tables of the engine
    for measure in (*NEW_TERMS, "trading_sales", "trading_cost", "company_ffo"):
        assert f"`{measure}`" in text, measure
    note = flat(PIECES["note-property-owner"])
    assert "{{valor-table:ffo}}" in note and "no se calcula" not in note
    assert "cada una con su página" in note and "no publica ninguna" in note


def test_the_guide_says_how_to_record_each_term_of_the_ffo():
    text = flat(SKILL / "references" / "printed-measures.md", "## Which figure", "## Before recording")
    for measure in (*NEW_TERMS, "company_ffo"):
        assert f"`{measure}`" in text, measure
    for words in (
            "never of receivables",  # impairments
            "lines (iv) and (x)", "Never all the deferred tax",  # the two rules of the tax, in that order
            "never from line (ii)",  # the margin, not to count it twice
            "`trading_sales` and `trading_cost`", "both closes",  # the pair, and what is not asked
            "AFFO"):
        assert words in text, words
    assert text.index("lines (iv) and (x)") < text.index("Never all the deferred tax")


def test_the_three_auditors_question_the_tax_and_the_minorities_of_the_ffo():
    for path in sorted((ROOT / "plugin" / "agents").glob("value-auditor-*.md")):
        text = flat(path)
        assert "the tax and the share of the minorities tied to what was removed" in text, path.name
