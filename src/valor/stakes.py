"""When a balance sheet is mostly stakes (spec of the sum of the parts, A): the candidate ``holding``, and the
balance lines no chart line holds, which the sum of the parts needs. A candidate, never a kind: a person
answers it."""

from __future__ import annotations

import tomllib
from collections.abc import Collection, Iterable, Mapping
from datetime import date
from decimal import ROUND_DOWN, Decimal
from functools import cache
from importlib import resources

from valor.esef.report import fiscal_year_label
from valor.pdf.labels import normalise
from valor.sec.facts import RawFact

HOLDING = "holding"
STAKE_SHARE = Decimal("0.5")  # of total assets
EQUITY_METHOD = "ifrs-full:InvestmentAccountedForUsingEquityMethod"
OCI_EQUITY = ("ifrs-full:FairValueOfInvestmentsInEquityInstrumentsDesignatedAsMeasuredAtFairValueThroughOther"
              "ComprehensiveIncome")
# the two overlap (one is the noncurrent part, the other the mandatory part of the same category)
FVTPL = ("ifrs-full:NoncurrentFinancialAssetsAtFairValueThroughProfitOrLoss",
         "ifrs-full:FinancialAssetsAtFairValueThroughProfitOrLossMandatorilyMeasuredAtFairValue")
STAKES = (EQUITY_METHOD, OCI_EQUITY, *FVTPL)
INVESTMENT_PROPERTY = "ifrs-full:InvestmentProperty"
FINANCIAL_NONCURRENT = ("ifrs-full:NoncurrentFinancialAssets", "ifrs-full:OtherNoncurrentFinancialAssets")
TOTAL_FINANCIAL, OTHER_FINANCIAL = FINANCIAL_NONCURRENT
# every line that can hold a part, raw: ``financial_line`` puts them together without counting one twice
BALANCE_SIGNS = (INVESTMENT_PROPERTY, *FINANCIAL_NONCURRENT, OCI_EQUITY, *FVTPL)
WHOLE_LINES = (INVESTMENT_PROPERTY, TOTAL_FINANCIAL)
# the chart lines of a balance sheet that are not stakes: cash and liquid lines, client funds, receivables,
# inventories, property, rights of use, goodwill and intangibles. It asks too often rather than too little.
NOT_STAKES = ("cash", "liquid_investments", "marketable_current", "restricted_cash", "client_funds_assets",
              "trade_receivables", "inventories", "ppe_net", "rou_assets", "goodwill", "other_intangibles")


def stakes_of(balance: Mapping[str, Decimal]) -> Decimal:
    """The largest sum of the stake tags in which nothing is counted twice."""
    zero = Decimal(0)
    return (balance.get(EQUITY_METHOD, zero) + balance.get(OCI_EQUITY, zero)
            + max(balance.get(concept, zero) for concept in FVTPL))


def financial_line(signs: Mapping[str, str]) -> Decimal | None:
    """What the balance sheet holds in financial assets that can be a part; ``None`` when no tag says. The
    total of the non-current ones already holds the stakes at fair value, so the larger of the two counts.
    Without it, "other" non-current financial assets are added to the stakes only while they are smaller:
    from there on the line may be the one that holds them. The mandatory fair value tag is left out: it holds
    current assets too (money market funds), which the parts already count as cash."""
    held = [Decimal(signs[c]) for c in (OCI_EQUITY, FVTPL[0]) if c in signs]
    if TOTAL_FINANCIAL in signs:
        return max(Decimal(signs[TOTAL_FINANCIAL]), sum(held, Decimal(0)))
    at_fair_value = sum(held, Decimal(0))
    if OTHER_FINANCIAL in signs:
        other = Decimal(signs[OTHER_FINANCIAL])
        return at_fair_value + other if other < at_fair_value else other
    return at_fair_value if held else None


# Goodwill and the other intangibles together, as some banks and insurers tag them: what a tangible equity
# takes off (``metrics/equity.py``). A sign of the balance sheet, not a line of the chart.
INTANGIBLES_TOTAL = "ifrs-full:IntangibleAssetsAndGoodwill"


