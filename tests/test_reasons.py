import ast
import re
from pathlib import Path

import pytest

import valor
from valor import reasons
from valor.reasons import (
    FAMILIES,
    GAP_TEXT,
    JUDGEMENT_TEXT,
    RAW_CODE,
    UNTRANSLATED,
    cell_sentence,
    cell_text,
    explain,
    explain_graham,
    name_es,
    year_ranges,
)

SRC = Path(valor.__file__).parent


def test_the_four_examples_of_the_spec_read_in_plain_spanish():
    assert cell_sentence("missing_input:dep_ppe@2024(note_only)") == (
        "falta «Depreciación del inmovilizado material» de 2024: el informe solo la da en las "
        "notas, sin cifra etiquetada")
    assert cell_sentence("insufficient_history:revenue@2016") == (
        "no hay cuentas de 2016: la historia guardada es más corta")
    assert cell_sentence("insufficient_history:needs_3_meaningful_years") == (
        "hacen falta al menos 3 años con significado")
    assert cell_sentence("filing_missing:total_equity@2018") == (
        "falta el informe de 2018 en mitad de la serie")


def test_a_nested_reason_translates_its_inside_with_the_same_registry():
    code = "missing_input:maintenance_capex@2024(missing_input:dep_ppe@2024(note_only))"
    text, years = cell_text(code)
    assert years == (2024,) and text.count("{years}") == 1
    assert text == ("falta «Capex de mantenimiento» de {years}: falta «Depreciación del inmovilizado "
                    "material»: el informe solo la da en las notas, sin cifra etiquetada")
    # the price: no year, and the inside is a family of its own
    assert cell_sentence("missing_input:price(quote_not_stored)") == (
        "falta «Precio»: sin cotización guardada: `valor quote` la guarda")


def test_a_year_is_said_once_however_deep_the_reason_goes():
    code = "missing_input:ebit(insufficient_history:revenue@2016)"
    text, years = cell_text(code)
    assert years == (2016,) and text.count("{years}") == 1
    assert cell_sentence(code) == (
        "falta «EBIT (resultado de explotación)» de 2016: la historia guardada es más corta")
    code = "input_not_meaningful:roic@2020(denominator<=0:invested_capital)"
    assert cell_sentence(code).count("2020") == 1


def test_two_lines_joined_by_a_plus_are_both_named():
    assert cell_sentence("missing_input:st_debt+lt_debt@2023(not_tagged)").startswith(
        "falta «Deuda financiera a corto plazo» y «Deuda financiera a largo plazo» de 2023")


@pytest.mark.parametrize("code, words", [
    ("not_tagged", "el informe no trae esta línea"),
    ("no_filing_for_year", "la historia guardada es más corta"),
    ("denominator<=0:ebit", "no significativa: «EBIT (resultado de explotación)» es cero o negativo"),
    ("denominator<=0:adjusted_ev", "el VE ajustado es cero o negativo"),
    ("cagr_end_not_positive", "el valor final no es positivo"),
    ("cagr_start_not_positive", "el valor inicial no es positivo"),
    ("insufficient_history:needs_3_values", "hacen falta al menos 3 cifras"),
    ("insufficient_history:needs_3_meaningful_values", "al menos 3 cifras con significado"),
    ("insufficient_history:7_of_10_years", "hay 7 de los 10 años que se piden"),
    ("insufficient_history:fcf_window7", "la ventana pide 7 años"),
    ("pdf_check_failed:scale", "la escala de la tabla"),
    ("non_contiguous_years:fcf_last5(2021)", "faltan años en mitad de la ventana: 2021"),
    ("share_count_check:jump", "puede haber una partición"),
    ("share_count_check:not_available", "no hay recuento de acciones en la portada"),
    ("input_not_meaningful:roic@2020(denominator<=0:invested_capital)", "no significativa"),
])
def test_each_family_has_a_sentence_a_reader_can_use(code, words):
    assert words in cell_sentence(code), cell_sentence(code)
    assert not RAW_CODE.search(cell_sentence(code).replace("`valor quote`", "")), cell_sentence(code)


def test_a_code_nobody_knows_prints_the_engine_code_and_says_so():
    assert explain("zzz_made_up") is None
    assert cell_sentence("zzz_made_up") == UNTRANSLATED.format(code="zzz_made_up")
    assert UNTRANSLATED == "motivo del motor: `{code}`"


def test_the_family_sentences_of_today_are_kept_word_for_word():
    assert explain("insufficient_history:revenue@2016") == (
        "historia insuficiente: no hay años bastantes para calcularla")
    assert explain("missing_input:dep_ppe@2024(note_only)") == "falta una cifra de la que se calcula"
    assert explain("missing_input:price(quote_not_stored)") == (
        "falta el precio: sin cotización guardada o sin tipo de cambio para convertirla")
    assert explain("floor_binds") == (
        "el capex de mantenimiento lo fija el suelo de la mitad de la depreciación")
    assert dict(GAP_TEXT)["note_only"] == "solo en las notas del informe ESEF: texto sin cifra etiquetada"
    assert dict(JUDGEMENT_TEXT)["leases_inside_debt"] == (
        "los arrendamientos van dentro de la deuda de la empresa")


