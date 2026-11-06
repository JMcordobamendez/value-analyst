"""Tables that do not fit one page are cut by the engine into parts, each a complete table."""

import re

import pytest
from test_report import cell, full_analysis, graham_stub, latest_stub

from valor.report import (
    BLOCK_BUDGET,
    TABLE_ORDER,
    accounts_tables,
    block_lines,
    paged,
    report_tables,
    restatements_tables,
    table_base,
)

HEADER = ["Línea", "2023"]


def plain(label, note=None):
    """A row that points to a footnote of its own when it has a note."""
    def build(notes):
        return [label, "1,0 ✓" + (f" [{notes.ref(note)}]" if note else "")]
    return build


def labels(block):
    return [x.split("|")[1].strip() for x in block.splitlines() if x.startswith("| ")][1:]


def test_a_table_that_fits_is_one_table_with_its_own_name():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(10)], ["Nota final"])
    assert list(out) == ["t"]
    assert out["t"].startswith("<!-- valor-table:t -->\n**Cuenta (M)**\n")
    assert out["t"].endswith("- Nota final\n<!-- /valor-table:t -->")


def test_a_table_with_no_rows_is_still_one_table():
    assert list(paged("t", "Cuenta (M)", HEADER, [])) == ["t"]


def test_a_long_table_is_cut_into_complete_parts_that_keep_the_rows_in_order():
    rows = [plain(f"r{i}") for i in range(90)]
    out = paged("t", "Cuenta (M)", HEADER, rows)
    assert list(out) == ["t_1", "t_2", "t_3"]
    assert [labels(b) for b in out.values()] == [
        [f"r{i}" for i in range(0, 37)], [f"r{i}" for i in range(37, 74)], [f"r{i}" for i in range(74, 90)]]
    assert all(block_lines(b) <= BLOCK_BUDGET for b in out.values())
    assert [b.splitlines()[1] for b in out.values()] == [
        "**Cuenta (M) — parte 1 de 3**", "**Cuenta (M) — parte 2 de 3**", "**Cuenta (M) — parte 3 de 3**"]
    assert all("| Línea | 2023 |" in b for b in out.values())  # every part has its header


def test_the_parts_are_cut_at_the_boundary_when_the_sections_fit():
    rows = [plain(f"r{i}") for i in range(45)]
    out = paged("t", "Cuenta (M)", HEADER, rows, ends=(20,))
    assert [len(labels(b)) for b in out.values()] == [20, 25]


def test_a_section_too_long_on_its_own_is_cut_by_rows():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(45)], ends=(44,))
    assert [len(labels(b)) for b in out.values()] == [37, 8]


def test_the_notes_weigh_and_each_part_numbers_its_own():
    rows = [plain(f"r{i}", note=f"reason {i}") for i in range(30)]
    out = paged("t", "Cuenta (M)", HEADER, rows)
    assert len(out) > 1 and all(block_lines(b) <= BLOCK_BUDGET for b in out.values())
    second = out["t_2"].splitlines()
    first_row = next(x for x in second if x.startswith("| r"))
    assert first_row.endswith("| 1,0 ✓ [1] |") and any(
        x.startswith("- [1] reason ") for x in second)  # numbered again from one
    kept = [x for b in out.values() for x in re.findall(r"^- \[\d+\] (reason \d+)$", b, re.M)]
    assert kept == [f"reason {i}" for i in range(30)]  # every note in exactly one part


def test_a_long_note_weighs_by_its_length():
    block = "| a |\n|---|\n| b |\n- [1] " + "x" * 300
    assert block_lines(block) == 2 + 1 + 1 + 3  # caption, header, row, 306 characters in three lines


def test_the_closing_lines_go_in_every_part_so_that_a_part_reads_alone():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(60)], ["Nota final"])
    assert [b.count("- Nota final") for b in out.values()] == [1, 1]
    assert all(block_lines(b) <= BLOCK_BUDGET for b in out.values())


def test_closing_lines_that_alone_fill_a_page_leave_the_table_whole_not_one_row_per_part():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(45)], ["x" * 4400])
    assert list(out) == ["t"] and len(labels(out["t"])) == 45


def test_the_closing_lines_count_toward_the_page_of_the_part_that_carries_them():
    out = paged("t", "Cuenta (M)", HEADER, [plain(f"r{i}") for i in range(37)], ["x" * 300])
    assert len(out) == 2 and all(block_lines(b) <= BLOCK_BUDGET for b in out.values())  # 37 rows fit alone


def part_of(out, text):
    """The names of the parts whose block holds ``text``."""
    return [name for name, block in out.items() if text in block]


