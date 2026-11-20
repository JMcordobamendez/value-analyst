"""The official share count in the market: the market cap, its marks and the per-share guard."""

from datetime import date
from decimal import Decimal

from metric_support import grid

from valor.fx import FxBook
from valor.metrics import graham
from valor.metrics.market import build_market, per
from valor.model import Flag, Status
from valor.store import Company, QuoteRow

D = Decimal
TODAY = date(2026, 11, 19)
OFFICIAL = {"status": "ok", "shares": "137640289", "as_of": "2026-08-31", "source": "annual_report_pdf",
            "pdf_sha256": "ab" * 32, "pdf_page": 345, "share_count_id": 1,
            "cross_check": {"basis": "net_profit_attrib/eps_basic", "ratio": "0.980"}}
COVER = {"status": "ok", "shares": "100", "as_of": "2026-10-15", "filed": "2026-10-30", "accession": "A-26",
         "form": "10-K"}


def company(**detail):
    base = {"cover_count": {"status": "not_available"}, "share_count_check": "not_available"}
    return Company("lei:X", "Acme N.V.", currency="EUR", detail={**base, **detail})


def market(co, day="2026-11-18"):
    quote = QuoteRow("lei:X", f"{day}T18:00:00", "agreed", D("20"), "EUR", day, None, {"reason": None})
    return build_market(co, quote, FxBook({}), TODAY)


def test_without_a_cover_count_the_official_count_makes_the_market_cap():
    m = market(company(official_count=OFFICIAL))
    assert m.shares.value == 137_640_289 and m.shares.status == Status.PDF_CHECKED_PARTIAL
    assert Flag.JUDGEMENT in m.shares.flags and "official_share_count" in m.shares.notes
    assert m.shares.detail["pdf_page"] == 345 and m.shares.detail["source"] == "annual_report_pdf"
    assert m.cap.value == 20 * 137_640_289 and m.cap.mark == "QP½J"


def test_a_cover_count_wins_over_an_official_one():
    m = market(company(cover_count=COVER, share_count_check="ok", official_count=OFFICIAL))
    assert m.shares.value == 100 and "official_share_count" not in m.shares.notes and not m.guard_lifted


def test_an_official_count_older_than_the_latest_fiscal_year_gives_no_market_cap():
    m = market(company(official_count={**OFFICIAL, "status": "older_than_annual"}))
    assert m.shares.value is None and m.shares.reason == "official_count_older_than_annual"
    assert m.cap.value is None


def test_a_stale_official_count_carries_e_and_keeps_the_per_guard():
    m = market(company(official_count={**OFFICIAL, "as_of": "2026-03-31"}))  # 232 days before the price
    assert Flag.ESTIMATE in m.shares.flags and "stale_share_count" in m.shares.notes
    assert m.guard == "share_count_check:not_available" and not m.guard_lifted
    assert per(grid({"eps_diluted": ["1.21"]}, years=[2026]), 2026, m).value is None


def test_a_fresh_official_count_lifts_the_not_available_guard_and_the_per_carries_j():
    m = market(company(official_count=OFFICIAL))
    assert m.guard is None and m.guard_lifted
    out = per(grid({"eps_diluted": ["1.21"]}, years=[2026]), 2026, m)
    assert out.value is not None and Flag.JUDGEMENT in out.flags
    assert "split_check_by_official_count" in out.notes


def test_the_three_year_per_of_graham_carries_the_same_judgement():
    m = market(company(official_count=OFFICIAL))
    out = graham._per3(grid({"eps_diluted": ["1.00", "1.10", "1.21"]}, years=[2024, 2025, 2026]), 2026, m)
    assert out.value is not None and Flag.JUDGEMENT in out.flags
    assert "split_check_by_official_count" in out.notes


def test_a_jump_is_never_lifted_by_an_official_count():
    m = market(company(official_count=OFFICIAL, share_count_check="jump"))
    assert m.guard == "share_count_check:jump" and not m.guard_lifted


def test_without_any_count_nothing_changes():
    m = market(company())
    assert m.shares.reason == "cover_share_count_not_available"
    assert m.guard == "share_count_check:not_available" and not m.guard_lifted


GRID = grid({"eps_diluted": ["1.21"]}, years=[2026])


def refused(m):
    return m.guard == "share_count_check:not_available" and not m.guard_lifted \
        and per(GRID, 2026, m).value is None


def test_a_cover_count_in_ok_keeps_the_guard_even_with_a_fresh_official_count():
    m = market(company(cover_count=COVER, official_count=OFFICIAL))  # the cover rules: the guard stays
    assert refused(m) and m.shares.value == 100


def test_unresolved_share_classes_keep_the_guard_even_with_a_fresh_official_count():
    m = market(company(cover_count={"status": "unresolved_classes"}, official_count=OFFICIAL))
    assert refused(m) and m.shares.reason == "unresolved_share_classes"


def test_an_official_count_older_than_the_annual_report_does_not_lift_the_guard():
    assert refused(market(company(official_count={**OFFICIAL, "status": "older_than_annual"})))


def test_a_company_without_a_recorded_split_check_has_its_guard_lifted_by_the_count():
    co = Company("lei:X", "Acme N.V.", currency="EUR", detail={"official_count": OFFICIAL})  # a PDF-only one
    m = market(co)
    assert m.guard is None and m.guard_lifted


def test_the_183_day_limit_is_measured_to_the_price_date_for_the_estimate_and_for_the_guard():
    # the price is of 2026-06-30, months before TODAY: 183 days earlier is 2025-12-29 (fresh), 184 is stale
    fresh = market(company(official_count={**OFFICIAL, "as_of": "2025-12-29"}), day="2026-06-30")
    assert Flag.ESTIMATE not in fresh.shares.flags and "stale_share_count" not in fresh.shares.notes
    assert fresh.guard is None and fresh.guard_lifted
    old = market(company(official_count={**OFFICIAL, "as_of": "2025-12-28"}), day="2026-06-30")
    assert Flag.ESTIMATE in old.shares.flags and "stale_share_count" in old.shares.notes
    assert refused(old)
