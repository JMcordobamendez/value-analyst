"""«Lo que no sé» starts with what the engine does not know: the figures without a value and the notes of
judgement it left on the figures that have one, explained, grouped, with their years (Plan 4)."""

from valor.report import (
    BLOCK_BUDGET,
    TABLE_ORDER,
    UNKNOWNS_WRAP,
    block_lines,
    table_base,
    unknowns_tables,
    year_ranges,
)


def cell(value=None, reason=None, notes=()):
    return {"value": value, "reason": reason, "notes": list(notes), "mark": "✓" if value else "—"}


def test_the_years_are_runs_and_a_gap_is_not_hidden():
    assert year_ranges([2016, 2014, 2015, 2019]) == "2014-2016, 2019"
    assert year_ranges([2020]) == "2020" and year_ranges([]) == "—"


def test_a_gap_of_the_accounts_and_a_judgement_of_the_metrics_are_explained_with_their_years():
    accounts = {"lines": [{"label": "Fondo de comercio", "values": {
        "2019": cell(reason="no_mapping"), "2020": cell(reason="no_mapping"), "2021": cell("5"),
        "2022": cell(reason="not_tagged")}}]}
    analysis = {"series": {"cash": {"maintenance_capex": {
        "2021": cell("3", notes=["floor_binds"]), "2022": cell("4", notes=["floor_binds"]),
        "2023": cell("4")}}}, "averages": {"roic": {"last5": cell(reason="insufficient_history:roic")}}}
    (block,) = unknowns_tables(analysis, accounts).values()
    assert ("| un concepto del informe sin mapear a la línea | Fondo de comercio | 2019-2020 | "
            "no_mapping |") in block
    assert ("| el capex de mantenimiento lo fija el suelo de la mitad de la depreciación | Capex de "
            "mantenimiento | 2021-2022 | floor_binds |") in block
    assert ("| historia insuficiente: no hay años bastantes para calcularla | ROIC medio (5 años) | — "
            "| insufficient_history |") in block


def test_figures_with_the_same_explanation_and_years_share_a_row():
    analysis = {"series": {"returns": {"roe": {"2014": cell(reason="insufficient_history:roe")},
                                       "roce": {"2014": cell(reason="insufficient_history:roce")}}},
                "averages": {}}
    (block,) = unknowns_tables(analysis, {"lines": []}).values()
    assert ("| historia insuficiente: no hay años bastantes para calcularla | ROE; ROCE | 2014 | "
            "insufficient_history |") in block
    assert "not_tagged" not in block  # a plain absence is the accounts' own footnote, not a gap


def test_nothing_to_say_is_no_table_and_the_table_is_in_the_report_order():
    assert unknowns_tables({"series": {}, "averages": {}}, {"lines": []}) == {}
    assert TABLE_ORDER[-1] == "unknowns"


def test_apple_has_its_table_of_what_the_engine_does_not_know_and_each_part_fits_a_page(aapl_world):
    parts = [b for n, b in aapl_world.run["tables"].items() if table_base(n) == "unknowns"]
    assert parts and all("| Por qué | Cifras | Años | Código |" in b for b in parts)
    assert all(block_lines(b, UNKNOWNS_WRAP) <= BLOCK_BUDGET for b in parts)
    assert any("| el capex de mantenimiento lo fija el suelo" in b for b in parts)


def test_a_heading_goes_with_the_portrait_table_it_introduces():
    """Before a long portrait table (``unknowns`` is one), a heading left at the foot of a page would be
    its last line (``heading_ends_page``): it travels with the table in a block that is never broken."""
    from valor.pdfreport import body_html

    block = "<!-- valor-table:t -->\n**T**\n\n| a | b |\n|---|---:|\n| x | 1,0 ✓ |\n<!-- /valor-table:t -->"
    html = body_html(f"Texto.\n\n### El título\n\n{block}\n", allow_wide=True)
    assert '<div class="keep"><h3>El título</h3>' in html and html.index("Texto.") < html.index("keep")
