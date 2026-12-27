"""What the report of a property company shows and leaves out (spec of real estate, C7 and E): the tagged
debt left out of every table, the tables of the block and of the recorded figures and their references."""

from __future__ import annotations

import io
import json
import re
import shutil
from contextlib import redirect_stdout
from datetime import date
from functools import partial

import pytest
import test_keyfigures_real_estate as first_page
from pdf_support import make_pdf
from realestate_support import (
    GENERAL,
    INSUR_PRINTED,
    MERLIN_PRINTED,
    MIXED,
    OWNER,
    entry,
    of_kind,
    with_entry,
)
from test_printed import page
from test_real_estate_metrics import MERLIN_RAW
from test_realestate import INSUR_LEI, _cache
from test_report import accounts_stub, graham_stub
from weasyprint import HTML

from valor import reasons, report
from valor.analysis import AnalysisError
from valor.cli import main
from valor.compare import Entry, compare
from valor.fx import FxBook
from valor.labels import label_es
from valor.pdfreport import stylesheet
from valor.printed import catalogue
from valor.references import build_references
from valor.report import (
    ffo_tables,
    identity_tables,
    metrics_tables,
    printed_tables,
    report_tables,
    restatements_tables,
    summary_figures,
    unknowns_tables,
    without_tagged_debt,
    without_tagged_identity,
)
from valor.runfile import restated_figures
from valor.store import Company

insur, insur_analysis = first_page.insur, first_page.insur_analysis
merlin_analysis = first_page.merlin_analysis
ffo_analysis, FFO_PRINTED, FFO_LINES = first_page.ffo_analysis, first_page.FFO_PRINTED, first_page.FFO_LINES

TAGGED = ("st_debt", "lt_debt", "lt_debt_current", "st_borrowings_total", "st_borrowings_other",
          "commercial_paper")
HAS_ROWS = ("st_debt", "lt_debt_current", "lt_debt")  # of the six, those Insur has figures of
NOTE = ("No se muestran las líneas de deuda de las cuentas: en una inmobiliaria pueden recoger solo "
        "una parte. La deuda financiera total ")
TOTALS = {year: f"Total financial debt at the close {figure}"
          for year, figure in ((2024, "255,305"), (2025, "235,110"))}
PAGES = [page("Debt in thousands of the year 2024", ("Total financial debt at the close", "255,305")),
         page("Debt in thousands of the year 2025", ("Total financial debt at the close", "235,110"))]


def run(root, *argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv), env={"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"})
    return code, json.loads(out.getvalue())


def done(root, *argv):
    code, out = run(root, *argv)
    assert code == 0, out
    return out


def insur_store(root, *kind):
    """The frozen Grupo Insur fetched into ``root`` through the command line."""
    shutil.copytree(_cache("INSUR"), root / "cache")
    done(root, "fetch", INSUR_LEI, *kind)


def record_totals(root, years=(2024, 2025)):
    pdf = make_pdf(root / "annual.pdf", PAGES)
    for year in years:
        done(root, "printed-measure", INSUR_LEI, "--measure", "total_debt", "--fiscal-year", str(year),
             "--value", TOTALS[year].split()[-1].replace(",", ""), "--scale", "thousands", "--pdf",
             str(pdf), "--page", str(year - 2023), "--quote", TOTALS[year], "--reason", "note 18")


def report_run(root):
    done(root, "report-tables", INSUR_LEI, "--run", str(root / "insur.json"))
    return json.loads((root / "insur.json").read_text(encoding="utf-8"))


def block(tables, base):
    return "\n".join(t for name, t in tables.items() if name == base or name.startswith(f"{base}_"))


MIXED_KIND = ("--kind", "developer", "--also", "property_owner", "--kind-reason", "it builds too")
GENERAL_KIND = ("--kind", "general", "--kind-reason", "control")


@pytest.fixture(scope="module")
def mixed(tmp_path_factory):
    root = tmp_path_factory.mktemp("mixed")
    insur_store(root, *MIXED_KIND)
    record_totals(root)
    return root


@pytest.fixture(scope="module")
def mixed_run(mixed):
    return report_run(mixed)


@pytest.fixture(scope="module")
def general_run(tmp_path_factory):
    root = tmp_path_factory.mktemp("general")
    insur_store(root, *GENERAL_KIND)
    return report_run(root)


