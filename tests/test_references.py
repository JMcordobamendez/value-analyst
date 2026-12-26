"""The quotable figures of a run: ids, the text a sentence gets, and the refusals."""

import re
from decimal import Decimal

import pytest
from summary_support import with_marks

from valor.references import (
    CURRENT,
    RefError,
    build_references,
    candidates,
    caveats,
    inline_text,
    resolve,
)
from valor.report import (
    BALANCE_ROWS,
    KINDS,
    LATEST_MARKET_ROWS,
    METRIC_GROUPS,
    STABILITY_ROWS,
    spanish,
    table_base,
)

D = Decimal


def cell(value, mark="✓", reason=None, **extra):
    if value is None:
        return {"value": None, "mark": "—", "reason": reason or "not_tagged"}
    return {"value": D(str(value)), "mark": mark, **extra}


@pytest.mark.parametrize("value, kind, unit, text", [
    ("394328000000", "millions", "currency", "394.328,0 M USD ✓"),
    ("0.1534", "pct", "", "15,3 % ✓"),
    ("1.25", "times", "", "1,3x ✓"),
    ("6.11", "plain", "per_share", "6,11 USD ✓"),
    ("15552752000", "millions", "shares", "15.552,8 M acc. ✓"),
    ("-12000000", "net_millions", "currency", "Caja neta 12,0 M USD ✓"),
    ("12000000", "net_millions", "currency", "12,0 M USD ✓"),
    ("0.0004", "pct", "", "<0,1 % ✓"),
])
def test_a_figure_reads_as_number_unit_and_mark(value, kind, unit, text):
    assert inline_text(cell(value), kind, unit, "USD") == text


def test_a_figure_without_a_value_has_no_text():
    assert inline_text(cell(None), "millions", "currency", "USD") is None
    assert inline_text(None, "millions", "currency", "USD") is None


def test_a_count_has_neither_unit_nor_mark():
    assert inline_text({"value": D(3), "mark": ""}, "int", "", "USD") == "3"


def test_what_the_engine_says_about_a_figure_is_beside_it_not_inside_the_sentence():
    zero = cell("5000000", "✓J", notes=["assumed_zero:minorities_bs@2023"])
    assert inline_text(zero, "millions", "currency", "USD") == "5,0 M USD ✓J"
    assert caveats(zero, "millions") == ["tratada como 0: Minoritarios"]
    assert caveats(cell("5000000"), "millions") == []
    assert caveats(cell(None), "millions") == []


def stubs(years=(2022, 2023)):
    ys = [str(y) for y in years]
    accounts = {"currency": "USD", "fiscal_years": list(years), "lines": [
        {"line_item": "revenue", "label": "Ventas", "statement": "is", "unit": "currency",
         "values": {"2022": cell("100000000"), "2023": cell("120000000")}},
        {"line_item": "eps_diluted", "label": "BPA diluido", "statement": "is", "unit": "per_share",
         "values": {"2022": cell("1.5"), "2023": cell(None, reason="not_tagged")}}]}
    series = {group: {key: {y: cell("0.1") for y in ys} for key, _, _ in rows}
              for _, (_, group, rows) in METRIC_GROUPS.items()}
    series["per_share"]["eps_diluted"]["2023"] = cell("1.6")
    analysis = {
        "currency": "USD", "fiscal_years": list(years), "series": series,
        "averages": {"roce": {"last5": cell("0.2"), "full": cell("0.18")},
                     "roic": {"last5": cell("0.15"), "full": cell(None)}},
        "stability": {key: {part: cell("0.05") for part in ("stdev", "min", "max")}
                      for key, _ in STABILITY_ROWS},
        "market": {"price": cell("250", "Q"), "market_cap": cell("3500000000000", "Q"),
                   "ev": {"adjusted": cell("3600000000000", "Q")},
                   "ratios": {"per": cell("30", "Q"), "ev_ebit": cell("25", "Q"),
                              "price_book": cell("40", "Q")},
                   "yields": {"fcf_yield_adjusted_last5": cell("0.03", "Q")}}}
    graham = {"passed": 3, "covered": 1, "failed": 2, "unknown": 1, "of": 7}
    return analysis, accounts, graham, {"available": False}


