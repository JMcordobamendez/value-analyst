"""The table «Qué descuenta el precio» printed: an owner taken through the command line to a PDF that
``check-note`` and ``check-pdf`` accept (spec of 2026-12-26, A1)."""

import json

import pytest
from pdf_support import Page, make_pdf
from test_acceptance_real_estate import AVERAGE, INSUR_PAGES, OWN_SHARES, document
from test_report_real_estate import INSUR_LEI, done, insur_store, record_totals, report_run, run
from test_skill_real_estate import PIECES, with_pieces
from test_skill_template import TEMPLATE, fill

from valor.marks import CELL_MARK, QUALITY_LINE, split_mark

OWNER_KIND = ("--kind", "property_owner", "--also", "none", "--kind-reason", "it lets buildings")
RECORDS = {"nav": "Net asset value of the parent owners 421,206",
           "nav_per_share": "Net asset value per share of the group 23.40",
           "net_initial_yield": "EPRA net initial yield of the portfolio 4.60"}
DEFINITION = "The figure is the one the company defines for its own buildings at the close"
BASIS = ("--basis", "nta", "--appraiser", "CBRE")


def record_value_measures(root):
    pages = [Page(title=f"Value of the year 2025, {measure}", years=None, note=DEFINITION,
                  rows=((*line.rsplit(" ", 1), None),)) for measure, line in RECORDS.items()]
    pdf = make_pdf(root / "value.pdf", pages)
    for number, (measure, line) in enumerate(RECORDS.items(), start=1):
        figure = line.rsplit(" ", 1)[1]
        more = {"nav": ("--scale", "thousands", "--holders", "parent", *BASIS),
                "nav_per_share": BASIS, "net_initial_yield": ()}[measure]
        done(root, "printed-measure", INSUR_LEI, "--measure", measure, "--fiscal-year", "2025", "--value",
             figure.replace(",", ""), *more, "--pdf", str(pdf), "--page", str(number), "--quote", line,
             "--definition", DEFINITION, "--definition-page", str(number), "--reason", "value note")


def record_count(root):
    """The count of shares of the company, without which no price is set against a value per share."""
    pdf = document(root / "count.pdf", INSUR_PAGES)
    done(root, "printed-measure", INSUR_LEI, "--measure", "diluted_shares", "--fiscal-year", "2025",
         "--value", "18335482", "--scale", "units", "--pdf", str(pdf), "--page", "53", "--quote", AVERAGE,
         "--reason", "note 13")
    done(root, "share-count", INSUR_LEI, "--pdf", str(pdf), "--page", "85", "--treasury-page", "86",
         "--ordinary", "18669031", "--treasury", "379093", "--as-of", "2025-12-31", "--quote",
         "está compuesto por 18.669.031 acciones de 2 euros de valor nominal", "--quote", OWN_SHARES,
         "--reason", "r")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("owner")
    insur_store(root, *OWNER_KIND)
    record_totals(root)
    record_value_measures(root)
    record_count(root)
    done(root, "quote", INSUR_LEI, "--price", "13.00", "--date", "2026-10-20", "--currency", "EUR",
         "--source", "Google Finance")
    found = report_run(root)
    found["judgements"]["restatements"] = []  # their filings are not in the frozen cache: nothing to cite
    path = root / "insur.json"
    path.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
    note = TEMPLATE
    note = with_pieces(note, PIECES["note-property-owner"].read_text(encoding="utf-8"))
    note_path = root / "insur.md"
    note_path.write_text(fill(note, found), encoding="utf-8")
    done(root, "render-note", str(note_path), str(path))
    done(root, "check-note", str(note_path), str(path))
    done(root, "render-pdf", str(note_path), str(path))
    code, out = run(root, "check-pdf", str(note_path.with_suffix(".pdf")), str(path))
    return found, code, out


def test_the_run_has_the_table_and_its_figures(built):
    found, _, _ = built
    table = found["tables"]["price_discount"]
    assert "| Rentabilidad inicial neta, según la empresa | 4,60 %" in table
    assert "cotización del 2026-10-20" in table and "balance a 2025-12-31" in table
    assert found["references"]["market.implied_yield"]["values"]["current"]["value"] is not None


def test_the_key_figures_keep_their_marks_in_a_line_and_the_legend_explains_them(built):
    found, _, _ = built
    table = found["tables"]["summary_figures"]
    (line,) = [x for x in table.splitlines() if x.startswith(f"- {QUALITY_LINE}")]
    said = {group.rsplit(", ", 1)[1] for group in line[len(QUALITY_LINE) + 2:].split("; ")}
    cells = [x.split(" | ")[1] for x in table.splitlines() if x.startswith("| ") and "| Cifra |" not in x]
    assert not [w for cell in cells for w in cell.split() if w != "—" and CELL_MARK.fullmatch(w)]
    printed = {entry["mark"] for entry in found["legend"]}
    assert said and all(set(split_mark(mark)) <= printed for mark in said)


def test_the_printed_note_passes_check_pdf(built):
    _, code, out = built
    assert code == 0, out