# ---- the tagged debt is left out (C7) ------------------------------------------------------------

def shown_labels(tables):
    return [line for t in tables.values() for line in t.splitlines()
            if any(line.startswith(f"| {label_es(i, i)} |") for i in TAGGED)
            or line.startswith("- Sin dato en ningún año") and any(label_es(i, i) in line for i in TAGGED)]


def test_no_tagged_debt_line_reaches_a_table_a_reference_or_a_restatement(mixed_run):
    refs = mixed_run["references"]
    assert [i for i in TAGGED if f"line.{i}" in refs] == []
    assert shown_labels(mixed_run["tables"]) == []
    assert [r for r in mixed_run["judgements"]["restatements"] if r["line_item"] in TAGGED] == []


def test_the_control_the_same_company_as_general_has_them(general_run):
    refs = general_run["references"]
    assert [i for i in TAGGED if f"line.{i}" not in refs] == []
    for i in HAS_ROWS:
        assert f"| {label_es(i, i)} |" in block(general_run["tables"], "accounts_bs")
    assert refs["line.st_debt"]["values"]["2024"]["value"] == "35070000.0"
    assert refs["line.lt_debt"]["values"]["2024"]["value"] == "25989000.0"
    assert NOTE not in block(general_run["tables"], "accounts_bs")


def test_the_balance_sheet_says_why_and_gives_the_recorded_total(mixed_run):
    balance = block(mixed_run["tables"], "accounts_bs")
    line = next(line for line in balance.splitlines() if NOTE in line)
    assert line.endswith(f"{NOTE}se copia del informe: 235,1 P½J (2025), 255,3 P½J (2024); "
                         "sin copiar: 2019-2023")


def test_without_a_single_copied_total_the_balance_sheet_says_so():
    left = without_tagged_debt(hand_made_accounts(), OWNER, {})
    assert left["tagged_debt_note"] == f"{NOTE}se copia del informe y no está copiada: 2024"


def test_the_printed_table_says_that_an_amount_takes_away(insur):
    parts = {2024: "406", 2025: "96"}
    disposals = [with_entry(entry("disposal_and_bargain_gains", year, int(figure), effect=effect),
                            printed=[{"figure": figure, "page": 91, "scale": "thousands"}])
                 for (year, figure), effect in zip(parts.items(), ("lowers", "raises"), strict=True)]
    entries = [e for e in INSUR_PRINTED if e["measure"] != "disposal_and_bargain_gains"] + disposals
    found = "".join(printed_tables(insur_analysis(insur, entries=entries)).values())
    assert "406 miles (resta)" in found and "96 miles (resta)" not in found
    assert "Cifras copiadas del informe anual" in found


def override(line_item):
    return {"id": 1, "company": "c", "key": "x:y", "line_item": line_item, "line": line_item, "from": "2024",
            "to": "2025", "semantic": True, "reason": "r", "effect": "applied", "figures": 2}


def test_an_override_on_a_tagged_debt_line_is_said_to_be_unused_by_a_property_company(insur):
    said = "no se usa en una inmobiliaria"
    for kind, line_item, expected in ((MIXED, "st_debt", True), (MIXED, "revenue", False),
                                      (GENERAL, "st_debt", False)):
        analysis = insur_analysis(insur, kind=kind)
        tables = report_tables(analysis, accounts_stub(), graham_stub(), {"available": False, "note": "x"},
                               None, [override(line_item)])
        assert (said in tables["overrides"]) is expected, (kind.kind, line_item)


def hand_made_accounts():
    cell = {"value": "25989000", "status": "official", "mark": "✓R", "reason": None,
            "flags": ["restated"], "detail": {"original_value": "1000000", "original_document": "a",
                                              "restated_in": "b"}}
    return {"currency": "EUR", "fiscal_years": [2024],
            "lines": [{"line_item": i, "label": i, "statement": "bs", "unit": "currency",
                       "values": {"2024": cell}} for i in TAGGED]}


def test_a_restated_debt_line_is_left_out_of_the_restatements_too():
    control = without_tagged_debt(hand_made_accounts(), GENERAL, {})
    assert [r["line_item"] for r in restated_figures(control)] == list(TAGGED)
    assert "| lt_debt | 2024 |" in restatements_tables(control)["restatements"]
    assert control == hand_made_accounts()
    for kind in (OWNER, MIXED):
        left = without_tagged_debt(hand_made_accounts(), kind, {})
        assert restated_figures(left) == [] and restatements_tables(left) == {}


