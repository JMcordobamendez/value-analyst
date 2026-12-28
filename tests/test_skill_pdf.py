"""The skill learns to import a report from a PDF (Plan 6, Task 16): the guide `references/pdf.md`, the two
steps of SKILL.md that link it, and what the contract says of the commands it runs. Every rule of the guide is
read back from the text, so a guide that stops saying one fails here."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest
import test_pdf_cli as cli
from test_pdf_cli_pages import ROWS
from test_skill_contract import CONTRACT, SKILL, SOURCE, mentions, parsers, path_in, skill_files, spans

from valor.pdf import assemble
from valor.pdf import importer as pdf_importer

GUIDE_PATH = SKILL / "references" / "pdf.md"
GUIDE = GUIDE_PATH.read_text(encoding="utf-8") if GUIDE_PATH.exists() else ""
PROSE = " ".join(GUIDE.split())
SKILL_MD = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
PDF_COMMANDS = ("pdf-fetch", "pdf-locate", "pdf-rasterise", "pdf-import", "pdf-recheck")
ROOT = Path(__file__).resolve().parent.parent


def sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.:;])\s+(?=[-A-Z`\"(])", text)


def with_word(word: str) -> list[str]:
    """The sentences of the guide that hold ``word`` as a word (``derived`` is not ``candidates_derived``)."""
    return [s for s in sentences(PROSE) if re.search(rf"(?<![\w]){re.escape(word)}(?![\w])", s)]


def bullet(start: str) -> str:
    """The list item of the guide that opens with ``start``: its lines, up to the next item or paragraph."""
    found = re.search(rf"^- {re.escape(start)}.*?(?=^- |\n\n|\Z)", GUIDE, re.M | re.S)
    assert found, f"the guide has no list item that opens with {start!r}"
    return " ".join(found[0].split())


def item(code: str) -> str:
    """The list item whose head names the code (one item may name several: «`a`, `b` and `c`: ...»)."""
    found = re.search(rf"^- (?:`[a-z_]+`(?:,\s*|\s+and\s+))*`{code}`.*?(?=^- |\n\n|\Z)", GUIDE, re.M | re.S)
    assert found, f"the guide has no list item for {code}"
    return " ".join(found[0].split())


def item_heads() -> list[str]:
    """Every code named at the head of a list item, once per mention."""
    return [c for head in re.findall(r"^- ((?:`[a-z_]+`(?:,\s*|\s+and\s+))*`[a-z_]+`):", GUIDE, re.M)
            for c in re.findall(r"`([a-z_]+)`", head)]


def test_the_guide_exists_and_the_skill_lists_it():
    assert GUIDE_PATH.is_file()
    assert GUIDE_PATH in skill_files()


def test_every_pdf_command_of_the_skill_files_is_in_the_contract_and_in_the_parser():
    real = parsers()
    seen = {c for w, c, _ in mentions() if c.startswith("pdf-")}
    assert set(PDF_COMMANDS) <= {c for w, c, _ in mentions() if w == "pdf.md"}
    for where, command, options in mentions():
        if command.startswith("pdf-"):
            assert command in CONTRACT["commands"] and command in real, (where, command)
            assert options <= real[command], (where, command, options - real[command])
    assert set(PDF_COMMANDS) <= seen
    for command in PDF_COMMANDS:  # the contract has a reads list and the codes the guide branches on
        assert command in CONTRACT["commands"] and CONTRACT["commands"][command]["errors"]
    assert "--no-esef" in real["pdf-import"] and "--pages" in real["pdf-rasterise"]


def command_lines(text: str) -> list[str]:
    """Every code span or indented code line of the guide that runs a ``valor`` command."""
    return [s for _, s in spans(text) if re.search(r"(?:^|\s)valor [a-z]", s)]


def test_no_command_of_the_pdf_guide_has_a_heredoc_an_assignment_in_front_or_4000_characters():
    """Decision 0009: the headless session's permission rule covers a command that starts with ``valor``, with
    no heredoc and no ``VAR=`` before it, of fewer than 4,000 characters."""
    found = command_lines(GUIDE)
    assert len(found) >= 8
    for line in found:
        assert line.startswith("valor "), line  # nothing in front: no assignment, no `cd`, no pipe
        assert "<<" not in line and "\n" not in line, line
        assert not re.match(r"\s*[A-Za-z_]\w*=", line), line
        assert len(line) < 4000, len(line)
    assert re.search(r"(?i)never[^.]*heredoc", PROSE) and "4,000" in PROSE
    # a command in front of which something stands is no span at all: look at every line and every span
    assert not re.search(r"[A-Za-z_]\w*=\S*\s+valor [a-z]", GUIDE)
    assert [line for line in GUIDE.splitlines() if line.startswith("    ") and "valor " in line
            and not line.strip().startswith("valor ")] == []


def test_the_guide_tells_claude_to_read_only_the_page_images_never_the_pdf_itself():
    assert "pdf-rasterise" in PROSE and "page-NNN.png" in PROSE
    assert "Read only the PNG files" in PROSE
    assert not re.search(r"(?i)\b(read|reads|reading|leer)\s+(the|a|el)\s+pdf\b", GUIDE)
    assert not re.search(r"(?i)\bopen(s|ing)?\s+(the|a)\s+pdf\b", GUIDE)
    assert re.search(r"(?i)never[^.]*(open|read)[^.]*\.pdf", PROSE)


def test_the_guide_gets_the_pdf_with_pdf_fetch_and_stops_to_ask_josemi_on_pdf_refused():
    assert 'valor pdf-fetch "<url>"' in PROSE  # quoted: an address with & or ? is one argument
    assert 'valor pdf-locate "<pdf>"' in PROSE  # quoted: a path with spaces is one argument
    refused = with_word("pdf_refused")
    assert refused and all("stop" in s.lower() and "Josemi" in s for s in refused[:1])
    sentence = refused[0]
    assert "file" in sentence and not re.search(r"(?i)\b(retry|try again|another route)\b", sentence)
    assert re.search(r"(?i)never[^.]*(work|get)[^.]*round", PROSE)  # a 403 is final
    # he is also asked when the investor-relations site has no such PDF: there is no other source
    assert re.search(r"(?i)investor[- ]relations", PROSE) and re.search(r"no other source", PROSE)


def test_the_guide_and_the_skill_name_the_same_places_a_report_comes_from():
    skill = (Path(__file__).parents[1] / "plugin/skills/value-analyst/SKILL.md").read_text(encoding="utf-8")
    for text in (PROSE, skill):
        flat = " ".join(text.split())
        assert re.search(r"investor-relations website (of the company )?or (from )?its country's officially "
                         r"appointed mechanism", flat)
        assert "never from a third party" in flat


def test_the_guide_says_pdf_import_is_for_european_and_swiss_companies_and_never_an_sec_one():
    flat = " ".join(PROSE.split())
    assert "Great Britain and Switzerland" in flat and "Never import a report of an SEC registrant" in flat
    assert "ESEF or SEC company" not in flat


def test_the_guide_asks_for_one_candidates_file_per_report_and_never_one_per_statement():
    assert "one candidates file per report" in PROSE
    assert not re.search(r"(?i)\b(one|a|each|every)\s+(candidates\s+)?file\s+(per|for\s+each)\s+"
                         r"(statement|table|page|state)", PROSE.replace("never one per statement", ""))
    assert re.search(r"(?i)importing a report again replaces its candidates", PROSE)
    assert re.search(r"(?i)never[^.]*(split|one per statement)", PROSE)
    assert "Write" in PROSE and re.search(r"(?i)\bWrite tool\b", PROSE)  # no echo, no heredoc


def test_the_guide_tells_claude_to_declare_net_change_includes_fx_from_the_cash_flow_page():
    found = [" ".join(p.split()) for p in GUIDE.split("\n\n")
             if p.startswith("**How the cash flow states the net change**")]
    assert len(found) == 1, "the guide has no paragraph on how the cash flow states the net change"
    paragraph = found[0]
    assert "net_change_includes_fx" in paragraph and "cash flow" in paragraph
    # the direction: the printed net increase includes the effect -> true; it comes before it -> false
    assert re.search(r"already includes the effect of exchange rates, declare `true`", paragraph)
    assert re.search(r"comes before that effect[^.;]*declare `false`", paragraph)
    # no row for the effect of exchange rates: `true` (the two forms agree and `false` would need a row)
    assert re.search(r"has no row for the effect of exchange rates, declare `true`", PROSE)
    assert re.search(r"(?i)fx_effect", PROSE) and re.search(r"(?i)cash roll-forward", PROSE)


def raised_codes(path: str, function: str | None = None, error: str = "") -> set[str]:
    """The literal first argument of every ``error(...)`` call in a module (or in one of its functions)."""
    tree = ast.parse((ROOT / "src/valor/pdf" / path).read_text(encoding="utf-8"))
    scope = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == function] \
        if function else [tree]
    assert scope, (path, function)
    return {c.args[0].value for part in scope for c in ast.walk(part)
            if isinstance(c, ast.Call) and getattr(c.func, "id", "") == error and c.args
            and isinstance(c.args[0], ast.Constant) and isinstance(c.args[0].value, str)}


# The codes of ``candidates.py`` and ``labels.py`` that a reading never reaches: they are given while the
# file or the table is loaded (``candidates.load``, ``_periods``, ``labels.load``), and ``valor pdf-import``
# refuses the whole import with them, before anything is quarantined. Section 6 of the guide names the
# candidates ones.
LOAD_ONLY = {
    "candidates_format": "load: the file cannot be read or is not valor-pdf-candidates/1",
    "candidates_months": "load and _periods: the months or the periods of the header",
    "candidates_derived": "load: a candidate with derived: true is refused at import, never stored",
    "label_table_date": "labels._date, while the label table loads",
    "label_table_missing": "labels.load",
    "label_table_language": "labels.load",
    "label_table_line": "labels.load",
    "label_table_sign": "labels.load",
    "label_table_duplicate": "labels.load",
    "label_table_statement": "labels.load",
    "label_table_unmapped": "labels.load",
    "label_table_continuing": "labels.load (a label override is refused as label_override_continuing)",
}


def every_code(path: str, error: str) -> set[str]:
    """Every literal code of every ``error(...)`` call in a module, wherever it is raised."""
    return raised_codes(path, error=error)


def quarantine_codes() -> set[str]:
    """The codes a reading can be quarantined with, read from the code: the order the failures of a figure
    are named by, the unmapped label of ``assemble``, what the importer refuses (the page, a period_end
    the pages do not print), and what ``assemble``
    does with the error of a reading (``refuse(exc.code, ...)``): every ``CandidateError`` code of
    ``candidates.py`` and every ``LabelError`` code of ``labels.py``, but the ones that are only given while a
    file or a table loads (``LOAD_ONLY``): a new code in those files fails the test until the guide and the
    contract name it, or it joins that list with its reason."""
    importer_text = (ROOT / "src/valor/pdf/importer.py").read_text(encoding="utf-8")
    assemble_text = (ROOT / "src/valor/pdf/assemble.py").read_text(encoding="utf-8")
    return (set(assemble.PRECEDENCE) | set(re.findall(r'\brefuse\(\s*"([a-z_]+)"', assemble_text))
            | set(re.findall(r'refused\[\(row\.report_id, cid\)\] = \("([a-z_]+)"', importer_text))
            | raised_codes("assemble.py", error="CandidateError")
            | (every_code("candidates.py", "CandidateError") | every_code("labels.py", "LabelError"))
            - LOAD_ONLY.keys())


def test_the_guide_names_every_quarantine_code_the_engine_can_give():
    codes = quarantine_codes()
    # the exclusions are what they say: codes of those files that assemble never raises, nor refuses with
    everything = every_code("candidates.py", "CandidateError") | every_code("labels.py", "LabelError")
    assert LOAD_ONLY.keys() <= everything
    assemble_text = (ROOT / "src/valor/pdf/assemble.py").read_text(encoding="utf-8")
    assert not [c for c in LOAD_ONLY if f'"{c}"' in assemble_text]
    assert raised_codes("labels.py", "load", error="LabelError") | raised_codes("labels.py", "_date",
                                                                                 error="LabelError") \
        == {c for c in LOAD_ONLY if c.startswith("label_table_")}
    assert {"label_not_mapped", "page", "sign", "table_shape", "no_check"} <= codes  # the plan lacks two
    assert "date_unproven" in codes  # the importer's, after the page check (final re-review)
    assert {"label_override_conflict", "candidates_shape", "candidates_year"} <= codes  # from the raise sites
    heads = item_heads()
    assert codes <= set(heads), sorted(codes - set(heads))
    assert codes == set(CONTRACT["findings"]["pdf-import"]["codes"])
    for code in codes:  # an item each, and it says what to do next
        assert len(item(code)) > 100 and heads.count(code) == 1, code


def test_what_the_guide_does_with_the_codes_that_have_a_rule_of_their_own():
    line = item
    assert "override" in line("label_not_mapped")
    assert "label_ambiguous" in PROSE and re.search(r"label_ambiguous[^.]*(gap|refus)", PROSE)
    assert re.search(r"never[^.]*(fix|change|adjust)[^.]*(value|figure)", line("text_lookup"), re.I)
    assert "consolidated" in line("not_consolidated") and "page" in line("not_consolidated")
    assert "no text layer" in PROSE and "no lo sé" in PROSE  # a scanned statement page
    # a scan has two doors: the declared page of a statement is `page`; the page of one candidate (a
    # continuation page) is `text_lookup` with `no_text_layer`: a gap (assemble.py records it that way)
    lookup = line("text_lookup")
    assert "no_text_layer" in lookup and re.search(r"(?i)own page is a scan", lookup)
    assert re.search(r"no_text_layer[^.]*(gap|no lo sé)|(gap|no lo sé)[^.]*no_text_layer", lookup)
    assert "`page`" in lookup and re.search(r"(?i)scan", line("page"))


def test_the_guide_never_asks_for_a_derived_row_or_a_dash_as_zero():
    derived = with_word("derived")
    assert derived and all(re.search(r"(?i)\b(never|not|no)\b", s) for s in derived)
    assert not re.search(r"derived\W{1,3}true", re.sub(r"(?i)never `derived: true`", "", PROSE))
    every = sentences(PROSE)
    # a sentence about a dash, and the one after it
    dash = [" ".join(every[i:i + 2]) for i, s in enumerate(every) if "dash" in s]
    assert dash and any("omit" in s for s in dash)
    assert any(re.search(r"(?i)never[^.]*(as|a) zero", s) for s in dash)
    # the rule of the candidates list itself: omit the candidate, never send a zero
    rule = re.search(r"^- A dash or an empty cell.*?(?=^- |\n\n|\Z)", GUIDE, re.M | re.S)
    assert rule, "the candidates list has no rule for a dash"
    assert "omit that candidate" in " ".join(rule.group().split())
    assert re.search(r"(?i)never send it as zero", " ".join(rule.group().split()))
    assert not re.search(r"(?i)(send|write|give|enter)[^.]*dash[^.]*as (a )?(`?0`?|zero)",
                         " ".join(s for s in dash if "never" not in s))


def test_the_old_sentence_that_pdf_import_is_a_later_plan_is_gone():
    assert "a later plan" not in SKILL_MD and "later plan" not in PROSE
    assert "can only come in by PDF import, a later plan" not in SKILL_MD
    assert "importing them as PDF is a later plan" not in SKILL_MD


def test_skill_md_links_the_guide_from_step_1_and_step_3():
    step_1 = SKILL_MD.split("1. **Resolve the company.**")[1].split("2. **Fetch twelve years.**")[0]
    step_3 = SKILL_MD.split("3. **Resolve the gaps.**")[1].split("4. **Classify (Lynch).**")[0]
    assert "references/pdf.md" in step_1 and "references/pdf.md" in step_3
    assert "total` 0" in step_1 and "not_indexed" in step_1
    assert "pdf.label_not_mapped" in step_3 and "pdf.quarantine" in step_3


def test_the_guide_orders_the_reports_and_asks_nothing_of_a_company_xbrl_already_gives():
    assert re.search(r"(?i)most recent (annual )?report first", PROSE)
    assert re.search(r"(?i)one (annual )?report per year", PROSE)
    assert re.search(r"(?i)interim reports?[^.]*latest[^.]*same period of the year before", PROSE)
    assert "carve_out" in PROSE and re.search(r"(?i)prospectus[^.]*years[^.]*not in an annual report", PROSE)
    assert "note_only" in PROSE and re.search(r"(?i)never[^.]*complete[^.]*XBRL|XBRL[^.]*complete", PROSE)
    assert "esef_not_fetched" in PROSE and re.search(r"(?i)is fetched before", PROSE)
    assert "--no-esef" in PROSE and "not_indexed" in PROSE


def test_the_identity_fields_and_the_file_come_from_a_page_never_from_memory():
    assert re.search(r"(?i)never from memory", PROSE)
    assert re.search(r"(?i)published[^.]*(board|auditor)", PROSE) and "ISIN" in PROSE
    file = bullet("`report.file`")  # its own bullet: a relative path made the import fail
    assert re.search(r"(?i)absolute path", file) and "pdf_unreadable" in file
    assert re.search(r"(?i)ask Josemi", PROSE)


def test_the_guide_leaves_out_what_the_engine_cannot_take_and_what_is_not_a_figure():
    cents = bullet("A figure printed in cents")  # each rule in its own bullet: deleting it must fail
    assert re.search(r"(?i)cents|hundredths", cents) and re.search(r"(?i)omit it", cents)
    assert re.search(r"(?i)never convert", cents)
    subtotal = bullet("A printed subtotal with no row label")
    assert re.search(r"(?i)never a candidate", subtotal) and "omit" in subtotal
    scan = bullet("A page with no text layer")
    assert "cannot be imported" in scan and "no lo sé" in scan


def test_the_guide_has_the_rules_of_a_label_override():
    section = PROSE.split("Label overrides")[1] if "Label overrides" in PROSE else ""
    assert "valor override" in section and "valor pdf-recheck" in section
    for trap in ("goodwill", "right-of-use", "leases", "continuing", "attributable", "proposed",
                 "interest paid", "--sign -1", "gap"):
        assert trap in section, trap
    assert re.search(r"(?i)when in doubt, leave it a gap", section)


def test_the_notes_start_on_the_page_of_note_1_and_are_always_declared():
    # the real Inditex candidates declared the second notes page: the rows of the first were refused
    found = bullet("`report.statements` gives")
    assert re.search(r"first page of the notes[^.]*note 1[^.]*never a later", found), found
    assert re.search(r"(?i)declare[^.]*notes[^.]*(always|whenever)", found), found


def test_the_guide_says_what_an_upgrade_of_the_label_table_does_to_the_stored_figures():
    # Task 18a took the ambiguous labels out of the generic table: a recheck after it may refuse them
    found = [s for s in re.split(r"\n\n", GUIDE) if "stale_data" in s]
    assert len(found) == 1, found
    text = " ".join(found[0].split())
    assert "`valor pdf-recheck <company>`" in text and "`label_not_mapped`" in text
    for family in ("earnings per share", "income tax", "associates", "R&D", "intangibles"):
        assert family in text, family
    assert "label override" in text and re.search(r"\bgap\b", text)


# ---- the contract ---------------------------------------------------------------------------------------


def test_the_contract_is_version_2026_9_and_gives_the_pdf_findings_their_modules():
    assert CONTRACT["version"] == "2026.10"
    group = CONTRACT["findings"]["pdf-import"]
    assert set(group["modules"]) == {f"pdf/{m}.py" for m in (
        "assemble", "candidates", "checks", "identities", "importer", "labels")}
    assert {"pdf", "pdf.quarantine", "pdf.label_not_mapped"} <= {
        *CONTRACT["commands"]["gaps"]["reads"], *CONTRACT["commands"]["gaps"].get("optional_reads", [])}


def test_every_word_of_the_pdf_vocabulary_is_in_the_source():
    """The words the guide names that belong to no command (the reasons of the quarantine, the states of a
    PDF figure, the fields of the candidates file) are the engine's own."""
    vocabulary = CONTRACT["vocabulary"]
    for group in ("pdf", "candidates"):
        words = vocabulary[group]
        assert len(words) > 5, group
        missing = [w for w in words if w.split(".")[-1] not in SOURCE]
        assert not missing, (group, missing)
    from valor.pdf.candidates import KINDS, STATEMENTS

    assert set(STATEMENTS) | set(KINDS) <= set(vocabulary["candidates"])


