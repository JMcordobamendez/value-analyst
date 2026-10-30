### Task 11: `valor check-note`: cada número de la nota tiene dueño

Es la barrera que la spec pone entre la redacción y el informe: «cada número de la nota es del motor, está citado, está marcado como externo o no necesita fuente; todo lo demás falla». Esta tarea cubre las reglas 1, 2, 4, 5 y 6 de la spec y el fichero `check.json`; la regla 3 (citas literales) es la tarea 13 y entra en el mismo `check_note` antes de las externas. Lee la nota y el fichero de corrida y nada más: ni almacén, ni red, ni documentos.

Decisiones fuera de la spec:

1. **Orden de la pasada.** Primero se reclama lo que el motor escribió (tablas y anclas) y se **borra con espacios** del texto, de modo que las posiciones y las líneas no se mueven; luego los marcadores externos; luego se quitan los comentarios HTML y las URL; lo que queda se separa en números y cada uno es permitido por patrón, año, cubierto por un marcador externo o un fallo `uncited_number` con su línea. Una cifra del motor tecleada a mano **falla aunque sea correcta**: la spec exige que se escriba como referencia.
2. **Ancla y cifra.** El texto de una ancla vale si es idéntico al del motor o si, leído, tiene la forma del motor (prefijo `Caja neta` solo si el neto es negativo, la unidad exacta, la marca exacta) y su número coincide con el valor del motor **a la precisión de los decimales escritos** (±medio dígito). Las cifras con `<0,1` se comparan con su cota. Si no coincide, el mensaje dice cuál de los dos fallos de la spec es: `anchor_wrong_year` (es el valor de esa línea en otro año), `anchor_wrong_line` (es el valor de otra línea con la misma unidad en ese año) o `anchor_value` (ninguno: un dígito cambiado).
3. **Un año es un entero de cuatro cifras, entre 1990 y 2100, sin separador, signo, decimales ni unidad.** `2050` es un año; `2.050 M€` y `1.998` son importes y necesitan fuente. El punto antes de exactamente tres cifras es separador de miles, la coma es el decimal, y un punto tras otras cifras (`12.5`) es un decimal inglés.
4. **Los números de la plantilla son una lista corta y explícita** en `tokens.TEMPLATE_NUMBERS` (`de 7 criterios`, `7 pruebas`, `5 fuentes`, `15 puntos de Fisher` y el `10 años` de un encabezado), más la numeración de listas y encabezados y las marcas de pie `[n]` cuando la nota tiene esa línea de pie. **Cada patrón libera el número que nombra y nada más de su frase ni de su línea:** «subió 15 puntos» o «un 7 %» no son la plantilla, y un encabezado que acaba en «10 años» no libera las otras cifras de su línea. Añadir un patrón es una decisión del que toca la plantilla, no una sorpresa del que redacta.
5. **Un marcador `[externa, no verificada: <URL>]` cubre la frase en la que termina**, desde el final de la frase anterior de la misma línea (`.`, `!` o `?` seguidos de espacio) o el principio de la línea. Exige una URL; la spec pide además un tier 3-4 y eso no se comprueba aquí (el tier lo da `snapshot`, tarea 12). Un marcador abierto y no cerrado en su línea, o mal escrito, es `external_malformed` (no cubre nada). La URL que **ninguna instantánea de la corrida guarda** no falla, pero `check.json` la lista en `external_unregistered`: el nivel y la fuente los juzga la skill, y esto es lo que necesita ver.
6. **Una tabla del motor ausente en la nota no es un fallo, salvo las obligatorias**: `tables.missing` lista las que faltan, y una nota puede ser corta. Las que la corrida marca como `required` (Task 9: `summary_figures` y, si hay, `overrides`) sí tienen que estar: sin ellas el informe saldría sin las cifras clave o sin la lista de juicios con que se leyeron, y `check-note` da `table_required`. Una tabla presente pero alterada es `table_changed`, no además `table_required`.
7. **El resultado se guarda siempre** junto a la corrida, `<nota>.check.json`, también cuando falla (con `ok: false` y los hallazgos), con el hash SHA-256 de la nota con saltos LF. El PDF (tarea 14) se niega a salir sin un `check.json` con `ok: true` y el mismo hash. El código de salida es 1 si hay hallazgos, y el error JSON `note_check_failed` los trae todos.
8. **Referencias sin renderizar** (`{{valor:…}}`, `{{valor-table:…}}`) y anclas mal formadas (abiertas sin cerrar, partidas en dos líneas) son hallazgos, no se ignoran.
9. **Un número pegado a letras sigue siendo un número** (`12B`, `30bps`, `250MM`, `$12K`): los nombres con cifras se distinguen por lo que los precede (`Q3`, `COVID-19`), por la forma que cierran (`10-K`, `20-F`) o por un patrón que los nombra (`Item 1A`, `1.º`). Sin esto, una cifra con sufijo se colaba como si fuera una etiqueta.
10. **Una imagen (`![](…)`) y una entidad numérica (`&#x34;`) son hallazgos** (`image_not_allowed`, `entity_not_allowed`) fuera de los comentarios: una cifra pintada en una imagen o escrita con entidades no la leería nadie. `render-pdf` tampoco las interpreta (Task 14).
11. **El resultado lleva el hash de la corrida** (`run_sha256`): la comprobación vale para esa corrida y no para otra con el mismo nombre (Task 14, Task 15).

**Files:**
- Create: `src/valor/tokens.py`, `src/valor/notecheck.py`, `tests/test_tokens.py`, `tests/test_notecheck.py`, `tests/test_check_cli.py`
- Modify: `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `notes.ANCHOR`, `notes.line_of`; `references.CURRENT`; `runfile.load_run`, `write_json`, `check_path`; `cli._read_text`.
- Produces: `valor.tokens`: `Token(start, end, text, value, places, grouped, unit)` con `is_year`, `parse_number(body)`, `numeric_tokens(text)`, `allowed_spans(text)`, `TEMPLATE_NUMBERS`. `valor.notecheck`: `CHECK_FORMAT = "valor-check/1"`, `note_hash(text) -> str`, `Finding(rule, code, line, token, message)`, `CheckResult` (`note_sha256`, `run_sha256`, `findings`, `counts`, `tables_matched`, `tables_missing`, `unregistered_urls`, `ok`, `as_dict()`), `check_anchor(...)` y `check_note(text, run) -> CheckResult`. Códigos de hallazgo: `unrendered_reference`, `table_unterminated`, `table_unknown`, `table_changed`, `anchor_unknown`, `anchor_shape`, `anchor_wrong_year`, `anchor_wrong_line`, `anchor_value`, `anchor_malformed`, `external_without_url`, `external_malformed`, `table_required`, `image_not_allowed`, `entity_not_allowed`, `uncited_number` (los de la regla 3 los añade la Task 13). En `cli`: el comando `check-note <note> <run>` (`on_files=True`) y el error JSON `note_check_failed`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_tokens.py`:

