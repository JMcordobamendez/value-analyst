"""Builders for RawFact lists and a normaliser runner, shared by the normaliser tests."""

from datetime import date
from decimal import Decimal

from valor.chart import load_us_gaap
from valor.normalise import normalise
from valor.sec.facts import RawFact

D = date.fromisoformat
CHART, MAPPING = load_us_gaap()
FILED = {2017: "2017-11-01", 2018: "2018-11-01", 2019: "2019-11-01", 2020: "2020-11-01",
         2021: "2021-11-01"}


def flow(concept, year, val, *, unit="USD", accn=None, fy=None, filed=None, form="10-K",
         start=None, end=None, taxonomy="us-gaap", prefix=None, fp="FY"):
    end = end or f"{year}-09-30"
    start = start or f"{year - 1}-10-01"
    return RawFact(f"{prefix or taxonomy}:{concept}", unit, D(start), D(end), Decimal(val),
                   accn or f"A{fy or year}", form, D(filed or FILED[fy or year]), fy or year, fp)


def inst(concept, year, val, *, unit="USD", accn=None, fy=None, filed=None, form="10-K",
         end=None, fp="FY"):
    end = end or f"{year}-09-30"
    return RawFact(f"us-gaap:{concept}", unit, None, D(end), Decimal(val),
                   accn or f"A{fy or year}", form, D(filed or FILED[fy or year]), fy or year, fp)


def run(raw, **kw):
    return normalise("sec:1", raw, CHART, MAPPING, **kw)


def pick(result, line, year):
    [f] = [f for f in result.facts if f.line_item == line and f.fiscal_year == year]
    return f


def cover(shares, *, accn, filed, form="10-K", fy=2021):
    """The share count on the cover page of a filing (dei:EntityCommonStockSharesOutstanding)."""
    return RawFact("dei:EntityCommonStockSharesOutstanding", "shares", None, D(filed),
                   Decimal(shares), accn, form, D(filed), fy, "FY")
