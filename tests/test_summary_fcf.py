"""The yields of the first page: the figure of the last year, its range, the fixed footnotes and the
warning when the cash FCF and the normalised FCF are apart."""

from decimal import Decimal

from test_report import ASC606_LINE, cell, summary_stub, summary_world

from valor.keyfigures import CFO_CLIENT_FUNDS_NOTE
from valor.report import CONTRAST_WARNING, Notes, contrast_warning, range_suffix, summary_figures

D = Decimal
M = 1_000_000


def year_cell(value, mark="Q", year=2023):
    return cell(value, mark) | {"detail": {"fiscal_year": year, "years_used": [year]}}


def end(value, year, years, mark="Q"):
    return cell(value, mark) | {"detail": {"fiscal_year": year, "years_used": years}}


def row(text, label):
    return next(line for line in text.splitlines() if line.startswith(f"| {label} |"))


def window(years, cash, normalised, ratio):
    return {"years": years, "cash": cell(cash * M), "normalised": cell(normalised * M),
            "ratio": cell(ratio) if ratio is not None else cell(None, reason="denominator<=0:fcf_normalised")}


def block(pair="cash_vs_normalised", shown="last5", apart=True, ratio="0.89"):
    return {"pair": pair, "apart": apart, "shown": shown,
            "last5": window([2019, 2020, 2021, 2022, 2023], 790, 890, ratio and D(ratio)),
            "last3": window([2021, 2022, 2023], 474, 564, D("0.84"))}


def widen(stub, years):
    """Make every stored range of ``stub`` cover ``years``: a note that counts the years of the range it sits
    on says seven only where the range has seven."""
    blocks = [stub["market"]["yields"], *[(stub["market"].get("own_cash") or {}).get("yields", {})]]
    for yields in blocks:
        for key, found in yields.items():
            if "_range_" in key:
                found["detail"]["years_used"] = list(years)


def test_the_range_is_written_after_the_figure_with_the_ends_their_marks_and_the_years_it_covers():
    used = [2019, 2020, 2021, 2022, 2023]
    ends = (end("0.039", 2019, used), end("0.0725", 2023, used))
    assert range_suffix(ends, Notes(None)) == " (entre 3,9 % y 7,3 % en 2019-2023)"
    gapped = (end("0.039", 2019, [2019, 2021, 2022]), end("0.0725", 2023, [2019, 2021, 2022]))
    assert range_suffix(gapped, Notes(None)).endswith(" en 2019, 2021-2022)")  # a gap is never hidden


def test_a_judged_range_keeps_its_mark_and_a_range_without_both_ends_is_not_written():
    judged = (end("0.03", 2018, [2018, 2023], "QJ"), end("0.08", 2023, [2018, 2023], "QJ"))
    assert range_suffix(judged, Notes(None)) == " (entre 3,0 % y 8,0 % en 2018, 2023)"
    no_high = cell(None, reason="insufficient_history:needs_3_meaningful_years")
    low_only = (end("0.03", 2018, [2018, 2023]), no_high)
    assert range_suffix(low_only, Notes(None)) == "" and range_suffix(None, Notes(None)) == ""
    assert range_suffix((None, None), Notes(None)) == ""


def test_the_range_of_a_link_that_falls_through_is_the_range_of_that_link():
    stub = summary_stub()
    stub["market"]["yields"] |= {
        "fcf_normalised_yield_adjusted": cell(None, reason="missing_input:dep_ppe@2023(note_only)"),
        "fcf_normalised_total_capex_yield_adjusted": year_cell("0.05"),
        "fcf_normalised_total_capex_yield_adjusted_range_low": end("0.04", 2020, [2019, 2020, 2021]),
        "fcf_normalised_total_capex_yield_adjusted_range_high": end("0.06", 2021, [2019, 2020, 2021])}
    label = "Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2023)"
    line = row(summary_figures(stub), label)
    assert "5,0 % Q (entre 4,0 % y 6,0 % en 2019-2021) [1]" in line


def test_a_company_analysed_as_cyclical_carries_the_fixed_footnote_on_both_yield_rows():
    stub = summary_stub()
    stub["fcf_cash_means"] = {"judgement": {"window": 7, "lynch": None}}
    stub["market"]["yields"]["fcf_normalised_yield_conservative"] = year_cell("0.06")
    widen(stub, range(2017, 2024))
    text = summary_figures(stub)
    note = ("Empresa analizada como cíclica: la rentabilidad es la de un solo ejercicio y el rango cubre los "
            "7 últimos.")
    assert f"- [1] {note}\n" in text
    assert row(text, "Rentabilidad FCF normalizado sobre VE ajustado (2023)").endswith("en 2017-2023) [1] |")
    assert row(text, "Rentabilidad FCF normalizado sobre VE conservador (2023)").endswith("6,0 % Q [1] |")
    assert "Empresa analizada como cíclica" not in summary_figures(summary_stub())