```python
"""The numbers of a text as a Spanish note writes them, and the few that need no source."""

from decimal import Decimal

import pytest

from valor.tokens import allowed_spans, numeric_tokens, parse_number

D = Decimal


def values(text):
    return [t.value for t in numeric_tokens(text)]


@pytest.mark.parametrize("body, value, places, grouped", [
    ("12", D(12), 0, False),
    ("12,5", D("12.5"), 1, False),
    ("12.5", D("12.5"), 1, False),            # an English decimal: a dot after other than 3 digits
    ("1.998", D(1998), 0, True),              # a dot before exactly three digits is a thousands mark
    ("1.234.567,80", D("1234567.80"), 2, True),
])
def test_a_number_is_read_the_spanish_way(body, value, places, grouped):
    assert parse_number(body) == (value, places, grouped)


def test_a_sign_a_unit_and_the_digits_after_the_comma_are_kept():
    (token,) = numeric_tokens("cayó un -12,5 % en el año")
    assert (token.value, token.places, token.unit, token.is_year) == (D("-12.5"), 1, "%", False)
    assert [t.unit for t in numeric_tokens("5x, 10 M€ y 3 veces")] == ["x", "M€", "veces"]


@pytest.mark.parametrize("text, year", [
    ("en 2050", True), ("en 2023", True), ("en 1990", True), ("en 2100", True),
    ("en 1989", False), ("en 2101", False), ("en FY2023", True),
    ("2.050 M€", False),                      # an amount: a separator and a unit
    ("1.998", False),                         # an amount with a thousands mark
    ("2050 M€", False), ("2023,5", False), ("-2023", False),
    ("2000\u00a0M€", False), ("2000\u202fM€", False), ("2000\u00a0%", False),  # a no-break space is a space
    ("2000 m€", False), ("2000 MM USD", False), ("2000 mn", False),
])
def test_only_a_bare_four_digit_integer_between_1990_and_2100_is_a_year(text, year):
    (token,) = numeric_tokens(text)
    assert token.is_year is year


@pytest.mark.parametrize("text", ["el 10-K de 2023", "una 20-F", "el 10-Q", "el trimestre Q3", "COVID-19",
                                  "http://x.org/a1b2", "H2O y H-1B y S-1", "el FY23", "### overrides_1",
                                  "### latest_ltm_2", "el COVID-19 en Q3"])
def test_names_that_contain_digits_are_not_numbers(text):
    assert [t.text for t in numeric_tokens(text) if t.text != "2023"] == []


@pytest.mark.parametrize("text, found", [
    ("una deuda de 12B USD", ["12"]), ("subió 30bps", ["30"]), ("unos 15pp", ["15"]),
    ("250MM de ventas", ["250"]), ("$12K", ["12"]), ("la red 5G", ["5"]), ("a 30-day", ["30"]),
    ("12B y 7M", ["12", "7"]),
    # the same thing from the other side: what is before the figure does not hide it
    ("_394.328 M€_ de ventas", ["394.328"]), ("__12 %__", ["12"]), ("Deuda USD394 millones", ["394"]),
    ("ROCE42,7 %", ["42,7"]), ("margen-45 %", ["-45"]), ("ROCE-45%", ["-45"]), ("top-10 %", ["-10"]),
    ("394-MM", ["394"]), ("12-M", ["12"]), ("SP500", ["500"]),
])
def test_digits_touching_letters_are_still_a_number(text, found):
    assert [t.text for t in numeric_tokens(text)] == found


def free_numbers(text):
    """The numeric tokens of ``text`` that no pattern frees."""
    spans = allowed_spans(text)
    return [t.text for t in numeric_tokens(text)
            if not any(a <= t.start and t.end <= b for a, b, _ in spans)]


def test_dates_pages_and_the_numbers_of_the_template_need_no_source():
    text = ("Cierre el 2023-09-30 y el 22 de octubre de 2026 (30/09/2023), p. 45 y págs. 3-4.\n"
            "## 2. Foso\nEl negocio cumple 3 de 7 pruebas; mira 5 fuentes y 15 puntos de Fisher.\n"
            "## Cifras de 10 años\n1. Primero\nSegún la fuente [3].\n[3] Memoria anual\n")
    # left over: the year of the long date (a year needs no source on its own) and the engine's count
    # of "cumple 3 de 7", which must be a reference
    assert free_numbers(text) == ["2026", "3"]
    assert {kind for _, _, kind in allowed_spans(text)} == {"date", "page", "template"}


def test_a_number_outside_those_patterns_is_not_allowed():
    assert free_numbers("Compraron 120 acciones el 3 de marzo.") == ["120"]


def test_a_place_or_an_order_is_not_an_amount_but_only_up_to_two_digits():
    text = "Ver la clase 1A, el Item 1A y la Nota 12; el 1.º trimestre y el 3.er año; la sección 450."
    assert free_numbers(text) == ["450"]
    assert {kind for _, _, kind in allowed_spans(text)} == {"label"}


@pytest.mark.parametrize("text, left", [
    ("## Ingresos de 394.328 M€ y ROCE 45 % en 10 años", ["394.328", "45"]),  # only the 10 is freed
    ("El ROCE medio es de 7 %.", ["7"]),
    ("La deuda es de 7 M€.", ["7"]),
    ("El margen subió 15 puntos.", ["15"]),
    ("Mira 5 empresas y 7 criterios nuevos de Graham.", ["5"]),
    ("Ingresos [4500] M€ y [99].", ["4500", "99"]),  # no footnote has those numbers
    ("La parte 40 % del negocio.", ["40"]),  # a label or a page frees no amount: a unit follows it
    ("En la nota 12 M€ de deuda.", ["12"]), ("Sección 87 %.", ["87"]), ("Apartado 3 mil millones.", ["3"]),
    ("En la página 394328 millones.", ["394328"]), ("Mira p. 394328 y págs. 12345.", ["394328", "12345"]),
    ("El ROCE fue [42].", ["42"]),
    ("450. El resto.", ["450"]),
])
def test_a_pattern_of_the_template_frees_its_number_and_no_more(text, left):
    assert free_numbers(text) == left


def test_a_footnote_mark_is_free_only_when_the_note_has_that_footnote():
    assert free_numbers("Dato [2].\n\n[2] Informe anual, p. 10\n") == []
    assert free_numbers("Dato [2].\n\n- [2] Informe anual\n") == []
    assert free_numbers("Dato [2] y [3].\n\n[2] Informe anual\n") == ["3"]
```

Fichero `tests/test_notecheck.py`:

```python
"""``check-note``: what the engine gave, what is sourced, what needs no source, and the rest."""

import copy

import pytest
from test_references import stubs

from valor.notecheck import CHECK_FORMAT, check_note, note_hash, printed_numbers
from valor.notes import render_note
from valor.references import build_references

TABLE = ("<!-- valor-table:summary_figures -->\n**Cifras**\n\n| Ventas | 120,0 |\n| EBIT | 30,0 |\n"
         "<!-- /valor-table:summary_figures -->")


def run():
    refs = build_references(*stubs())
    ebit = copy.deepcopy(refs["line.revenue"])  # another line in the same unit: 25 and 30
    ebit["label"] = "EBIT"
    for year, value in (("2022", "25000000"), ("2023", "30000000")):
        ebit["values"][year] = {"value": value, "mark": "✓", "text": f"{int(value) // 10**6},0 M USD ✓",
                                "caveats": [], "reason": None}
    refs["line.ebit"] = ebit
    return {"references": dict(sorted(refs.items())), "tables": {"summary_figures": TABLE},
            "order": ["summary_figures"], "engine": "valor test", "as_of": "2026-10-22"}


def anchored(ref_id, year, text):
    where = f"{ref_id}@{year}" if year else ref_id
    return f"<!--valor:{where}-->{text}<!--/valor-->"


def codes(text):
    return [(f.code, f.line, f.token) for f in check_note(text, run()).findings]


def test_a_note_made_of_references_and_words_passes_and_says_what_it_counted():
    source = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}} y el PER "
              "{{valor:market.per}}.\n\n{{valor-table:summary_figures}}\n")
    text = render_note(source, run()).text
    result = check_note(text, run())
    assert result.ok and result.findings == []
    assert result.tables_matched == ["summary_figures"] and result.tables_missing == []
    assert result.counts["anchors"] == 2 and result.counts["tables"] == 1
    assert result.counts["years"] == 1 and result.counts["uncited"] == 0
    assert result.as_dict()["format"] == CHECK_FORMAT and result.as_dict()["ok"] is True
    assert result.note_sha256 == note_hash(text)


def test_an_invented_number_fails_with_its_line():
    assert codes("Hola.\n\nLa empresa gana 4,2 M USD al año.\n") == [("uncited_number", 3, "4,2")]


def test_an_engine_figure_typed_by_hand_fails_even_when_it_is_right():
    assert codes("Las ventas fueron 120,0 M USD en 2023.") == [("uncited_number", 1, "120,0")]


def test_the_right_number_of_another_year_is_named_as_such():
    text = "Ventas: " + anchored("line.revenue", "2023", "100,0 M USD ✓")  # 100,0 is 2022
    (found,) = check_note(text, run()).findings
    assert (found.rule, found.code) == (2, "anchor_wrong_year")
    assert "line.revenue in 2022" in found.message


def test_the_right_number_of_another_line_is_named_as_such():
    text = "EBIT: " + anchored("line.ebit", "2023", "120,0 M USD ✓")  # 120,0 is revenue 2023
    (found,) = check_note(text, run()).findings
    assert (found.rule, found.code) == (2, "anchor_wrong_line")
    assert "line.revenue" in found.message


def test_a_transposed_digit_is_a_wrong_value():
    text = "Ventas: " + anchored("line.revenue", "2023", "210,0 M USD ✓")
    (found,) = check_note(text, run()).findings
    assert found.code == "anchor_value" and "120,0 M USD ✓" in found.message


def test_the_digits_shown_may_be_fewer_but_must_round_to_the_engine():
    ok = "Ventas: " + anchored("line.revenue", "2023", "120 M USD ✓")
    off = "Ventas: " + anchored("line.revenue", "2023", "121 M USD ✓")
    assert check_note(ok, run()).ok
    assert [f.code for f in check_note(off, run()).findings] == ["anchor_value"]


@pytest.mark.parametrize("shown", ["120,0 M USD", "120,0 M EUR ✓", "120,0 ✓", "unas 120,0 M USD ✓"])
def test_the_unit_and_the_mark_of_the_engine_are_part_of_the_figure(shown):
    (found,) = check_note("V " + anchored("line.revenue", "2023", shown), run()).findings
    assert found.code == "anchor_shape"


def test_an_anchor_for_a_figure_the_run_does_not_have_fails():
    for ref, year in (("line.nothing", "2023"), ("line.revenue", "1999"), ("line.eps_diluted", "2023"),
                      ("market.per", "2023"), ("line.revenue", None)):
        found = check_note("x " + anchored(ref, year, "1,0"), run()).findings
        assert [f.code for f in found] == ["anchor_unknown"], (ref, year)


def test_a_figure_too_small_for_its_digits_is_checked_against_its_bound():
    refs = run()
    refs["references"]["avg.roce.last5"]["values"]["current"].update(value="0.0004", text="<0,1 % ✓")
    assert check_note("x " + anchored("avg.roce.last5", None, "<0,1 % ✓"), refs).ok
    refs["references"]["avg.roce.last5"]["values"]["current"].update(value="0.04", text="4,0 % ✓")
    assert not check_note("x " + anchored("avg.roce.last5", None, "<0,1 % ✓"), refs).ok


def test_net_cash_is_shown_without_sign_and_with_its_prefix():
    refs = run()
    cash = {"label": "Caja neta", "kind": "net_millions", "unit": "M USD", "scale": "1000000",
            "series": False, "values": {"current": {"value": "-12000000", "mark": "✓", "reason": None,
                                                     "text": "Caja neta 12,0 M USD ✓", "caveats": []}}}
    refs["references"]["market.net_cash"] = cash
    def check(shown):
        return [f.code for f in check_note("x " + anchored("market.net_cash", None, shown), refs).findings]

    assert check("Caja neta 12,0 M USD ✓") == []
    assert check("Caja neta 12,5 M USD ✓") == ["anchor_value"]
    assert check("12,0 M USD ✓") == ["anchor_shape"]


def test_an_anchor_that_is_not_closed_on_its_line_is_malformed():
    text = "a <!--valor:line.revenue@2023-->120,0 M USD ✓\n<!--/valor--> b"
    # its figure is then nobody's: it is reported as uncited too
    assert [f.code for f in check_note(text, run()).findings] == [
        "anchor_malformed", "uncited_number", "anchor_malformed"]


def test_a_reference_that_was_not_rendered_fails():
    assert codes("Ventas {{valor:line.revenue:2023}}.\nOtra {{valor-table:summary_figures}}") == [
        ("unrendered_reference", 1, "{{valor:line.revenue:2023}}"),
        ("unrendered_reference", 2, "{{valor-table:summary_figures}}")]


def test_a_table_pasted_with_one_changed_character_fails_on_its_line():
    changed = TABLE.replace("| Ventas | 120,0 |", "| Ventas | 120,5 |")
    (found,) = check_note("# Nota\n\n" + changed + "\n", run()).findings
    assert (found.rule, found.code, found.line) == (1, "table_changed", 6)
    assert "| Ventas | 120,0 |" in found.message and found.token == "| Ventas | 120,5 |"


def test_a_table_with_an_extra_or_a_missing_line_fails():
    more = TABLE.replace("| EBIT | 30,0 |\n", "| EBIT | 30,0 |\n| Otra | 1 |\n")
    fewer = TABLE.replace("| EBIT | 30,0 |\n", "")
    assert [f.code for f in check_note(more, run()).findings] == ["table_changed"]
    assert [f.code for f in check_note(fewer, run()).findings] == ["table_changed"]


def test_a_table_that_is_never_closed_fails_and_hides_nothing_after_it():
    text = "<!-- valor-table:summary_figures -->\n**Cifras**\n\nAdemás ganó 99,9 M USD."
    assert [f.code for f in check_note(text, run()).findings] == ["table_unterminated", "uncited_number"]


def test_a_table_opened_again_before_it_is_closed_fails_on_the_first_opening():
    text = "<!-- valor-table:summary_figures -->\nIntro\n" + TABLE
    assert [(f.code, f.line) for f in check_note(text, run()).findings] == [("table_unterminated", 1)]


def test_a_table_closed_but_never_opened_and_a_table_the_run_does_not_have_fail():
    assert [f.code for f in check_note("x\n<!-- /valor-table:summary_figures -->", run()).findings] \
        == ["table_unterminated"]
    other = "<!-- valor-table:nothing -->\n| 1 |\n<!-- /valor-table:nothing -->"
    assert [f.code for f in check_note(other, run()).findings] == ["table_unknown"]


def test_the_tables_of_the_run_that_the_note_does_not_have_are_listed_not_failed():
    result = check_note("Una nota corta.\n", run())
    assert result.ok and result.tables_missing == ["summary_figures"] and result.tables_matched == []


def test_a_table_the_run_requires_cannot_be_left_out_of_the_note():
    required = {**run(), "required": ["summary_figures"]}
    result = check_note("Una nota corta.\n", required)
    assert [(f.code, f.token) for f in result.findings] == [("table_required", "summary_figures")]
    assert check_note(TABLE + "\n", required).ok
    # a table that is there but altered is the changed-table finding, not also a missing one
    changed = TABLE.replace("120,0", "121,0")
    assert [f.code for f in check_note(changed, required).findings] == ["table_changed"]


def test_dates_pages_years_and_the_template_need_no_source():
    text = ("## 2. Foso\n\nEn 2023, el 22 de octubre de 2026 (2026-10-22), según el 10-K, p. 45.\n"
            "Cumple los 7 criterios del Graham y las 5 fuentes del foso.\n")
    result = check_note(text, run())
    assert result.ok and result.counts["years"] == 2


@pytest.mark.parametrize("text, token", [
    ("Una deuda de 12B USD.", "12"), ("Subió 30bps.", "30"), ("Subió 15pp.", "15"),
    ("Vendió por 250MM.", "250"), ("Pagó $12K.", "12"),
    ("## Ingresos de 394.328 M€ y ROCE 45 % en 10 años", "394.328"),
    ("El ROCE medio es de 7 %.", "7"), ("El margen subió 15 puntos.", "15"),
    ("Ingresos [4500] M€.", "4500"), ("El ROCE fue [42].", "42"),
])
def test_a_figure_cannot_get_past_the_check_by_touching_a_letter_or_borrowing_a_pattern(text, token):
    assert token in [t for _, _, t in codes(text)]


def test_a_picture_and_a_numeric_entity_are_findings_but_not_inside_a_comment():
    assert [c for c, _, _ in codes("![gráfico](http://127.0.0.1:8765/chart.png)\n")] == ["image_not_allowed"]
    assert [c for c, _, _ in codes("![gráfico][ref]\n\n[ref]: http://x.org/c.png\n")] == ["image_not_allowed"]
    found = codes("El ROCE medio fue &#x34;&#x32;,7 % y &#52;&#50;.\n")
    assert [c for c, _, _ in found] == ["entity_not_allowed"] * 4
    assert codes("<!-- ![x](y) &#52; -->\nUn [enlace](http://x.org) y AT&T.\n") == []


def test_2050_is_a_year_but_2_050_m_euros_is_an_amount():
    assert check_note("En 2050 veremos.", run()).ok
    assert codes("Deuda de 2.050 M€.") == [("uncited_number", 1, "2.050")]
    assert codes("Compró 1.998 acciones.") == [("uncited_number", 1, "1.998")]


def test_numbers_hidden_in_comments_and_urls_do_not_count_but_do_not_hide_others():
    text = "<!-- borrador 4,2 -->\nVer https://example.com/a/12345 y 7,7 M USD.\n"
    assert codes(text) == [("uncited_number", 2, "7,7")]


def test_a_comment_that_swallows_a_reference_is_a_finding():
    text = render_note("<!-- draft: {{valor:line.revenue:2023}}; ROCE del 87,3 % -->\n", run()).text
    assert [c for c, _, _ in codes(text)] == ["comment_nested"]
    # the PDF ends that comment at the anchor's first --> and prints the figures that follow it:
    # none of them is among the numbers the result says the PDF will print
    assert check_note(text, run()).printed == {}


def test_a_comment_that_swallows_a_table_is_a_finding():
    text = f"<!-- borrador\n\n{TABLE}\n\ncon un ROCE del 87,3 % -->\n"
    assert [c for c, _, _ in codes(text)] == ["comment_nested"]
    assert [c for c, _, _ in codes("<!-- a <!-- b -->\n")] == ["comment_nested"]
    assert codes("<!-- a -->\nTexto <!-- b -->\n") == []


def test_a_marker_inside_a_comment_covers_nothing():
    text = "Margen operativo 45 % <!-- [externa, no verificada: https://example.com/x] -->\n"
    assert codes(text) == [("uncited_number", 1, "45")]
    assert check_note(text, run()).counts["external_markers"] == 0


def test_the_result_counts_the_numbers_the_pdf_prints_and_not_those_of_tags_and_comments():
    source = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}} (p. 7).\n\n"
              "<!-- nota 99 -->\n\n{{valor-table:summary_figures}}\n")
    result = check_note(render_note(source, run()).text, run())
    assert result.ok
    # 2023 once: the anchor's @2023 is a tag; 120,0 twice (the anchor and the table), 99 not at all
    assert result.printed == {"120,0": 2, "2023": 1, "30,0": 1, "7": 1}
    assert result.as_dict()["printed_numbers"] == result.printed


def test_the_tags_of_a_table_are_not_printed_but_its_rows_are():
    block = "<!-- valor-table:fy_2023 -->\n**Cifras**\n\n| Ventas | 120,0 |\n<!-- /valor-table:fy_2023 -->"
    held = {**run(), "tables": {"fy_2023": block}, "order": ["fy_2023"]}
    assert check_note(block + "\n", held).printed == {"120,0": 1}


def test_printed_numbers_pairs_comments_as_the_printer_does_and_undoes_the_escapes():
    assert printed_numbers("a 1,5 <!-- 2,5 --> b 3\\.5\n") == {"1,5": 1, "3.5": 1}
    # from each <!-- to the first -->: what is left of this one is " 5 -->", and the 5 is printed
    assert printed_numbers("<!-- a <!-- 4 --> 5 -->") == {"5": 1}
    assert printed_numbers("margen -45 % y 45 y +7") == {"45": 2, "7": 1}  # by the digits alone


def test_an_external_figure_with_its_url_covers_its_own_sentence_only():
    text = ("La cuota es del 31 % según el mercado [externa, no verificada: https://example.com/x]. "
            "Y 12 tiendas más.\n")
    result = check_note(text, run())
    assert [(f.code, f.token) for f in result.findings] == [("uncited_number", "12")]
    assert result.counts["external_markers"] == 1 and result.counts["numbers_in_external"] == 1


def test_an_external_url_that_no_snapshot_holds_is_listed_for_the_skill_not_failed():
    text = ("La cuota es del 31 % [externa, no verificada: https://example.com/x]. "
            "Y 12 tiendas [externa, no verificada: https://stored.example/y]. "
            "Y 9 más [externa, no verificada: https://example.com/x].\n")
    held = {**run(), "snapshots": [{"id": "web-000000000001", "url": "https://stored.example/y"}]}
    result = check_note(text, held)
    assert result.ok and result.unregistered_urls == ["https://example.com/x"]  # once, in order
    assert result.as_dict()["external_unregistered"] == ["https://example.com/x"]
    assert check_note(text, run()).unregistered_urls == ["https://example.com/x", "https://stored.example/y"]


def test_an_external_marker_covers_the_sentence_it_ends_not_the_one_before_it():
    text = "Tenía 12 tiendas. La cuota es del 31 % [externa, no verificada: https://example.com/x].\n"
    assert [(f.code, f.token) for f in check_note(text, run()).findings] == [("uncited_number", "12")]


def test_an_external_marker_that_is_never_closed_covers_nothing_and_is_a_finding():
    text = ("Ver [externa, no verificada: https://example.com/a\n\nEl ROCE fue 42,7 % y el margen "
            "99,9 %.\n\nfin] ok.\n")
    assert codes(text) == [("external_malformed", 1, "[externa, no verificada: https://example.com/a"),
                           ("uncited_number", 3, "42,7"), ("uncited_number", 3, "99,9")]
    assert codes("Cuota 31 % [externa: https://example.com/a].") == [
        ("external_malformed", 1, "[externa: https://example.com/a]"), ("uncited_number", 1, "31")]


def test_an_external_marker_without_a_url_fails_and_covers_nothing_extra():
    (found,) = [f for f in check_note("Cuota 31 % [externa, no verificada: web].", run()).findings
                if f.rule == 4]
    assert found.code == "external_without_url"


def test_findings_come_in_the_order_of_the_note():
    text = "a 1,5 b\n" + anchored("line.revenue", "2023", "210,0 M USD ✓") + "\nc 2,5\n"
    assert [(f.line, f.code) for f in check_note(text, run()).findings] == [
        (1, "uncited_number"), (2, "anchor_value"), (3, "uncited_number")]


def test_the_hash_is_of_the_text_and_changes_with_a_character():
    assert note_hash("a\n") == note_hash("a\n") != note_hash("b\n")
    assert len(note_hash("a")) == 64
    assert check_note("a", run()).note_sha256 == note_hash("a")


def test_a_figure_inside_an_anchor_is_not_counted_again_as_uncited():
    text = "V " + anchored("line.revenue", "2023", "120,0 M USD ✓")
    result = check_note(text, run())
    assert result.ok and result.counts["uncited"] == 0 and result.counts["anchors"] == 1


def test_a_run_with_a_gap_year_cannot_be_anchored():
    # eps_diluted has no value in 2023 in this run: an anchor to it is unknown, not a crash
    refs = run()
    refs["references"]["line.eps_diluted"]["values"]["2023"] = {
        "value": None, "mark": "—", "text": None, "caveats": [], "reason": "not_tagged"}
    (found,) = check_note("x " + anchored("line.eps_diluted", "2023", "1,6 USD"), refs).findings
    assert found.code == "anchor_unknown" and "not_tagged" in found.message
```