def test_every_kind_of_figure_has_an_id_with_its_namespace():
    refs = build_references(*stubs())
    assert {"line.revenue", "metric.roce", "avg.roce.last5", "stability.roic.stdev", "market.price",
            "market.ev_adjusted", "market.per", "market.fcf_yield_adjusted_last5",
            "graham.passed", "graham.of"} <= set(refs)
    assert list(refs) == sorted(refs)  # the same data always gives the same file
    assert not [i for i in refs if i.startswith("latest.")]  # no interim report, no latest


def test_a_figure_per_year_has_a_column_for_each_year_and_the_others_one_current_value():
    refs = build_references(*stubs())
    assert refs["line.revenue"]["series"] and list(refs["line.revenue"]["values"]) == ["2022", "2023"]
    assert not refs["market.price"]["series"] and list(refs["market.price"]["values"]) == [CURRENT]
    assert refs["line.revenue"]["values"]["2023"] == {
        "value": "120000000", "mark": "✓", "text": "120,0 M USD ✓", "caveats": [], "reason": None}
    assert refs["line.revenue"]["scale"] == "1000000" and refs["line.revenue"]["unit"] == "M USD"


def test_a_missing_figure_keeps_the_reason_of_the_engine():
    gap = build_references(*stubs())["line.eps_diluted"]["values"]["2023"]
    assert gap["value"] is None and gap["text"] is None and gap["reason"] == "not_tagged"


def test_a_share_count_is_quoted_in_shares_and_not_in_money():
    refs = build_references(*stubs())
    assert refs["metric.shares_diluted"]["unit"] == "M acc."
    assert refs["metric.eps_diluted"]["unit"] == "USD"
    assert refs["metric.shares_change"]["unit"] == "%"


def test_the_metrics_of_the_report_have_one_id_each():
    keys = [key for _, (_, _, rows) in METRIC_GROUPS.items() for key, _, _ in rows]
    assert len(keys) == len(set(keys))  # `metric.<key>` would otherwise hide one of two figures


def test_the_latest_period_is_quotable_when_there_is_one():
    analysis, accounts, graham, _ = stubs()
    line = {"revenue": {"current": cell("109417000000"), "prior": cell("94036000000"),
                        "change": cell("0.1635")}}
    latest = {"available": True, "currency": "USD", "quarter": {"lines": line}, "year_to_date": None,
              "ltm": {"lines": {"revenue": cell("466823000000")}},
              "balance_sheet": {"date": "2026-06-27", "reason": "no_balance_sheet"},
              "market": {key: cell(None) for key, _, _ in LATEST_MARKET_ROWS}}
    refs = build_references(analysis, accounts, graham, latest)
    assert refs["latest.quarter.revenue.current"]["values"][CURRENT]["text"] == "109.417,0 M USD ✓"
    assert refs["latest.quarter.revenue.change"]["values"][CURRENT]["text"] == "16,4 % ✓"
    assert refs["latest.ltm.revenue"]["values"][CURRENT]["value"] == "466823000000"
    assert not [i for i in refs if i.startswith("latest.ytd")]