def test_the_first_family_that_matches_wins_so_the_specific_ones_come_first():
    prefixes = [f.prefix for f in FAMILIES]
    assert prefixes.index("missing_input:price") < prefixes.index("missing_input:")
    assert prefixes.index("quote_not_stored") < prefixes.index("quote_")
    assert prefixes.index("cagr_start_not_positive") < prefixes.index("cagr_")
    assert prefixes.index("pdf_check_failed:scale") < prefixes.index("pdf_check_failed:")


def test_a_note_nobody_explains_in_unknowns_still_has_its_sentence():
    silent = [f for f in FAMILIES if f.note and not f.shown]
    assert {f.prefix for f in silent} >= {"total_equity=equity_attrib+minorities_bs",
                                           "growth_capex_on_total_capex_with_ppe_ratio"}
    assert all(f.cell for f in silent)
    assert all(f.prefix not in dict(JUDGEMENT_TEXT) for f in silent)


def test_a_line_name_comes_from_the_chart_then_the_derived_names_then_itself():
    assert name_es("dep_ppe@2024") == "Depreciación del inmovilizado material"
    assert name_es("net_debt") == "Deuda financiera neta"
    assert name_es("ebit_eur") == "EBIT (resultado de explotación) en euros"
    assert name_es("something_new") == "something_new"
    assert name_es("fcf_before_split_prior") == "FCF antes de la separación del periodo anterior"
    assert name_es("revenue_prior") == "Ingresos del periodo anterior"
    assert name_es("capex[ltm]") == "Capex (últimos doce meses)"
    assert name_es("capex[quarter:current]") == "Capex"


def test_year_ranges_joins_runs_and_never_hides_a_gap():
    assert year_ranges([2014, 2015, 2016, 2019]) == "2014-2016, 2019"
    assert year_ranges([]) == "—"


def test_graham_reasons_are_read_part_by_part():
    why = "insufficient_history:7_of_10_years,fails_in:[2019, 2020],dividends_not_tagged:[2012]"
    text = explain_graham(why)
    assert text == ("hay 7 de los 10 años que se piden; no cumple en 2019-2020; "
                    "la empresa no etiqueta los dividendos en 2012")
    assert explain_graham("fails:current_ratio>=2") == "el ratio corriente es inferior a 2"
    both = "current_ratio>=2,long_term_debt<=net_current_assets"  # the spec's own example of C1
    assert explain_graham(f"fails:{both}") == (
        "el ratio corriente es inferior a 2; la deuda a largo plazo supera el activo corriente neto")
    assert explain_graham(f"cannot_check:{both}") == (
        "no se puede comprobar que el ratio corriente llegue a 2; no se puede comprobar que la deuda "
        "a largo plazo no supere el activo corriente neto")
    assert explain_graham(f"fails:{both},fails_in:[2019, 2020]").endswith("activo corriente neto; "
                                                                           "no cumple en 2019-2020")
    assert explain_graham("cannot_check:long_term_debt<=net_current_assets") == (
        "no se puede comprobar que la deuda a largo plazo no supere el activo corriente neto")
    assert explain_graham("start_eps_not_positive") == "el BPA medio inicial no es positivo"
    assert explain_graham("per_x_pb=17,3") == "PER por precio / valor contable: 17,3"
    assert explain_graham("no_figure:missing_input:eps_diluted@2013(note_only)").startswith(
        "sin cifra: falta «BPA diluido» de 2013")


# ---- the closure: every head the engine can write has a family ---------------------------------

def _constants() -> dict[str, str]:
    """The module-level string constants of the engine (``NOT_TAGGED = "not_tagged"``)."""
    found: dict[str, str] = {}
    for path in SRC.rglob("*.py"):
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id.isupper()
                    and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
                found[node.targets[0].id] = node.value.value
    return found


# What a variable holds when the head is not a literal: the values the engine can give it at run time.
RUNTIME_HEADS = {
    "follows": ["interim_does_not_follow_the_last_annual"],
    "rate": ["no_balance_sheet_date", "no_price_date", "fiscal_start_unknown:2020",
             "fx_unavailable:USD@2020-12-31"],
    "why": ["derived_needs:cfo", "derived_basis_differs:cfo"],
    "reason": [], "culprit": [],
}
DYNAMIC = ("<expr>",)  # a head built from a variable: its pieces are heads of their own