Fichero `tests/test_check_cli.py`:

```python
"""``valor check-note`` on Apple: render, check, and the failures a careless edit makes."""

import json

from run_support import World

from valor.cli import main
from valor.runfile import sha256_file

NOTE = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}}; el PER es "
        "{{valor:market.per}}.\n\n{{valor-table:summary_figures}}\n")
NO_STORE = "no-store"


def prepare(world: World, tmp_path, text=NOTE):
    """The note rendered beside a copy of the run file; returns (note path, run path)."""
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(text, encoding="utf-8")
    run = world.copy_to(tmp_path)
    assert main(["render-note", str(note), str(run)], env={"VALOR_DATA_DIR": str(tmp_path / NO_STORE)}) == 0
    return note, run


def check(note, run, tmp_path):
    return main(["check-note", str(note), str(run)], env={"VALOR_DATA_DIR": str(tmp_path / NO_STORE)})


def test_a_rendered_note_passes_and_the_result_is_saved_beside_the_run(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    capsys.readouterr()
    code = check(note, run, tmp_path)
    out = json.loads(capsys.readouterr().out)
    saved = json.loads((tmp_path / f"{run.stem}.check.json").read_text(encoding="utf-8"))
    assert code == 0 and out["ok"] is True and out["check"] == str(tmp_path / f"{run.stem}.check.json")
    assert saved["ok"] is True and saved["findings"] == []
    assert saved["printed_numbers"] and out["printed_numbers"] == saved["printed_numbers"]
    others = [name for name in aapl_world.run["order"] if name != "summary_figures"]
    assert saved["tables"] == {"matched": ["summary_figures"], "missing": others} and others
    assert saved["note_sha256"] == out["note_sha256"] and saved["format"] == "valor-check/1"
    assert saved["run_sha256"] == sha256_file(run) == out["run_sha256"]  # the run it was checked against
    assert not (tmp_path / NO_STORE).exists()  # no store, no user agent: the note and the run are enough


def test_a_figure_typed_in_after_rendering_fails_and_is_saved_as_failed(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_text(note.read_text(encoding="utf-8") + "\nAdemás ganó 99,9 M USD.\n", encoding="utf-8")
    capsys.readouterr()
    code = check(note, run, tmp_path)
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "note_check_failed"
    (found,) = out["findings"]
    assert (found["rule"], found["code"], found["token"]) == (6, "uncited_number", "99,9")
    saved = json.loads((tmp_path / f"{run.stem}.check.json").read_text(encoding="utf-8"))
    assert saved["ok"] is False and saved["findings"] == out["findings"]


def test_a_figure_changed_inside_its_anchor_is_found(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    text = note.read_text(encoding="utf-8")
    note.write_text(text.replace("383.285,0 M USD", "383.825,0 M USD"), encoding="utf-8")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 1
    (found,) = json.loads(capsys.readouterr().out)["findings"]
    assert found["code"] == "anchor_value" and found["line"] == 3


def test_a_table_of_the_engine_with_one_digit_changed_is_found(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    table = aapl_world.run["tables"]["summary_figures"]
    row = next(line for line in table.split("\n") if "Ventas" in line and any(c.isdigit() for c in line))
    digit = next(c for c in row if c.isdigit() and c != "9")
    changed = row.replace(digit, "9", 1)
    note.write_text(note.read_text(encoding="utf-8").replace(row, changed, 1), encoding="utf-8")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 1
    (found,) = json.loads(capsys.readouterr().out)["findings"]
    assert (found["rule"], found["code"]) == (1, "table_changed") and found["token"] == changed[:120]


def test_a_note_with_windows_line_ends_is_the_same_note(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_bytes(note.read_bytes().replace(b"\n", b"\r\n"))
    capsys.readouterr()
    assert check(note, run, tmp_path) == 0


def test_a_run_file_that_is_not_one_and_a_missing_note_are_errors_not_crashes(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    bad = tmp_path / "other.json"
    bad.write_text("[]", encoding="utf-8")
    capsys.readouterr()
    assert check(note, bad, tmp_path) == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"
    assert check(tmp_path / "none.md", run, tmp_path) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "io"
    assert not (tmp_path / "other.check.json").exists()


def test_an_empty_note_fails_for_lack_of_the_required_tables_but_a_short_one_may_omit_the_rest(
        aapl_world, tmp_path, capsys):
    assert aapl_world.run["required"] == ["summary_figures"]
    note, run = prepare(aapl_world, tmp_path, text="")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 1
    saved = json.loads(run.with_name(run.stem + ".check.json").read_text(encoding="utf-8"))
    assert [(f["code"], f["token"]) for f in saved["findings"]] == [("table_required", "summary_figures")]
    note, run = prepare(aapl_world, tmp_path, text="{{valor-table:summary_figures}}\n")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 0
    out = json.loads(capsys.readouterr().out)
    others = [name for name in aapl_world.run["order"] if name != "summary_figures"]
    assert out["tables"]["matched"] == ["summary_figures"] and out["tables"]["missing"] == others
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_tokens.py tests/test_notecheck.py tests/test_check_cli.py
```

Esperado: `2 errors` de recogida: `ModuleNotFoundError: No module named 'valor.tokens'` y `'valor.notecheck'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/tokens.py`:

```python
"""The numbers in a text, read the way a Spanish note writes them, and the few that need no source.

``check-note`` classifies every numeric token of a note; this module finds them and says which ones
are allowed by pattern (spec, rule 5): dates, page numbers, the numbers of the template, and a
year, which is only a bare four-digit integer between 1990 and 2100 with no separator and no unit
(``2.050 M€`` and ``1.998`` are amounts, not years).

A run of digits is a number whatever letters touch it, before or after (``12B``, ``30bps``, ``250MM``,
``$12K``, ``USD394``, ``_394.328 M€_``): the names that hold digits are told apart by a short bare
number that closes a name (``Q3``, ``H2O``, ``COVID-19``, ``overrides_1``), by the form they close
(``10-K``) or by a pattern that names them (``Item 1A``, ``1.º``). Every allowed pattern frees the
number it names and nothing else of its phrase or of its line.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

YEAR_MIN, YEAR_MAX = 1990, 2100
MONTHS = ("enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|"
          "diciembre")
# What may follow a number to make it an amount (a unit) rather than a bare count or year.
UNIT = (r"(?:%|x(?![A-Za-z])|[Mm]€|M(?![A-Za-z])|MM(?![A-Za-z])|[Mm]n(?![A-Za-z])|mm(?![A-Za-z])|"
        r"bn(?![A-Za-z])|k(?![A-Za-z])|€|\$|£|USD|EUR|GBP|CHF|GBX|JPY|millones|miles|mil(?![A-Za-z])|"
        r"veces)")
NUMBER = re.compile(
    r"""
    (?<![.,\d])                         # not the tail of another number (a letter before is judged below)
    (?P<sign>[-−+]?)
    (?P<body>\d{1,3}(?:\.\d{3})+(?:,\d+)?   # 1.234.567,8 and 1.998
            |\d+,\d+                            # 12,5
            |\d+\.\d+                           # 12.5
            |\d+)
    (?!-(?:K|Q|F|KT)\b)                  # 10-K, 10-Q, 20-F: a form, not an amount
    (?!\d)                              # the whole run of digits, whatever letters follow it
    """, re.X)
THOUSANDS = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?")
# A name that ends in digits (Q3, H2O, COVID-19, overrides_1): one letter, or a letter and a dash or an
# underscore, right before the number. The underscore alone is the italic of Markdown (``_394 M€_``).
NAMED = re.compile(r"(?:[^\W\d_]|[^\W\d_][-_])\Z")
# A unit follows its figure after a space, a tab or a no-break space (the thin one included).
UNIT_AFTER = re.compile(rf"[ \t\u00a0\u202f]?({UNIT})")


@dataclass(frozen=True)
class Token:
    start: int
    end: int
    text: str
    value: Decimal
    places: int  # digits after the decimal comma, as written
    grouped: bool  # written with thousands separators
    unit: str  # the unit that follows it, "" if none

    @property
    def is_year(self) -> bool:
        """A bare four-digit integer between 1990 and 2100: no sign, separator, decimals or unit."""
        body = self.text.lstrip("-−+")
        return (body == self.text and re.fullmatch(r"\d{4}", body) is not None
                and YEAR_MIN <= int(body) <= YEAR_MAX and not self.unit)


def parse_number(body: str) -> tuple[Decimal, int, bool]:
    """``(value, places, grouped)`` of a number written Spanish style: a dot before exactly three
    digits is a thousands separator (``1.998`` is 1998), the comma is the decimal mark, and a dot
    after other digits (``12.5``) is an English decimal."""
    if THOUSANDS.fullmatch(body):
        whole, _, fraction = body.partition(",")
        return Decimal(whole.replace(".", "") + ("." + fraction if fraction else "")), len(fraction), True
    if "," in body:
        fraction = body.partition(",")[2]
        return Decimal(body.replace(",", ".")), len(fraction), False
    if "." in body:
        return Decimal(body), len(body.partition(".")[2]), False
    return Decimal(body), 0, False


def numeric_tokens(text: str) -> list[Token]:
    found = []
    for m in NUMBER.finditer(text):
        value, places, grouped = parse_number(m["body"])
        unit = UNIT_AFTER.match(text, m.end())
        if NAMED.search(text, max(0, m.start() - 2), m.start()) and not (
                unit or places or grouped or len(m["body"]) > 2):
            continue  # a short bare number that closes a name: Q3, H2O, COVID-19 (USD394 is an amount)
        negative = m["sign"] in ("-", "−")
        found.append(Token(m.start(), m.end(), m[0], -value if negative else value, places, grouped,
                           unit[1] if unit else ""))
    return found


# ---- what needs no source -----------------------------------------------------------------------

# The numbers of the template: the Graham criteria, the five sources of a moat, Fisher's points and
# the ten years of the two headings. Each pattern is the exact phrase of the template and its group
# marks the number alone: «subió 15 puntos» or «un 7 %» are not the template, and a heading that ends
# in «10 años» frees that 10 and not the other figures of its line. Anything else the template says is
# a word.
TEMPLATE_NUMBERS = (r"\bde (7) (?:criterios|pruebas)\b", r"\b(7) (?:criterios|pruebas)\b",
                    r"\b(5) fuentes\b", r"\b(15) puntos de Fisher\b",
                    r"(?m)^#{1,6} [^\n]*?\b(10) años\b")
# The numbers that name a place or an order, not an amount: «Item 1A», «clase 1A», «1.º», «3.er».
LABELS = (r"(?i)\b(?:clase|class|[ií]tem|item|parte|part|nota|note|apartado|secci[oó]n|section|"
          r"art[ií]culo|article|cap[ií]tulo|chapter|anexo|exhibit)[ \t]+(\d{1,2}[A-Za-z]?)\b",
          r"\b(\d{1,2})(?:\.?[ºª]|\.?er\b)")
ALLOWED = {
    "date": [r"\b\d{4}-\d{2}-\d{2}\b", r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",
             rf"\b\d{{1,2}} de (?:{MONTHS})\b"],
    "page": [r"\bpp?\. ?(\d{1,4}(?:[-–]\d{1,4})?)", r"\bpágs?\. ?(\d{1,4}(?:[-–]\d{1,4})?)",
             r"\bpágina (\d{1,4})"],
    "template": [*TEMPLATE_NUMBERS, r"(?m)^#{1,6} +(\d{1,2})\.", r"(?m)^[ \t]*(\d{1,2})[.)] "],
    "label": [*LABELS],
}
ALLOWED_RE = {kind: [re.compile(p) for p in patterns] for kind, patterns in ALLOWED.items()}
# A footnote mark ``[3]`` is a number only if the note has the line of that footnote (``[3] ...``).
FOOTNOTE = re.compile(r"\[(\d{1,2})\]")
FOOTNOTE_LINE = re.compile(r"(?m)^[ \t]*(?:[-*][ \t]+)?\[(\d{1,2})\]")


# A place or a page is not an amount: «la nota 12 M€ de deuda» and «sección 87 %» borrow the words of a label.
NO_UNIT_AFTER = ("page", "label")


def allowed_spans(text: str) -> list[tuple[int, int, str]]:
    """``(start, end, kind)`` of what needs no source. A pattern with a group frees that group only, and
    a page or a label frees nothing that a unit follows."""
    found = [(*m.span(1 if p.groups else 0), kind)
             for kind, patterns in ALLOWED_RE.items() for p in patterns for m in p.finditer(text)
             if not (kind in NO_UNIT_AFTER and UNIT_AFTER.match(text, m.end(1 if p.groups else 0)))]
    defined = {m[1] for m in FOOTNOTE_LINE.finditer(text)}
    found += [(*m.span(1), "template") for m in FOOTNOTE.finditer(text) if m[1] in defined]
    return sorted(found)
```

Fichero `src/valor/notecheck.py`:

```python
"""``valor check-note``: every number of a note is one the engine gave, one that is sourced, or one that
needs no source (spec, "Note check").

The note is read once. What the engine rendered is claimed first and blanked out of the text (the
tables, the anchored figures), then what is sourced (a quotation with its citation, a figure marked as
external), and every numeric token still left is classified: allowed by pattern, a bare year, or a
failure with the token and its line. Nothing here reaches the store or the network: the note and the
run file are all it reads.

The result also says which numbers the PDF will print of the note (``printed_numbers``, counted): the
note without the comments and the anchor tags that the PDF drops, and nothing else. ``check-pdf``
reads the printed page back and fails on any number that is not in that count, so a way of writing a
note that ``check-note`` and the printer read differently cannot put a figure in the report.

The rules, numbered as the spec numbers them:

1. a table between its anchors equals the table of the run, byte for byte;
2. an anchored figure (``render-note``) carries the value the engine gave for that line and year,
   within the rounding of the digits shown, and the unit and the mark of the engine;
3. a quotation with ``[cita: ...]`` occurs in the cited text (``citations``, when the run has any);
4. ``[externa, no verificada: <URL>]`` covers the numbers of its sentence, and is counted;
5. dates, page numbers, the numbers of the template and bare years need no source;
6. anything else fails.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from valor.notes import ANCHOR, line_of
from valor.references import CURRENT
from valor.tokens import Token, allowed_spans, numeric_tokens

CHECK_FORMAT = "valor-check/1"
TABLE_OPEN = re.compile(r"<!-- valor-table:([a-z0-9_]+) -->")
TABLE_CLOSE = re.compile(r"<!-- /valor-table:([a-z0-9_]+) -->")
STRAY_ANCHOR = re.compile(r"<!--/?valor:?[^>]*-->")
PLACEHOLDER = re.compile(r"\{\{\s*valor[^}\n]*\}?\}?")
EXTERNAL = re.compile(r"\[externa, no verificada:([^\]\n]*)\]")
STRAY_EXTERNAL = re.compile(r"\[externa\b[^\]\n]*(?:\]|$)", re.M)
COMMENT = re.compile(r"<!--.*?-->", re.S)
URL = re.compile(r"https?://[^\s)\]>]+")
SENTENCE_END = re.compile(r"[.!?](?=\s)")
NET_PREFIX = "Caja neta"
IMAGE = re.compile(r"!\[[^\]\n]*\](?:\(|\[)")  # ![alt](url) and ![alt][ref]
ENTITY = re.compile(r"&#(?:[0-9]+|[xX][0-9a-fA-F]+);")  # a numeric character reference
ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")  # a Markdown backslash escape: the PDF prints the character alone


def note_hash(text: str) -> str:
    """The hash the check and the PDF agree on: of the note as text with LF line ends."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def printed_numbers(text: str, unprinted: list[tuple[int, int]] | None = None) -> dict[str, int]:
    """The numbers the PDF prints of ``text``, each counted: the numeric tokens of the note without the
    spans the printer drops (``unprinted``; by default every comment, paired the way the printer pairs
    them, from each ``<!--`` to the first ``-->``) and with the Markdown escapes undone. Counted by the
    digits alone, because a sign can come out of the page glued to a word or apart from it."""
    chars = list(text)
    for start, end in unprinted if unprinted is not None else [m.span() for m in COMMENT.finditer(text)]:
        for i in range(start, end):
            if chars[i] != "\n":
                chars[i] = " "
    counts = Counter(t.text.lstrip("-−+") for t in numeric_tokens(ESCAPE.sub(r"\1", "".join(chars))))
    return dict(sorted(counts.items()))


@dataclass(frozen=True)
class Finding:
    rule: int
    code: str
    line: int
    token: str
    message: str

    def as_dict(self) -> dict[str, Any]:
        return {"rule": self.rule, "code": self.code, "line": self.line, "token": self.token,
                "message": self.message}


@dataclass
class CheckResult:
    note_sha256: str
    findings: list[Finding] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    tables_matched: list[str] = field(default_factory=list)
    tables_missing: list[str] = field(default_factory=list)
    engine: str = ""
    as_of: str = ""
    run_sha256: str = ""  # of the run file the check was made against (the command fills it)
    unregistered_urls: list[str] = field(default_factory=list)  # external URLs no snapshot holds
    printed: dict[str, int] = field(default_factory=dict)  # the numbers the PDF prints of the note

    @property
    def ok(self) -> bool:
        return not self.findings

    def as_dict(self) -> dict[str, Any]:
        return {"format": CHECK_FORMAT, "ok": self.ok, "note_sha256": self.note_sha256,
                "run_sha256": self.run_sha256, "engine": self.engine, "run_as_of": self.as_of,
                "findings": [f.as_dict() for f in self.findings], "counts": self.counts,
                "external_unregistered": self.unregistered_urls,
                "printed_numbers": self.printed,
                "tables": {"matched": self.tables_matched, "missing": self.tables_missing}}


class _Text:
    """The note as it is blanked: a claimed span becomes spaces, so offsets and lines never move."""

    def __init__(self, text: str):
        self.original, self.chars = text, list(text)
        self.unprinted: list[tuple[int, int]] = []  # what the PDF drops: comments and the engine's tags

    def live(self) -> str:
        return "".join(self.chars)

    def unprint(self, start: int, end: int) -> None:
        self.unprinted.append((start, end))

    def blank(self, start: int, end: int) -> None:
        for i in range(start, end):
            if self.chars[i] != "\n":
                self.chars[i] = " "


def _tolerance(places: int) -> Decimal:
    return Decimal(1).scaleb(-places) / 2


def _expected(entry: dict[str, Any], cell: dict[str, Any]) -> Decimal:
    value = Decimal(cell["value"]) / Decimal(entry["scale"])
    return abs(value) if entry["kind"].startswith("net_") else value


def _shown(entry: dict[str, Any], cell: dict[str, Any], text: str) -> tuple[str | None, Token | None, bool]:
    """``(problem, number, tiny)`` of an anchored text: what is wrong with its shape (``None`` if
    nothing), the number it shows and whether it is the ``<0,1`` of a figure too small for its digits."""
    tokens = numeric_tokens(text)
    if len(tokens) != 1:
        return f"expected one number, found {len(tokens)}", None, False
    token = tokens[0]
    prefix = text[:token.start].strip()
    tiny = prefix.endswith("<")
    if tiny:
        prefix = prefix.removesuffix("<").removesuffix("-").strip()
    net = entry["kind"].startswith("net_") and Decimal(cell["value"]) < 0
    if prefix != (NET_PREFIX if net else ""):
        return f"unexpected text {prefix!r} before the number", token, tiny
    rest = text[token.end:].lstrip()
    unit = entry["unit"]
    if unit and not rest.startswith(unit):
        return f"expected the unit {unit!r} after the number", token, tiny
    after = rest[len(unit):].strip()
    if after != (cell["mark"] or ""):
        return f"expected the mark {cell['mark'] or '(none)'!r}, found {after or '(none)'!r}", token, tiny
    return None, token, tiny


def _matches(entry: dict[str, Any], cell: dict[str, Any], token: Token, tiny: bool) -> bool:
    if cell["value"] is None:
        return False
    expected = _expected(entry, cell)
    if tiny:  # "<0,1": the engine's value is not zero and is below the digit shown
        return expected != 0 and abs(expected) < Decimal(1).scaleb(-token.places)
    return abs(token.value - expected) <= _tolerance(token.places)


def _elsewhere(references: dict[str, Any], ref_id: str, year: str | None, token: Token) -> tuple[str, str]:
    """When the figure is wrong, whether it is the right one for another year or another line: the
    two mistakes the spec asks to see rejected. ``(code, how it reads in the message)``."""
    entry = references[ref_id]
    for other, cell in entry["values"].items():
        if other != (year or CURRENT) and _matches(entry, cell, token, False):
            return "anchor_wrong_year", f"; it is the value of {ref_id} in {other}"
    key = year or CURRENT
    same = [i for i, e in references.items() if i != ref_id and e["unit"] == entry["unit"]
            and key in e["values"] and _matches(e, e["values"][key], token, False)]
    if same:
        return "anchor_wrong_line", f"; it is the value of {', '.join(same[:3])}"
    return "anchor_value", ""


def check_anchor(references: dict[str, Any], ref_id: str, year: str | None, shown: str, line: int,
                 token_text: str) -> Finding | None:
    entry = references.get(ref_id)
    if entry is None:
        return Finding(2, "anchor_unknown", line, token_text, f"{ref_id!r} is not a figure of this run")
    key = year if entry["series"] else CURRENT
    if entry["series"] != (year is not None) or key not in entry["values"]:
        return Finding(2, "anchor_unknown", line, token_text,
                       f"{ref_id} has no value for {year or 'today'} in this run")
    cell = entry["values"][key]
    if cell["value"] is None:
        return Finding(2, "anchor_unknown", line, token_text,
                       f"{ref_id} has no value for {year or 'today'} ({cell['reason']})")
    if shown == cell["text"]:
        return None
    problem, token, tiny = _shown(entry, cell, shown)
    if problem is None and token is not None and _matches(entry, cell, token, tiny):
        return None
    where = f"{ref_id}{'@' + year if year else ''}"
    if problem is not None:
        return Finding(2, "anchor_shape", line, token_text,
                       f"{where}: {problem}; the engine's text is {cell['text']!r}")
    assert token is not None
    code, hint = _elsewhere(references, ref_id, year, token)
    return Finding(2, code, line, token_text,
                   f"{where}: the note shows {shown!r}, the engine's value is {cell['text']!r}{hint}")


def check_note(text: str, run: dict[str, Any]) -> CheckResult:
    result = CheckResult(note_hash(text), engine=run["engine"], as_of=run["as_of"])
    live = _Text(text)
    counts = {"anchors": 0, "tables": 0, "external_markers": 0, "numbers_allowed_by_pattern": 0,
              "years": 0, "numbers_in_external": 0, "uncited": 0}
    _placeholders(live, result)
    _nested_comments(text, result)
    _tables(live, run, result, counts)
    _anchors(live, run, result, counts)
    for comment in COMMENT.finditer(live.live()):  # invisible: it carries no figure and no marker
        live.unprint(comment.start(), comment.end())
        live.blank(comment.start(), comment.end())
    clauses = _externals(live, run, result, counts)
    _hidden_markup(live, result)
    for url in URL.finditer(live.live()):
        live.blank(url.start(), url.end())
    body = live.live()
    allowed = allowed_spans(body)
    for token in numeric_tokens(body):
        if any(a <= token.start and token.end <= b for a, b, _ in allowed):
            counts["numbers_allowed_by_pattern"] += 1
        elif token.is_year:
            counts["years"] += 1
        elif any(a <= token.start and token.end <= b for a, b in clauses):
            counts["numbers_in_external"] += 1
        else:
            counts["uncited"] += 1
            line = line_of(text, token.start)
            result.findings.append(Finding(
                6, "uncited_number", line, token.text,
                "a number with no source: write it as {{valor:<id>:<FY>}}, cite it with "
                "[cita: <documento>, <lugar>] after its quotation, or mark it "
                "[externa, no verificada: <URL>]"))
    result.counts = counts
    result.printed = printed_numbers(text, live.unprinted)
    result.findings.sort(key=lambda f: (f.line, f.rule))
    return result


def _nested_comments(text: str, result: CheckResult) -> None:
    """Rule 6: a comment that holds the opening of another one (a reference, a table, an anchor). The
    printer ends a comment at its first ``-->`` and prints what follows; the claiming of the anchors
    would read the whole as one comment, and a figure after the first ``-->`` would be printed unread."""
    for comment in COMMENT.finditer(text):
        if "<!--" in comment[0][4:]:
            result.findings.append(Finding(
                6, "comment_nested", line_of(text, comment.start()), comment[0][:40],
                "a comment holds the opening of another (a reference, a table, an anchor): the PDF "
                "ends it at the first -->, and what follows is printed"))


def _hidden_markup(live: _Text, result: CheckResult) -> None:
    """Rule 6: what the PDF could show without ``check-note`` having read it. A picture may hold a
    number as an image, and a numeric entity writes digits the tokenizer does not see."""
    for pattern, code, message in (
            (IMAGE, "image_not_allowed", "a picture is not part of a report: write the figure as a "
             "reference or a table of the engine"),
            (ENTITY, "entity_not_allowed", "write the character itself, not its numeric code")):
        for m in pattern.finditer(live.live()):
            result.findings.append(Finding(6, code, line_of(live.original, m.start()), m[0][:80], message))
            live.blank(m.start(), m.end())


def _placeholders(live: _Text, result: CheckResult) -> None:
    for m in PLACEHOLDER.finditer(live.live()):
        result.findings.append(Finding(2, "unrendered_reference", line_of(live.original, m.start()),
                                       m[0], "a reference that render-note has not rendered"))
        live.blank(m.start(), m.end())


def _tables(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    text = live.original
    opens, closes = list(TABLE_OPEN.finditer(text)), list(TABLE_CLOSE.finditer(text))
    used: set[int] = set()
    for opener in opens:
        name = opener[1]
        line = line_of(text, opener.start())
        closer = next((c for c in closes if c.start() > opener.end() and c[1] == name
                       and c.start() not in used), None)
        nxt = next((o for o in opens if o.start() > opener.start()), None)
        if closer is None or (nxt is not None and nxt.start() < closer.start()):
            result.findings.append(Finding(1, "table_unterminated", line, opener[0],
                                           f"the table {name} is never closed"))
            continue
        used.add(closer.start())
        block = text[opener.start():closer.end()]
        live.blank(opener.start(), closer.end())
        live.unprint(opener.start(), opener.end())  # the two lines of tags are not printed, the table is
        live.unprint(closer.start(), closer.end())
        counts["tables"] += 1
        expected = run["tables"].get(name)
        if expected is None:
            result.findings.append(Finding(1, "table_unknown", line, name,
                                           f"{name!r} is not a table of this run"))
        elif block != expected:
            result.findings.append(_table_difference(name, block, expected, line))
        else:
            result.tables_matched.append(name)
    for closer in closes:
        if closer.start() not in used:
            result.findings.append(Finding(1, "table_unterminated", line_of(text, closer.start()),
                                           closer[0], f"the table {closer[1]} is closed, never opened"))
    result.tables_missing = [n for n in run["order"] if n not in result.tables_matched]
    named = {o[1] for o in opens}
    for name in run.get("required", []):  # the note may be short, but not without these tables
        if name not in named:
            result.findings.append(Finding(1, "table_required", 1, name,
                                           f"the note must carry the table {name} of the run"))


def _table_difference(name: str, block: str, expected: str, line: int) -> Finding:
    """The first line where the pasted table departs from the engine's."""
    mine, theirs = block.split("\n"), expected.split("\n")
    for i, (a, b) in enumerate(zip(mine, theirs, strict=False)):
        if a != b:
            return Finding(1, "table_changed", line + i, a[:120],
                           f"table {name}, line {i + 1} of the table: the engine's is {b[:120]!r}")
    longer = "more" if len(mine) > len(theirs) else "fewer"
    return Finding(1, "table_changed", line, name, f"table {name} has {longer} lines than the engine's")


def _anchors(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    text = live.live()
    for m in ANCHOR.finditer(text):
        counts["anchors"] += 1
        found = check_anchor(run["references"], m[1], m[2], m[3], line_of(live.original, m.start()), m[3])
        if found:
            result.findings.append(found)
        live.blank(m.start(), m.end())
        live.unprint(m.start(), m.start(3))  # the two tags are not printed, the text between them is
        live.unprint(m.end(3), m.end())
    for m in STRAY_ANCHOR.finditer(live.live()):
        result.findings.append(Finding(2, "anchor_malformed", line_of(live.original, m.start()), m[0],
                                       "an anchor that is not <!--valor:id@year-->text<!--/valor--> "
                                       "on one line"))
        live.blank(m.start(), m.end())


def _externals(live: _Text, run: dict[str, Any], result: CheckResult,
               counts: dict[str, int]) -> list[tuple[int, int]]:
    """The spans of the sentences an external marker covers (rule 4). The URL of a marker that no
    snapshot of the run holds is listed in the result, not failed: the tier and the source are for the
    skill to judge, and this is what it needs to see."""
    text, clauses = live.live(), []
    stored = {s.get("url") for s in run.get("snapshots", [])}
    for m in EXTERNAL.finditer(text):
        counts["external_markers"] += 1
        url = URL.search(m[1])
        if not url:
            result.findings.append(Finding(4, "external_without_url", line_of(text, m.start()),
                                           m[0][:80], "an external figure needs the URL it came from"))
        elif url[0] not in stored and url[0] not in result.unregistered_urls:
            result.unregistered_urls.append(url[0])
        line_start = text.rfind("\n", 0, m.start()) + 1
        ends = [e.end() for e in SENTENCE_END.finditer(text, line_start, m.start())]
        clauses.append(((ends[-1] if ends else line_start), m.start()))
        live.blank(m.start(), m.end())
    for m in STRAY_EXTERNAL.finditer(live.live()):  # opened and never closed on its line, or misspelt
        result.findings.append(Finding(4, "external_malformed", line_of(text, m.start()), m[0][:80],
                                       "an external marker is [externa, no verificada: <URL>] on one line"))
        live.blank(m.start(), m.end())
    return clauses
```