def test_the_ficha_says_nothing_of_the_tagged_debt():
    lines = {line: {2024: "x"} for line in (*TAGGED, "inventories")}
    identity = {"concept_changes": lines, "also_reported": lines}
    for kind in (OWNER, MIXED):
        left = without_tagged_identity(identity, kind)
        assert [list(left[key]) for key in ("concept_changes", "also_reported")] == [["inventories"]] * 2
    assert without_tagged_identity(identity, GENERAL) == identity


# ---- the tables of the block and of the recorded figures, and their references (E3) ----------------

def references_of(analysis):
    return build_references(analysis, {"currency": "EUR", "fiscal_years": [], "lines": []},
                            {k: 0 for k in ("passed", "covered", "failed", "unknown", "of")}, {})


def rows_of(text):
    return [[c.strip() for c in line.strip("|").split(" | ")] for line in text.splitlines()
            if line.startswith("| ")][1:]


def labels_of(text):
    return [row[0].split(" [")[0] for row in rows_of(text)]


RETURNS = ["Resultado operativo / inmuebles", "Rentabilidad de los inmuebles alquilados",
           "Rentabilidad de la promoción, sin ventas de suelo ni locales"]


def test_the_block_has_its_table_with_the_returns_of_each_kind(insur):
    mixed = block(metrics_tables(insur_analysis(insur)), "metrics_real_estate")
    owner = block(metrics_tables(merlin_analysis()), "metrics_real_estate")
    assert [x for x in RETURNS if x in labels_of(mixed)] == RETURNS[1:]
    assert [x for x in RETURNS if x in labels_of(owner)] == RETURNS[:1]
    first = dict(zip(["label", "2019", "2020", "2021", "2022", "2023", "2024", "2025"],
                     rows_of(mixed)[0], strict=False))
    assert first["label"].startswith("Resultado operativo sin tasaciones")
    assert first["2025"].startswith("34,1") and first["2024"].startswith("27,4")


def test_a_general_company_has_neither_table_nor_reference(insur):
    analysis = insur_analysis(insur, kind=GENERAL, entries=[])
    assert not [n for n in metrics_tables(analysis) if n.startswith("metrics_real_estate")]
    assert printed_tables(analysis) == {}
    assert "printed" not in {i.split(".")[0] for i in references_of(analysis)}


def test_the_recorded_figures_have_their_table(insur):
    text = block(printed_tables(insur_analysis(insur)), "printed_measures")
    rows = {(r[0].split(" [")[0], r[1]): r for r in rows_of(text)}
    due = rows["Deuda que vence en tres años", "2025"]
    assert due[2].startswith("123,1 P½J")
    assert due[3] == "94.172 miles + 16.958 miles + 11.947 miles" and due[5] == "91, 95"
    assert rows["Deuda neta / valor de los inmuebles, según la empresa", "2025"][2].startswith("31,5 %")
    assert rows[catalogue()["development_one_off_sales"].label_es, "2024"][2].startswith("no hay")
    assert "después del cierre, 28,3 M EUR pasa a vencer en 2030 (p. 91)" in text
    assert "base activos menos deuda, tasador CBRE, parte de los accionistas de la dominante" in text
    assert "con la parte de los socios minoritarios" in text


def test_what_a_recorded_figure_says_against_the_tags_is_said_under_it():
    wrong = [e for e in MERLIN_PRINTED if e["measure"] != "fair_value_change"]
    wrong.append(entry("fair_value_change", 2025, 493_846, effect="lowers"))
    raw = {year: {**figures, "ifrs-full:GainsLossesOnFairValueAdjustmentInvestmentProperty": "493846000"}
           for year, figures in MERLIN_RAW.items()}
    analysis = merlin_analysis(entries=wrong, raw=raw)
    said = reasons.cell_sentence("tag_sign_differs")
    assert said in block(printed_tables(analysis), "printed_measures")
    assert said not in block(printed_tables(merlin_analysis(raw=raw)), "printed_measures")