def test_the_ltm_ratios_and_the_interim_balance_are_quotable_too():
    analysis, accounts, graham, _ = stubs()
    latest = {"available": True, "currency": "USD", "quarter": {"lines": {}}, "year_to_date": None,
              "ltm": {"lines": {}},
              "balance_sheet": {"date": "2026-06-27", "net_debt": cell("-12000000000"),
                                "liquid": cell("48000000000"), "current_ratio": cell("1.1")},
              "market": {"shares": cell("15000000000"), "market_cap": cell("3700000000000", "Q"),
                         "per_cap_ltm": cell("33", "Q"), "adjusted_ev": cell("3690000000000", "Q"),
                         "ev_ebit_ltm": cell("29", "Q"), "ev_with_leases": cell("3690000000000", "Q"),
                         "fcf_yield_ltm": cell("0.05", "Q")}}
    refs = build_references(analysis, accounts, graham, latest)
    assert refs["latest.market.fcf_yield_ltm"]["values"][CURRENT]["text"] == "5,0 % Q"
    assert refs["latest.market.shares"]["values"][CURRENT]["text"] == "15.000,0 M acc. ✓"
    assert refs["latest.balance.net_debt"]["values"][CURRENT]["text"] == "Caja neta 12.000,0 M USD ✓"
    gap = refs["latest.balance.financial_debt"]["values"][CURRENT]  # the balance has no such row
    assert gap["value"] is None and gap["reason"] == "not_computed"
    assert {i for i in refs if i.startswith(("latest.balance.", "latest.market."))} == {
        *(f"latest.balance.{key}" for key, _, _ in BALANCE_ROWS),
        *(f"latest.market.{key}" for key, _, _ in LATEST_MARKET_ROWS)}


def test_a_balance_the_record_does_not_have_gives_every_row_its_reason():
    analysis, accounts, graham, _ = stubs()
    latest = {"available": True, "currency": "USD", "quarter": {"lines": {}}, "year_to_date": None,
              "ltm": {"lines": {}}, "balance_sheet": {"date": "2026-06-27", "reason": "no_balance_sheet"},
              "market": {key: cell(None) for key, _, _ in LATEST_MARKET_ROWS}}
    refs = build_references(analysis, accounts, graham, latest)
    assert refs["latest.balance.liquid"]["values"][CURRENT]["reason"] == "no_balance_sheet"


def test_a_name_that_is_unique_without_its_namespace_stands_for_its_id():
    refs = build_references(*stubs())
    assert candidates(refs, "revenue") == ["line.revenue"]
    assert candidates(refs, "line.revenue") == ["line.revenue"]
    assert candidates(refs, "roce.last5") == ["avg.roce.last5"]
    assert candidates(refs, "per") == ["market.per"]
    assert candidates(refs, "nothing") == []
    assert resolve(refs, "revenue", "2023")[0] == "line.revenue"
    assert resolve(refs, "per", None)[1]["text"] == "30,0x Q"


@pytest.mark.parametrize("name, year, code", [
    ("nothing", "2023", "unknown_reference"),
    ("eps_diluted", "2023", "ambiguous_reference"),   # a line and a metric of the same name
    ("line.revenue", None, "year_required"),
    ("market.price", "2023", "year_not_applicable"),
    ("line.revenue", "2031", "year_not_available"),
    ("line.eps_diluted", "2023", "reference_without_value"),
    ("avg.roic.full", None, "reference_without_value"),
])
def test_a_reference_that_cannot_be_resolved_says_why_with_a_code(name, year, code):
    with pytest.raises(RefError) as err:
        resolve(build_references(*stubs()), name, year)
    assert err.value.code == code


def test_the_message_of_an_ambiguous_name_lists_the_ids_and_that_of_a_gap_gives_the_reason():
    refs = build_references(*stubs())
    with pytest.raises(RefError, match=r"line\.eps_diluted, metric\.eps_diluted"):
        resolve(refs, "eps_diluted", "2023")
    with pytest.raises(RefError, match=r"not_tagged.*missing in the text"):
        resolve(refs, "line.eps_diluted", "2023")


# ---- the references are the cells of the tables (round 1, I1) ---------------------------------

UNITS = (" M USD", " M acc.", " USD")
# counts the tables write as a sentence, not as a cell
NOT_IN_A_TABLE = ("graham.",)


