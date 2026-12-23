"""How the page dresses the note: every word and figure stays, only its look changes."""

import html as htmllib
import re

import pytest
from test_pdfreport import RUN, block, note, prose

from valor import pdfreport
from valor.notecheck import printed_numbers
from valor.pdfcheck import check_pdf
from valor.pdfreport import build_html, joined, needs_landscape, pieces, render_pdf, table_html
from valor.printlook import dress, dress_summary, flow_html, tiles
from valor.printrefs import Label
from valor.report import Notes, table

LABELS = {"web-2900514316a8": Label('Uno & "dos"', "https://example.com/a", False)}


def words(rendered):
    return " ".join(htmllib.unescape(re.sub(r"<[^>]*>", "", rendered)).split())


def test_the_mark_beside_a_figure_is_small_and_the_figure_is_the_same():
    made = dress("<p>El precio es 0,73x QP½EJ y 12,0 M EUR ✓.</p>", {})
    assert words(made) == "El precio es 0,73x QP½EJ y 12,0 M EUR ✓."
    assert re.findall(r'class="mk">([^<]*)<', made) == ["QP½EJ", "✓"]


def test_a_quoted_row_of_a_table_is_set_apart_and_a_sentence_is_not():
    made = dress("<p>«EBITDA 1 2 3 4 5» y «subió 3 veces»</p>", {})
    assert made.count('class="figs"') == 1 and words(made) == "«EBITDA 1 2 3 4 5» y «subió 3 veces»"


def test_a_citation_is_a_link_with_its_name_escaped_and_never_a_link_inside_a_link():
    text = "[cita: web-2900514316a8, Título]"
    made = dress(f"<p>{text}</p>", LABELS)
    assert '<a class="cite" href="https://example.com/a">[Uno &amp; "dos", Título]</a>' in made
    assert dress(f'<a href="x">{text}</a>', LABELS).count("<a ") == 1


def test_the_command_that_fills_a_gap_is_not_the_readers():
    assert words(dress("<li>falta (<code>valor share-count</code>)</li>", {})) == "falta"


def test_a_tile_keeps_the_label_the_value_and_the_notes():
    footnotes = Notes()
    value = f"— [{footnotes.ref('no se sabe')}]"
    block_ = table("summary_figures", "Cifras clave", ["Métrica", "Valor"],
                   [["PER", value], ["ROE", "5,0 % ✓"]], footnotes)
    made = table_html("summary_figures", block_)
    assert made.count('class="tile"') == 2 and 'class="v none"' in made
    assert all(w in words(made) for w in ("Cifras clave", "PER", "5,0 % ✓", "no se sabe"))


def test_a_table_of_another_shape_is_no_tile_and_is_printed_as_a_table():
    assert tiles("<p>x</p>", ("", "")) is None
    assert "<table" in table_html("summary_figures", block("summary_figures", 2))


def parts(name, *sizes):
    return "\n\n".join(block(f"{name}_{i}", n, notes=1, caption=f"Lista — parte {i} de {len(sizes)}")
                       for i, n in enumerate(sizes, 1))


def test_the_parts_of_a_long_list_are_one_table_with_every_row_and_every_marker():
    made = build_html(note(parts("unknowns", 3, 4)), RUN)
    report = made[made.index("<main>"):]
    assert report.count("<table") == 1 and report.count("<tr>") == 1 + 7
    assert "parte 1 de 2" not in report
    for i in (1, 2):
        assert report.index(f"⟦T:unknowns_{i}:start⟧") < report.index(f"⟦T:unknowns_{i}:end⟧")


def test_text_between_two_parts_keeps_them_apart():
    text = block("unknowns_1", 2) + "\n\nTexto.\n\n" + block("unknowns_2", 2)
    assert [p.kind for p in joined(pieces(text))] == ["flow", "prose", "flow"]


def test_a_note_that_closes_every_part_is_printed_once_and_the_others_with_their_rows():
    part = ("<p>L</p><table><thead><tr><th>A</th></tr></thead><tbody><tr><td>{}</td></tr></tbody></table>"
            "<ul><li>[1] nota {}</li><li>de todas</li></ul>")
    made = flow_html("unknowns", [part.format(i, i) for i in "xy"], [("", "")] * 2)
    assert made.count("de todas") == 1 and made.index("nota x") < made.index("<td>y")


def test_a_list_that_is_not_one_is_printed_part_by_part(monkeypatch):
    monkeypatch.setattr(pdfreport, "flow_html", lambda *a: None)
    made = build_html(note(parts("unknowns", 3, 4)), RUN)
    assert made[made.index("<main>"):].count("<table") == 2