def test_the_prose_measures_of_a_mixed_company_point_to_the_note(insur):
    extra = with_entry(entry("occupancy", 2025, value="0.9"), definition="Area")
    said = "se comenta en la sección 4 de la nota"
    assert said in block(printed_tables(insur_analysis(insur, entries=[*INSUR_PRINTED, extra])),
                         "printed_measures")
    assert said not in block(printed_tables(merlin_analysis()), "printed_measures")


def test_the_references_of_a_property_company(insur):
    refs = references_of(insur_analysis(insur))
    assert refs["printed.total_debt"]["values"]["2025"]["text"] == "235,1 M EUR P½J"
    assert refs["printed.ltv"]["values"]["2025"]["text"] == "31,5 % P½J"
    assert refs["printed.diluted_shares"]["values"]["2025"]["text"] == "18,3 M acc. P½J"
    assert refs["metric.property_operating_result"]["values"]["2025"]["value"] == "34058000.0"
    assert {"market.price_nav", "market.operating_yield"} <= set(refs)
    assert refs["market.price_nav"]["values"]["current"]["value"] is None
    assert refs["market.operating_yield"]["values"]["current"]["reason"] == "mixed_company"
    assert "metric.result_on_property" not in refs and "metric.rent_yield" in refs


def test_a_recorded_total_debt_is_all_a_general_company_refers_to(insur):
    refs = references_of(insur_analysis(insur, kind=GENERAL))
    assert [i for i in refs if i.startswith("printed.")] == ["printed.total_debt"]
    assert "market.price_nav" not in refs


def test_the_unknowns_name_the_gaps_of_the_block(insur):
    analysis = insur_analysis(insur)
    text = block(unknowns_tables(analysis, {"lines": []}), "unknowns")
    assert "Coste de la deuda, calculado" in text and "Precio / valor neto de los activos" in text


# ---- refusals and the identity table (B3, B4, E4) -------------------------------------------------

def test_an_unanswered_candidate_stops_the_report_before_it_writes(tmp_path):
    insur_store(tmp_path)
    code, out = run(tmp_path, "report-tables", INSUR_LEI, "--run", str(tmp_path / "insur.json"))
    assert code != 0 and out["error"] == "kind_undecided"
    assert "58,8 %" in out["message"] and "--kind-reason" in out["message"]
    assert not (tmp_path / "insur.json").exists()


def test_the_identity_table_marks_a_kind_answered_by_hand(mixed_run, general_run):
    said = "| Tipo de empresa | promotora y patrimonialista J (respondido a mano: it builds too) |"
    assert said in mixed_run["tables"]["identity"]
    assert "| Tipo de empresa | general J (respondido a mano: control) |" in general_run["tables"]["identity"]


def test_the_identity_table_of_a_kind_by_rule_has_no_mark_and_a_general_one_no_row():
    owner = identity_tables({}, OWNER)["identity"]
    assert "| Tipo de empresa | patrimonialista |" in owner
    assert "Tipo de empresa" not in identity_tables({}, GENERAL)["identity"]
    assert identity_tables({}) == identity_tables({}, GENERAL)


def test_compare_refuses_a_property_company_as_studied_or_as_peer(mixed):
    code, out = run(mixed, "compare", INSUR_LEI, INSUR_LEI)
    assert code != 0 and out["error"] == "kind_not_comparable"
    studied = Entry(Company("g", "General", ticker=None), [], None, FxBook({}))
    peer = Entry(of_kind(Company("o", "Owner", ticker=None), OWNER), [], None, FxBook({}))
    for entries in ([peer, studied], [studied, peer]):
        with pytest.raises(AnalysisError) as error:
            compare(entries, [], today=date(2026, 12, 22))
        assert error.value.code == "kind_not_comparable" and "Owner" in str(error.value)


BY_RULE = "No se muestran, por regla, en una empresa inmobiliaria: "


