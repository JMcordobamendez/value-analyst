"""The template of the note and the research guide say what the engine checks (Task 14): the sections
are the engine's, the tables are tables of the run, the judgements are the keys of rule 7, and the
template, filled with neutral text, passes ``check-note`` and the template part of ``check-delivery``."""

from __future__ import annotations

import json
import re
from pathlib import Path

from valor.cli import main
from valor.delivery import NO_VERDICT, REQUIRED_JUDGEMENTS, Delivery, check_template
from valor.judgements import KEYS, MARKER, MIN_SAMPLE
from valor.report import RUN_ORDER, table_base
from valor.template import SECTIONS_V2, sections

SKILL = Path(__file__).resolve().parent.parent / "plugin" / "skills" / "value-analyst"
TEMPLATE = (SKILL / "templates" / "note.md").read_text(encoding="utf-8")
RESEARCH = (SKILL / "references" / "research.md").read_text(encoding="utf-8")
WRITING = (SKILL / "references" / "writing.md").read_text(encoding="utf-8")
SKILL_MD = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
INTERROGATION = " ".join((SKILL / "references" / "interrogation.md").read_text(encoding="utf-8").split())
PLACEHOLDER = re.compile(r"<<[^>]*>>")
TABLE = re.compile(r"\{\{valor-table:([a-z0-9_]+)\}\}")
AFTER = "<<tras el interrogatorio:"
STUB = re.compile(r"\[juicio: ([a-z0-9_.]+)=<<[^>]*>>(?:; fuentes: <<ids>>)?\]")


def test_the_sections_of_the_template_are_the_engines_in_order():
    assert [s.title for s in sections(TEMPLATE)] == list(SECTIONS_V2)


def test_the_annex_holds_the_engines_unknowns_and_sources_and_section_10_only_the_analysts_list():
    from valor.template import ANNEX_SECTION, UNKNOWN_SECTION, section

    annex, unknown = section(TEMPLATE, ANNEX_SECTION), section(TEMPLATE, UNKNOWN_SECTION)
    assert annex is not None and unknown is not None
    assert TABLE.findall(annex.body(TEMPLATE)) == ["fcf_bridge", "unknowns", "sources"]
    assert TABLE.findall(unknown.body(TEMPLATE)) == []
    assert "anexo técnico" in unknown.body(TEMPLATE)


def test_every_table_of_the_template_is_a_table_of_the_run():
    named = TABLE.findall(TEMPLATE)
    assert set(named) <= set(RUN_ORDER) and len(named) == len(set(named))
    assert {"summary_figures", "unknowns", "sources"} <= set(named)
    # section 11 is not in the run until `valor interrogation`: its marker is a hole for step 9
    assert "interrogation" not in named
    assert f"{AFTER} el marcador de la tabla interrogation" in TEMPLATE


def test_the_template_asks_for_every_judgement_and_names_only_keys_of_rule_7():
    asked = STUB.findall(TEMPLATE)
    assert set(REQUIRED_JUDGEMENTS) <= set(asked) <= set(KEYS)
    assert len(asked) == len(set(asked))
    assert NO_VERDICT in TEMPLATE


def test_the_research_guide_names_every_key_and_the_engines_sample():
    for key in KEYS:
        assert f"`{key}`" in RESEARCH or key.startswith(("fisher.p0", "fisher.p1")), key
    assert "`fisher.p01` to `fisher.p15`" in RESEARCH
    assert f"engine asks for {MIN_SAMPLE} reviews" in " ".join(RESEARCH.split())
    assert "`reference_without_value`" in WRITING and "`anchor_signed`" in WRITING


def fill(template: str, run: dict, *, step: int = 9) -> str:
    """The template with its holes filled by neutral text and every judgement «no lo sé»: what the engine
    says of the template itself, before any analysis is written in it. At step 7 (SKILL.md) the holes
    that wait for the interrogation are left as they are."""
    present = {table_base(n) for n in run["tables"]}
    if "sum_of_parts" not in present:  # SKILL.md step 7: the heading and its hole leave with the table
        template, found = re.subn(r"(?ms)^### Las partes y lo que paga el precio\n.*?(?=^### )", "", template)
        assert found == 1
    lines = [line for line in template.split("\n")
             if not ((m := TABLE.fullmatch(line)) and m[1] not in present)]
    text = "\n".join(lines)
    text = STUB.sub(lambda m: f"[juicio: {m[1]}={'baja' if m[1] == 'foso.confianza' else 'no_lo_se'}]", text)
    return PLACEHOLDER.sub(lambda m: m[0] if step == 7 and m[0].startswith(AFTER) else "Texto", text)