En `src/valor/cli.py`, sustituye:

```python
from valor.normalise import NormaliseError
from valor.notes import RenderError, render_note
```

por:

```python
from valor.normalise import NormaliseError
from valor.notecheck import check_note
from valor.notes import RenderError, render_note
```

En `src/valor/cli.py`, sustituye:

```python
    build_run,
    document_entries,
```

por:

```python
    build_run,
    check_path,
    document_entries,
```

En `src/valor/cli.py`, sustituye:

```python
    load_run,
    snapshots_of,
```

por:

```python
    load_run,
    sha256_file,
    snapshots_of,
```

En `src/valor/cli.py`, sustituye:

```python

# ---- entry point -----------------------------------------------------------------------------
```

por:

```python

def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
    """Check every number of a rendered note against the run (spec, "Note check"). The result is
    saved beside the run file (``<stem>.check.json``) whether it passes or not; the exit code is 1
    when it does not, with the findings in the JSON line."""
    run_path = Path(args.run)
    run = load_run(run_path)
    result = check_note(_read_text(Path(args.note), "the note"), run)
    result.run_sha256 = sha256_file(run_path)
    saved = check_path(run_path)
    write_json(saved, result.as_dict())
    if not result.ok:
        raise CliError("note_check_failed", f"{len(result.findings)} problem(s) in the note; "
                       f"the first, on line {result.findings[0].line}: {result.findings[0].message}",
                       check=str(saved), findings=[f.as_dict() for f in result.findings])
    _emit({**result.as_dict(), "check": str(saved)})


# ---- entry point -----------------------------------------------------------------------------
```

En `src/valor/cli.py`, sustituye:

```python
    s.set_defaults(func=cmd_render_note, on_files=True)
    return p
```

por:

```python
    s.set_defaults(func=cmd_render_note, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
    s.add_argument("note", help="the rendered Markdown note")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_check_note, on_files=True)
    return p
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_tokens.py tests/test_notecheck.py tests/test_check_cli.py tests/test_notes.py tests/test_note_cli.py
.venv/bin/ruff check -q .
```

Esperado: 130 pruebas nuevas pasan, las anteriores siguen pasando y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "elif token.is_year:"
new = "elif token.is_year or True:"
tests = ["tests/test_notecheck.py"]
note = "every number is taken for a year"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "return Decimal(1).scaleb(-places) / 2"
new = "return Decimal(1).scaleb(-places)"
tests = ["tests/test_notecheck.py"]
note = "a figure off by a whole unit of its last digit passes"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "return \"anchor_wrong_year\", f\"; it is the value of {ref_id} in {other}\""
new = "return \"anchor_value\", \"\""
tests = ["tests/test_notecheck.py"]
note = "the right number of another year is not told from a wrong one"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "    if same:\n"
new = "    if False:\n"
tests = ["tests/test_notecheck.py"]
note = "the right number of another line is not told from a wrong one"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "return expected != 0 and abs(expected) < Decimal(1).scaleb(-token.places)"
new = "return expected != 0"
tests = ["tests/test_notecheck.py"]
note = "a \"<0,1\" is accepted for any value"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "if prefix != (NET_PREFIX if net else \"\"):"
new = "if False:"
tests = ["tests/test_notecheck.py"]
note = "net cash may lose its prefix"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "if unit and not rest.startswith(unit):"
new = "if False:"
tests = ["tests/test_notecheck.py"]
note = "the unit of an anchored figure is not checked"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "if after != (cell[\"mark\"] or \"\"):"
new = "if False:"
tests = ["tests/test_notecheck.py"]
note = "the mark of an anchored figure is not checked"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "    if shown == cell[\"text\"]:\n        return None"
new = "    if True:\n        return None"
tests = ["tests/test_notecheck.py"]
note = "every anchored text passes"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "elif block != expected:"
new = "elif False:"
tests = ["tests/test_notecheck.py", "tests/test_check_cli.py"]
note = "a changed table passes"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "return Finding(1, \"table_changed\", line + i, a[:120],"
new = "return Finding(1, \"table_changed\", line, a[:120],"
tests = ["tests/test_notecheck.py"]
note = "a changed table is reported on its first line, not on the line that changed"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "if closer is None or (nxt is not None and nxt.start() < closer.start()):"
new = "if closer is None:"
tests = ["tests/test_notecheck.py"]
note = "a table opened twice is taken for one"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "result.tables_missing = [n for n in run[\"order\"] if n not in result.tables_matched]"
new = "result.tables_missing = []"
tests = ["tests/test_notecheck.py", "tests/test_check_cli.py"]
note = "the tables that the note lacks are not listed"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "clauses.append(((ends[-1] if ends else line_start), m.start()))"
new = "clauses.append((line_start, m.start()))"
tests = ["tests/test_notecheck.py"]
note = "an external marker covers the whole line, not its sentence"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "            result.findings.append(Finding(4, \"external_without_url\", line_of(text, m.start()),\n                                           m[0][:80], \"an external figure needs the URL it came from\"))\n"
new = "            pass\n"
tests = ["tests/test_notecheck.py"]
note = "an external marker without a URL passes"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "for comment in COMMENT.finditer(live.live()):"
new = "for comment in []:"
tests = ["tests/test_notecheck.py"]
note = "the numbers of a comment count"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "for url in URL.finditer(live.live()):"
new = "for url in []:"
tests = ["tests/test_notecheck.py"]
note = "the digits of a URL count"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "result.findings.sort(key=lambda f: (f.line, f.rule))"
new = "result.findings.sort(key=lambda f: 0)"
tests = ["tests/test_notecheck.py"]
note = "the findings are not in the order of the note"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = ".hexdigest()"
new = ".hexdigest()[:63]"
tests = ["tests/test_notecheck.py"]
note = "the hash of the note is cut"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "YEAR_MIN, YEAR_MAX = 1990, 2100"
new = "YEAR_MIN, YEAR_MAX = 1991, 2099"
tests = ["tests/test_tokens.py"]
note = "the range of years shrinks"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "if THOUSANDS.fullmatch(body):"
new = "if False:"
tests = ["tests/test_tokens.py"]
note = "1.998 is read as a decimal"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "and not self.unit)"
new = ")"
tests = ["tests/test_tokens.py"]
note = "2050 M€ is taken for a year"