@pytest.mark.parametrize("kind", [MIXED, OWNER, GENERAL])
def test_a_row_the_rule_refuses_in_every_year_is_named_below_and_not_printed(insur, kind):
    analysis = insur_analysis(insur, kind=kind)
    tables = report_tables(analysis, accounts_stub(), graham_stub(), {"available": False, "note": "x"}, None)
    whole = "\n".join(tables.values())
    solidity, market = tables["metrics_solidity"], tables["market"]
    if kind is GENERAL:
        assert BY_RULE not in whole and "| Cobertura de intereses |" in solidity and "fcf_bridge" in tables
        return
    assert "| Cobertura de intereses |" not in solidity and "| Deuda neta / EBIT |" not in solidity
    line = next(found for found in solidity.splitlines() if BY_RULE in found)
    assert "Deuda neta / EBIT; " in line and "Cobertura de intereses" in line
    assert "| ROCE |" not in tables["metrics_returns"] and "Margen EBIT" in tables["metrics_returns"]
    assert "| Margen EBIT |" not in tables["metrics_returns"]
    assert "| Payout |" not in tables["metrics_per_share"]
    assert "| ROIC |" not in tables["metrics_stability"] and "ROIC" in tables["metrics_stability"]
    assert "| VE / EBIT" not in market and "VE / EBIT" in market
    assert "fcf_bridge" not in tables  # every row of it goes: no table, as overrides without overrides


def test_one_year_of_change_in_the_shares_is_not_called_a_mean(insur):
    owner = block(metrics_tables(merlin_analysis()), "metrics_real_estate")
    assert "| Acciones diluidas, variación anual |" in owner and "variación anual media" not in owner
    mixed = block(metrics_tables(insur_analysis(insur)), "metrics_real_estate")
    assert "| Acciones diluidas, variación anual media |" in mixed


def test_one_year_of_change_is_not_called_a_mean_in_the_gaps_or_the_references():
    analysis = merlin_analysis()
    gaps = "\n".join(unknowns_tables(analysis, accounts_stub()).values())
    assert "variación anual media" not in gaps and "Acciones diluidas, variación anual;" in gaps
    refs = build_references(analysis, accounts_stub(), graham_stub(), {"available": False, "note": "x"})
    assert refs["metric.diluted_shares_growth"]["label"] == "Acciones diluidas, variación anual"


def test_a_definition_cannot_add_a_column_to_the_table_of_recorded_figures():
    extra = with_entry(entry("occupancy", 2025, value="0.9"), definition="Area | gross <!-- x")
    entries = [e for e in MERLIN_PRINTED if e["measure"] != "occupancy"]
    table = block(printed_tables(merlin_analysis(entries=[*entries, extra])), "printed_measures")
    [row] = [line for line in table.splitlines() if "gross" in line]
    assert "«Area \\| gross &lt;!-- x»" in row


def test_an_item_outside_the_operating_result_is_never_shown_or_quoted_as_zero():
    items = ("fair_value_change", "jv_result_in_operating_result", "disposal_and_bargain_gains")
    entries = [e for e in MERLIN_PRINTED if e["measure"] not in items]
    analysis = merlin_analysis(entries=[*entries, *(entry(m, 2025, effect="absent") for m in items)])
    text = block(printed_tables(analysis), "printed_measures")
    rows = {r[0].split(" [")[0]: r[2] for r in rows_of(text)}
    refs = references_of(analysis)
    for measure in items:
        assert rows[catalogue()[measure].label_es].startswith("no está en el resultado operativo"), measure
        assert refs[f"printed.{measure}"]["values"]["2025"]["value"] is None, measure
        why = refs[f"printed.{measure}"]["values"]["2025"]["reason"]
        assert why == ("change_not_in_operating_result" if measure == "fair_value_change"
                       else "item_not_in_operating_result"), measure
    assert "no está en el resultado operativo" in reasons.cell_sentence("item_not_in_operating_result")
    assert "no han entrado en caja" not in summary_figures(analysis)


# ---- the FFO (spec of 2026-12-27) ----------------------------------------------------------------

FFO_SAID = ("El FFO es el beneficio de los accionistas de la matriz sin tasaciones, ventas de inmuebles ni "
            "otros cambios de valor, y sin los impuestos y la parte de los socios minoritarios que van con "
            "ellos. No es caja: no descuenta las obras en los edificios.")
COPIED = ("Los impuestos, los negocios conjuntos y los minoritarios de esos ajustes se copian del informe: "
          "un parecido no prueba ese reparto.")
THEIRS = "El FFO de la empresa y el nuestro miden cosas distintas: ella elige qué partidas deja fuera"
NOTHING = "No se ha anotado ninguna cifra de la empresa con la que compararlo"