def test_the_fields_of_the_candidates_file_the_guide_names_are_the_ones_the_loader_reads():
    text = "\n".join((ROOT / "src/valor/pdf" / name).read_text(encoding="utf-8")
                     for name in ("candidates.py", "printed.py"))
    for word in CONTRACT["vocabulary"]["candidates"]:
        leaf = word.split(".")[-1]
        assert f'"{leaf}"' in text or leaf in text, word  # a key read, or a value the loader accepts
    for key in ("sha256", "net_change_includes_fx", "balance_comparative_end", "carve_out", "published",
                "restatement_page", "in_total", "role", "table"):
        assert key in CONTRACT["vocabulary"]["candidates"] or any(
            w.endswith("." + key) for w in CONTRACT["vocabulary"]["candidates"]), key


# ---- the answers the contract reads: run on a made-up report ----------------------------------------------


@pytest.fixture(autouse=True)
def labels(monkeypatch):
    monkeypatch.setattr(pdf_importer, "label_table", lambda chart: cli.LABELS)


def test_the_fields_the_contract_reads_of_the_pdf_commands_are_in_their_real_answers(tmp_path, capsys):
    """``pdf-locate``, ``pdf-rasterise``, ``pdf-import``, ``pdf-recheck`` and the ``pdf`` of ``gaps`` on a
    made-up report (``pdf-fetch`` needs a server: test_pdf_cli_pages runs it, the source has its fields)."""
    from pdf_support import make_pdf, running_title_pages

    pages = make_pdf(tmp_path / "pages.pdf", running_title_pages(5, 6, extra=ROWS))
    code, locate = cli.run(capsys, tmp_path, "pdf-locate", str(pages), "6")
    assert code == 0
    code, raster = cli.run(capsys, tmp_path, "pdf-rasterise", str(pages), "--pages", "1-2",
                           str(tmp_path / "png"))
    assert code == 0
    first = cli.imported(capsys, tmp_path, 2023)
    second = cli.imported(capsys, tmp_path, 2024)
    code, again = cli.run(capsys, tmp_path, "pdf-recheck", cli.COMPANY)
    assert code == 0
    code, gaps = cli.run(capsys, tmp_path, "gaps", cli.COMPANY)
    assert code == 0
    got = {"pdf-locate": [locate], "pdf-rasterise": [raster], "pdf-import": [first, second],
           "pdf-recheck": [again], "gaps": [gaps]}
    for name, answers in got.items():
        entry = CONTRACT["commands"][name]
        fields = [f for f in entry["reads"] if name != "gaps" or f.startswith("pdf")]
        assert fields, name
        missing = [f for f in fields if not any(path_in(a, f) for a in answers)]
        assert not missing, (name, missing, json.dumps(answers)[:400])
        for field in entry.get("optional_reads", []):  # lists that may be empty: the key is in the source
            assert f'"{field.split(".")[-1]}"' in SOURCE, (name, field)
    fetched = [*CONTRACT["commands"]["pdf-fetch"]["reads"]]
    assert fetched and all(f'"{f}"' in SOURCE for f in fetched)