def test_the_template_at_step_seven_renders_and_passes_check_note(aapl_world, tmp_path, capsys):
    """What SKILL.md says to do at step 7, literally: every hole but those of the interrogation."""
    run = aapl_world.copy_to(tmp_path)
    note = run.with_suffix(".md")
    note.write_text(fill(TEMPLATE, aapl_world.run, step=7), encoding="utf-8")
    assert main(["render-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 0
    assert main(["check-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 0
    capsys.readouterr()
    assert note.read_text(encoding="utf-8").count(AFTER) == 4


def test_the_template_filled_passes_check_note_and_the_template_check(aapl_world, tmp_path, capsys):
    run = aapl_world.copy_to(tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["restatements"] = []  # their filings are not in the frozen cache: nothing to cite
    run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    note = run.with_suffix(".md")
    note.write_text(fill(TEMPLATE, saved), encoding="utf-8")
    assert main(["render-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 0
    assert main(["check-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 0
    capsys.readouterr()
    result = Delivery()
    check_template(note.read_text(encoding="utf-8"), saved, result)
    assert [f["code"] for f in result.findings] == ["interrogation_not_written"]  # the one step left


def test_the_fisher_points_at_no_lo_se_pass_in_one_paragraph_and_an_answered_one_does_not_join_them(
        aapl_world, tmp_path, capsys):
    """What the research guide asks of the points left unanswered, and why the answered ones stay apart."""
    saved = json.loads(aapl_world.copy_to(tmp_path / "run").read_text(encoding="utf-8"))
    points = [p for p in fill(TEMPLATE, saved).split("\n\n") if "[juicio: fisher." in p]
    assert len(points) == 15
    grouped = " ".join(p[p.index("Texto"):] for p in points)
    for name, paragraph, expected in (
            ("unanswered", grouped, []),
            ("answered", grouped.replace("p01=no_lo_se", "p01=si"), ["fisher_uncited"])):
        world = tmp_path / name
        run = aapl_world.copy_to(world)
        saved = json.loads(run.read_text(encoding="utf-8"))
        saved["judgements"]["restatements"] = []
        run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
        note = run.with_suffix(".md")
        note.write_text(fill(TEMPLATE, saved).replace("\n\n".join(points), paragraph), encoding="utf-8")
        assert main(["render-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 0
        capsys.readouterr()
        main(["check-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"})
        codes = {f["code"] for f in json.loads(capsys.readouterr().out)["findings"]}
        assert [c for c in sorted(codes) if c == "fisher_uncited"] == expected, name
        if not expected:
            assert not codes, codes


def test_an_unfilled_template_is_not_deliverable(aapl_world):
    result = Delivery()
    check_template(TEMPLATE, aapl_world.run, result)
    assert "template_placeholder" in [f["code"] for f in result.findings]
    assert MARKER.search(TEMPLATE)


def test_the_guides_say_what_rule_7_and_the_anchors_need():
    flat = " ".join(RESEARCH.split())
    assert "registrable domain" in flat and "without a stated date" in flat and "D never alone" in flat
    assert "`snapshot_excluded`" in flat and "AI-generated summaries" in flat
    assert "`virtud.*`" in flat and "`no_lo_se`" in flat
    assert "<!--valor:...-->" in WRITING and "`anchor_not_in_note`" in WRITING


HEADINGS = ["### Las partes y lo que paga el precio", "### Último periodo",
            "### Dirección y asignación de capital", "### Dirección y propiedad",
            "### Voz del cliente y del empleado", "### Los quince puntos de Fisher"]


def test_the_template_keeps_its_subsections():
    assert [line for line in TEMPLATE.split("\n") if line.startswith("### ")] == HEADINGS
    assert "voz.clientes=" in TEMPLATE and "voz.empleados" in TEMPLATE and "muestra=N" in TEMPLATE


def test_the_research_guide_keeps_every_mandatory_point():
    flat = " ".join(RESEARCH.split())
    for point in (
        "US filers", "DEF 14A", "Form 4", "officially appointed mechanism", "article 19",
        "track record", "what they said against what they did", "podcasts", "other boards",
        "side ventures", "long-term vision and commitment", "skin in the game and pay",
        "owner type", "which generation", "succession", "dual-class", "related-party",
        "the Stoic virtues", "wisdom", "justice", "courage", "temperance",
        "red flags, searched explicitly", "sanctions", "fraud", "litigation", "abrupt departures",
        "only from a stored transcript", "context, not evidence",
        "| D | voice of customers and employees", "opinion, never fact, never alone",
        "| excluded |", "«según la empresa»", "«evidencia débil»", "«fuente antigua»",
        "Never quote from memory", "never paraphrase a quotation",
        "never in a table, never as an engine reference", "[externa, no verificada: <URL>]",
        "`promesa`", "`propiedad`", "`direccion.historial`", "`virtud.*`",
        "fake or brigaded", "`opinion_as_fact`", "`voice_sample`", "may list the sources that were looked at",
        "`valor snapshot",
    ):
        assert point in flat, point


def test_the_writing_guide_keeps_its_rules():
    flat = " ".join(WRITING.split())
    for point in (
        "A trend without a number", "No checker enforces this", "Tables are the engine's",
        "five words at least", "three words each at least", "negations included",
        "«hay 2000 en total» would pass", "A name with digits is refused as a number",
        "A URL is never bare", "(`bare_url`)", "An ordered list is numbered", "`latest_note`",
        "not HTML entities", "verdict_in_note", "No recommendation, no price target",
        "at most two pages", "never the font", "Sin precio objetivo ni veredicto: la decisión es tuya",
    ):
        assert point in flat, point


def codes_of(text: str, world, tmp_path, capsys) -> list[str]:
    """The codes check-note gives a filled note with ``text`` added in section 9."""
    run = world.copy_to(tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["restatements"] = []
    run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    note = run.with_suffix(".md")
    filled = fill(TEMPLATE, saved).replace("## 10. Lo que no sé", f"{text}\n\n## 10. Lo que no sé")
    note.write_text(filled, encoding="utf-8")
    assert main(["render-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 0
    capsys.readouterr()
    main(["check-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"})
    answer = json.loads(capsys.readouterr().out)
    return sorted({f["code"] for f in answer["findings"]})


def test_the_examples_of_the_writing_guide_are_what_check_note_does(aapl_world, tmp_path, capsys):
    """Point 1 and 3 of «What check-note cannot see»: what passes, and what is refused."""
    for i, (sentence, expected) in enumerate([
        ("Hay 2000 en total.", []), ("Q4 y FY23 en el 10-K, Item 1A.", []),
        ("1) uno\n2) dos", []),
        ("Tiene 2000 empleados.", ["uncited_number"]), ("El ROCE45 es alto.", ["uncited_number"]),
        ("Es un top-10 del sector.", ["uncited_number"]),
    ]):
        assert codes_of(sentence, aapl_world, tmp_path / str(i), capsys) == expected, sentence


def summary_of_the_template() -> str:
    return next(s for s in sections(TEMPLATE) if s.title == SECTIONS_V2[0]).body(TEMPLATE)


def test_the_summary_of_the_template_follows_the_order_of_the_spec():
    body = summary_of_the_template()
    wanted = ["<<Dos o tres frases", "{{valor-table:summary_figures}}", "Clasificación de Lynch:",
              "Dos lecturas. A favor:", "Último periodo:", "Lo que no sé, lo más importante:", NO_VERDICT]
    at = [body.index(part) for part in wanted]
    assert at == sorted(at)
    assert body.lstrip().startswith("<<Dos o tres frases")  # the business first
    assert body.rstrip().endswith(f"{NO_VERDICT}.")


def test_the_summary_has_no_price_hole_because_the_table_prints_the_short_price_line():
    body = summary_of_the_template()
    assert "market.price" not in body and "cotización" not in body.lower()


def test_dos_lecturas_has_a_favourable_half_to_write_now_and_a_contrary_half_for_after_the_interrogation():
    paragraph = next(p for p in summary_of_the_template().split("\n\n") if p.startswith("Dos lecturas."))
    favourable, contrary = paragraph.split(" En contra: ")
    assert favourable.startswith("Dos lecturas. A favor: <<") and AFTER not in favourable
    assert contrary.startswith(AFTER) and "dato que la resolvería" in contrary
    assert "Tesis contrarias" not in TEMPLATE
    assert TEMPLATE.count(AFTER) == 4  # the overrides, the contrary half, section 10 and the marker of 11


def test_at_step_seven_the_favourable_half_is_written_and_the_contrary_half_still_waits(aapl_world):
    text = fill(TEMPLATE, aapl_world.run, step=7)
    assert "Dos lecturas. A favor: Texto. En contra: <<tras el interrogatorio:" in text


def test_the_writing_guide_describes_the_summary_of_version_two():
    flat = " ".join(WRITING.split())
    for point in ("two or three sentences on what the company is", "(8 rows)", "short price line",
                  "«Dos lecturas» is a reading, not a verdict", "written before the audit copies are made",
                  "one sentence for each auditor", "the fact that would settle it",
                  "Never cite a fallback figure without the qualifier of its label",
                  "Say plainly which key figures are «—»", "they are in the annex"):
        assert point in flat, point
    assert "one line per auditor's contrary thesis" not in flat  # replaced by «Dos lecturas»


def test_the_workflow_says_when_each_half_of_the_two_readings_is_written():
    assert "The favourable reading of «Dos lecturas» is not one of them: it is written now" in SKILL_MD
    assert "the contrary lines of «Dos lecturas» in the summary" in SKILL_MD
    assert "theses in the summary" not in SKILL_MD
    assert "«Anexo técnico», holds engine tables only and you write nothing in it" in SKILL_MD
    assert "`template_version_unknown`" in SKILL_MD
    assert "If the report does not state it, record nothing" in SKILL_MD
    assert "the single basis overstates the cash" in SKILL_MD
    assert ("The copy carries the paragraph «Dos lecturas» with its favourable reading already written"
            in INTERROGATION)
    assert "finish the paragraph «Dos lecturas»" in INTERROGATION


def test_the_workflow_and_the_guides_say_whole_sentences_that_a_reversal_would_break():
    assert ("If it answers `template_version_unknown`, the run file was written by an engine of another "
            "version: stop and tell Josemi, even if the message suggests running `valor report-tables` "
            "again.") in SKILL_MD
    assert ("The note has thirteen sections: the last, «Anexo técnico», holds engine tables only and you "
            "write nothing in it.") in SKILL_MD
    assert ("it is written now, so that the audit copies carry it and the auditors question it like the "
            "rest.") in SKILL_MD
    assert ("and its contrary lines still open: the auditors question the favourable reading like any "
            "other sentence.") in INTERROGATION
    assert ("after its favourable reading, which you do not touch now, one sentence for each auditor with "
            "its contrary thesis in your words and the fact that would settle it") in INTERROGATION
    flat = " ".join(WRITING.split())
    assert "After the interrogation it gains one sentence for each auditor:" in flat
    assert ("`valor check-delivery` reads it with the same list of verdict phrases as the rest of the "
            "note.") in flat
    assert ("shows a named fallback («FCF normalizado con todo el capex», «FCF simple», «sobre intereses "
            "pagados») in the place of the one asked for") in flat
    assert "one line for each auditor" not in flat + INTERROGATION + SKILL_MD


def test_the_gaps_of_dos_lecturas_ask_for_a_text_without_a_final_stop_so_the_paragraph_has_no_double_stop():
    paragraph = next(p for p in summary_of_the_template().split("\n\n") if p.startswith("Dos lecturas."))
    assert "para que los auditores la interroguen; sin punto final>>. En contra:" in paragraph
    assert ("una frase por auditor, con su tesis contraria y el dato que la resolvería; sin punto "
            "final>>.") in paragraph

