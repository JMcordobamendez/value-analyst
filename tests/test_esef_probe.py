import json
from datetime import date

from esef_probe import filing_rows, fiscal_period_end, latest_per_period, plain_facts, summarise

LEI = "549300TTCXZOGZM2EY83"


def api_item(fxo_suffix, period_end, added, published="2026-03-11 00:00:00", errors=0):
    return {"type": "filing", "id": "1", "attributes": {
        "period_end": period_end, "fxo_id": f"{LEI}-{period_end}-ESEF-ES-{fxo_suffix}",
        "date_added": added, "published": published, "json_url": f"/x/{fxo_suffix}.json",
        "error_count": errors}}


def test_filing_rows_read_the_json_api_shape_including_a_missing_published_date():
    body = json.dumps({"data": [api_item(0, "2025-01-31", "2025-04-01 10:00:00"),
                                api_item(1, "2025-01-31", "2025-05-01 10:00:00", published=None)]})
    rows = filing_rows(body.encode())
    assert [(r.variant, r.published) for r in rows] == [(0, "2026-03-11 00:00:00"), (1, None)]
    assert rows[0].period_end == date(2025, 1, 31)


def test_the_highest_resubmission_number_wins_then_the_latest_upload():
    rows = filing_rows(json.dumps({"data": [
        api_item(0, "2025-01-31", "2025-06-01 10:00:00"),
        api_item(1, "2025-01-31", "2025-04-01 10:00:00"),
        api_item(0, "2024-01-31", "2024-04-01 10:00:00")]}).encode())
    best = latest_per_period(rows)
    assert best[date(2025, 1, 31)].variant == 1 and best[date(2024, 1, 31)].variant == 0


def fact(concept, period, value, unit="iso4217:EUR", **extra):
    dims = {"concept": concept, "entity": f"scheme:{LEI}", "period": period, **extra}
    if unit:
        dims["unit"] = unit
    return {"value": value, "decimals": -6, "dimensions": dims}


XBRL = json.dumps({"documentInfo": {"namespaces": {"ifrs-full": "x"}}, "facts": {
    "f1": fact("ifrs-full:Revenue", "2025-02-01T00:00:00/2026-02-01T00:00:00", "39864000000.0"),
    "f2": fact("ifrs-full:Assets", "2026-02-01T00:00:00", "35638000000.0"),
    "f3": fact("ifrs-full:ProfitLoss", "2025-02-01T00:00:00/2026-02-01T00:00:00", "6220000000.0"),
    "f4": fact("ifrs-full:ProfitLoss", "2025-02-01T00:00:00/2026-02-01T00:00:00", "6220000000.0"),
    "f5": fact("ifrs-full:Equity", "2026-02-01T00:00:00", "1.0",
               **{"ifrs-full:ComponentsOfEquityAxis": "ifrs-full:RetainedEarningsMember"}),
    "f6": fact("itx:Custom", "2026-02-01T00:00:00", "5.0"),
}}).encode()


def test_period_ends_are_made_inclusive_because_the_file_ends_are_exclusive():
    by_concept = {f.concept: f for f in plain_facts(XBRL)}
    revenue = by_concept["ifrs-full:Revenue"]
    assert (revenue.start, revenue.end) == (date(2025, 2, 1), date(2026, 1, 31))
    assert by_concept["ifrs-full:Assets"].end == date(2026, 1, 31)  # instant: the day before


def test_summary_counts_repeats_and_dimensional_facts_and_extensions():
    s = summarise(XBRL)
    assert s["facts"] == 6 and s["plain_facts"] == 5
    assert s["extra_dimension_keys"] == {"ifrs-full:ComponentsOfEquityAxis": 1}
    assert s["concept_prefixes"] == {"ifrs-full": 4, "itx": 1}
    assert s["repeated_keys"] == 1 and s["conflicting_repeats"] == 0


def test_same_variant_filings_are_ordered_by_the_later_upload():
    rows = filing_rows(json.dumps({"data": [
        api_item(0, "2025-01-31", "2025-04-01 10:00:00"),
        api_item(0, "2025-01-31", "2025-06-01 10:00:00")]}).encode())
    assert latest_per_period(rows)[date(2025, 1, 31)].date_added == "2025-06-01 10:00:00"


def test_error_count_and_json_url_are_carried_through():
    row = filing_rows(json.dumps({"data": [api_item(0, "2025-01-31", "2025-04-01 10:00:00",
                                                    errors=3)]}).encode())[0]
    assert (row.error_count, row.json_url) == (3, "/x/0.json")


def test_decimals_are_carried_through_and_inf_means_none():
    body = json.dumps({"documentInfo": {}, "facts": {
        "a": fact("ifrs-full:Assets", "2026-02-01T00:00:00", "1"),
        "b": {"value": "2", "decimals": "INF", "dimensions": {
            "concept": "ifrs-full:Equity", "entity": "e", "period": "2026-02-01T00:00:00"}}}}).encode()
    by = {f.concept: f for f in plain_facts(body)}
    assert by["ifrs-full:Assets"].decimals == -6 and by["ifrs-full:Equity"].decimals is None


def test_the_same_fact_with_different_values_is_counted_as_a_conflict():
    body = json.dumps({"documentInfo": {}, "facts": {
        "a": fact("ifrs-full:Assets", "2026-02-01T00:00:00", "1.0"),
        "b": fact("ifrs-full:Assets", "2026-02-01T00:00:00", "2.0")}}).encode()
    s = summarise(body)
    assert s["repeated_keys"] == 1 and s["conflicting_repeats"] == 1


def test_fiscal_period_end_is_the_latest_end_of_a_year_long_context_not_the_best_populated():
    # the comparative year has more facts than the current one; a 1-day dividend context ends later
    facts = {f"p{i}": fact("ifrs-full:Revenue", "2024-01-01T00:00:00/2025-01-01T00:00:00", "1")
             for i in range(5)}
    facts |= {"c": fact("ifrs-full:Revenue", "2025-01-01T00:00:00/2026-01-01T00:00:00", "1"),
              "d": fact("ul:Dividend", "2026-02-12T00:00:00/2026-02-13T00:00:00", "1"),
              "i": fact("ifrs-full:Assets", "2026-01-01T00:00:00", "1")}
    body = json.dumps({"documentInfo": {}, "facts": facts}).encode()
    assert fiscal_period_end(body) == date(2025, 12, 31)