[[mutation]]
task = "p3-11"
file = "src/valor/cli.py"
old = "    write_json(saved, result.as_dict())\n    if not result.ok:"
new = "    if result.ok:\n        write_json(saved, result.as_dict())\n    if not result.ok:"
tests = ["tests/test_check_cli.py"]
note = "a failed check leaves no result file"

[[mutation]]
task = "p3-11"
file = "src/valor/cli.py"
old = "    if not result.ok:\n        raise CliError(\"note_check_failed\""
new = "    if False:\n        raise CliError(\"note_check_failed\""
tests = ["tests/test_check_cli.py"]
note = "a note that fails the check exits 0"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "    (?!\\d)                              # the whole run of digits, whatever letters follow it\n"
new = "    (?![\\w])\n"
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "a number touching letters (12B, 30bps) is not a number"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "(?!-(?:K|Q|F|KT)\\b)"
new = "(?!-[A-Za-z])"
tests = ["tests/test_tokens.py"]
note = "30-day is taken for the name of a form"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "m.span(1 if p.groups else 0)"
new = "m.span()"
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "a pattern of the template frees the whole phrase around its number"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "if m[1] in defined]"
new = "if True]"
tests = ["tests/test_tokens.py"]
note = "a footnote mark with no footnote is free"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "r\"\\bde (7) (?:criterios|pruebas)\\b\""
new = "r\"\\bde (7)\\b\""
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "every \"de 7\" is the template"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "r\"\\b(15) puntos de Fisher\\b\""
new = "r\"\\b(15) puntos\\b\""
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "15 percentage points are Fisher's points"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "r\"(?m)^#{1,6} [^\\n]*?\\b(10) años\\b\")"
new = "r\"(?m)^#{1,6} [^\\n]*?\\b10 años\\b\")"
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "a heading that ends in \"10 años\" frees its other figures"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "(\\d{1,2}[A-Za-z]?)\\b\","
new = "(\\d+[A-Za-z]?)\\b\","
tests = ["tests/test_tokens.py"]
note = "\"sección 450\" is a label, not an amount"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "r\"\\b(\\d{1,2})(?:\\.?[ºª]|\\.?er\\b)\")"
new = "r\"(?!x)x(\\d)\")"
tests = ["tests/test_tokens.py"]
note = "an ordinal (1.º) is an amount"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "no verificada:([^\\]\\n]*)\\]\")"
new = "no verificada:([^\\]]*)\\]\")"
tests = ["tests/test_notecheck.py"]
note = "an external marker reaches over lines and covers the figures in between"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "for m in STRAY_EXTERNAL.finditer(live.live()):"
new = "for m in []:"
tests = ["tests/test_notecheck.py"]
note = "an external marker that is never closed is not a finding"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "\"run_sha256\": self.run_sha256, "
new = ""
tests = ["tests/test_check_cli.py"]
note = "the check result does not say which run file it saw"

[[mutation]]
task = "p3-11"
file = "src/valor/cli.py"
old = "    result.run_sha256 = sha256_file(run_path)\n"
new = ""
tests = ["tests/test_check_cli.py"]
note = "check-note does not record the run file it checked against"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "    _hidden_markup(live, result)\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "a picture or an entity in a note is not a finding"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "ENTITY = re.compile(r\"&#(?:[0-9]+|[xX][0-9a-fA-F]+);\")"
new = "ENTITY = re.compile(r\"&#(?:[0-9]+);\")"
tests = ["tests/test_notecheck.py"]
note = "a hexadecimal entity writes digits unseen"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "for name in run.get(\"required\", []):"
new = "for name in []:"
tests = ["tests/test_notecheck.py", "tests/test_check_cli.py"]
note = "a note without a required table passes"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        if name not in named:\n            result.findings.append(Finding(1, \"table_required\""
new = "        if name not in result.tables_matched:\n            result.findings.append(Finding(1, \"table_required\""
tests = ["tests/test_notecheck.py"]
note = "an altered required table is reported twice: as changed and as missing"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        elif url[0] not in stored and url[0] not in result.unregistered_urls:"
new = "        elif url[0] not in result.unregistered_urls:"
tests = ["tests/test_notecheck.py"]
note = "a URL a snapshot holds is listed as unregistered"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "    stored = {s.get(\"url\") for s in run.get(\"snapshots\", [])}\n"
new = "    stored = set()\n"
tests = ["tests/test_notecheck.py"]
note = "the snapshots of the run are not looked at"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "                \"external_unregistered\": self.unregistered_urls,\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "the check result does not say which external URLs no snapshot holds"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        if \"<!--\" in comment[0][4:]:\n"
new = "        if False:\n"
tests = ["tests/test_notecheck.py"]
note = "a comment that holds the opening of another is not a finding"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "    for comment in COMMENT.finditer(live.live()):  # invisible: it carries no figure and no marker\n        live.unprint(comment.start(), comment.end())\n        live.blank(comment.start(), comment.end())\n    clauses = _externals(live, run, result, counts)\n"
new = "    clauses = _externals(live, run, result, counts)\n    for comment in COMMENT.finditer(live.live()):\n        live.unprint(comment.start(), comment.end())\n        live.blank(comment.start(), comment.end())\n"
tests = ["tests/test_notecheck.py"]
note = "an external marker inside a comment still covers the figure of its sentence"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        live.unprint(m.start(), m.start(3))  # the two tags are not printed, the text between them is\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "the tag of an anchor counts among the numbers the PDF prints"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        live.unprint(opener.start(), opener.end())  # the two lines of tags are not printed, the table is\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "the opening tag of a table counts among the numbers the PDF prints"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        live.unprint(closer.start(), closer.end())\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "the closing tag of a table counts among the numbers the PDF prints"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "        live.unprint(comment.start(), comment.end())\n"
new = ""
tests = ["tests/test_notecheck.py"]
note = "a figure in a comment counts among the numbers the PDF prints"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "ESCAPE.sub(r\"\\1\", \"\".join(chars))"
new = "\"\".join(chars)"
tests = ["tests/test_notecheck.py"]
note = "an escaped dot (1\\.5) is not the number the page prints"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "t.text.lstrip(\"-−+\")"
new = "t.text"
tests = ["tests/test_notecheck.py"]
note = "the sign of a printed number tells it from the same number unsigned"

[[mutation]]
task = "p3-11"
file = "src/valor/notecheck.py"
old = "[m.span() for m in COMMENT.finditer(text)]"
new = "[]"
tests = ["tests/test_notecheck.py"]
note = "the comments of a bare note are printed"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "    (?<![.,\\d])                         # not the tail of another number (a letter before is judged below)\n"
new = "    (?<![\\w.,])(?<![A-Za-z]-)\n"
tests = ["tests/test_tokens.py", "tests/test_notecheck.py"]
note = "a figure right after a letter, an underscore or a dash (USD394, _394 M€_, margen-45 %) is not a number"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "        if NAMED.search(text, max(0, m.start() - 2), m.start()) and not (\n                unit or places or grouped or len(m[\"body\"]) > 2):\n"
new = "        if False and not (\n                unit or places or grouped or len(m[\"body\"]) > 2):\n"
tests = ["tests/test_tokens.py"]
note = "Q3, H2O and COVID-19 are numbers"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "unit or places or grouped or len(m[\"body\"]) > 2):"
new = "unit or places or grouped):"
tests = ["tests/test_tokens.py"]
note = "SP500 closes a name like Q3"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "UNIT_AFTER = re.compile(rf\"[ \\t\\u00a0\\u202f]?({UNIT})\")"
new = "UNIT_AFTER = re.compile(rf\"[ \\t]?({UNIT})\")"
tests = ["tests/test_tokens.py"]
note = "a no-break space between a figure and its unit hides the unit"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "|[Mm]€|M(?![A-Za-z])|MM(?![A-Za-z])|[Mm]n(?![A-Za-z])|"
new = "|M€|M(?![A-Za-z])|"
tests = ["tests/test_tokens.py"]
note = "2000 m€, 2000 MM and 2000 mn are taken for the year 2000"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "\n             if not (kind in NO_UNIT_AFTER and UNIT_AFTER.match(text, m.end(1 if p.groups else 0)))]"
new = "]"
tests = ["tests/test_tokens.py"]
note = "a label or a page frees an amount that a unit follows"

[[mutation]]
task = "p3-11"
file = "src/valor/tokens.py"
old = "r\"\\bpp?\\. ?(\\d{1,4}(?:[-–]\\d{1,4})?)\""
new = "r\"\\bpp?\\. ?(\\d+(?:[-–]\\d+)?)\""
tests = ["tests/test_tokens.py"]
note = "a page number has any number of digits"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-11
```

Esperado: sesenta líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y el final `KILLS by assertion 54, by error 6, unknown 0`. Seis salen `KILLED (error: …)`: el mutante rompe un camino y la prueba que lo vigila lo ve como excepción. `ValueError` (tres: la unidad y la marca de una cifra anclada y el marcador externo sin URL) al desempaquetar el hallazgo que ya no sale; `FileNotFoundError` al no escribirse el `check.json` de una nota que falla; `KeyError` (dos) al pedir al `check.json` las claves `run_sha256` y `external_unregistered` que el mutante no escribe.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/tokens.py src/valor/notecheck.py src/valor/cli.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(notes): check-note finds every number of a note that has no owner"
```

Esperado: ningún `failed` y `ruff` sin salida.

