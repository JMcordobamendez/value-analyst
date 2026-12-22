"""Normalising IFRS facts: ESEF reports are annual reports, a line the report gives only in a note is
`note_only` (never a zero), and a year presented in another currency says so."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from valor.chart import load_ifrs, note_only_lines
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, NOTE_ONLY, Flag, Source, Status
from valor.normalise import normalise
from valor.overrides import Override, override_effects
from valor.periods import ESEF_FORM, build_year_labels, is_annual_form
from valor.sec.facts import RawFact

CHART, MAPPING = load_ifrs()
NOTE_ONLY_LINES = note_only_lines(MAPPING, CHART)


def fact(concept, value, end, *, start=None, unit="EUR", report="R2025", fy=2025, filed=None):
    """One fact of an ESEF report: ``report`` is its filing id, ranked by its fiscal end."""
    return RawFact(concept=f"ifrs-full:{concept}", unit=unit, start=start, end=end,
                   value=Decimal(value), accession=report, form=ESEF_FORM,
                   filed=filed or date(fy, 12, 31), fy=fy, fp="FY")


Y25, Y24 = (date(2025, 1, 1), date(2025, 12, 31)), (date(2024, 1, 1), date(2024, 12, 31))


def flow(concept, value, period, **kw):
    return fact(concept, value, period[1], start=period[0], **kw)


def two_reports():
    """The 2025 report (with 2024 as comparative) and the 2024 report."""
    return [
        flow("Revenue", "1000", Y25), flow("Revenue", "900", Y24),
        flow("ProfitLossFromOperatingActivities", "120", Y25),
        fact("Assets", "5000", Y25[1]), fact("Assets", "4800", Y24[1]),
        flow("DepreciationRightofuseAssets", "30", Y25),
        flow("Revenue", "880", Y24, report="R2024", fy=2024),
        fact("Assets", "4800", Y24[1], report="R2024", fy=2024),
    ]


def by_line(result, year):
    return {f.line_item: f for f in result.facts if f.fiscal_year == year}


def test_an_esef_report_is_an_annual_report_and_labels_its_own_year():
    assert is_annual_form(ESEF_FORM) and not is_annual_form("ESEF-1")
    labels = build_year_labels(two_reports())
    assert labels.own == {date(2025, 12, 31): 2025, date(2024, 12, 31): 2024}


def test_ifrs_facts_normalise_onto_the_chart_with_the_esef_source():
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y25 = by_line(result, 2025)
    assert result.currency == "EUR"
    assert (y25["revenue"].value, y25["revenue"].concept) == (Decimal("1000"), "ifrs-full:Revenue")
    assert y25["revenue"].source == Source.ESEF_XBRL and y25["revenue"].document == "R2025"
    assert y25["ebit"].value == Decimal("120") and y25["total_assets"].status == Status.OFFICIAL


def test_a_comparative_the_later_report_changed_is_restated_with_both_reports():
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.ESEF_XBRL)
    revenue = by_line(result, 2024)["revenue"]
    assert revenue.value == Decimal("900") and Flag.RESTATED in revenue.flags
    assert (revenue.detail["original_document"], revenue.detail["restated_in"]) == ("R2024", "R2025")


def test_a_note_only_line_the_report_does_not_tag_is_note_only_never_not_tagged():
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y25 = by_line(result, 2025)
    assert (y25["lease_interest"].status, y25["lease_interest"].reason) == (Status.MISSING, NOTE_ONLY)
    assert y25["dep_rou"].value == Decimal("30")  # a note-only line the report does tag is a figure
    assert y25["cash"].reason == NOT_TAGGED  # a face line stays "not tagged"


def test_without_the_note_only_list_an_untagged_line_is_not_tagged():
    """A 20-F at the SEC tags its notes in detail: the list is passed only for ESEF reports."""
    result = normalise("lei:X", two_reports(), CHART, MAPPING, years=2, source=Source.SEC_XBRL)
    assert by_line(result, 2025)["lease_interest"].reason == NOT_TAGGED


def test_a_year_presented_in_another_currency_says_so_instead_of_not_tagged():
    raw = [flow("Revenue", "1000", Y25, unit="USD"), fact("Assets", "5000", Y25[1], unit="USD"),
           flow("ProfitLossFromOperatingActivities", "100", Y25, unit="USD"),
           flow("Revenue", "800", Y24, unit="GBP", report="R2024", fy=2024),
           fact("Assets", "4000", Y24[1], unit="GBP", report="R2024", fy=2024),
           flow("BasicEarningsLossPerShare", "0.5", Y24, unit="GBP/shares", report="R2024", fy=2024)]
    result = normalise("lei:X", raw, CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y24 = by_line(result, 2024)
    assert result.currency == "USD"
    assert y24["revenue"].reason == "other_currency:GBP" and y24["revenue"].value is None
    assert y24["revenue"].detail == {"reporting_currency": "USD"}
    assert y24["eps_basic"].reason == "other_currency:GBP/shares"
    assert y24["cash"].reason == NOT_TAGGED  # not tagged in any currency


def test_an_unmapped_ifrs_exchange_rate_effect_is_named_on_the_missing_fx_line():
    raw = [*two_reports(), flow("EffectOfExchangeRateChangesOnCashAndCashEquivalentsHeldAbroad", "5", Y25)]
    result = normalise("lei:X", raw, CHART, MAPPING, years=2, source=Source.ESEF_XBRL)
    fx = by_line(result, 2025)["fx_effect"]
    assert fx.detail["unmapped_fx_concepts"] == [
        "ifrs-full:EffectOfExchangeRateChangesOnCashAndCashEquivalentsHeldAbroad"]


def test_a_year_without_its_own_report_is_no_filing_for_year_never_note_only_or_another_currency():
    """A line without a report is not a line of the notes: the year before the first report says it
    has none, even when a later report gives it as a comparative in another currency."""
    y23 = (date(2023, 1, 1), date(2023, 12, 31))
    raw = [*two_reports(), flow("Revenue", "700", y23, unit="GBP", report="R2024", fy=2024)]
    result = normalise("lei:X", raw, CHART, MAPPING, years=3, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y23_lines = by_line(result, 2023)
    assert y23_lines["lease_interest"].reason == NO_FILING_FOR_YEAR
    assert y23_lines["revenue"].reason == NO_FILING_FOR_YEAR and y23_lines["revenue"].value is None


# ---- the cash-flow statement's own closing cash (the balance sheet may close net of overdrafts) ------

CLOSING = "CashAndCashEquivalentsIfDifferentFromStatementOfFinancialPosition"


def cash_facts(*, with_statement_concept=True):
    rows = [flow("Revenue", "1000", Y25), flow("Revenue", "900", Y24),
            flow("Revenue", "900", Y24, report="R2024", fy=2024),  # 2024 has a report of its own
            fact("CashAndCashEquivalents", "1400", Y25[1]), fact("CashAndCashEquivalents", "1500", Y24[1])]
    if with_statement_concept:
        rows += [fact(CLOSING, "1301", Y25[1]), fact(CLOSING, "1415", Y24[1])]
    return rows


def test_cash_cf_takes_the_closing_concept_of_the_cash_flow_statement_over_the_balance_sheets():
    result = normalise("lei:X", cash_facts(), CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    y25, y24 = by_line(result, 2025), by_line(result, 2024)
    assert (y25["cash_cf"].value, y25["cash_cf"].concept) == (Decimal("1301"), f"ifrs-full:{CLOSING}")
    assert y24["cash_cf"].value == Decimal("1415")
    assert y25["cash"].value == Decimal("1400")  # the balance sheet keeps its own concept


def test_cash_cf_falls_back_to_the_balance_sheet_concept_when_the_statement_has_no_closing_concept():
    result = normalise("lei:X", cash_facts(with_statement_concept=False), CHART, MAPPING, years=2,
                       source=Source.ESEF_XBRL, note_only=NOTE_ONLY_LINES)
    y25 = by_line(result, 2025)
    assert (y25["cash_cf"].value, y25["cash_cf"].concept) == (Decimal("1400"),
                                                              "ifrs-full:CashAndCashEquivalents")


def test_the_cash_roll_closes_on_the_statements_closing_cash_and_still_fails_on_a_real_mismatch():
    from valor.integrity import FAIL, PASS, check_integrity

    def roll(change):
        rows = cash_facts() + [flow("IncreaseDecreaseInCashAndCashEquivalents", change, Y25)]
        facts = normalise("lei:X", rows, CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                          note_only=NOTE_ONLY_LINES).facts
        _, results = check_integrity(facts, CHART, MAPPING)
        return [r.outcome for r in results if r.identity == "cf_cash_roll" and r.fiscal_year == 2025]

    assert roll("-114") == [PASS]  # 1415 - 114 = 1301; the balance sheet's 1500 would not
    assert roll("-100") == [FAIL]


def one_year(*facts):
    base = [flow("Revenue", "1000", Y25), fact("Assets", "5000", Y25[1])]
    return by_line(normalise("lei:X", [*base, *facts], CHART, MAPPING, years=1, source=Source.ESEF_XBRL,
                             note_only=NOTE_ONLY_LINES), 2025)


def test_the_associates_are_read_from_the_taxonomys_singular_name():
    f = one_year(fact("InvestmentAccountedForUsingEquityMethod", "70", Y25[1]))["associates_investments"]
    assert (f.value, f.concept) == (Decimal("70"), "ifrs-full:InvestmentAccountedForUsingEquityMethod")
    assert Flag.JUDGEMENT not in f.flags


def test_the_inventories_total_is_read_and_the_plain_element_is_preferred():
    alone = one_year(fact("InventoriesTotal", "40", Y25[1]))["inventories"]
    assert (alone.value, alone.concept) == (Decimal("40"), "ifrs-full:InventoriesTotal")
    assert Flag.JUDGEMENT in alone.flags  # nothing says it holds no non-current inventories
    both = one_year(fact("InventoriesTotal", "41", Y25[1]),
                    fact("Inventories", "40", Y25[1]))["inventories"]
    assert (both.value, both.concept) == (Decimal("40"), "ifrs-full:Inventories")


FLOWS = [("cfo", "Operating"), ("cfi", "Investing"), ("cff", "Financing")]


@pytest.mark.parametrize("line,activity", FLOWS)
def test_the_continuing_flow_stands_for_the_total_only_as_a_judgement(line, activity):
    name = f"CashFlowsFromUsedIn{activity}Activities"
    alone = one_year(flow(f"{name}ContinuingOperations", "415", Y25))[line]
    assert (alone.value, alone.concept) == (Decimal("415"), f"ifrs-full:{name}ContinuingOperations")
    assert Flag.JUDGEMENT in alone.flags
    total = one_year(flow(f"{name}ContinuingOperations", "415", Y25), flow(name, "500", Y25))[line]
    assert (total.value, total.concept) == (Decimal("500"), f"ifrs-full:{name}")
    assert Flag.JUDGEMENT not in total.flags


@pytest.mark.parametrize("line,activity", FLOWS)
def test_the_continuing_flow_is_not_the_total_beside_a_discontinued_flow(line, activity):
    name = f"CashFlowsFromUsedIn{activity}Activities"
    f = one_year(flow(f"{name}ContinuingOperations", "415", Y25),
                 flow(f"{name}DiscontinuedOperations", "85", Y25))[line]
    assert (f.status, f.value, f.reason) == (Status.MISSING, None, NOT_TAGGED)
    assert [e["why"] for e in f.detail["shadowed"]] == [f"gate:ifrs-full:{name}DiscontinuedOperations"]


def parts(cfo="415", cfi="-100", cff="-200"):
    return [flow(f"CashFlowsFromUsedIn{a}ActivitiesContinuingOperations", v, Y25)
            for (_, a), v in zip(FLOWS, (cfo, cfi, cff), strict=True)]


def net_change(value):
    return flow("IncreaseDecreaseInCashAndCashEquivalents", value, Y25)


def flows_of(figures):
    return [figures[line].value for line, _ in FLOWS]


STAND = [Decimal("415"), Decimal("-100"), Decimal("-200")]
CLOSED = [None, None, None]


@pytest.mark.parametrize("earlier,later", [("", "ContinuingOperations"), ("ContinuingOperations", "")])
@pytest.mark.parametrize("line,activity", FLOWS)
def test_the_continuing_flow_never_displaces_a_total_some_report_tags(line, activity, earlier, later):
    name = f"CashFlowsFromUsedIn{activity}Activities"
    values = {"": "500", "ContinuingOperations": "415"}
    facts = [flow("Revenue", "900", Y24, report="R2024", fy=2024),
             flow(name + earlier, values[earlier], Y24, report="R2024", fy=2024),
             flow("Revenue", "1000", Y25), flow("Revenue", "900", Y24),
             flow(name + later, values[later], Y24)]
    result = normalise("lei:X", facts, CHART, MAPPING, years=2, source=Source.ESEF_XBRL,
                       note_only=NOTE_ONLY_LINES)
    f = by_line(result, 2024)[line]
    assert (f.value, f.concept, f.flags) == (Decimal("500"), f"ifrs-full:{name}", ())
    assert [(e["value"], e["why"]) for e in f.detail["shadowed"]] == [("415", "part_of_total")]


@pytest.mark.parametrize("line,activity", FLOWS)
def test_the_continuing_flow_is_not_the_total_with_a_discontinued_result(line, activity):
    name = f"CashFlowsFromUsedIn{activity}ActivitiesContinuingOperations"
    f = one_year(flow(name, "415", Y25), flow("ProfitLossFromDiscontinuedOperations", "-7", Y25))[line]
    assert (f.status, f.value, f.reason) == (Status.MISSING, None, NOT_TAGGED)
    assert [e["why"] for e in f.detail["shadowed"]] == ["gate:ifrs-full:ProfitLossFromDiscontinuedOperations"]


@pytest.mark.parametrize("line,activity", FLOWS)
def test_a_discontinued_flow_or_result_of_zero_lets_the_continuing_flow_stand(line, activity):
    name = f"CashFlowsFromUsedIn{activity}Activities"
    f = one_year(flow(f"{name}ContinuingOperations", "415", Y25),
                 flow(f"{name}DiscontinuedOperations", "0", Y25),
                 flow("ProfitLossFromDiscontinuedOperations", "0", Y25))[line]
    assert (f.value, Flag.JUDGEMENT in f.flags) == (Decimal("415"), True)


def test_a_gate_of_a_whole_concept_still_counts_a_zero():
    [total, continuing] = MAPPING.for_line("cfo")
    strict = replace(MAPPING, candidates={**MAPPING.candidates,
                                          "cfo": (total, replace(continuing, part=False))})
    name = "CashFlowsFromUsedInOperatingActivities"
    facts = [flow("Revenue", "1000", Y25), flow(f"{name}ContinuingOperations", "415", Y25),
             flow(f"{name}DiscontinuedOperations", "0", Y25)]
    result = normalise("lei:X", facts, CHART, strict, years=1, source=Source.ESEF_XBRL)
    assert by_line(result, 2025)["cfo"].value is None


@pytest.mark.parametrize("extra", [
    [net_change("115")],
    [net_change("125"), flow("EffectOfExchangeRateChangesOnCashAndCashEquivalents", "10", Y25)],
    [],  # nothing to check against
])
def test_the_continuing_flows_stand_when_they_tie_or_cannot_be_checked(extra):
    figures = one_year(*parts(), *extra)
    assert flows_of(figures) == STAND
    assert all(Flag.JUDGEMENT in figures[line].flags for line, _ in FLOWS)


@pytest.mark.parametrize("extra", [
    [net_change("195")],  # no exchange effect tagged: the gap is the discontinued operations
    [net_change("115"), flow("EffectOfExchangeRateChangesOnCashAndCashEquivalents", "10", Y25)],
])
def test_the_continuing_flows_are_not_the_totals_when_the_net_change_does_not_tie(extra):
    figures = one_year(*parts(), *extra)
    assert flows_of(figures) == CLOSED
    for line, _ in FLOWS:
        f = figures[line]
        assert (f.status, f.reason, f.flags) == (Status.MISSING, NOT_TAGGED, ())
        [entry] = f.detail["shadowed"]
        assert (entry["why"], entry["value"]) == ("net_change_does_not_tie", str(STAND[FLOWS.index(
            (line, entry["concept"].split("UsedIn")[1].split("Activities")[0]))]))


def test_only_the_continuing_flows_are_closed_by_the_net_change_and_a_total_stays():
    figures = one_year(*parts(), flow("CashFlowsFromUsedInFinancingActivities", "-200", Y25),
                       net_change("195"))
    assert flows_of(figures) == [None, None, Decimal("-200")]


def test_totals_that_do_not_tie_keep_their_figures():
    totals = [flow(f"CashFlowsFromUsedIn{a}Activities", v, Y25)
              for (_, a), v in zip(FLOWS, ("415", "-100", "-200"), strict=True)]
    assert flows_of(one_year(*totals, net_change("195"))) == STAND


def test_an_exchange_effect_nobody_maps_or_a_missing_flow_leaves_the_net_change_unchecked():
    hidden = flow("EffectOfExchangeRateChangesInDisguise", "80", Y25)
    hidden = replace(hidden, concept="acme:ExchangeRateEffectOnCash")
    assert flows_of(one_year(*parts(), net_change("195"), hidden)) == STAND
    assert flows_of(one_year(*parts()[:2], net_change("195")))[:2] == STAND[:2]


def test_a_lower_ranked_concept_that_is_no_part_still_replaces_an_older_figure():
    # only a part keeps off the whole: any other fallback a later report tags is the restated figure
    facts = [flow("Revenue", "900", Y24, report="R2024", fy=2024),
             fact("Inventories", "40", Y24[1], report="R2024", fy=2024),
             flow("Revenue", "1000", Y25), flow("Revenue", "900", Y24),
             fact("InventoriesTotal", "41", Y24[1])]
    result = normalise("lei:X", facts, CHART, MAPPING, years=2, source=Source.ESEF_XBRL)
    f = by_line(result, 2024)["inventories"]
    assert (f.value, f.concept) == (Decimal("41"), "ifrs-full:InventoriesTotal")
    assert Flag.RESTATED in f.flags


def override(activity, line, ident=7):
    concept = f"ifrs-full:CashFlowsFromUsedIn{activity}ActivitiesContinuingOperations"
    return Override(ident, "lei:X", "concept", concept, line, date(2024, 1, 1), date(2025, 12, 31),
                    "the filer's total", "2026-01-01")


def overridden(*facts):
    overrides = [override(activity, line, i) for i, (line, activity) in enumerate(FLOWS, start=1)]
    result = normalise("lei:X", [flow("Revenue", "1000", Y25), *facts], CHART, MAPPING, years=1,
                       source=Source.ESEF_XBRL, overrides=overrides, note_only=NOTE_ONLY_LINES)
    return by_line(result, 2025), override_effects(overrides, result.facts)


@pytest.mark.parametrize("extra", [
    [net_change("195")],  # does not tie
    [flow("ProfitLossFromDiscontinuedOperations", "-7", Y25)],  # the gate
    [flow(f"CashFlowsFromUsedIn{a}ActivitiesDiscontinuedOperations", "80", Y25) for _, a in FLOWS],
    [flow(f"CashFlowsFromUsedIn{a}Activities", "500", Y25) for _, a in FLOWS],  # a tagged total
])
def test_an_override_of_a_continuing_flow_always_sets_the_figure(extra):
    figures, effects = overridden(*parts(), *extra)
    assert flows_of(figures) == STAND
    assert [figures[line].detail["override_id"] for line, _ in FLOWS] == [1, 2, 3]
    assert [(e["effect"], e["figures"]) for e in effects.values()] == [("applied", 1)] * 3


def test_an_override_of_one_flow_leaves_the_tie_to_the_other_continuing_flows():
    result = normalise("lei:X", [flow("Revenue", "1000", Y25), *parts(), net_change("195")], CHART, MAPPING,
                       years=1, source=Source.ESEF_XBRL, overrides=[override("Operating", "cfo")],
                       note_only=NOTE_ONLY_LINES)
    assert flows_of(by_line(result, 2025)) == [Decimal("415"), None, None]


H1_25, H1_26 = (date(2025, 1, 1), date(2025, 6, 30)), (date(2026, 1, 1), date(2026, 6, 30))


def interim_flow(name, value):
    return replace(flow(name, value, H1_26, report="Q2-26", fy=2026, filed=date(2026, 8, 1)), form="10-Q")


def interim_cfo(*facts):
    annual = [replace(f, form="20-F") for f in (
        flow("Revenue", "1000", Y25), flow("CashFlowsFromUsedInOperatingActivities", "415", Y25))]
    result = normalise("lei:X", [*annual, *facts], CHART, MAPPING, years=1, source=Source.SEC_XBRL,
                       note_only=NOTE_ONLY_LINES)
    [f] = [f for f in result.interim if f.line_item == "cfo"]
    return f


CFO = "CashFlowsFromUsedInOperatingActivities"


@pytest.mark.parametrize("facts,value", [
    ([interim_flow(CFO, "150")], Decimal("150")),
    ([interim_flow(f"{CFO}ContinuingOperations", "140")], Decimal("140")),
    ([interim_flow(f"{CFO}ContinuingOperations", "140"),
      interim_flow(f"{CFO}DiscontinuedOperations", "0"),
      interim_flow("ProfitLossFromDiscontinuedOperations", "0")], Decimal("140")),
    ([interim_flow(f"{CFO}ContinuingOperations", "140"),
      interim_flow(f"{CFO}DiscontinuedOperations", "9")], None),
    ([interim_flow(f"{CFO}ContinuingOperations", "140"),
      interim_flow("ProfitLossFromDiscontinuedOperations", "-9")], None),
])
def test_the_interim_flows_of_an_ifrs_filer_take_the_same_gates(facts, value):
    assert interim_cfo(*facts).value == value


# ---- a paid interest tagged with the wrong sign ----------------------------------------------------

PAID = "InterestPaidClassifiedAsOperatingActivities"  # mapped with sign -1: positive as tagged is an outflow


def paid(*values, source=Source.ESEF_XBRL, **kw):
    """The interest paid of 2024 as tagged by one to three reports, oldest first: the last one is of 2025,
    the first the report of 2024, the middle one that year's report filed again."""
    reports = [("R2024", 2024, date(2024, 12, 31)), ("R2024b", 2024, date(2025, 6, 30)),
               ("R2025", 2025, date(2025, 12, 31))]
    used = reports[-1:] if len(values) == 1 else reports[:len(values) - 1] + reports[-1:]
    raw = two_reports() + [flow(PAID, v, Y24, report=name, fy=fy, filed=filed)
                           for v, (name, fy, filed) in zip(values, used, strict=True)]
    result = normalise("lei:X", raw, CHART, MAPPING, years=2, source=source, **kw)
    return by_line(result, 2024)["interest_paid"]


