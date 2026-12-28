"""A bank for the tests of the banks plan: the figures of Bankinter 2025 and 2024, in thousands of euros, from
the group's accounts as the CNMV publishes them (page = page of the printed register file). Public figures;
no PDF is stored."""

from __future__ import annotations

from decimal import Decimal as D

from metric_support import C, facts_of
from realestate_support import entry, printed

from valor.banktags import HELD_FOR_SALE
from valor.calc import Grid
from valor.realestate import Kind

THOUSAND = D(1000)
BANK = Kind("bank", None, None, {}, None)
YEARS = [2023, 2024, 2025]
# chart lines. 2023 is the comparative that the 2024 filing tags (not read on a page).
LINES = {"total_assets": (113_011_600, 121_971_823, 131_018_892),          # p. 12
         "other_intangibles": (302_000, 320_446, 370_906),                 # p. 12, goodwill included
         "total_equity": (5_322_940, 5_877_665, 6_411_484),                # p. 14
         "net_profit_attrib": (None, 952_971, 1_089_976)}                  # p. 15
TAGGED = {"InterestRevenueExpense": (None, 2_278_408, 2_237_092),           # p. 15
          "GrossProfit": (None, 2_901_478, 3_046_869),                      # p. 15
          "AdministrativeExpense": (None, 966_269, 1_009_125),              # p. 15
          "DepreciationAndAmortisationExpense": (None, 87_453, 90_358),     # p. 15
          "ImpairmentLossOnFinancialAssets": (None, 359_100, 312_500),      # ESEF tag
          "LoansAndAdvancesToCustomers": (74_199_000, 77_060_329, 80_675_874),
          "DepositsFromCustomers": (None, 86_308_704, 96_190_234),          # p. 13
          HELD_FOR_SALE: (None, 164_523, 133_362)}                          # p. 12
MONEY = {"customer_loans": (74_199_000, 77_060_329, 80_675_874),
         "shares_outstanding": (None, None, None),
         "hybrid_coupon": (None, 30_758, 41_350),                           # p. 82
         "dividends_paid": (None, 462_348, 516_717),                        # p. 19
         "bad_loans": (None, 1_883_804, 1_811_685),                         # p. 134 and 202
         "bad_loan_base": (None, 89_204_429, 93_184_129),
         "credit_provisions": (None, 1_296_822, 1_230_032),
         "cet1_capital": (None, 5_272_237, 5_781_431),                      # p. 167
         "risk_weighted_assets": (None, 42_475_608, 45_453_891),
         "bonds_book": (None, 14_226_418, 15_101_561),                      # p. 112 and 115
         "bonds_fair_value": (None, 13_941_980, 15_058_078)}
PERCENT = {"bad_loan_ratio": (None, "2.11", "1.94"), "cet1_ratio_printed": (None, "12.41", "12.72"),
           "cet1_requirement": (None, "8.01", "8.36"), "lcr": (None, None, "181.2")}  # p. 143 and 167
SHARES = {2024: D(898_677_068), 2025: D(898_696_272)}  # p. 79 and 80, issued less treasury
CHARGES = {2024: [("3,791", "in_income"), ("95,001", "in_income"), (None, "in_income")],     # p. 93
           2025: [("4,335", "in_income"), (None, "in_income")]}


def record(measure, year, *, thousands=None, percent=None, shares=None, parts=None, absent=False,
           group=True, **qualifiers):
    """An entry as ``printed`` stores it, with what the page prints."""
    figures, value, effect = [], None, None
    if thousands is not None:
        value = D(thousands) * THOUSAND
        figures = [{"figure": str(thousands), "page": 1, "scale": "thousands"}]
    if percent is not None:
        value, figures = D(percent) / 100, [{"figure": percent, "page": 1, "scale": None}]
    if shares is not None:
        value, figures = D(shares), [{"figure": str(int(shares)), "page": 1, "scale": "units"}]
    if parts is not None:
        figures = [{"figure": f and f.replace(",", ""), "page": 93, "scale": "thousands" if f else None,
                    "place": p} for f, p in parts]
        value = sum((D(f.replace(",", "")) * THOUSAND for f, _ in parts if f), D(0))
    if absent:
        value, effect, figures = None, "absent", [{"figure": None, "page": 1, "scale": None}]
    if measure == "hybrid_coupon" and not absent:
        effect = "raises"
    out = entry(measure, year, value=value, effect=effect)
    if measure == "customer_loans":
        out["definition"] = "Loans and advances to customers net of provisions, without debt securities"
    said = dict({"perimeter": "group"} if group else {}, **qualifiers)
    return {**out, "printed": figures, **({"qualifiers": said} if said else {})}


def qualifiers_of(measure, year):
    """The qualifiers the command asks of these measures."""
    if measure.startswith("bad_loan"):
        return {"base": "loans_and_guarantees"}
    if measure in ("credit_provisions", "coverage_printed"):
        return {"base": "loans_and_guarantees"}
    if measure in ("cet1_capital", "risk_weighted_assets", "cet1_ratio_printed"):
        return {"rules": "full", "as_of": f"{year}-12-31"}
    return {"average": "closing"} if measure == "lcr" else {}


def records(*, without=()):
    out = []
    for i, year in enumerate(YEARS):
        for measure, values in MONEY.items():
            if values[i] is not None:
                out.append(record(measure, year, thousands=values[i], **qualifiers_of(measure, year)))
        for measure, values in PERCENT.items():
            if values[i] is not None:
                out.append(record(measure, year, percent=values[i], **qualifiers_of(measure, year)))
        out.append(record("hybrid_capital", year, absent=True))      # p. 14: no instrument inside equity
        if year > 2023:
            out.append(record("shares_outstanding", year, shares=SHARES[year]))
            out.append(record("share_repurchases", year, absent=True))
            out.append(record("regulatory_charges", year, parts=CHARGES[year]))
    return [e for e in out if (e["measure"], e["fiscal_year"]) not in without
            and e["measure"] not in without]


def lines(**changed):
    out = {name: [C(None) if v is None else D(v) * THOUSAND for v in values]
           for name, values in LINES.items()}
    return {**out, **changed}


def tagged(**changed):
    """``detail["bank"]``; ``changed`` is concept -> (2023, 2024, 2025) in thousands, or ``conflict``."""
    out = {}
    for concept, values in {**TAGGED, **changed}.items():
        for year, value in zip(YEARS, values, strict=True):
            if value is not None:
                out.setdefault(str(year), {})[concept] = (value if value == "conflict"
                                                          else str(D(value) * THOUSAND))
    return out


def bank_grid(*, entries=None, raw=None, events=(), chart_lines=None):
    return Grid(facts_of(chart_lines or lines(), years=YEARS), events, kind=BANK,
                printed=printed(*(records() if entries is None else entries)),
                raw=tagged() if raw is None else raw)


__all__ = ["BANK", "YEARS", "bank_grid", "lines", "record", "records", "tagged"]
