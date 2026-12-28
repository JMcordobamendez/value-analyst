"""What the note says of a figure read in a picture (spec §7): the mark, the footnote with the sum that
holds it, and the gap with its reason once the accounts no longer hold it. Every figure is made up."""

from __future__ import annotations

import json
import shutil
import sqlite3

import pytest
from image_support import DEFINITION, Sheet, Table, image_pdf, reader
from test_report_real_estate import INSUR_LEI, block, done, insur_store, report_run, run

from valor.imagemeasure import recheck
from valor.report import image_note

BALANCE = Table(
    "Balance sheet by scope, December 2025",
    ("Group as reported 2025", "Share of associates", "Non controlling interest", "Combined 2025"),
    (("Investment properties at fair value", ("250,000", "1,000", "(2,000)", "249,000")),
     ("Cash and cash equivalents", ("83,795", "500", "(300)", "83,995"))), unit_text="In thousand euros")
YIELDS = Table("EPRA yields", ("2025", "2024"),
               (("Annualised net rents", ("377", "330")), ("Grossed up property", ("10,056", "9,500")),
                ("Net initial yield", ("3.75%", "3.28%"))), notes=("Excludes the building delivered",))
FILLER = "Every figure of this report is made up and stands for no company that there is at all"
MINORITY_SAID = "Inmuebles que corresponden a los socios minoritarios: leída en una imagen (p. 3)"
YIELD_SAID = "Rentabilidad inicial neta de los inmuebles, según la empresa: leída en una imagen (p. 2)"
BROKEN = "la cifra leída en una imagen ya no cuadra con las cuentas"


def folders(root, pdf, page, table, tag):
    def command(env, *argv):
        return run(root, *argv)

    return [str(reader(root, command, None, pdf, page, f"{tag}-{model}", model, table.reading()))
            for model in ("sonnet", "opus")]


@pytest.fixture(scope="module")
def recorded(tmp_path_factory):
    root = tmp_path_factory.mktemp("images")
    insur_store(root, "--kind", "property_owner", "--kind-reason", "it rents")
    text = ("Net asset value per share 15.36 as appraised by the valuer of the group",
            "Net asset value of the parent 286,000 as appraised by the valuer of the group",
            "The share capital is 18,669,031 ordinary shares at 31 December 2025",
            "The company held 0 treasury shares at 31 December 2025",
            "Weighted average diluted shares of 2025 18,669,031")
    pdf = image_pdf(root / "results.pdf", [Sheet(lines=(DEFINITION, FILLER, *text)), Sheet(table=YIELDS),
                                           Sheet(table=BALANCE)])
    shared = ("--fiscal-year", "2025", "--pdf", str(pdf), "--reason", "the results")
    done(root, "printed-measure", INSUR_LEI, "--measure", "nav_per_share", "--value", "15.36", "--page",
         "1", "--quote", text[0], "--basis", "nta", "--appraiser", "the valuer", "--definition", DEFINITION,
         "--definition-page", "1", *shared)
    done(root, "printed-measure", INSUR_LEI, "--measure", "nav", "--value", "286000", "--scale",
         "thousands", "--page", "1", "--quote", text[1], "--basis", "nta", "--appraiser", "the valuer",
         "--holders", "parent", "--definition", DEFINITION, "--definition-page", "1", *shared)
    done(root, "printed-measure", INSUR_LEI, "--measure", "diluted_shares", "--value", "18669031",
         "--scale", "units", "--page", "1", "--quote", text[4], *shared)
    done(root, "share-count", INSUR_LEI, "--pdf", str(pdf), "--page", "1", "--ordinary", "18669031",
         "--treasury", "0", "--as-of", "2025-12-31", "--quote", text[2], "--quote", text[3], "--reason",
         "the capital")
    done(root, "printed-measure", INSUR_LEI, "--measure", "net_initial_yield", "--value", "3.75", "--page",
         "2", "--readings", *folders(root, pdf, 2, YIELDS, "y"), "--cell", "Net initial yield|2025",
         "--ratio", "Annualised net rents / Grossed up property", "--definition", DEFINITION,
         "--definition-page", "1", *shared)
    done(root, "printed-measure", INSUR_LEI, "--measure", "minority_property", "--value", "2000", "--scale",
         "thousands", "--page", "3", "--readings", *folders(root, pdf, 3, BALANCE, "b"), "--cell",
         "Investment properties at fair value|Non controlling interest", "--sum-row",
         "Group as reported 2025; Share of associates; Non controlling interest = Combined 2025", "--anchor",
         "Cash and cash equivalents|Group as reported 2025=cash", *shared)
    done(root, "quote", INSUR_LEI, "--price", "12.00", "--date", "2026-12-23", "--currency", "EUR",
         "--source", "a broker")
    return root