def is_range_end(ref_id: str) -> bool:
    """An end of the range of a yield of the normalised FCF (Plan 9). The market table prints the two ends
    of a range in ONE cell («15,0 % QE (2019) – 18,9 % QE (2023)»), so an end alone is never a cell: it is
    checked as part of its range row (``test_the_text_of_each_range_end_is_inside_its_printed_range_row``)."""
    return (ref_id.startswith(("market.fcf_normalised_", "market.fcf_simple_yield_"))
            and "_range_" in ref_id)


def _cells(tables: dict) -> set[str]:
    cells = set()
    for table in tables.values():
        for line in table.split("\n"):
            if not line.startswith("|") or set(line) <= set("|- :"):
                continue
            for cell in line.strip().strip("|").split("|"):
                cells.add(re.sub(r"\s*\[\d+\]", "", cell).strip())
    return cells


def _printed(tables: dict) -> set[str]:
    """The cells of the tables, and each key figure with the mark its closing line gives it."""
    return _cells(tables) | {re.sub(r"\s*\[\d+\]", "", cell)
                             for cell in with_marks(tables["summary_figures"]).values()}


def test_every_quotable_text_is_a_cell_of_the_printed_tables(aapl_world):
    run = aapl_world.run
    cells = _printed(run["tables"])
    checked, bad = 0, []
    for ref_id, entry in run["references"].items():
        if (ref_id.startswith(NOT_IN_A_TABLE) or is_range_end(ref_id)
                or (ref_id.startswith("avg.") and ref_id.endswith(".full"))):
            continue  # no table prints a count of Graham tests or a full-window average
        for year, value in entry["values"].items():
            if value["text"] is None:
                continue
            text = value["text"]
            for unit in UNITS:
                text = text.replace(unit, "")
            checked += 1
            if text not in cells:
                bad.append((ref_id, year, value["text"]))
    assert checked > 900 and not bad, bad[:5]


def test_the_five_normalised_yields_are_quotable_and_are_cells_of_the_market_table(aapl_world):
    cells = _cells({"market": "\n".join(t for n, t in aapl_world.run["tables"].items()
                                 if table_base(n) == "market")})
    for key in ("fcf_normalised_yield_adjusted", "fcf_normalised_yield_adjusted_with_leases",
                "fcf_normalised_yield_conservative", "fcf_normalised_total_capex_yield_adjusted",
                "fcf_normalised_total_capex_yield_conservative"):
        text = aapl_world.run["references"][f"market.{key}"]["values"][CURRENT]["text"]
        assert text is not None and text.replace(" USD", "") in cells, (key, text)


def test_nothing_the_tables_do_not_print_as_a_cell_escapes_the_cell_test_but_the_exempt(aapl_world):
    """What is not a cell of a table is only the counts of Graham, the full-window averages and the two ends
    of a range (printed together in one cell): the exemption of
    ``test_every_quotable_text_is_a_cell_of_the_printed_tables``. An end may equal a cell by chance (the
    high end of the last year is the headline), so the exemption can be wider than the figures, never
    narrower, and it only names those ends."""
    run = aapl_world.run
    cells = _printed(run["tables"])
    not_a_cell = set()
    for ref_id, entry in run["references"].items():
        for value in entry["values"].values():
            text = value["text"]
            for unit in UNITS:
                text = (text or "").replace(unit, "")
            if value["text"] is not None and text not in cells:
                not_a_cell.add(ref_id)
    exempt = {i for i in run["references"] if i.startswith(NOT_IN_A_TABLE) or is_range_end(i)
              or (i.startswith("avg.") and i.endswith(".full"))}
    assert not_a_cell and not_a_cell <= exempt
    ends = {i for i in run["references"] if is_range_end(i)}
    assert ends and all(i.endswith(("_range_low", "_range_high")) for i in ends)