def grid_rows(block):
    """label -> the cells of each column, as printed, of a table of several years."""
    found = [[c.strip() for c in line.strip("|").split(" | ")]
             for line in block.splitlines() if line.startswith("| ")]
    return {row[0]: row[1:] for row in found}


def last(block):
    found = grid_rows(block)
    return {label: cells[-1].split(" [")[0] for label, cells in found.items() if label != "Término"}


def test_the_table_takes_the_profit_to_the_ffo():
    found = block(ffo_tables(ffo_analysis()), "ffo")
    assert "**Del beneficio al FFO (millones de EUR; por acción en EUR)" in found
    assert grid_rows(found)["Término"] == ["2024", "2025"]
    assert list(last(found).items()) == [
        ("Beneficio de los accionistas de la matriz", "786,1 ✓"),
        ("Cambios de valor de los inmuebles", "-493,8 P½J"),
        ("Ventas de inmovilizado y compras ventajosas", "-9,3 P½J"),
        ("Deterioros y otros cambios de valor", "no hay P½J"),
        ("Instrumentos financieros y coste de cancelar deuda", "7,3 P½J"),
        ("Impuestos ligados a esas partidas", "19,8 P½J"),
        ("Las mismas partidas en los negocios conjuntos", "-12,1 P½J"),
        ("Parte de los socios minoritarios en esas partidas", "no se pide"),
        ("Cupón de los híbridos", "no hay P½J"),
        ("Margen de los edificios vendidos desde existencias", "no se pide"),
        ("**FFO, calculado**", "297,9 P½J"),
        ("**Por acción (diluida)**", "0,53 P½J"),
        ("Impuesto sobre beneficios que queda dentro (gasto en positivo)", "—"),
        ("EPRA Earnings, según la empresa", "297,2 P½J"),
        ("El calculado menos el EPRA Earnings", "0,7; 0,2 % P½J"),
        ("FFO o resultado recurrente, según la empresa", "326,7 P½J"),
        ("El calculado menos el de la empresa", "-28,8; -8,8 % P½J"),
        ("Lo que la empresa añade: su cifra menos el EPRA Earnings", "29,5 P½J"),
        ("Precio / FFO, calculado", "22,7x QP½J"),
        ("Reparto / FFO, calculado", "79,2 % P½J")]
    said = notes_of(found)
    assert FFO_SAID in said and COPIED in said and THEIRS in said and NOTHING not in found
    assert [found.count(sentence) for sentence in (FFO_SAID, COPIED, THEIRS)] == [1, 1, 1]


def notes_of(block):
    return [line[2:] for line in block.splitlines() if line.startswith("- ")]


def footnotes_of(block, label, column=-1):
    part, = [p for p in block.split("<!-- valor-table:") if label in grid_rows(p)]  # numbered by part
    found = {n.split("]")[0].strip("["): n.split("] ", 1)[1] for n in notes_of(part) if n.startswith("[")}
    return [found[k] for k in re.findall(r"\[(\d+)\]", grid_rows(part)[label][column])]


def test_the_table_says_why_a_term_is_not_asked_and_the_multiples_are_of_the_last_year():
    found = block(ffo_tables(ffo_analysis()), "ffo")
    said, = footnotes_of(found, "Parte de los socios minoritarios en esas partidas")
    assert said.startswith("los socios minoritarios tienen el 1,0 % del patrimonio, no más del 5 %")
    said, = footnotes_of(found, "Margen de los edificios vendidos desde existencias")
    assert said.startswith("existencias a cero al cierre del año anterior")
    assert grid_rows(found)["Precio / FFO, calculado"][0].startswith("— [")
    assert footnotes_of(found, "Precio / FFO, calculado", 0) == [
        "solo del último ejercicio, con la cotización de hoy"]


def test_a_missing_term_is_a_dash_that_says_why_and_the_ffo_names_it():
    found = block(ffo_tables(ffo_analysis(without={("jv_adjustments", 2025)})), "ffo")
    assert last(found)["Las mismas partidas en los negocios conjuntos"] == "—"
    assert last(found)["**FFO, calculado**"] == "—"
    said, = footnotes_of(found, "**FFO, calculado**")
    assert said.startswith("falta «Las mismas partidas dentro de los negocios conjuntos»")
    said, = footnotes_of(found, "Las mismas partidas en los negocios conjuntos")
    assert said.startswith("partida sin copiar del informe anual")