def test_the_warning_names_the_two_figures_the_window_and_what_to_look_at_when_they_are_apart():
    stub = summary_stub() | {"fcf_contrast": block()}
    text = summary_figures(stub)
    assert ("\n- Aviso: en 2019-2023 el FCF de caja suma 790,0 M USD y el FCF normalizado 890,0 M USD "
            "(89 %). El FCF normalizado parte del beneficio contable; una diferencia así pide mirar el "
            "capital circulante, la retribución en acciones y los impuestos diferidos.\n") in text
    assert contrast_warning(stub) == [CONTRAST_WARNING.format(
        line="en 2019-2023 el FCF de caja suma 790,0 M USD y el FCF normalizado 890,0 M USD (89 %).")]


def test_the_years_of_the_range_reach_the_asc_606_note():
    stub = summary_world()
    assert ASC606_LINE not in summary_figures(stub)
    used = [2017, 2018, 2019, 2020, 2021]
    stub["market"]["yields"] |= {
        "fcf_normalised_yield_adjusted_range_low": end("0.03", 2017, used),
        "fcf_normalised_yield_adjusted_range_high": end("0.08", 2021, used)}
    assert ASC606_LINE in summary_figures(stub)


def test_the_warning_is_on_the_window_the_contrast_says_to_show():
    stub = summary_stub() | {"fcf_contrast": block(shown="last3")}
    assert "Aviso: en 2021-2023 el FCF de caja suma 474,0 M USD y el FCF normalizado 564,0 M USD (84 %)." in (
        summary_figures(stub))


def test_the_second_pair_names_its_figures_and_a_ratio_that_means_nothing_has_no_percentage():
    stub = summary_stub() | {"fcf_contrast": block(pair="simple_vs_total_capex", ratio=None)}
    line, = contrast_warning(stub)
    assert line.startswith("Aviso: en 2019-2023 el FCF simple suma 790,0 M USD y el FCF normalizado con todo "
                           "el capex 890,0 M USD. El FCF normalizado parte del beneficio contable;")
    assert "%" not in line


def test_there_is_no_warning_when_the_figures_agree_or_there_is_no_contrast():
    assert contrast_warning(summary_stub() | {"fcf_contrast": block(apart=False)}) == []
    assert contrast_warning(summary_stub() | {"fcf_contrast": None}) == []
    assert contrast_warning(summary_stub()) == []
    assert "Aviso" not in summary_figures(summary_stub() | {"fcf_contrast": block(apart=False)})


def test_a_company_with_client_funds_ends_the_warning_with_the_sentence_on_the_cash_from_operations():
    stub = summary_stub() | {"fcf_contrast": block()}
    stub["series"]["solidity"] = {**stub["series"]["solidity"], "client_float": {"2023": cell(-5)}}
    line, = contrast_warning(stub)
    assert line.endswith(f"los impuestos diferidos. {CFO_CLIENT_FUNDS_NOTE}.")
    assert CFO_CLIENT_FUNDS_NOTE not in contrast_warning(summary_stub() | {"fcf_contrast": block()})[0]


def test_the_warning_comes_after_the_price_line_and_before_the_asc_606_note():
    stub = summary_world() | {"fcf_contrast": block()}
    stub["market"]["yields"]["fcf_normalised_yield_adjusted"]["detail"]["years_used"] = [2017, 2023]
    lines = [x for x in summary_figures(stub).splitlines() if x.startswith("- ") and not x.startswith("- [")]
    assert [x.split(":")[0].split(" (")[0] for x in lines] == ["- Precio", "- Aviso", "- ASC 606"]


# ---- the range, word for word, at its edges ---------------------------------------------------------


def test_the_range_of_a_one_year_history_and_of_equal_ends_is_written_as_it_is():
    one = (end("0.0725", 2023, [2023]), end("0.0725", 2023, [2023]))
    assert range_suffix(one, Notes(None)) == " (entre 7,3 % y 7,3 % en 2023)"
    equal = (end("0.05", 2019, [2019, 2020, 2021]), end("0.05", 2021, [2019, 2020, 2021]))
    assert range_suffix(equal, Notes(None)) == " (entre 5,0 % y 5,0 % en 2019-2021)"