def test_the_text_of_each_range_end_is_inside_its_printed_range_row(aapl_world):
    refs = aapl_world.run["references"]
    ranges = [line for name, text in aapl_world.run["tables"].items() if table_base(name) == "market"
              for line in text.splitlines() if line.startswith("| Rango en ")]
    lows = [i for i in refs if is_range_end(i) and i.endswith("_range_low")]
    assert len(lows) == 4  # the adjusted and the conservative yield of both flows; Apple has no own cash
    for low_id in lows:
        low = refs[low_id]["values"][CURRENT]["text"]
        high = refs[low_id.removesuffix("low") + "high"]["values"][CURRENT]["text"]
        assert low is not None and high is not None, low_id
        found = [row for row in ranges if low in row and high in row]
        assert found, (low_id, low, high)
        assert all(row.index(low) < row.index(high) for row in found)


def test_the_stored_value_is_the_figure_the_text_rounds(aapl_world):
    bad = []
    for ref_id, entry in aapl_world.run["references"].items():
        places = KINDS[entry["kind"]][1]
        for year, value in entry["values"].items():
            if value["value"] is None:
                continue
            shown = spanish(abs(Decimal(value["value"]) / Decimal(entry["scale"])), places)
            if shown not in value["text"]:
                bad.append((ref_id, year, value["value"], value["text"]))
    assert not bad, bad[:5]


def test_apple_has_the_year_to_date_block_and_both_sides_of_a_change(aapl_world):
    ids = aapl_world.run["references"]
    assert any(i.startswith("latest.ytd.") for i in ids)
    assert any(i.startswith("latest.quarter.") and i.endswith(".prior") for i in ids)
    assert any(i.startswith("latest.ytd.") and i.endswith(".prior") for i in ids)


def test_the_net_float_is_a_quotable_figure_only_for_a_company_with_client_funds():
    analysis, accounts, graham, latest = stubs()
    assert "metric.client_float" not in build_references(analysis, accounts, graham, latest)
    analysis["series"]["solidity"]["client_float"] = {"2022": cell("-5000000"), "2023": cell("-6000000")}
    entry = build_references(analysis, accounts, graham, latest)["metric.client_float"]
    assert entry["label"] == "Float neto (fondos de clientes − obligaciones)"


def test_a_simple_yield_the_tables_do_not_print_is_not_quotable():
    analysis, accounts, graham, latest = stubs()
    analysis["market"]["yields"] |= {"fcf_yield_conservative_last5": cell("0.06"),
                                     "fcf_simple_yield_adjusted_last5": cell("0.05", "QJ"),
                                     "fcf_simple_yield_conservative_last5": cell("0.04", "Q")}
    refs = build_references(analysis, accounts, graham, latest)
    assert "market.fcf_yield_adjusted_last5" in refs
    assert not [i for i in refs if i.startswith("market.fcf_simple")]


def test_a_simple_yield_the_market_table_draws_is_quotable():
    analysis, accounts, graham, latest = stubs()
    yields = analysis["market"]["yields"]
    yields["fcf_yield_adjusted_last5"] = cell(None, reason="missing_input:dep_ppe@2024(note_only)")
    yields["fcf_simple_yield_adjusted_last5"] = cell("0.05", "QJ")
    refs = build_references(analysis, accounts, graham, latest)
    assert "market.fcf_simple_yield_adjusted_last5" in refs


def test_the_paid_interest_cover_row_the_solidity_table_draws_is_quotable():
    analysis, accounts, graham, latest = stubs()
    solidity = analysis["series"]["solidity"]
    gap = "missing_input:interest_expense_debt@2023(note_only)"
    solidity["interest_cover"]["2023"] = cell(None, reason=gap)
    solidity["interest_cover_paid"] = {"2022": cell("7", "✓J"), "2023": cell("8", "✓J")}
    refs = build_references(analysis, accounts, graham, latest)
    assert "metric.interest_cover_paid" in refs
    assert refs["metric.interest_cover_paid"]["label"] == "Cobertura de intereses (sobre intereses pagados)"
    del solidity["interest_cover_paid"]
    assert "metric.interest_cover_paid" not in build_references(analysis, accounts, graham, latest)