def test_a_paid_interest_that_comes_out_as_a_receipt_is_a_gap_and_its_sign_is_never_flipped():
    found = paid("-16")
    assert (found.value, found.status, found.reason) == (None, Status.MISSING, "paid_tagged_as_receipt")
    assert found.detail["shadowed"] == [
        {"concept": f"ifrs-full:{PAID}", "value": "16", "document": "R2025", "why": "paid_tagged_as_receipt"}]


def test_a_newer_report_with_the_exact_negation_of_an_outflow_restates_nothing():
    found = paid("16", "-16")
    assert (found.value, found.document) == (Decimal("-16"), "R2024")
    assert Flag.RESTATED not in found.flags
    assert [(e["document"], e["why"]) for e in found.detail.get("shadowed", [])] == [
        ("R2025", "paid_tagged_as_receipt")]
    assert paid("16", "-16", "-16").value == Decimal("-16")  # the wrong sign repeated is as wrong


@pytest.mark.parametrize("values", [("16", "-17"), ("-17", "-16")])
def test_a_receipt_whose_negation_no_report_gives_is_a_gap(values):
    found = paid(*values)
    assert (found.value, found.reason) == (None, "paid_tagged_as_receipt")


def test_a_report_that_gives_both_signs_proves_neither():
    raw = two_reports() + [flow(PAID, v, Y24) for v in ("16", "-16")]
    found = by_line(normalise("lei:X", raw, CHART, MAPPING, years=2, source=Source.ESEF_XBRL), 2024)
    assert (found["interest_paid"].value, found["interest_paid"].status) == (None, Status.CONFLICT)


