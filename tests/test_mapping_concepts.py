"""Every concept name of the mapping tables is one some source in the repository has: a misspelt element
(a plural for a singular) never matches a fact, and nothing else says so. The sources are the frozen
responses of the golden companies: the facts they tag and the elements their extension taxonomies
reference. A name no frozen company uses is written down below as unconfirmed, on purpose."""

import gzip
import io
import json
import re
import tomllib
import zipfile
from functools import cache
from importlib import resources
from pathlib import Path

import pytest

GOLDEN = Path(__file__).parent / "golden"

# Written from the taxonomy, not seen in any frozen response: unverified. A name goes out of the set
# as soon as a fixture has it.
UNCONFIRMED = {
    "mapping_ifrs.toml": {
        "CurrentInvestments", "CurrentPortionOfLongtermBorrowings",
        "CurrentRestrictedCashAndCashEquivalents", "DepreciationExpense",
        "DividendsRecognisedAsDistributionsToOwnersOfParentPerShare",
        "ImpairmentLossRecognisedInProfitOrLossIntangibleAssetsOtherThanGoodwill",
        "InterestExpenseOnBorrowings", "InvestmentsInAssociatesAccountedForUsingEquityMethod",
        "NetDefinedBenefitLiability", "NoncurrentPortionOfNoncurrentBorrowings",
        "OtherInflowsOutflowsOfCashClassifiedAsInvestingActivities", "ProceedsFromNoncurrentBorrowings",
        "RestrictedCashAndCashEquivalents"},
    "mapping_us_gaap.toml": {
        "DefinedBenefitPensionPlanLiabilitiesNoncurrent", "EarningsPerShareBasicAndDiluted",
        "FundsHeldForClients", "GainLossOnSaleOfPropertyPlantEquipment", "InterestAndDebtExpense",
        "InterestAndOtherIncome", "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations",
        "NetCashProvidedByUsedInInvestingActivitiesContinuingOperations",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
        "NetIncomeLossAttributableToRedeemableNoncontrollingInterest",
        "PaymentsToAcquireProductiveAssets", "ProceedsFromEquityMethodInvestmentDividendsOrDistributions",
        "RedeemableNoncontrollingInterestEquityCommonCarryingAmount",
        "RedeemableNoncontrollingInterestEquityOtherCarryingAmount",
        "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost",
        "RevenueFromContractWithCustomerIncludingAssessedTax", "ShortTermInvestments",
        "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests",
        "WeightedAverageNumberOfShareOutstandingBasicAndDiluted"},
}


def _names_in(body: bytes, found: set[str]) -> None:
    if body.startswith(b"\x1f\x8b"):
        body = gzip.decompress(body)
    if body.startswith(b"PK\x03\x04"):
        with zipfile.ZipFile(io.BytesIO(body)) as package:
            for member in package.namelist():
                _names_in(package.read(member), found)
        return
    text = body.decode("utf-8", "replace")
    if text.startswith("{") and '"facts"' in text:  # companyfacts: facts.<taxonomy>.<concept>
        for taxonomy, concepts in json.loads(text).get("facts", {}).items():
            found.update(f"{taxonomy}:{name}" for name in concepts)
    found.update(f"{m[1]}:{m[2]}" for m in re.finditer(r"\b(ifrs-full|us-gaap)[:_]([A-Z][A-Za-z0-9]+)", text))


@cache
def _seen() -> frozenset[str]:
    found: set[str] = set()
    for body in GOLDEN.rglob("*.body"):
        _names_in(body.read_bytes(), found)
    return frozenset(found)


@pytest.mark.parametrize("table", sorted(UNCONFIRMED))
def test_every_name_of_the_mapping_is_seen_in_a_frozen_response_or_listed_as_unconfirmed(table):
    data = tomllib.loads(resources.files("valor.data").joinpath(table).read_text(encoding="utf-8"))
    names: set[str] = set()
    for line in data["line"].values():
        names.update(line.get("ambiguous", []))
        for candidate in line["candidates"]:
            names.add(candidate["concept"])
            names.update(candidate.get("unless_tagged", []))
    unseen = {name for name in names if f"{data['taxonomy']}:{name}" not in _seen()}
    assert unseen == UNCONFIRMED[table]