def test_a_range_with_a_negative_end_writes_the_minus_sign_and_one_with_a_gap_end_is_not_written():
    used = [2019, 2020, 2021]
    assert range_suffix((end("-0.02", 2020, used), end("0.03", 2021, used)), Notes(None)) == (
        " (entre -2,0 % y 3,0 % en 2019-2021)")
    no_low = cell(None, reason="insufficient_history:needs_3_meaningful_years")
    assert range_suffix((no_low, end("0.03", 2021, used)), Notes(None)) == ""


def test_the_first_page_prints_the_range_of_a_one_year_history_and_a_negative_yield():
    stub = summary_stub()
    stub["market"]["yields"] |= {
        "fcf_normalised_yield_adjusted": year_cell("-0.021"),
        "fcf_normalised_yield_adjusted_range_low": end("-0.021", 2023, [2023]),
        "fcf_normalised_yield_adjusted_range_high": end("-0.021", 2023, [2023])}
    line = row(summary_figures(stub), "Rentabilidad FCF normalizado sobre VE ajustado (2023)")
    assert line == ("| Rentabilidad FCF normalizado sobre VE ajustado (2023) | "
                    "-2,1 % Q (entre -2,1 % y -2,1 % en 2023) |")


def test_a_row_without_a_range_prints_the_figure_alone():
    stub = summary_stub()
    stub["market"]["yields"]["fcf_normalised_yield_conservative"] = year_cell("0.0611")
    line = row(summary_figures(stub), "Rentabilidad FCF normalizado sobre VE conservador (2023)")
    assert line == "| Rentabilidad FCF normalizado sobre VE conservador (2023) | 6,1 % Q |"


# ---- the twins of the own cash -------------------------------------------------------------------

WHOLE_ADJUSTED = "Rentabilidad FCF normalizado sobre VE ajustado (2023) (toda la caja)"
OWN_ADJUSTED = "Rentabilidad FCF normalizado sobre VE ajustado (2023) (solo caja propia)"
WHOLE_CONSERVATIVE = "Rentabilidad FCF normalizado sobre VE conservador (2023) (toda la caja)"
OWN_CONSERVATIVE = "Rentabilidad FCF normalizado sobre VE conservador (2023) (solo caja propia)"
YEARS_5 = [2019, 2020, 2021, 2022, 2023]


def own_world(window=None):
    from test_basis_labels import summary_world as with_own

    stub = with_own()
    own = stub["market"]["own_cash"]["yields"]
    own["fcf_normalised_yield_adjusted_own_cash_range_low"] = end("0.061", 2020, YEARS_5, "P½J")
    own["fcf_normalised_yield_adjusted_own_cash_range_high"] = end("0.093", 2022, YEARS_5, "P½J")
    if window:
        stub["fcf_cash_means"] = {"judgement": {"window": window, "lynch": None}}
    return stub


def test_a_twin_of_the_own_cash_prints_its_own_range_and_the_row_of_the_whole_cash_its_own():
    text = summary_figures(own_world())
    assert "9,0 % P½J (entre 6,1 % y 9,3 % en 2019-2023)" in row(text, OWN_ADJUSTED)
    whole = row(text, WHOLE_ADJUSTED)
    assert "(entre 3,9 % y 7,3 % en 2019-2023)" in whole and "6,1 %" not in whole


def test_the_cyclical_note_is_on_every_row_that_shows_a_yield_twins_included_and_said_once():
    stub = own_world(window=7)
    stub["market"]["yields"]["fcf_normalised_yield_conservative"] = year_cell("0.0611")
    widen(stub, range(2017, 2024))
    text = summary_figures(stub)
    foot = ("Empresa analizada como cíclica: la rentabilidad es la de un solo ejercicio y el rango cubre "
            "los 7 últimos.")
    number = next(line for line in text.splitlines() if line.endswith(foot)).split("]")[0].removeprefix("- [")
    assert text.count(foot) == 1
    carrying = [line.split("|")[1].strip() for line in text.splitlines()
                if line.startswith("| ") and line.rstrip(" |").endswith(f"[{number}]")]
    # the conservative twin has no figure (a gap): it carries no note; the others show one
    assert carrying == [WHOLE_ADJUSTED, OWN_ADJUSTED, WHOLE_CONSERVATIVE]
    assert row(text, OWN_CONSERVATIVE).endswith("| — [" + str(int(number) + 1) + "] |")


# ---- the warning on a run, on each side of the engine's threshold ---------------------------------------