def result_of(text, run=RUN):
    check = {"format": pdfreport_format(), "ok": True, "note_sha256": pdfreport.note_hash(text),
             "run_sha256": "a" * 64, "printed_numbers": printed_numbers(text), "findings": []}
    return check_pdf(render_pdf(text, run), check, run, "a" * 64)


def pdfreport_format():
    from valor.notecheck import CHECK_FORMAT
    return CHECK_FORMAT


def test_a_long_list_runs_on_to_the_next_page_and_any_other_table_may_not():
    text = note(prose(8), parts("unknowns", 35, 35))
    result = result_of(text)
    assert [f.code for f in result.findings] == []
    first, last = result.tables["unknowns_1"], result.tables["unknowns_2"]
    assert first[0] < last[1] and first[0] == 2  # it starts right under the text, not on a page of its own


def test_seven_years_go_upright_and_ten_wide_ones_lie_down():
    seven = "\n".join(["| Línea | " + " | ".join(map(str, range(2019, 2026))) + " |", "|---" * 8 + "|",
                       "| Ingresos | " + " | ".join(["136,3 ✓R"] * 7) + " |"])
    assert not needs_landscape(seven) and needs_landscape(block("w", 3, columns=10))
    assert not needs_landscape("") and not needs_landscape(block("n", 3, columns=3))


def test_the_summary_opens_with_a_masthead_and_sets_the_two_readings_side_by_side():
    made = dress_summary("<h1>Acme</h1><h2>Resumen</h2>\n<p>Vende cosas.</p>"
                         "<p>Dos lecturas. A favor: barata. En contra: cíclica.</p>"
                         "<p>Último periodo: bien.</p>",
                         "{h1}<div>Sociedad</div>")
    assert '<div class="masthead"><h1>Acme</h1><div>Sociedad</div></div>' in made and 'class="lede"' in made
    assert words(made[made.index('<div class="two">'):]).startswith("A favor: barata.")
    assert "En contra: cíclica." in words(made) and '<b class="runin">Último periodo:</b>' in made


def test_a_summary_without_the_words_of_the_template_is_left_as_it_is():
    assert dress_summary("<p>Dos lecturas, sin más.</p>", "{h1}") == "<p>Dos lecturas, sin más.</p>"


def test_the_numbers_of_the_charts_and_the_masthead_are_the_engines_and_no_others():
    row = "| Ingresos | " + " | ".join(f"{n},5 ✓" for n in range(71, 78)) + " |"
    lines = ["<!-- valor-table:accounts_is -->", "Cuenta (millones de EUR)", "",
             "| Línea | " + " | ".join(map(str, range(2019, 2026))) + " |", "|---" * 8 + "|", row,
             "<!-- /valor-table:accounts_is -->"]
    made = "\n".join(lines)
    run = {**RUN, "tables": {"accounts_is": made}}
    text = note("### Cuentas\n\n" + made)
    assert 'class="charts"' in build_html(text, run)
    assert [f.code for f in result_of(text, run).findings] == []
    without = {**RUN, "tables": {}}  # the same page judged by a run that draws no chart
    check = {"format": pdfreport_format(), "ok": True, "note_sha256": pdfreport.note_hash(text),
             "run_sha256": "a" * 64, "printed_numbers": printed_numbers(text), "findings": []}
    found = check_pdf(render_pdf(text, run), check, without, "a" * 64).findings
    assert {f.code for f in found} == {"pdf_number_unowned"}


def charted(*extra):
    row = "| Ingresos | " + " | ".join(f"{n},5 ✓" for n in range(71, 78)) + " |"
    made = "\n".join(["<!-- valor-table:accounts_is -->", "Cuenta (millones de EUR)", "",
                      "| Línea | " + " | ".join(map(str, range(2019, 2026))) + " |", "|---" * 8 + "|", row,
                      "<!-- /valor-table:accounts_is -->"])
    return made, {**RUN, "tables": {"accounts_is": made}}


def unowned(text, run, counted):
    check = {"format": pdfreport_format(), "ok": True, "note_sha256": pdfreport.note_hash(text),
             "run_sha256": "a" * 64, "printed_numbers": counted, "findings": []}
    return [f.message.split("'")[1] for f in check_pdf(render_pdf(text, run), check, run, "a" * 64).findings
            if f.code == "pdf_number_unowned"]


def test_a_figure_of_a_chart_is_the_engines_only_as_often_as_the_chart_prints_it():
    made, run = charted()
    whole, more = note("### Cuentas\n\n" + made), note("### Cuentas\n\n" + made, "Y otra vez 71,5.")
    counted = printed_numbers(whole)
    assert unowned(whole, run, counted) == [] and unowned(more, run, counted) == ["71,5"]


