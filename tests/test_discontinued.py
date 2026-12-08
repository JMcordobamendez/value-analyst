from datetime import date
from decimal import Decimal

from metric_support import C, facts_of

from valor import discontinued
from valor.analysis import analyse
from valor.fx import FxBook
from valor.model import NOT_TAGGED, Status
from valor.report import identity_tables
from valor.store import Company

D = Decimal
YEARS = [2022, 2023, 2024, 2025]
SENTENCE = ("revenue, EBIT and capex of this year may be those of the continuing operations only "
            "while net profit and operating cash flow may include the discontinued ones: do not "
            "mix them in one ratio without reading the note")


def lines(disc):
    return facts_of({"discontinued_ops": disc, "revenue": [100, 110, 120, 130]}, years=YEARS)


def test_a_year_with_discontinued_operations_warns_and_a_year_without_does_not():
    facts = lines([None, D("-5"), D("7.5"), None])
    assert discontinued.years(facts) == {2023: D("-5"), 2024: D("7.5")}
    assert [w[:4] for w in discontinued.warnings(facts)] == ["2023", "2024"]


def test_the_years_come_in_order_whatever_the_order_of_the_facts():
    facts = lines([None, D("1"), D("2"), D("3")])
    scrambled = [facts[3], facts[1], facts[2], facts[0], *facts[4:]]
    assert list(discontinued.years(scrambled)) == [2023, 2024, 2025]
    assert [w[:4] for w in discontinued.warnings(scrambled)] == ["2023", "2024", "2025"]


def test_a_zero_discontinued_line_does_not_warn():
    facts = lines([0, 0, D("0.00"), 3])
    assert discontinued.years(facts) == {2025: D("3")}
    assert len(discontinued.warnings(facts)) == 1


def test_an_untagged_or_note_only_line_does_not_warn_and_does_not_claim_there_are_none():
    facts = lines([None, C(None, Status.MISSING, reason="note_only"),
                   C(None, Status.MISSING, reason=NOT_TAGGED), None])
    assert discontinued.years(facts) == {}
    assert discontinued.warnings(facts) == []
    assert discontinued.years([]) == {} and discontinued.warnings([]) == []


def test_the_warning_names_the_year_the_amount_and_the_reason_in_a_fixed_sentence():
    [text] = discontinued.warnings(lines([None, None, D("-1234.5"), None]))
    assert text == f"2024: discontinued operations of -1234.5 in the year; {SENTENCE}"


def company():
    return Company("c", "Synth", ticker="SYN", currency="USD", fetched_on="2026-10-21",
                   detail={"cover_count": {"status": "ok", "shares": "100", "as_of": "2025-12-15"},
                           "share_count_check": "ok", "last_annual": {"filed": "2026-02-15"}})


def analysed(facts):
    return analyse(company(), facts, None, FxBook({}), today=date(2026, 4, 5))


def test_metrics_carries_the_warning_in_its_warnings_list():
    out = analysed(lines([None, None, None, D("9")]))
    assert out["warnings"] == [f"2025: discontinued operations of 9 in the year; {SENTENCE}"]
    assert "discontinued" not in str(out["latest_balance"])


def test_the_warning_covers_every_stored_year_not_only_the_years_shown():
    facts = lines([D("-8"), None, None, None])
    out = analyse(company(), facts, None, FxBook({}), years=2, today=date(2026, 4, 5))
    assert out["fiscal_years"] == [2024, 2025]
    assert [w[:4] for w in out["warnings"]] == ["2022"]


NOTE = "El motor solo ve las actividades interrumpidas que la empresa etiqueta en su cuenta de resultados"


def test_the_identity_table_lists_the_years_with_discontinued_operations_in_millions():
    identity = {"standard": "ifrs-full", "lei": None, "isin": None, "cik": None, "source": "sec_xbrl",
                "cross_check": None, "years": {"sec_xbrl": [2024, 2025]}, "currency": "EUR",
                "discontinued": {2025: D("7500000"), 2024: D("-5000000")}}
    text = identity_tables(identity)["identity"]
    assert "| Años con actividades interrumpidas | 2024: -5,0 M EUR; 2025: 7,5 M EUR |" in text
    assert NOTE in text
    del identity["discontinued"]
    without = identity_tables(identity)["identity"]
    assert "Años con actividades interrumpidas" not in without
    assert NOTE in without  # the absence of a row is when the reader needs the sentence


def test_latest_gives_no_discontinued_warning():
    from test_latest import annual
    from test_latest import run as latest_run
    out = latest_run(yearly=[*annual(), *lines([None, None, D("-3"), D("4")])])
    assert not any("discontinued" in w for w in out.get("warnings", []))


NORMALISED = ("fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
              "fcf_normalised_total_capex_before_leases")


def apart(series):
    """The series without what the discontinued result is meant to move: the bridge and the four figures."""
    return {group: {k: v for k, v in rows.items() if k not in NORMALISED}
            for group, rows in series.items() if group != "fcf_bridge"}


def test_the_discontinued_result_leaves_the_normalised_figure_and_the_bridge_shows_it():
    base = {"revenue": [100, 110, 120, 130], "ppe_net": [100, 100, 100, 100], "capex_ppe": [-10] * 4,
            "dep_ppe": [10] * 4, "net_profit": [20, 21, 22, 23], "da_total": [10] * 4,
            "lease_principal_paid": [-3] * 4}
    plain = analysed(facts_of({**base, "discontinued_ops": [None] * 4}, years=YEARS))
    marked = analysed(facts_of({**base, "discontinued_ops": [None, None, 40, -50]}, years=YEARS))

    def at(out, group, name, year):
        cell = out["series"][group][name][str(year)]
        assert cell["value"] is not None, cell
        return Decimal(cell["value"])

    for year, result in ((2024, 40), (2025, -50)):
        assert at(marked, "fcf_bridge", "discontinued_ops", year) == -result
        figure_marked = at(marked, "cash", "fcf_normalised", year)
        assert figure_marked == at(plain, "cash", "fcf_normalised", year) - result
        assert at(marked, "fcf_bridge", "result", year) == at(marked, "cash", "fcf_normalised", year)
    assert at(marked, "cash", "fcf_normalised", 2023) == at(plain, "cash", "fcf_normalised", 2023)
    assert at(plain, "fcf_bridge", "discontinued_ops", 2024) == 0


def test_the_warning_changes_no_figure():
    base = {"revenue": [100, 110, 120, 130], "ebit": [20, 22, 24, 26],
            "net_profit_attrib": [15, 16, 17, 18], "cfo": [30, 31, 32, 33],
            "capex_ppe": [-10, -10, -11, -11]}
    plain = analysed(facts_of({**base, "discontinued_ops": [None] * 4}, years=YEARS))
    marked = analysed(facts_of({**base, "discontinued_ops": [None, None, 40, 50]}, years=YEARS))
    assert apart(marked["series"]) == apart(plain["series"]) and marked["averages"] == plain["averages"]
    for key in ("counts", "stability", "fcf_cash_means", "market"):
        assert marked[key] == plain[key], key
    assert plain["warnings"] == [] and len(marked["warnings"]) == 2