def world(cfo):
    from datetime import date

    from metric_support import facts_of
    from test_analysis import company, quote
    from test_report_fcf import YEARS

    from valor.analysis import analyse
    from valor.fx import FxBook

    lines = {"revenue": [1000] * 10, "ppe_net": [360] * 10, "capex_ppe": [-30] * 10, "dep_ppe": [40] * 10,
             "net_profit": [100 + 10 * k for k in range(10)], "da_total": [50] * 10,
             "lease_principal_paid": [-12] * 10, "cfo": [cfo] * 10, "st_debt": [10] * 10,
             "lt_debt": [90] * 10, "cash": [50] * 10, "total_liabilities": [300] * 10,
             "lease_current": [2] * 10, "lease_noncurrent": [8] * 10}
    facts = facts_of({k: [v * M for v in vs] for k, vs in lines.items()}, years=YEARS)
    firm = company(cover_count={"status": "ok", "shares": "100000000", "as_of": "2023-12-15"})
    return analyse(firm, facts, quote(), FxBook({}), today=date(2024, 4, 5))


TAIL = (" El FCF normalizado parte del beneficio contable; una diferencia así pide mirar el capital "
        "circulante, la retribución en acciones y los impuestos diferidos.")


def test_a_run_where_the_cash_and_the_normalised_fcf_agree_has_no_warning():
    assert contrast_warning(world(200)) == []  # 790 against 890 in five years, 474 against 564 in three
    assert "Aviso" not in summary_figures(world(200))


def test_a_run_apart_in_the_last_three_years_only_warns_on_those_three():
    assert contrast_warning(world(190)) == [
        "Aviso: en 2021-2023 el FCF de caja suma 444,0 M USD y el FCF normalizado 564,0 M USD (79 %)." + TAIL]


def test_a_run_apart_in_both_windows_warns_on_the_five_years():
    assert contrast_warning(world(150)) == [
        "Aviso: en 2019-2023 el FCF de caja suma 540,0 M USD y el FCF normalizado 890,0 M USD (61 %)." + TAIL]


def test_a_run_with_a_negative_cash_flow_writes_the_negative_sum_and_ratio():
    assert contrast_warning(world(20)) == [
        "Aviso: en 2019-2023 el FCF de caja suma -110,0 M USD y el FCF normalizado 890,0 M USD (-12 %)."
        + TAIL]
    assert "\n- Aviso: en 2019-2023 el FCF de caja suma -110,0 M USD" in summary_figures(world(20))


def test_the_ends_of_the_range_are_printed_bare_and_leave_no_footnote_of_their_own():
    stub = summary_stub()
    used = [2019, 2020, 2021, 2022, 2023]
    # the figure carries a mark and a footnote (a net change before the exchange effect); its ends carry other
    # marks, an assumed zero and a footnote of their own, none of which the first page repeats
    figure_cell = year_cell("0.0725", "Q") | {"detail": {"fiscal_year": 2023, "years_used": [2023],
                                                        "not_converted": True}}
    low = end("0.039", 2019, used, "QJ") | {"notes": ["assumed_zero:impairments@2019"]}
    high = end("0.0811", 2022, used, "P½J") | {"detail": {"fiscal_year": 2022, "years_used": used,
                                                         "not_converted": True}}
    stub["market"]["yields"] |= {"fcf_normalised_yield_adjusted": figure_cell,
                                 "fcf_normalised_yield_adjusted_range_low": low,
                                 "fcf_normalised_yield_adjusted_range_high": high}
    text = summary_figures(stub)
    line = row(text, "Rentabilidad FCF normalizado sobre VE ajustado (2023)")
    assert line == ("| Rentabilidad FCF normalizado sobre VE ajustado (2023) | 7,3 % Q [1] "
                    "(entre 3,9 % y 8,1 % en 2019-2023) |")
    notes = [x for x in text.splitlines() if x.startswith("- [")]  # the ends numbered nothing: [3] is theirs
    assert len(notes) == 2 and notes[0].startswith("- [1] antes del efecto del cambio")
    assert notes[1] == "- [2] la historia guardada es más corta de lo que hace falta"
    assert "tratada como 0" not in text  # the assumed zero of an end is in the market table, not here


def test_a_footnote_only_a_range_end_would_have_referenced_is_not_in_the_table():
    stub = summary_stub()
    used = [2019, 2020, 2021, 2022, 2023]
    stub["market"]["yields"] |= {
        "fcf_normalised_yield_adjusted_range_low": end("0.039", 2019, used) | {
            "notes": ["assumed_zero:impairments@2019"]},
        "fcf_normalised_yield_adjusted_range_high": end("0.0725", 2023, used)}
    text = summary_figures(stub)
    assert "(entre 3,9 % y 7,3 % en 2019-2023) |" in text
    assert "tratada como 0" not in text
    assert [x for x in text.splitlines() if x.startswith("- [")] == [
        "- [1] la historia guardada es más corta de lo que hace falta"]