def test_without_any_figure_of_the_company_the_table_says_so():
    found = block(ffo_tables(ffo_analysis(without={("epra_earnings", 2025), ("company_ffo", 2025)})), "ffo")
    assert NOTHING in notes_of(found) and THEIRS not in found
    assert not [label for label in grid_rows(found) if "EPRA" in label or "empresa" in label]


def test_the_figures_of_the_company_stand_each_on_its_own():
    only = block(ffo_tables(ffo_analysis(without={("company_ffo", 2025)})), "ffo")
    assert "EPRA Earnings, según la empresa" in grid_rows(only) and THEIRS not in only and NOTHING not in only
    assert not [label for label in grid_rows(only) if "de la empresa" in label or "resultado" in label]
    theirs = block(ffo_tables(ffo_analysis(without={("epra_earnings", 2025)})), "ffo")
    assert "FFO o resultado recurrente, según la empresa" in grid_rows(theirs) and THEIRS in theirs
    assert not [label for label in grid_rows(theirs) if "EPRA" in label]


def test_a_mixed_company_has_the_table_under_its_own_name_and_no_multiple(insur):
    found = block(ffo_tables(insur_analysis(insur)), "ffo")
    assert "**Beneficio sin tasaciones ni ventas de inmovilizado (incluye la promoción)" in found
    assert "FFO" not in found and "Precio /" not in found and "Margen de los edificios" not in found
    assert "**Beneficio sin tasaciones ni ventas, calculado**" in grid_rows(found)
    assert NOTHING in notes_of(found) and COPIED in notes_of(found)
    assert any(n.endswith("incluye la promoción. No es caja: no descuenta las obras en los edificios.")
               for n in notes_of(found))


def test_no_page_of_a_mixed_company_has_the_word_ffo(mixed_run):
    assert [name for name, text in mixed_run["tables"].items() if "FFO" in text] == []
    assert any(name.startswith("ffo") for name in mixed_run["tables"])


def test_a_year_left_out_of_the_table_is_named(insur):
    analysis = insur_analysis(insur)
    block_ = analysis["real_estate"]["ffo"]
    block_["years"], block_["skipped"] = ["2022", "2024", "2025"], [2023]
    found = block(ffo_tables(analysis), "ffo")
    assert grid_rows(found)["Término"] == ["2022", "2024", "2025"]
    assert "No se muestra 2023: falta alguna cifra para calcularlo." in notes_of(found)


def test_the_table_is_after_the_one_of_the_block_and_a_general_company_has_none(mixed_run, general_run):
    names = [re.sub(r"_\d+$", "", n) for n in mixed_run["tables"]]
    assert names.index("metrics_real_estate") < names.index("ffo") < names.index("printed_measures")
    assert not [n for n in general_run["tables"] if n.startswith("ffo")]
    assert not [i for i in general_run["references"] if "ffo" in i]


def test_a_note_can_quote_the_ffo_and_its_multiples(mixed_run):
    analysis = ffo_analysis()
    stubs = accounts_stub()
    stubs["currency"] = "EUR"
    refs = build_references(analysis, stubs, graham_stub(), {"available": False})
    assert refs["metric.ffo"]["values"]["2025"]["text"] == "297,9 M EUR P½J"
    assert refs["metric.ffo_per_share"]["values"]["2025"]["text"] == "0,53 EUR P½J"
    assert refs["metric.vs_company"]["values"]["2025"]["text"] == "-28,8 M EUR P½J"
    assert refs["market.price_ffo"]["values"]["current"]["text"] == "22,7x QP½J"
    assert refs["market.payout_ffo"]["values"]["current"]["text"] == "79,2 % P½J"
    held = mixed_run["references"]
    assert "metric.ffo" in held and "market.price_ffo" not in held
    assert "FFO" not in " ".join(e["label"] for i, e in held.items())


def test_the_unknowns_name_the_terms_that_are_not_copied():
    stubs = accounts_stub()
    said = block(unknowns_tables(ffo_analysis(without={("impairments", 2025)}), stubs), "unknowns")
    # each row of the table names its figures apart, one after another
    named = {name for line in said.splitlines() if line.startswith("| ")
             for name in line.strip("| ").split(" | ")[1].split("; ")}
    assert {"Deterioros y otros cambios de valor", "FFO, calculado"} <= named