def test_the_lines_of_a_row_close_only_the_part_that_holds_the_row():
    rows = [plain(f"r{i}") for i in range(40)]
    out = paged("t", "Cuenta (M)", HEADER, rows, row_extra=[[f"E{i} sobre r{i}"] for i in range(40)])
    assert len(out) > 1 and all(block_lines(b) <= BLOCK_BUDGET for b in out.values())
    for i in range(40):
        (holder,) = part_of(out, f"| r{i} |")
        assert part_of(out, f"- E{i} sobre r{i}") == [holder]


def test_the_common_lines_close_every_part_before_the_lines_of_the_rows():
    rows = [plain(f"r{i}") for i in range(40)]
    out = paged("t", "Cuenta (M)", HEADER, rows, ["Nota final"], row_extra=[[f"E{i}"] for i in range(40)])
    assert len(out) > 1 and all(b.count("- Nota final") == 1 for b in out.values())
    assert all(b.index("- Nota final") < b.index("- E") for b in out.values())


def test_the_lines_of_the_rows_count_toward_the_page_of_the_part_that_prints_them():
    rows = [plain(f"r{i}") for i in range(20)]  # 2 + 1 + 20 = 23 lines: one page; 20 notes more are not
    assert list(paged("t", "Cuenta (M)", HEADER, rows)) == ["t"]
    out = paged("t", "Cuenta (M)", HEADER, rows, row_extra=[[f"E{i}"] for i in range(20)])
    assert len(out) == 2 and all(block_lines(b) <= BLOCK_BUDGET for b in out.values())


def test_a_table_that_fits_one_page_prints_the_lines_of_its_rows_after_the_common_ones():
    rows = [plain(f"r{i}") for i in range(3)]
    out = paged("t", "Cuenta (M)", HEADER, rows, ["Nota final"], row_extra=[["a", "b"], [], ["c"]])
    assert list(out) == ["t"]
    assert out["t"].endswith("- Nota final\n- a\n- b\n- c\n<!-- /valor-table:t -->")


def test_a_row_whose_own_lines_fill_a_page_sits_alone_in_its_part():
    rows = [plain(f"r{i}") for i in range(10)]
    extra = [[] for _ in rows]
    extra[4] = ["x" * 4400]
    out = paged("t", "Cuenta (M)", HEADER, rows, row_extra=extra)
    (holder,) = part_of(out, "| r4 |")
    assert labels(out[holder]) == ["r4"] and len(out) == 3
    assert [labels(out[n]) for n in out if n != holder] == [["r0", "r1", "r2", "r3"],
                                                            ["r5", "r6", "r7", "r8", "r9"]]


def test_common_lines_that_alone_fill_a_page_leave_the_table_whole_whatever_the_rows_say():
    rows = [plain(f"r{i}") for i in range(45)]
    out = paged("t", "Cuenta (M)", HEADER, rows, ["x" * 4400], row_extra=[["y"]] * 45)
    assert list(out) == ["t"] and len(labels(out["t"])) == 45


def test_a_table_is_cut_at_the_budget_it_is_given_not_at_the_default_one():
    rows = [plain(f"r{i}") for i in range(50)]  # 2 + 1 + 50 = 53 lines
    assert len(paged("t", "Cuenta (M)", HEADER, rows)) == 2  # over BLOCK_BUDGET
    assert list(paged("t", "Cuenta (M)", HEADER, rows, budget=60)) == ["t"]
    out = paged("t", "Cuenta (M)", HEADER, rows, budget=30)
    assert len(out) == 2 and all(block_lines(b) <= 30 for b in out.values())
    assert max(block_lines(b) for b in out.values()) > BLOCK_BUDGET - 20  # parts as full as the budget lets


def test_lines_for_more_rows_than_the_table_has_are_an_error_not_dropped():
    with pytest.raises(ValueError, match="row_extra"):
        paged("t", "Cuenta (M)", HEADER, [plain("r0")], row_extra=[["a"], ["b"]])


def test_the_name_of_a_part_has_the_table_it_belongs_to_for_its_base():
    assert [table_base(n) for n in ("accounts_bs", "accounts_bs_2", "restatements_10", "latest_ltm")] == [
        "accounts_bs", "accounts_bs", "restatements", "latest_ltm"]
    assert not any(re.search(r"_\d+$", name) for name in TABLE_ORDER)


def line(item, label, statement, values, flags=(), detail=None):
    return {"line_item": item, "label": label, "statement": statement, "unit": "currency",
            "values": {y: cell(v) | ({"flags": list(flags), "detail": detail or {}} if flags else {})
                       for y, v in values.items()}}


def big_balance(n=45):
    """A balance of ``n`` lines whose total assets is the 20th."""
    lines = [line("total_assets" if i == 19 else f"b{i}", f"Linea {i}", "bs",
                  {"2022": 1_000_000 * (i + 1), "2023": 2_000_000 * (i + 1)}) for i in range(n)]
    return {"company": "Synth", "currency": "USD", "fiscal_years": [2022, 2023], "lines": lines}