def entry(**image):
    return {"measure": "net_initial_yield",
            "image": {"page": 38, "equations": ["377 / 10.056 = 3,75 %"], "range": ["3.74", "3.75"],
                      "anchor": None, "notes": [], **image}}


def test_the_footnote_of_a_percentage_says_there_was_no_anchor():
    assert image_note(entry()) == (
        "Leída en una imagen (p. 38). Cuadra con su tabla: 377 / 10.056 = 3,75 %. La cuenta admite de 3,74 "
        "a 3,75 %. Sin contraste con las cuentas")


def test_the_footnote_under_another_table_names_the_figure_and_keeps_the_pictures_notes_in_one_cell():
    said = image_note(entry(anchor={"line": "cash"}, notes=["Pro forma | restated"]), "La rentabilidad")
    assert said.startswith("La rentabilidad: leída en una imagen (p. 38).")
    assert said.endswith("Notas de la imagen: «Pro forma \\| restated»")
    assert "Sin contraste" not in said


def test_the_tables_say_the_figure_was_read_in_a_picture(recorded):
    made = report_run(recorded)
    printed = block(made["tables"], "printed_measures")
    assert "P½JI" in printed
    assert "Leída en una imagen (p. 3). Cuadra con su tabla: 250.000 + 1.000 − 2.000 = 249.000." in printed
    assert "Leída en una imagen (p. 2)" in printed and "Sin contraste con las cuentas" in printed
    assert "«Excludes the building delivered»" in printed
    discount = block(made["tables"], "price_discount")
    assert MINORITY_SAID in discount and YIELD_SAID in discount
    assert "JI" in discount  # what is computed from it carries the mark too
    taken = next(line for line in discount.splitlines() if "se han quitado" in line)
    assert "se han quitado 2,0 millones de EUR (" in taken
    assert " %) (leído en una imagen), la parte de los socios minoritarios" in taken
    assert "La cuenta admite de 1.998 a 2.002 miles" in printed  # the value beside it is in millions
    assert "I" in {item["mark"] for item in made["legend"]}


def restated(recorded, tmp_path, sql):
    root = tmp_path / "restated"
    shutil.copytree(recorded, root)
    with sqlite3.connect(root / "valor.sqlite") as db:
        assert db.execute(f"{sql} WHERE line_item = 'cash' AND fiscal_year = 2025").rowcount >= 1
    return report_run(root)


@pytest.mark.parametrize("sql", ["UPDATE fact SET value = '90000000'", "DELETE FROM fact"],
                         ids=["restated", "no longer tagged"])
def test_a_broken_anchor_takes_the_figure_away_and_the_report_still_runs(recorded, tmp_path, sql):
    made = restated(recorded, tmp_path, sql)
    unknowns = block(made["tables"], "unknowns")  # the table of the discount is gone with its figures
    assert BROKEN in unknowns
    printed = block(made["tables"], "printed_measures")
    assert BROKEN in printed
    assert "Cuadra con su tabla: 250.000" not in printed  # nothing still says the figure holds
    assert MINORITY_SAID not in block(made["tables"], "price_discount")


def test_a_run_of_the_text_alone_says_nothing_of_pictures(recorded, tmp_path):
    root = tmp_path / "text"
    shutil.copytree(recorded, root)
    with sqlite3.connect(root / "valor.sqlite") as db:
        assert db.execute("UPDATE printed_measure SET image = NULL").rowcount >= 2
    made = json.dumps(report_run(root)["tables"], ensure_ascii=False)
    assert "en una imagen" not in made and "½JI" not in made


@pytest.mark.parametrize("scale, said", [("units", ""), ("thousands", " miles"), ("millions", " millones"),
                                         ("billions", " miles de millones")])
def test_the_footnote_of_an_amount_says_the_scale_of_its_range(scale, said):
    amount = {**entry(scale=scale, range=["1998", "2002"], anchor={"line": "cash"}),
              "measure": "minority_property"}
    assert image_note(amount).endswith(f"La cuenta admite de 1.998 a 2.002{said}")


def test_the_entries_of_the_run_still_hold(recorded):
    entries = [e for e in report_run(recorded)["judgements"]["printed_measures"] if e.get("image")]
    assert [recheck(e) for e in entries] == [[], []]  # what check-delivery reads
