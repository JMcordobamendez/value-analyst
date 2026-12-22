"""The market table, paged: a table that fits a page is one block; a longer one is cut into parts
that never separate a range row from its yield or a row from its own-cash one."""

import hashlib
import re

import pytest
from test_analysis import company
from test_analysis_fcf_yields import ENTRY
from test_analysis_fcf_yields import run as yields_run
from test_render_pdf_cli import SUMMARY, prepare, render
from test_report_fcf import labels, rows, run, third_link

from valor import report
from valor.cli import main
from valor.report import BLOCK_BUDGET, MARKET_BUDGET, block_lines, market_table, market_tables, table_base

# sha256 of ``market_table(run())`` as it was printed before the table was paged, but for the one label
# the final review unified (the with-leases normalised yield): a table that fits is still that text.
# Moved by the review of the kept price (was 5d346021...): the quote of ``run()`` is five days old with
# sessions after it, so the title gives its date and the price line its age; no other line differs.
UNPAGED_SHA256 = "1b0219c349ad6363736f134628939abdcd3045d43ca617bb25dfa000b3412f16"
OWN_CASH_TWIN = "(solo caja propia)"


def own_cash_run():
    return yields_run(company=company(own_cash={"2023": ENTRY}))


def first_label(part):
    return labels(part)[0]


def follows_its_own_cash_row(name, names):
    """Whether ``name`` is the whole-cash row that comes right after its own-cash one (ranges aside)."""
    before = [n for n in names[:names.index(name)] if not n.startswith("Rango")]
    return bool(before) and before[-1] == f"{name.removesuffix(' (toda la caja)')} {OWN_CASH_TWIN}"


def test_the_market_budget_is_the_measured_page_less_a_margin_and_above_the_general_one():
    assert MARKET_BUDGET == 56 and BLOCK_BUDGET == 40  # measured 62 lines with a heading on the page


def test_a_market_table_that_fits_is_one_block_named_market_byte_for_byte(monkeypatch):
    monkeypatch.setattr(report, "MARKET_BUDGET", 100)
    tables = market_tables(run())
    assert list(tables) == ["market"]
    assert hashlib.sha256(tables["market"].encode()).hexdigest() == UNPAGED_SHA256
    assert tables["market"] == market_table(run())


def test_a_market_without_the_normalised_rows_is_one_block_at_the_real_budget():
    analysis = run()
    yields = analysis["market"]["yields"]
    analysis["market"]["yields"] = {k: v for k, v in yields.items() if k.startswith("fcf_yield_")}
    tables = market_tables(analysis)
    assert list(tables) == ["market"] and block_lines(tables["market"]) <= MARKET_BUDGET


def test_a_market_over_the_budget_is_parts_that_each_fit_it():
    tables = market_tables(run())  # 67 lines
    assert list(tables) == ["market_1", "market_2"]
    assert all(block_lines(part) <= MARKET_BUDGET for part in tables.values())
    assert "— parte 1 de 2" in tables["market_1"] and "— parte 2 de 2" in tables["market_2"]
    assert all(table_base(name) == "market" for name in tables)


# below ~44 lines one group (a yield, its range, its twin) alone does not fit: paged then cuts by rows
@pytest.mark.parametrize("budget", [44, 48, 56, 62])
def test_no_part_starts_with_a_range_or_splits_a_row_from_its_own_cash_one(
        monkeypatch, budget):
    monkeypatch.setattr(report, "MARKET_BUDGET", budget)
    analysis = own_cash_run()
    tables = market_tables(analysis)
    assert len(tables) > 1
    names = labels(market_table(analysis))
    for part in tables.values():
        first = first_label(part)
        assert not first.startswith("Rango") and not follows_its_own_cash_row(first, names), first
    assert [x for part in tables.values() for x in labels(part)] == names


def test_each_part_has_its_own_footnotes_numbered_from_one_and_the_lines_that_close_it(monkeypatch):
    monkeypatch.setattr(report, "MARKET_BUDGET", 36)
    tables = market_tables(own_cash_run())
    assert len(tables) > 2
    for part in tables.values():
        numbers = [int(n) for n in re.findall(r"^- \[(\d+)\]", part, re.M)]
        assert numbers == list(range(1, len(numbers) + 1)) and numbers
        used = {int(n) for line in rows(part) for n in re.findall(r"\[(\d+)\]", line)}
        assert used == set(numbers)
        assert "- Precio: cotización del" in part and "- Balance del" in part


def test_a_part_that_cannot_be_cut_further_is_never_empty(monkeypatch):
    monkeypatch.setattr(report, "MARKET_BUDGET", 1)  # nothing fits: the common lines alone fill it
    tables = market_tables(run())
    assert list(tables) == ["market"] and tables["market"] == market_table(run())


def test_the_smallest_note_with_a_heading_before_the_long_market_table_prints_without_a_finding(
        aapl_world, tmp_path, capsys):
    note, run_file = prepare(aapl_world, tmp_path, SUMMARY + "### market\n\n{{valor-table:market}}\n")
    code, out = render(note, run_file, tmp_path, capsys)
    assert code == 0, out
    assert main(["check-pdf", str(note.with_suffix(".pdf")), str(run_file)],
                env={"VALOR_DATA_DIR": str(tmp_path / "no-store")}) == 0
    assert {"market_1", "market_2"} <= set(out["tables"]) and "market" not in out["tables"]