def test_the_figures_of_a_chart_that_is_not_drawn_are_not_allowed():
    _, run = charted()
    text = note("Sin la tabla no hay gráfico, y 71,5 no es de nadie.")
    assert unowned(text, run, {}) == ["71,5"]


def test_the_figures_of_a_chart_are_not_allowed_for_a_table_of_the_summary():
    made, run = charted()
    counted = printed_numbers(note("### Cuentas\n\n" + made))
    text = note("Las ventas fueron 71,5.").replace("## Informe", made + "\n\n## Informe", 1)
    assert 'class="charts"' not in build_html(text, run)
    assert unowned(text, run, counted) == ["71,5"]


@pytest.mark.parametrize("company", [
    "Compagnie-des-Machines-Longues-1893-et-de-la-Finance-Internationale-de-Paris-et-de-la-Region-1902-"
    "Societe-Anonyme", "Compagnie Industrielle et Financière des Établissements Réunis de Haute-Normandie "
    "et de Saint-Germain-Beaupré de 1902 S.A."])
def test_a_long_company_name_may_break_anywhere_under_the_title(company):
    text, run = note("Texto."), {**RUN, "company": company}
    assert unowned(text, run, printed_numbers(text)) == []


def test_a_favourable_reading_that_says_against_is_left_as_one_paragraph():
    for text in ("<p>Dos lecturas. A favor: juega En contra, el ciclo. En contra: cara.</p>",
                 "<p>Dos lecturas. A favor: barata.</p><p>Nada. En contra: cara.</p>"):
        made = dress_summary(text, "{h1}")
        assert 'class="two"' not in made and words(made) == words(text)


def test_a_judgement_inside_a_sentence_stays_in_its_line():
    text = "<p>El plan [juicio: fisher.p02=no_lo_se], ni gasto [juicio: fisher.p03=no_lo_se].</p>"
    made = dress(text, LABELS)
    assert words(made) == "El plan (Respuesta: no lo sé), ni gasto (Respuesta: no lo sé)."
    assert made.count('class="aside"') == 2 and 'class="jud"' not in made


def test_the_mark_of_an_absent_item_is_small_too():
    assert re.findall(r'class="mk">([^<]*)<', dress("<td>no hay P½J</td>", {})) == ["P½J"]


def interrogation(*notes):
    head = "| N.º | Pregunta | Tipo | Auditor | Resultado | Juez |\n|---|---|---|---|---|---|\n"
    rows = "".join(f"| {n} | ¿Pregunta {n}? | dato | A | sostenida | respaldada |\n" for n in (1, 2))
    return ("<!-- valor-table:interrogation -->\n**Interrogatorio**\n\n" + head + rows + "\n"
            + "".join(f"- {n}\n" for n in notes) + "<!-- /valor-table:interrogation -->")


def test_the_interrogation_prints_each_question_with_its_own_notes_and_the_theses_first():
    made = build_html(note(interrogation("Pregunta 2: prueba dos", "Tesis de A: cara", "Juez: x",
                                                      "Pregunta 1, corregida: prueba uno")), RUN)
    report = words(made[made.index("<main>"):])
    order = ["Tesis de A: cara", "Juez: x", "¿Pregunta 1?", "Corregida: prueba uno", "¿Pregunta 2?",
             "Prueba dos"]
    assert [report.index(w) for w in order] == sorted(report.index(w) for w in order)
    assert made.count('class="q"') == 2 and "<table" not in made[made.index("<main>"):]


def test_a_note_about_a_question_of_no_row_is_kept():
    made = build_html(note(interrogation("Pregunta 9: suelta")), RUN)
    assert "Pregunta 9: suelta" in words(made[made.index("<main>"):])


def test_the_name_of_a_source_is_counted_as_the_page_prints_it():
    from test_notecheck import run as engine_run

    from valor.notecheck import check_note
    ident = "web-2900514316a8"
    run = {**RUN, "snapshots": [{"id": ident, "url": "https://example.com/a", "kind": "html"}],
           "source_names": {ident: "Informe 2031"}}
    text = note(f"Lo dice el informe [cita: {ident}, p. 7].")
    counted = check_note(text, {**engine_run(), **run}).printed
    assert counted["2031"] == 1 and counted["7"] == 1 and not any("2900514316" in n for n in counted)
    check = {"format": pdfreport_format(), "ok": True, "note_sha256": pdfreport.note_hash(text),
             "run_sha256": "a" * 64, "printed_numbers": counted, "findings": []}
    assert check_pdf(render_pdf(text, run), check, run, "a" * 64).findings == []