def test_a_receipt_with_another_figure_between_it_and_its_negation_is_set_aside():
    found = paid("16", "12", "-16")
    assert found.value == Decimal("-12") and Flag.RESTATED in found.flags


@pytest.mark.parametrize("values", [("-6", "6", "7"), ("6", "-6", "7")])
def test_a_restated_amount_keeps_its_mark_and_history_when_the_first_one_also_came_as_a_receipt(values):
    found = paid(*values)
    assert found.value == Decimal("-7") and Flag.RESTATED in found.flags
    assert found.detail["original_value"] == "-6"
    assert [h["value"] for h in found.detail["history"]] == ["-6", "-7"]


def test_an_amount_restated_after_a_receipt_nobody_gives_as_an_outflow_keeps_its_history():
    found = paid("-6", "7")
    assert found.value == Decimal("-7") and Flag.RESTATED in found.flags
    assert [h["value"] for h in found.detail["history"]] == ["6", "-7"]


def test_an_outflow_a_newer_report_changed_is_still_restated():
    found = paid("16", "12")
    assert found.value == Decimal("-12") and Flag.RESTATED in found.flags


def test_an_outflow_after_an_older_receipt_restates_nothing():
    found = paid("-16", "16")
    assert (found.value, found.document) == (Decimal("-16"), "R2025")
    assert Flag.RESTATED not in found.flags
    assert [(e["document"], e["why"]) for e in found.detail.get("shadowed", [])] == [
        ("R2024", "paid_tagged_as_receipt")]


def test_a_company_of_the_sec_reads_its_paid_interest_as_it_did():
    found = paid("16", "-16", source=Source.SEC_XBRL)
    assert found.value == Decimal("16") and Flag.RESTATED in found.flags


def test_an_override_with_the_right_sign_is_the_way_out_of_the_gap():
    override = Override(1, "lei:X", "concept", f"ifrs-full:{PAID}", "interest_paid", Y24[0], Y24[1],
                        "read in the printed statement", "2026-01-01", sign=1)
    assert paid("-16", overrides=[override]).value == Decimal("-16")