def test_the_cuts_the_table_allows_never_fall_before_a_range_or_the_twin_of_a_row(monkeypatch):
    seen = {}
    real = report.paged

    def spy(*args, **kwargs):
        seen["ends"] = list(args[5] if len(args) > 5 else kwargs["ends"])
        return real(*args, **kwargs)

    monkeypatch.setattr(report, "paged", spy)
    analysis = own_cash_run()
    market_tables(analysis)
    names = labels(market_table(analysis))
    assert seen["ends"][-1] == len(names) and len(seen["ends"]) > 10
    for end in seen["ends"][:-1]:  # the row that opens the next group
        assert not names[end].startswith("Rango"), names[end]
        assert not follows_its_own_cash_row(names[end], names), names[end]
    assert any(name.startswith("VE ") and name.endswith(OWN_CASH_TWIN) for name in names)


def simple_own_run(kind):
    """Both bases without the ``kind`` yield of the last five years, so both simple rows are drawn."""
    analysis = own_cash_run()
    for yields, tag in ((analysis["market"]["yields"], ""),
                        (analysis["market"]["own_cash"]["yields"], "_own_cash")):
        key, simple = f"fcf_yield_{kind}{tag}_last5", f"fcf_simple_yield_{kind}{tag}_last5"
        yields[simple] = {**yields[key]}
        yields[key] = {"value": None, "mark": "—", "reason": "not_computed"}
    return analysis


def conservative_third_link_run():
    """The simple yield of the year is the third link of the conservative rows only, on both bases."""
    analysis = third_link(own_cash_run())
    clean = own_cash_run()["market"]
    for yields, source, tag in ((analysis["market"]["yields"], clean["yields"], ""),
                                (analysis["market"]["own_cash"]["yields"], clean["own_cash"]["yields"],
                                 "_own_cash")):
        yields[f"fcf_normalised_yield_adjusted{tag}"] = source[f"fcf_normalised_yield_adjusted{tag}"]
    return analysis


@pytest.mark.parametrize("make, start", [
    (lambda: simple_own_run("adjusted"), "Rentabilidad FCF simple sobre VE ajustado"),
    (lambda: simple_own_run("conservative"), "Rentabilidad FCF simple sobre VE conservador"),
    (lambda: third_link(own_cash_run()), "Rentabilidad FCF simple sobre VE ajustado (2023)"),
    (lambda: third_link(own_cash_run()), "Rentabilidad FCF simple sobre VE conservador (2023)"),
    (conservative_third_link_run, "Rentabilidad FCF simple sobre VE conservador (2023)")])
def test_the_simple_rows_of_the_two_bases_are_one_group_own_cash_first(monkeypatch, make, start):
    seen = {}
    real = report.paged

    def spy(*args, **kwargs):
        seen["ends"] = list(args[5])
        return real(*args, **kwargs)

    monkeypatch.setattr(report, "paged", spy)
    analysis = make()
    market_tables(analysis)
    names = labels(market_table(analysis))
    pair = [i for i, n in enumerate(names) if n.startswith(start)]
    assert len(pair) == 2 and names[pair[0]].endswith(OWN_CASH_TWIN)
    assert follows_its_own_cash_row(names[pair[1]], names)
    assert not set(range(pair[0] + 1, pair[1] + 1)) & set(seen["ends"]), (names[pair[0]:pair[1] + 1])


def simple_run():
    """A market whose yield of the last five years has no value, so the simple one is drawn."""
    analysis = run()
    yields = analysis["market"]["yields"]
    yields["fcf_simple_yield_adjusted_last5"] = {**yields["fcf_yield_adjusted_last5"]}
    yields["fcf_yield_adjusted_last5"] = {"value": None, "mark": "—", "reason": "not_computed"}
    return analysis


def test_the_simple_row_takes_its_footnote_first_in_the_part_it_lands_in(monkeypatch):
    monkeypatch.setattr(report, "MARKET_BUDGET", 40)
    tables = market_tables(simple_run())
    assert len(tables) > 2
    holder = [part for part in tables.values()
              if any(line.startswith("| Rentabilidad FCF simple") for line in rows(part))]
    assert len(holder) == 1
    line = next(x for x in rows(holder[0]) if x.startswith("| Rentabilidad FCF simple"))
    assert line.endswith("[1] |")
    assert next(x for x in holder[0].splitlines() if x.startswith("- [1] ")).startswith("- [1] FCF simple")
    for part in tables.values():  # no other part reads a note it does not hold
        assert part is holder[0] or "- [1] FCF simple" not in part
    single = market_table(simple_run())
    assert "[1] FCF simple" in single


def test_the_balance_line_names_every_normalised_yield_with_its_own_cash_twin():
    analysis = yields_run(company=company(own_cash={"2023": ENTRY}))
    text = market_table(analysis)
    line = next(x for x in text.splitlines() if x.startswith("- Balance del"))
    yields = [x for x in labels(text) if x.startswith("Rentabilidad FCF normalizado")]
    assert len(yields) == 9 and all(x in line for x in yields)


def test_a_gap_normalised_yield_still_says_the_last_fiscal_year_in_the_market_table():
    a = run()
    gap = {"value": None, "mark": "—", "reason": "missing_input:price(quote_not_stored)",
           "notes": [], "detail": {"years_used": []}}
    for k in [k for k in a["market"]["yields"] if k.startswith("fcf_normalised_") and "_range_" not in k]:
        a["market"]["yields"][k] = gap
    names = [x for x in labels(market_table(a)) if x.startswith("Rentabilidad FCF normalizado")]
    assert len(names) == 5 and all("(2023)" in x for x in names)


@pytest.mark.parametrize("budget", range(43, 70))
def test_no_part_with_several_rows_is_over_the_budget(monkeypatch, budget):
    monkeypatch.setattr(report, "MARKET_BUDGET", budget)
    tables = market_tables(yields_run(company=company(own_cash={"2023": ENTRY})))
    assert all(len(tables) == 1 or report.block_lines(p) <= budget for p in tables.values())
