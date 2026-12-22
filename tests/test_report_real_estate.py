"""What the report of a property company shows and leaves out (spec of real estate, C7 and E): the tagged
debt left out of every table, the tables of the block and of the recorded figures and their references."""

from __future__ import annotations

import io
import json
import shutil
from contextlib import redirect_stdout

import pytest
from pdf_support import make_pdf
from realestate_support import GENERAL, MIXED, OWNER
from test_printed import page
from test_realestate import INSUR_LEI, _cache

from valor.cli import main
from valor.labels import label_es
from valor.report import restatements_tables, without_tagged_debt
from valor.runfile import restated_figures

TAGGED = ("st_debt", "lt_debt", "lt_debt_current", "st_borrowings_total", "st_borrowings_other",
          "commercial_paper")
HAS_ROWS = ("st_debt", "lt_debt_current", "lt_debt")  # of the six, those Insur has figures of
NOTE = ("Las líneas de deuda etiquetadas no se muestran: en una empresa inmobiliaria pueden recoger solo "
        "una parte. Deuda financiera total, tomada del informe: ")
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
    assert "255,3 P½J (2024)" in line and "235,1 P½J (2025)" in line
    assert "sin anotar (2019-2023)" in line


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