def _head(node: ast.AST, constants: dict[str, str]) -> list[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.JoinedStr):
        head = ""
        for part in node.values:  # the leading text, and a constant of the engine named by a variable
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                head += part.value
            elif (isinstance(part, ast.FormattedValue) and isinstance(part.value, ast.Name)
                  and part.value.id in constants):
                head += constants[part.value.id]
            else:
                break
        return [head] if head else []
    if isinstance(node, ast.Name):
        return [constants[node.id]] if node.id in constants else RUNTIME_HEADS.get(node.id, [])
    if isinstance(node, ast.BinOp):
        return _head(node.left, constants)
    return []


def engine_heads() -> set[str]:
    constants, heads = _constants(), set()
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else None
            if name == "missing" and len(node.args) >= 2:
                heads.update(_head(node.args[1], constants))
            if name == "NotMeaningful" and node.args:
                heads.update(_head(node.args[0], constants))
            if name == "calc":
                for kw in node.keywords:
                    if kw.arg == "notes" and isinstance(kw.value, (ast.List, ast.Tuple)):
                        for element in kw.value.elts:
                            heads.update(_head(element, constants))
            for kw in node.keywords:
                if kw.arg == "reason":
                    heads.update(_head(kw.value, constants))
    return {h for h in heads if h and h not in DYNAMIC}


def test_the_scan_finds_the_heads_of_the_engine():
    heads = engine_heads()
    assert {"capex_ppe_includes_intangibles", "not_tagged", "cagr_end_not_positive",
            "insufficient_history:", "denominator<=0:", "missing_input:st_debt+lt_debt@"} <= heads
    assert len(heads) > 40


def test_the_scan_reads_an_fstring_that_starts_with_a_constant_of_the_engine():
    """``missing(label, f"{INSUFFICIENT_HISTORY}:{label}")`` (metrics/windows.py) was invisible to it."""
    node = ast.parse('f"{INSUFFICIENT_HISTORY}:{label}"', mode="eval").body
    assert _head(node, {"INSUFFICIENT_HISTORY": "insufficient_history"}) == ["insufficient_history:"]
    assert _head(ast.parse('f"missing_input:{name}@{year}"', mode="eval").body, {}) == ["missing_input:"]
    assert _head(ast.parse('f"{name}_prior"', mode="eval").body, {}) == []


def test_every_head_the_engine_can_write_has_a_family():
    missing = sorted(h for h in engine_heads() if explain(h) is None)
    assert not missing, f"codes without a family in valor.reasons.FAMILIES: {missing}"


def test_a_head_nobody_registered_would_fail_the_closure(monkeypatch):
    monkeypatch.setattr(reasons, "FAMILIES", tuple(f for f in FAMILIES if f.prefix != "not_tagged"))
    assert explain("not_tagged") is None


# Where the engine names a figure, and the positions of the arguments that are the name
NAMING_CALLS = {"div": (2,), "calc": (0,), "missing": (0,), "Val": (0,), "assumed_zero": (0,),
                "_ratio": (0, 4), "_margin": (0,), "average": (0,)}


def engine_names() -> set[str]:
    """The name of every figure the engine writes in a code or in a ``Val`` (``div(a, b, "ebit")``,
    ``calc("net_debt@2023", …)``), without the year. A name built from a variable (``f"{name}_prior"``)
    has no head here: ``name_es`` reads its suffix."""
    names: set[str] = set()
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            called = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else None
            for position in NAMING_CALLS.get(called, ()):
                if position < len(node.args):
                    names.update(_head(node.args[position], {}))
    return {name for name in names if name and name[0].isalpha()}


def test_every_figure_name_the_engine_writes_has_a_spanish_name():
    untranslated = sorted(n for n in engine_names() if name_es(n) == re.split(r"[@\[]", n)[0])
    assert not untranslated, f"names without a Spanish name in valor.reasons.DERIVED_NAMES_ES: {untranslated}"
    assert len(engine_names()) > 30


def test_the_runtime_heads_have_a_family_too():
    for codes in RUNTIME_HEADS.values():
        for code in codes:
            assert explain(code) is not None, code


def test_the_raw_code_pattern_catches_engine_codes_and_not_spanish():
    for text in ("missing_input:dep_ppe@2024(note_only)", "not_tagged", "price_given_by_hand",
                 "fails:current_ratio>=2", "ver insufficient_history aquí",
                 "fails:growth"):  # a check with no underscore: only the ``fails:`` head matches it
        assert RAW_CODE.search(text), text
    for text in ("falta «Depreciación» de 2024: el informe solo la da en las notas",
                 "cifras: 1,3x ✓", "valor share-count", "Deuda financiera neta / EBIT",
                 "sources/share-count-2.txt", "NL0015001W49", "plx:CurrentBorrowings"):
        assert not RAW_CODE.search(text), text