def test_a_balance_too_tall_for_a_page_is_cut_after_total_assets():
    tables = accounts_tables(big_balance())
    assert list(tables) == ["accounts_is", "accounts_bs_1", "accounts_bs_2", "accounts_cf"]
    assert labels(tables["accounts_bs_1"])[-1] == "Linea 19" and len(labels(tables["accounts_bs_1"])) == 20
    assert labels(tables["accounts_bs_2"])[0] == "Linea 20"
    assert tables["accounts_bs_2"].splitlines()[1] == (
        "**Balance (millones de USD, salvo por acción) — parte 2 de 2**")


def restated(n):
    detail = {"original_value": "500000", "original_document": "10-K 2021", "restated_in": "10-K 2023"}
    lines = [line(f"r{i}", f"Reexpresada {i}", "is" if i < 30 else "bs", {"2022": 1_000_000 + i},
                  flags=("restated",), detail=detail) for i in range(n)]
    return {"company": "Synth", "currency": "USD", "fiscal_years": [2022], "lines": lines}


def test_a_long_list_of_restatements_is_cut_between_lines_and_none_is_lost():
    assert restatements_tables({"currency": "USD", "fiscal_years": [2022], "lines": []}) == {}
    tables = restatements_tables(restated(60))
    assert list(tables) == ["restatements_1", "restatements_2"]
    assert all(block_lines(b) <= BLOCK_BUDGET for b in tables.values())
    assert [x for b in tables.values() for x in labels(b)] == [f"Reexpresada {i}" for i in range(60)]
    assert list(restatements_tables(restated(5))) == ["restatements"]


def test_the_years_of_one_restated_line_stay_in_one_part():
    detail = {"original_value": "500000", "original_document": "A", "restated_in": "B"}
    years = {str(y): 1_000_000 * (y - 2018) for y in range(2019, 2024)}
    lines = [line(f"r{i}", f"Reexpresada {i}", "is", years, flags=("restated",), detail=detail)
             for i in range(16)]  # 80 rows, 5 per line: a cut at the budget would fall inside a line
    tables = restatements_tables({"currency": "USD", "fiscal_years": list(range(2019, 2024)),
                                  "lines": lines})
    assert len(tables) == 3
    shown = [set(labels(b)) for b in tables.values()]
    assert not (shown[0] & shown[1]) and not (shown[1] & shown[2])
    assert all(len(labels(b)) % 5 == 0 for b in tables.values())


def test_the_parts_come_in_the_order_of_the_table_they_belong_to():
    args = (full_analysis(), {**big_balance(), "lines": big_balance()["lines"] + restated(60)["lines"]},
            graham_stub(), latest_stub(), None)
    order = list(report_tables(*args))
    assert [table_base(n) for n in order] == sorted((table_base(n) for n in order),
                                                    key=TABLE_ORDER.index)
    assert order[order.index("accounts_bs_1") + 1] == "accounts_bs_2"
    assert order.index("restatements_1") == order.index("accounts_cf") + 1


def statement_lines(statement, n, ends):
    """``n`` lines of a statement, the ids of ``ends`` (a dict: position -> id) in their place."""
    return [line(ends.get(i, f"{statement}{i}"), f"Linea {i}", statement,
                 {"2017": 1_000_000 * (i + 1), "2019": 2_000_000 * (i + 1)}) for i in range(n)]


def synthetic(statement, n, ends):
    return {"company": "Synth", "currency": "USD", "fiscal_years": [2017, 2019],
            "lines": statement_lines(statement, n, ends)}


def test_a_cash_flow_too_tall_for_a_page_is_cut_after_sbc_investing_and_financing():
    tables = accounts_tables(synthetic("cf", 90, {9: "sbc", 39: "cfi", 69: "cff"}))
    parts = [labels(tables[n])[-1] for n in tables if n.startswith("accounts_cf_")]
    assert parts == ["Linea 9", "Linea 39", "Linea 69", "Linea 89"]


def test_an_income_statement_too_tall_for_a_page_is_cut_after_ebit_and_after_the_profit():
    tables = accounts_tables(synthetic("is", 90, {29: "ebit", 59: "net_profit_attrib"}))
    parts = [labels(tables[n])[-1] for n in tables if n.startswith("accounts_is_")]
    assert parts == ["Linea 29", "Linea 59", "Linea 89"]


def test_every_part_of_a_split_income_statement_keeps_the_asc_606_note():
    tables = accounts_tables(synthetic("is", 90, {29: "ebit", 59: "net_profit_attrib"}))
    mine = [t for n, t in tables.items() if n.startswith("accounts_is_")]
    assert len(mine) == 3 and all("ASC 606" in t for t in mine)