def test_the_text_of_each_range_end_is_inside_its_printed_range_row_with_own_cash():
    from test_analysis import company
    from test_analysis_fcf_yields import ENTRY
    from test_analysis_fcf_yields import run as yields_run

    from valor.report import market_tables

    analysis = yields_run(company=company(own_cash={"2023": ENTRY}))
    _, accounts, graham, latest = stubs()
    refs = build_references(analysis, accounts, graham, latest)
    ranges = [line for text in market_tables(analysis).values()
              for line in text.splitlines() if line.startswith("| Rango en ")]
    lows = [i for i in refs if is_range_end(i) and i.endswith("_range_low")]
    assert len(lows) == 8  # the adjusted and the conservative yield of both flows, with and without own cash
    for low_id in lows:
        low = refs[low_id]["values"][CURRENT]["text"]
        high = refs[low_id.removesuffix("low") + "high"]["values"][CURRENT]["text"]
        assert low is not None and high is not None, low_id
        found = [row for row in ranges if low in row and high in row]
        assert found, (low_id, low, high)
        assert all(row.index(low) < row.index(high) for row in found)


def test_the_references_of_the_simple_yield_of_the_year_read_as_the_cells_the_market_table_prints():
    """The third rung of the first page: the simple FCF of the year stands in for a normalised yield that
    has no figure. The ids and their text are the printed cells of the row and of its range row."""
    from test_analysis import company
    from test_analysis_fcf_yields import ENTRY
    from test_analysis_fcf_yields import run as yields_run
    from test_report_fcf import third_link

    from valor.report import market_tables

    analysis = third_link(yields_run(company=company(own_cash={"2023": ENTRY})))
    _, accounts, graham, latest = stubs()
    refs = build_references(analysis, accounts, graham, latest)
    printed = [line for text in market_tables(analysis).values() for line in text.splitlines()]
    expected = {  # id -> (label of its row, the range row that goes with it, the figure, low, high)
        "fcf_simple_yield_adjusted_year":
            ("Rentabilidad FCF simple sobre VE ajustado (2023) (toda la caja) |",
             "Rango en 5 ejercicios (toda la caja) |",
             "7,3 % Q", "6,4 % Q", "8,0 % Q"),
        "fcf_simple_yield_conservative_year":
            ("Rentabilidad FCF simple sobre VE conservador (2023) (toda la caja) |",
             "Rango en 5 ejercicios (toda la caja) |",
             "6,1 % Q", "5,0 % Q", "6,9 % Q"),
        "fcf_simple_yield_adjusted_own_cash_year":
            ("Rentabilidad FCF simple sobre VE ajustado (2023) (solo caja propia) |",
             "Rango en 5 ejercicios (solo caja propia) |", "8,3 % Q", "7,0 % Q", "9,1 % Q"),
        "fcf_simple_yield_conservative_own_cash_year":
            ("Rentabilidad FCF simple sobre VE conservador (2023) (solo caja propia) |",
             "Rango en 5 ejercicios (solo caja propia) |", "6,8 % Q", "5,6 % Q", "7,4 % Q")}
    for key, (label, _range_label, figure_text, low_text, high_text) in expected.items():
        assert refs[f"market.{key}"]["values"][CURRENT]["text"] == figure_text, key
        assert refs[f"market.{key}_range_low"]["values"][CURRENT]["text"] == low_text, key
        assert refs[f"market.{key}_range_high"]["values"][CURRENT]["text"] == high_text, key
        row = next(line for line in printed if f"| {label}" in line)
        assert row.split("|")[2].strip().startswith(figure_text), row
    simple_ids = [i for i in refs if i.startswith("market.fcf_simple_yield_") and "_year" in i]
    assert len(simple_ids) == 12  # four rows of the year and the two ends of each range
    ends = [line for line in printed if line.startswith("| Rango en ")]
    for key, (_, range_label, _, low_text, high_text) in expected.items():
        found = [line for line in ends if line.startswith(f"| {range_label}") and low_text in line]
        assert found and all(high_text in line and line.index(low_text) < line.index(high_text)
                             for line in found), key
