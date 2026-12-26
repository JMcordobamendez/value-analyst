"""The ``overrides`` table: the judgement the sheet of the note lists, with what each one did."""

import re

from test_report import accounts_stub, compare_stub, full_analysis, graham_stub, latest_stub

from valor.report import (
    BLOCK_BUDGET,
    OVERRIDE_WRAP,
    TABLE_ORDER,
    block_lines,
    overrides_tables,
    report_tables,
)

APPLIED = {"id": 3, "key": "acme:SubscriptionRevenue", "line": "Revenue", "from": "2019-09-30",
           "to": "2023-09-30", "semantic": False, "reason": "Tagged as an extension of us-gaap",
           "figures": 5, "effect": "applied", "why": None}
NO_FIGURE_ES = ("ninguna cifra lo usa: el concepto no figura en el informe para esta línea, unidad y "
                "rango de años (revisa su ortografía y los años que abarca), o la empresa no se ha "
                "descargado desde entonces")
KEPT_ES = ("deshecho, pero las cifras guardadas conservan el valor que dio: hay que volver a descargar las "
           "cuentas antes de imprimir el informe")
IDLE = {**APPLIED, "id": 4, "key": "acme:Typo", "semantic": True, "figures": 0, "effect": "no_effect",
        "why": "no figure uses it: check its spelling", "reason": "Wrong spelling"}
CELL_SPLIT = re.compile(r"(?<!\\)\|")

PINNED = "\n".join([
    "<!-- valor-table:overrides -->",
    "**Clasificación de partidas de las cuentas hecha a mano (J)**",
    "",
    "| N.º | Clave | Línea | Periodo | Semántico | Efecto | Justificación |",
    "|---|---|---|---|---|---|---|",
    "| 1 | acme:SubscriptionRevenue | Revenue | 2019-09-30 a 2023-09-30 | no | aplicado en 5 cifras "
    "| Tagged as an extension of us-gaap |",
    "| 2 | acme:Typo | Revenue | 2019-09-30 a 2023-09-30 | sí | sin efecto [1] | Wrong spelling |",
    "",
    f"- [1] {NO_FIGURE_ES}",
    "- Las clasificaciones vigentes y, hasta que se vuelvan a descargar las cuentas, las retiradas cuyas "
    "cifras aún las llevan; «semántico» es la que cambia lo que significa la cifra, no solo su nombre; el "
    "veredicto del interrogatorio va en la nota, no aquí",
    "<!-- /valor-table:overrides -->"])


def test_no_override_in_force_means_no_table():
    assert overrides_tables([]) == {}


def test_an_override_is_a_row_with_its_range_its_effect_and_its_justification():
    assert overrides_tables([APPLIED, IDLE]) == {"overrides": PINNED}


RETIRED = {**APPLIED, "id": 5, "figures": 3, "effect": "removed",
           "why": "undone, but the stored figures keep the value it gave"}


def test_a_retired_override_whose_figures_still_carry_it_is_listed_as_retired():
    table = overrides_tables([APPLIED, RETIRED])["overrides"]
    assert "| 2 | acme:SubscriptionRevenue | Revenue | 2019-09-30 a 2023-09-30 | no " \
           "| retirado: 3 cifras lo llevan aún [1] | Tagged as an extension of us-gaap |" in table
    assert f"- [1] {KEPT_ES}" in table
    one = overrides_tables([{**RETIRED, "figures": 1}])["overrides"]
    assert "retirado: 1 cifra lo lleva aún [1]" in one


def test_one_figure_is_not_written_in_the_plural():
    table = overrides_tables([{**APPLIED, "figures": 1}])["overrides"]
    assert "aplicado en 1 cifra |" in table and "en 1 cifras" not in table


def test_a_pipe_in_the_justification_does_not_add_a_column():
    text = overrides_tables([{**APPLIED, "reason": "a | b"}])["overrides"]
    rows = [line for line in text.splitlines() if line.startswith("| ")]
    assert "a \\| b" in rows[1]
    assert {len(CELL_SPLIT.split(line)) for line in rows} == {9}  # 7 cells between 8 bars + the ends


def test_a_justification_cannot_open_an_html_comment():
    text = overrides_tables([{**APPLIED, "reason": "see <!-- valor-table:x -->"}])["overrides"]
    assert text.count("<!--") == 2  # the opening and closing anchors of the table, nothing else


def test_a_long_list_is_cut_into_complete_tables_that_fit_a_page():
    many = [{**APPLIED, "id": n} for n in range(1, 61)]
    tables = overrides_tables(many)
    assert list(tables) == ["overrides_1", "overrides_2", "overrides_3", "overrides_4"]  # two lines a row
    assert all(block_lines(block, OVERRIDE_WRAP) <= BLOCK_BUDGET for block in tables.values())
    assert sum(block.count("| acme:SubscriptionRevenue |") for block in tables.values()) == 60
    assert all(block.count("| N.º |") == 1 for block in tables.values())  # each part has its header
    numbers = [int(line.split(" | ")[0].strip("| ")) for block in tables.values()
               for line in block.splitlines() if line.startswith("| ") and "acme:" in line]
    assert numbers == list(range(1, 61))  # the rows are numbered across the parts


def test_a_long_justification_weighs_by_the_lines_it_takes_and_cuts_the_table_before_a_page_overflows():
    long = " ".join(f"palabra{n:03d}" for n in range(140))  # 1.400 characters
    items = [{**APPLIED, "id": n, "reason": long} for n in range(1, 4)]
    tables = overrides_tables(items)
    assert list(tables) == ["overrides_1", "overrides_2", "overrides_3"]  # one each: 50 lines apiece
    assert all(block.count("| acme:SubscriptionRevenue |") == 1 for block in tables.values())
    short = overrides_tables([{**APPLIED, "id": n, "reason": "corta"} for n in range(1, 4)])
    assert list(short) == ["overrides"]  # a short one is a row, as before
    one = tables["overrides_1"]
    assert block_lines(one) < BLOCK_BUDGET < block_lines(one, OVERRIDE_WRAP)  # the old count saw a row


def test_the_table_comes_right_after_the_summary_figures_when_there_are_overrides():
    args = (full_analysis(), accounts_stub(), graham_stub(), latest_stub(), compare_stub())
    assert list(report_tables(*args, [APPLIED]))[:2] == ["summary_figures", "overrides"]
    assert "overrides" not in report_tables(*args)  # none in force, no table
    assert TABLE_ORDER[:2] == ("summary_figures", "overrides")


def test_with_overrides_of_more_than_one_company_the_table_says_whose_each_one_is():
    own = {**APPLIED, "company": "Acme"}
    peer = {**IDLE, "company": "Beta"}
    lines = overrides_tables([own, peer])["overrides"].splitlines()
    assert "| N.º | Empresa | Clave | Línea | Periodo | Semántico | Efecto | Justificación |" in lines
    assert any(line.startswith("| 1 | Acme | acme:SubscriptionRevenue |") for line in lines)
    assert any(line.startswith("| 2 | Beta | acme:Typo |") for line in lines)
    assert "Empresa" not in overrides_tables([own, {**APPLIED, "id": 9, "company": "Acme"}])["overrides"]
