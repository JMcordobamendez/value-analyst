"""What the report of a property company shows and leaves out (spec of real estate, C7 and E): the tagged
debt left out of every table, the tables of the block and of the recorded figures and their references."""

from __future__ import annotations

import io
import json
import shutil
from contextlib import redirect_stdout
from datetime import date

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

from valor import reasons
from valor.analysis import AnalysisError
from valor.cli import main
from valor.compare import Entry, compare
from valor.fx import FxBook
from valor.labels import label_es
from valor.printed import catalogue
from valor.references import build_references
from valor.report import (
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