def financial_ceiling(signs: Mapping[str, str]) -> Decimal | None:
    """The most the tagged financial assets leave room for; ``None`` when no tag says. A part is refused
    only when it surely does not fit, so unlike ``financial_line`` it is generous: the larger of the two
    fair value tags through profit or loss counts, also the mandatory one, and "other" is added whole."""
    fvtpl = [Decimal(signs[c]) for c in FVTPL if c in signs]
    held = ([Decimal(signs[OCI_EQUITY])] if OCI_EQUITY in signs else []) + ([max(fvtpl)] if fvtpl else [])
    if TOTAL_FINANCIAL in signs:
        return max(Decimal(signs[TOTAL_FINANCIAL]), sum(held, Decimal(0)))
    if OTHER_FINANCIAL in signs:
        held.append(Decimal(signs[OTHER_FINANCIAL]))
    return sum(held, Decimal(0)) if held else None


@cache
def _question_labels() -> dict[tuple[str, str], str]:
    text = resources.files("valor.data").joinpath("not_stakes_pdf.toml").read_text(encoding="utf-8")
    return {(language, normalise(label)): line for line, by_language in tomllib.loads(text).items()
            for language, found in by_language.items() for label in found}


def question_line(label: str, *, language: str) -> str | None:
    """The total of assets, or the line of ``NOT_STAKES``, of a label of a balance sheet that the question of
    stakes alone knows, matched whole; it names no figure (``data/not_stakes_pdf.toml``)."""
    return _question_labels().get((language, normalise(label)))


def unchecked(balance: Mapping[int, Mapping[str, Decimal]]) -> bool:
    """The latest annual balance sheet has no total of assets, so nothing can say whether it is mostly
    stakes."""
    return bool(balance) and not balance[max(balance)].get("total_assets", Decimal(0)) > 0


def pdf_evidence(balance: Mapping[int, Mapping[str, Decimal]]) -> dict | None:
    """``{"fiscal_year", "stakes"}`` when what is left of total assets is half of them or more, on the latest
    year that reads a total; ``None`` otherwise."""
    years = [year for year, lines in balance.items() if lines.get("total_assets", Decimal(0)) > 0]
    if not years:
        return None
    latest = max(years)
    lines = balance[latest]
    assets = lines["total_assets"]
    held = (assets - sum((abs(lines.get(line, Decimal(0))) for line in NOT_STAKES), Decimal(0))) / assets
    if held < STAKE_SHARE:
        return None
    return {"fiscal_year": latest, "stakes": str(held.quantize(Decimal("0.0001"), rounding=ROUND_DOWN))}


DISPUTED = "disputed"  # stored for a figure two versions of one report give with other values


def balance_signs(facts: Iterable[RawFact], currency: str, closes: Collection[date],
                  concepts: Collection[str] = BALANCE_SIGNS, *, zeros: bool = False,
                  disputed: Collection[tuple[str, str, str]] = ()) -> dict[str, dict[str, str]]:
    """Fiscal year -> {concept: value} of ``concepts`` at ``closes``, the closing days of the reports read,
    zeros left out unless asked for; the latest close of the year wins, and at the same date the newest
    report. A zero is kept only of a
    tag that states a whole line (``WHOLE_LINES``), where it says that the company holds nothing, or with
    ``zeros``. A winning figure named in ``disputed`` (filing, concept, closing day) is ``DISPUTED``."""
    figures: dict[tuple[str, str], Decimal | str] = {}
    for f in sorted(facts, key=lambda f: (f.end, f.filed)):
        if f.concept in concepts and f.unit == currency and f.start is None and f.end in closes:
            in_dispute = (f.accession, f.concept, f.end.isoformat()) in disputed
            figures[str(fiscal_year_label(f.end)), f.concept] = DISPUTED if in_dispute else f.value
    out: dict[str, dict[str, str]] = {}
    for (year, concept), value in sorted(figures.items()):
        if value != 0 or zeros or concept in WHOLE_LINES:
            out.setdefault(year, {})[concept] = str(value)
    return out
