"""Accounting identities run on every statement of every year.

The same identities are reused for PDF figures later. A year that fails keeps its values
(status ``official_inconsistent``) and the failing identity is listed; an identity with a
missing input is ``not_checked``, never assumed to pass.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Any

from valor.chart import Chart, Mapping
from valor.model import NOT_TAGGED, Fact, Status
from valor.numbers import unit_of
from valor.select import LOWER_RANK

PASS, FAIL, NOT_CHECKED = "pass", "fail", "not_checked"


@dataclass(frozen=True)
class Identity:
    id: str
    statement: str  # the statement whose figures are marked when it fails
    description: str
    terms: tuple[tuple[int, str, int], ...]  # (sign, chart line, year offset); sums to zero
    # A filer with no minorities does not tag a total-equity line: tagged-nothing is not missing
    # data, so these two switches pick the variant of the identity that fits the filer.
    skip_if_untagged: tuple[str, ...] = ()  # not applicable when ALL these lines are untagged
    only_if_untagged: tuple[str, ...] = ()  # applicable only when ALL these lines are untagged
    # Lines that most filers do not have (temporary equity): untagged counts as zero, not as a
    # missing input. If the identity then fails while one of them was reported in several parts
    # (only the first part is modelled; see ``_in_several_parts``), it is not_checked: the sheet
    # may well balance.
    optional: tuple[str, ...] = ()


@dataclass(frozen=True)
class IdentityResult:
    identity: str
    fiscal_year: int
    outcome: str
    detail: str

    def as_dict(self) -> dict[str, Any]:
        return {"identity": self.identity, "fiscal_year": self.fiscal_year,
                "outcome": self.outcome, "detail": self.detail}


def identities(mapping: Mapping) -> list[Identity]:
    cash_flow = [(1, "cfo", 0), (1, "cfi", 0), (1, "cff", 0)]
    if mapping.options.get("net_change_cash_includes_fx"):
        cash_flow.append((1, "fx_effect", 0))
    return [
        Identity("bs_balance", "bs", "total assets = total liabilities and equity",
                 ((1, "total_assets", 0), (-1, "total_liabilities_and_equity", 0))),
        Identity("bs_liabilities_equity", "bs",
                 "total liabilities and equity = total liabilities + temporary equity + total equity",
                 ((1, "total_liabilities_and_equity", 0), (-1, "total_liabilities", 0),
                  (-1, "temporary_equity", 0), (-1, "total_equity", 0)),
                 skip_if_untagged=("total_equity", "minorities_bs"),
                 optional=("temporary_equity",)),
        Identity("bs_liabilities_equity_no_minorities", "bs",
                 "total liabilities and equity = total liabilities + temporary equity + "
                 "attributable equity (no minorities tagged)",
                 ((1, "total_liabilities_and_equity", 0), (-1, "total_liabilities", 0),
                  (-1, "temporary_equity", 0), (-1, "equity_attrib", 0)),
                 only_if_untagged=("total_equity", "minorities_bs"),
                 optional=("temporary_equity",)),
        Identity("bs_equity_split", "bs", "total equity = attributable equity + minorities",
                 ((1, "total_equity", 0), (-1, "equity_attrib", 0), (-1, "minorities_bs", 0)),
                 skip_if_untagged=("minorities_bs",)),
        Identity("is_gross_profit", "is", "gross profit = revenue - cost of sales",
                 ((1, "gross_profit", 0), (-1, "revenue", 0), (1, "cost_of_sales", 0))),
        Identity("cf_net_change", "cf", "net change in cash = CFO + CFI + CFF (+ FX effect)",
                 tuple([(1, "net_change_cash", 0)] + [(-s, line, o) for s, line, o in cash_flow])),
        Identity("cf_cash_roll", "cf", "closing cash = opening cash + net change in cash",
                 ((1, "cash_cf", 0), (-1, "cash_cf", -1), (-1, "net_change_cash", 0))),
    ]


def _usable(fact: Fact | None) -> bool:
    return fact is not None and fact.status == Status.OFFICIAL and fact.value is not None


def _in_several_parts(fact: Fact | None) -> bool:
    """True when the filer reported the line in more parts than the one the model kept.

    ``shadowed`` also carries traces that are not parts: a concept of an older filing, a rival an
    override outranks, a value a condition left out (``gate:...``). Only a concept ranked below
    the chosen one, reported for the same period, is another part of the line.
    """
    return fact is not None and any(
        e.get("why") == LOWER_RANK for e in (fact.detail or {}).get("shadowed", ()))


def _untagged(fact: Fact | None) -> bool:
    return fact is not None and fact.status == Status.MISSING and fact.reason == NOT_TAGGED


def check_integrity(
    facts: list[Fact], chart: Chart, mapping: Mapping
) -> tuple[list[Fact], list[IdentityResult]]:
    by_key = {(f.line_item, f.fiscal_year): f for f in facts}
    years = sorted({f.fiscal_year for f in facts})
    results: list[IdentityResult] = []
    failed: dict[tuple[str, int], list[str]] = {}  # (statement, year) -> identity ids

    for identity in identities(mapping):
        for year in years:
            if identity.skip_if_untagged and all(
                    _untagged(by_key.get((line, year))) for line in identity.skip_if_untagged):
                continue
            if identity.only_if_untagged and not all(
                    _untagged(by_key.get((line, year))) for line in identity.only_if_untagged):
                continue
            terms = [(s, line, by_key.get((line, year + off))) for s, line, off in identity.terms]
            terms = [t for t in terms if not (t[1] in identity.optional
                                              and (t[2] is None or _untagged(t[2])))]
            unusable = sorted({line for _, line, f in terms if not _usable(f)})
            if unusable:
                results.append(IdentityResult(identity.id, year, NOT_CHECKED,
                                              "missing input: " + ", ".join(unusable)))
                continue
            total = sum((Decimal(s) * f.value for s, _, f in terms), Decimal(0))  # type: ignore[union-attr]
            tolerance = sum((unit_of(f.value) for _, _, f in terms), Decimal(0))  # type: ignore[arg-type]
            if abs(total) <= tolerance:
                results.append(IdentityResult(identity.id, year, PASS, f"difference {total}"))
            elif parts := [line for _, line, f in terms if line in identity.optional
                           and _in_several_parts(f)]:
                results.append(IdentityResult(
                    identity.id, year, NOT_CHECKED,
                    f"{', '.join(parts)} is reported in several parts and only one is modelled: "
                    f"off by {total} (tolerance {tolerance})"))
            else:
                results.append(IdentityResult(
                    identity.id, year, FAIL,
                    f"{identity.description}: off by {total} (tolerance {tolerance})"))
                failed.setdefault((identity.statement, year), []).append(identity.id)

    marked: list[Fact] = []
    for f in facts:
        ids = failed.get((chart.line(f.line_item).statement, f.fiscal_year))
        if ids and f.status == Status.OFFICIAL:
            marked.append(replace(f, status=Status.OFFICIAL_INCONSISTENT,
                                  detail={**f.detail, "failed_identities": list(ids)}))
        else:
            marked.append(f)
    return marked, results