def test_the_guide_says_how_a_session_declares_a_carve_out_and_when_combined_pages_pass():
    item = " ".join(bullet("`report.kind` is `annual`").split())
    assert "`report.carve_out` is `true` only for" in item
    assert "pre-listing combined statements of a spun-off company" in item
    assert "the prospectus is the source" in item
    assert "refuses `carve_out` `true` on a report whose `kind` is not `prospectus`" in item
    assert "heading says «Combined»" in item and "in English only" in item
    assert "Without the flag the engine refuses that page at check 0b" in item
    assert "Cite the historical combined statements of the prospectus, never its pro forma ones" in item


def test_the_prospectus_rule_of_the_import_order_agrees_with_the_carve_out_one():
    rule = " ".join(bullet("A prospectus (`kind` is `prospectus`)").split())
    assert "`carve_out` `true` only for the pre-listing combined statements of a spun-off company" in rule


def test_an_offshore_seat_is_fetched_before_it_is_imported_with_its_passage():
    seat = bullet("Jersey, Guernsey")
    assert seat.index("Fetch") < seat.index("`not_indexed`") < seat.index("--listed-quote")
    assert re.search(r"(?i)only if the fetch answers `not_indexed`", seat)


def test_the_passage_of_an_offshore_seat_says_where_the_shares_are_listed_today():
    seat = bullet("Jersey, Guernsey")
    assert "the **shares** are listed **today**" in seat
    assert re.search(r"not bonds", seat) and "nor a listing that has ended" in seat


def test_the_country_of_the_header_is_never_changed_to_get_a_report_in():
    found = bullet("The engine refuses any other seat")
    assert re.search(r"(?i)after a refusal, never change `company.country`", found)