def test_a_table_that_does_not_fit_is_cut_between_the_ffo_and_what_is_compared_with_it(monkeypatch):
    monkeypatch.setattr(report, "paged", partial(report.paged, budget=30))  # a shorter page
    parts = ffo_tables(ffo_analysis())
    assert list(parts) == ["ffo_1", "ffo_2"]
    first, second = (list(grid_rows(t))[1:] for t in parts.values())
    assert first[-1] == "Impuesto sobre beneficios que queda dentro (gasto en positivo)"
    assert second[0] == "EPRA Earnings, según la empresa" and second[-1] == "Reparto / FFO, calculado"
    # the fixed sentences close the table once: in its last part
    head, tail = parts.values()
    assert not [s for s in (FFO_SAID, COPIED, THEIRS) if s in head]
    assert all(s in tail for s in (FFO_SAID, COPIED, THEIRS))


def test_a_comparison_with_no_figure_of_ours_says_why_once():
    found = block(ffo_tables(ffo_analysis(without={("jv_adjustments", 2025)})), "ffo")
    for label in ("El calculado menos el EPRA Earnings", "El calculado menos el de la empresa"):
        assert last(found)[label] == "—"
        assert len(footnotes_of(found, label)) == 1


def test_a_balance_without_minorities_says_there_are_none_without_a_mark():
    none_held = {**FFO_LINES, "minorities_bs": {2024: 0, 2025: 0}}
    found = block(ffo_tables(ffo_analysis(lines=none_held)), "ffo")
    assert grid_rows(found)["Parte de los socios minoritarios en esas partidas"] == ["no hay", "no hay"]


def test_the_ffo_stands_out_in_the_pdf_like_a_total():
    """Its row in bold under a rule, with the marks and the numbers of the notes left light."""
    row = "<tr><td>{}</td><td>1,0 <span class='mk'>P</span></td></tr>"
    html = (f"<style>{stylesheet({'company': 'x'}, 'y')}</style><div class='tbl t-ffo'><table><tbody>"
            + row.format("Parte") + row.format("<strong>FFO, calculado</strong>") + "</tbody></table></div>")
    sheet, = HTML(string=html).render().pages
    found = list(sheet._page_box.descendants())
    plain, total = ([c for c in r.descendants() if type(c).__name__ == "TableCellBox"]
                    for r in found if type(r).__name__ == "TableRowBox")
    assert [c.style["font_weight"] for c in plain] == [400, 400]
    assert [c.style["font_weight"] for c in total] == [700, 700]
    assert total[1].style["border_top_width"] > plain[1].style["border_top_width"]
    marks = [b for c in total for b in c.descendants() if getattr(b, "element_tag", "") == "span"]
    assert marks and {b.style["font_weight"] for b in marks} == {400}


def test_an_ffo_far_from_the_epra_earnings_is_warned():
    assert [w for w in ffo_analysis()["warnings"] if "EPRA" in w] == []  # 0.2 % away
    entries = [e for e in FFO_PRINTED if e["measure"] != "epra_earnings"]
    far = ffo_analysis(entries=[*entries, entry("epra_earnings", 2025, 270_000)])
    said, = [w for w in far["warnings"] if "EPRA" in w]
    assert said.startswith("2025: the FFO computed is 10.3 % over the EPRA Earnings")
    assert "sign" in said and "year" in said and "twice" in said
    assert said.endswith("a difference that stands is often the coupon of the hybrids")
    under = ffo_analysis(entries=[*entries, entry("epra_earnings", 2025, 320_000)])
    assert [w for w in under["warnings"] if "6.9 % under" in w]


def test_a_mixed_company_is_not_warned_about_the_epra_earnings(insur):
    absent = ("impairments", "financial_value_change", "tax_on_adjustments", "jv_adjustments",
              "hybrid_coupon")  # so that its FFO is computed
    analysis = insur_analysis(insur, [*INSUR_PRINTED, entry("epra_earnings", 2025, 1),
                                      *(entry(m, 2025, effect="absent") for m in absent)])
    far = analysis["real_estate"]["ffo"]["series"]["vs_epra_pct"]["2025"]["value"]
    assert float(far) > 1  # far more than 5 % from the EPRA Earnings
    assert [w for w in analysis["warnings"] if "EPRA" in w] == []
