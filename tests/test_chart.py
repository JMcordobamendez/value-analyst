import pytest

from valor.chart import Chart, ChartError, ChartLine, load_chart, load_us_gaap


def test_chart_loads_with_unique_ids_and_valid_attributes():
    chart = load_chart()
    assert len(chart.lines) >= 70
    assert chart.line("revenue").statement == "is"
    assert chart.line("cash").kind == "instant"
    assert chart.line("eps_diluted").unit == "per_share"
    assert {x.id for x in chart.lines if x.liquid} == {"liquid_investments", "marketable_current"}


def test_us_gaap_mapping_targets_only_known_lines_and_qualifies_concepts():
    chart, mapping = load_us_gaap()
    assert set(mapping.candidates) <= set(chart.ids())
    first = mapping.for_line("revenue")[0]
    assert first.concept == "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
    # cash-flow payments are stored negative
    assert mapping.for_line("capex_ppe")[0].sign == -1
    assert mapping.for_line("buybacks")[0].sign == -1
    assert mapping.for_line("cfo")[0].sign == 1
    # broad labels used as highly liquid carry the judgement flag
    assert all(c.judgement for c in mapping.for_line("marketable_current"))
    assert mapping.options["net_change_cash_includes_fx"] is True


def test_net_income_is_a_gated_candidate_for_net_profit_and_plain_for_the_parents_share():
    _, mapping = load_us_gaap()
    profit_loss, net_income = mapping.for_line("net_profit")
    assert (profit_loss.concept, profit_loss.unless_tagged) == ("us-gaap:ProfitLoss", ())
    assert net_income.concept == "us-gaap:NetIncomeLoss"
    assert net_income.unless_tagged[:2] == (
        "us-gaap:MinorityInterest", "us-gaap:NetIncomeLossAttributableToNoncontrollingInterest")
    [attrib] = mapping.for_line("net_profit_attrib")
    assert attrib.concept == "us-gaap:NetIncomeLoss" and attrib.unless_tagged == ()


def test_lease_lines_are_finance_leases_as_the_spec_treats_them_like_ifrs_16():
    _, mapping = load_us_gaap()
    for line in ("lease_current", "lease_noncurrent", "rou_assets", "lease_interest",
                 "lease_principal_paid", "dep_rou"):
        assert all("OperatingLease" not in c.concept for c in mapping.for_line(line)), line
        assert any("FinanceLease" in c.concept for c in mapping.for_line(line)), line


def test_default_sign_is_the_one_of_the_lines_first_candidate():
    _, mapping = load_us_gaap()
    assert mapping.default_sign("capex_ppe") == -1 and mapping.default_sign("revenue") == 1
    assert mapping.default_sign("amort_other") == 1  # no candidates: positive


def test_every_chart_line_is_mapped_or_explicitly_empty():
    import tomllib
    from importlib import resources

    chart, _ = load_us_gaap()
    raw = tomllib.loads(resources.files("valor.data").joinpath("mapping_us_gaap.toml")
                        .read_text(encoding="utf-8"))
    assert set(raw["line"]) == set(chart.ids())


def test_duplicate_chart_line_is_rejected():
    line = ChartLine("a", "is", "flow", "currency", "A")
    with pytest.raises(ChartError):
        Chart("x", (line, line))


def test_invalid_attributes_are_rejected():
    with pytest.raises(ChartError):
        Chart("x", (ChartLine("a", "zz", "flow", "currency", "A"),))


def test_client_funds_and_restricted_cash_are_separate_lines_and_never_highly_liquid():
    chart, mapping = load_us_gaap()
    funds = {x.id for x in chart.lines if x.client_funds}
    assert funds == {"restricted_cash", "client_funds_assets", "client_funds_obligations"}
    assert not any(x.liquid for x in chart.lines if x.client_funds)
    # no concept feeds both `cash` (or the cash-flow total) and a client-funds line
    feeding_cash = {c.concept for line in ("cash", "cash_cf") for c in mapping.for_line(line)}
    feeding_funds = {c.concept for line in funds for c in mapping.for_line(line)}
    assert feeding_cash.isdisjoint(feeding_funds) and feeding_funds
    # the obligations have no US GAAP element: they arrive through the extension gaps
    assert mapping.for_line("client_funds_obligations") == ()


def test_a_client_funds_line_cannot_be_declared_liquid():
    bad = ChartLine("x", "bs", "instant", "currency", "X", liquid=True, client_funds=True)
    with pytest.raises(ChartError):
        Chart("v", (bad,))


def test_candidates_are_ranked_in_the_order_written_and_tied_ones_share_the_rank():
    _, mapping = load_us_gaap()
    revenue = mapping.for_line("revenue")
    assert [c.rank for c in revenue] == [0, 1, 2, 3, 4]
    lease = mapping.for_line("lease_current")
    assert [c.rank for c in lease] == [0, 0]  # synonyms: neither outranks the other
    assert all(c.rank == 0 for c in mapping.for_line("gross_profit"))


def test_the_only_condition_left_gates_net_income_for_the_profit():
    chart, mapping = load_us_gaap()
    gated = {(line.id, c.concept): c.unless_tagged
             for line in chart.lines for c in mapping.for_line(line.id) if c.unless_tagged}
    assert set(gated) == {("net_profit", "us-gaap:NetIncomeLoss")}


def test_the_chart_has_the_mezzanine_line_and_maps_it_total_first():
    chart, mapping = load_us_gaap()
    # 84 + commercial paper, two short-term borrowings, current LTD + the cash of a disposal group,
    # plus the seven lines of the normalised FCF, plus the other current financial assets
    # and the two lines of the working capital
    assert len(chart.lines) == 99
    te = chart.line("temporary_equity")
    assert (te.statement, te.kind, te.unit) == ("bs", "instant", "currency")
    assert [c.concept for c in mapping.for_line("temporary_equity")] == [
        "us-gaap:TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests",
        "us-gaap:TemporaryEquityCarryingAmountAttributableToParent",
        "us-gaap:RedeemableNoncontrollingInterestEquityCarryingAmount",
        "us-gaap:RedeemableNoncontrollingInterestEquityPreferredCarryingAmount",
        "us-gaap:RedeemableNoncontrollingInterestEquityCommonCarryingAmount",
        "us-gaap:RedeemableNoncontrollingInterestEquityOtherCarryingAmount"]


def _mapping_of(monkeypatch, text):
    import tomllib

    import valor.chart as module
    monkeypatch.setattr(module, "_read", lambda name: tomllib.loads(text))
    return module.load_mapping("x.toml", Chart("v", (ChartLine("a", "is", "flow", "currency", "A"),)))


def test_a_candidate_gated_by_a_sibling_of_its_own_line_is_rejected(monkeypatch):
    with pytest.raises(ChartError, match="rank them instead"):
        _mapping_of(monkeypatch, """
version = "t"
taxonomy = "us-gaap"
[line.a]
candidates = [{ concept = "X" }, { concept = "Y", unless_tagged = ["X"] }]
""")


def test_the_first_candidate_of_a_line_cannot_be_tied(monkeypatch):
    with pytest.raises(ChartError, match="cannot be tied"):
        _mapping_of(monkeypatch, """
version = "t"
taxonomy = "us-gaap"
[line.a]
candidates = [{ concept = "X", tied = true }]
""")


def test_tied_candidates_take_the_rank_of_the_previous_one_and_the_next_goes_one_lower(monkeypatch):
    m = _mapping_of(monkeypatch, """
version = "t"
taxonomy = "us-gaap"
[line.a]
candidates = [{ concept = "X" }, { concept = "Y", tied = true }, { concept = "Z" }]
""")
    assert [(c.concept, c.rank) for c in m.for_line("a")] == [
        ("us-gaap:X", 0), ("us-gaap:Y", 0), ("us-gaap:Z", 1)]


# ---- fix round 1 -------------------------------------------------------------------------------

def test_the_combined_weighted_share_count_is_the_singular_duration_element():
    _, mapping = load_us_gaap()
    for line, first in (("shares_basic", "WeightedAverageNumberOfSharesOutstandingBasic"),
                        ("shares_diluted", "WeightedAverageNumberOfDilutedSharesOutstanding")):
        assert [c.concept for c in mapping.for_line(line)] == [
            f"us-gaap:{first}", "us-gaap:WeightedAverageNumberOfShareOutstandingBasicAndDiluted"]


CASH_OUTFLOWS = {"capex_ppe", "capex_intangibles", "acquisitions", "other_investing",
                 "dividends_paid", "buybacks", "debt_repaid", "lease_principal_paid", "interest_paid"}


@pytest.mark.parametrize("line_id", [
    "da_total", "cfo", "sbc", "impairments", "impairment_goodwill", "impairment_intangibles",
    "disposal_gains_assets", "disposal_gains_investments", "associates_dividends",
    "associates_undistributed", "capex_ppe", "capex_intangibles", "acquisitions", "disposals",
    "other_investing", "cfi", "dividends_paid", "buybacks", "share_issuance", "debt_issued",
    "debt_repaid", "lease_principal_paid", "interest_paid", "cff", "fx_effect", "net_change_cash",
    "cash_cf", "cash_disposal_group"])
def test_every_candidate_of_a_cash_flow_line_has_the_sign_of_its_direction(line_id):
    _, mapping = load_us_gaap()
    expected = -1 if line_id in CASH_OUTFLOWS else 1
    assert mapping.for_line(line_id) and all(c.sign == expected for c in mapping.for_line(line_id))


def test_the_cash_flow_lines_are_exactly_the_ones_pinned_above():
    chart, mapping = load_us_gaap()
    cf = {x.id for x in chart.lines if x.statement == "cf"}
    negative = {x.id for x in chart.lines if any(c.sign == -1 for c in mapping.for_line(x.id))}
    assert negative == CASH_OUTFLOWS and CASH_OUTFLOWS <= cf and len(cf) == 30


def test_noncurrent_lease_liability_synonyms_are_tied_like_the_current_ones():
    _, mapping = load_us_gaap()
    assert [c.rank for c in mapping.for_line("lease_noncurrent")] == [0, 0]


def test_net_profit_is_gated_by_every_minority_profit_concept():
    _, mapping = load_us_gaap()
    gate = mapping.for_line("net_profit")[1].unless_tagged
    assert gate == tuple(f"us-gaap:{n}" for n in (
        "MinorityInterest", "NetIncomeLossAttributableToNoncontrollingInterest",
        "NetIncomeLossAttributableToRedeemableNoncontrollingInterest",
        "NetIncomeLossAttributableToNonredeemableNoncontrollingInterest"))


def test_for_line_rejects_an_id_the_mapping_does_not_know_but_allows_empty_lines():
    _, mapping = load_us_gaap()
    assert mapping.for_line("amort_other") == ()
    with pytest.raises(KeyError):
        mapping.for_line("no_such_line")


def test_default_sign_is_that_of_the_first_candidate_when_signs_are_mixed(monkeypatch):
    m = _mapping_of(monkeypatch, """
version = "t"
taxonomy = "us-gaap"
[line.a]
candidates = [{ concept = "X", sign = -1 }, { concept = "Y" }]
""")
    assert m.default_sign("a") == -1


def test_default_sign_is_positive_when_the_first_candidate_is_positive_and_a_later_one_negative(
        monkeypatch):
    m = _mapping_of(monkeypatch, """
version = "t"
taxonomy = "us-gaap"
[line.a]
candidates = [{ concept = "X" }, { concept = "Y", sign = -1 }]
""")
    assert m.default_sign("a") == 1


MAPPING_HEAD = 'version = "t"\ntaxonomy = "us-gaap"\n'


@pytest.mark.parametrize("body", [
    '[line.zzz]\ncandidates = [{ concept = "X" }]',                       # unknown chart line
    '[line.a]\ncandidates = [{ concept = "X" }, { concept = "X" }]',      # duplicate concept
    '[line.a]\ncandidates = [{ concept = "X", sign = 2 }]',               # bad sign
    '[line.a]\ncandidates = [{ concept = "X", sign = true }]',            # bool is not a sign
    '[line.a]\ncandidates = [{ concept = "X", colour = "red" }]',         # unknown key
    '[line.a]\ncandidates = [{ sign = 1 }]',                              # no concept
    '[line.a]\ncandidates = [{ concept = "X", judgement = "yes" }]',      # judgement not bool
    '[line.a]\ncandidates = [{ concept = "X" }, { concept = "Y", tied = 1 }]',  # tied not bool
    '[line.a]\ncandidates = [{ concept = "X", unless_tagged = "Y" }]',    # gate not a list
    '[line.a]\ncandidates = [{ concept = "X", unless_tagged = [1] }]',    # gate not strings
    '[line.a]\nrank = 3',                                                 # no candidates key
    '[line.a]\ncandidates = "X"',                                         # candidates not a list
    '[line.a]\ncandidates = [1]',                                        # candidate not a table
    '[line.a]\ncandidates = []\nambiguous = "X"',                          # ambiguous not a list
    '[line.a]\ncandidates = []\nambiguous = [1]',                          # ambiguous not strings
    '[line.a]\ncandidates = [{ concept = "X" }]\nambiguous = ["X"]',       # also a candidate
    'line = 3',                                                           # [line] not a table
    'unrelated = 1',                                                      # no [line] table
])
def test_a_malformed_mapping_raises_chart_error(monkeypatch, body):
    with pytest.raises(ChartError):
        _mapping_of(monkeypatch, MAPPING_HEAD + body)


def test_a_mapping_without_version_or_taxonomy_raises_chart_error(monkeypatch):
    with pytest.raises(ChartError):
        _mapping_of(monkeypatch, 'taxonomy = "us-gaap"\n[line.a]\ncandidates = []')
    with pytest.raises(ChartError):
        _mapping_of(monkeypatch, 'version = "t"\n[line.a]\ncandidates = []')


def _chart_of(monkeypatch, text):
    import tomllib

    import valor.chart as module
    monkeypatch.setattr(module, "_read", lambda name: tomllib.loads(text))
    return module.load_chart()


GOOD_LINE = '{ id = "a", statement = "is", kind = "flow", unit = "currency", label = "A" }'


def test_a_valid_synthetic_chart_loads(monkeypatch):
    chart = _chart_of(monkeypatch, f'version = "t"\nlines = [{GOOD_LINE}]')
    assert chart.ids() == ["a"]


@pytest.mark.parametrize("line", [
    '{ id = "a", statement = "is", kind = "flow", unit = "currency", label = "A", extra = 1 }',
    '{ id = "a", statement = "is", kind = "flow", unit = "currency" }',
    '{ id = "a", statement = "is", kind = "period", unit = "currency", label = "A" }',
    '{ id = "a", statement = "is", kind = "flow", unit = "euros", label = "A" }',
    '{ id = "a", statement = "is", kind = "flow", unit = "currency", label = "A", liquid = "yes" }',
    '{ id = "a", statement = "is", kind = "flow", unit = "currency", label = "A", client_funds = 1 }',
    '{ id = "a", statement = "is", kind = "flow", unit = "currency", label = 3 }',
    '"a"',
])
def test_a_malformed_chart_line_raises_chart_error(monkeypatch, line):
    with pytest.raises(ChartError):
        _chart_of(monkeypatch, f'version = "t"\nlines = [{line}]')


def test_a_chart_without_lines_or_version_raises_chart_error(monkeypatch):
    with pytest.raises(ChartError):
        _chart_of(monkeypatch, 'version = "t"')
    with pytest.raises(ChartError):
        _chart_of(monkeypatch, 'version = "t"\nlines = 3')
    with pytest.raises(ChartError):
        _chart_of(monkeypatch, f'lines = [{GOOD_LINE}]')


# ---- fix round 2 -------------------------------------------------------------------------------

def test_a_chart_line_the_mapping_omits_has_no_candidates_and_an_unknown_id_is_an_error(monkeypatch):
    import tomllib

    import valor.chart as module
    monkeypatch.setattr(module, "_read", lambda name: tomllib.loads(
        'version = "t"\ntaxonomy = "us-gaap"\n[line.a]\ncandidates = [{ concept = "X" }]'))
    chart = Chart("v", (ChartLine("a", "is", "flow", "currency", "A"),
                        ChartLine("b", "is", "flow", "currency", "B")))
    m = module.load_mapping("x.toml", chart)
    assert m.for_line("b") == () and m.default_sign("b") == 1
    assert [c.concept for c in m.for_line("a")] == ["us-gaap:X"]
    with pytest.raises(KeyError):
        m.for_line("zzz")


def test_the_chart_is_closed_for_the_metrics_at_version_2026_6():
    chart, mapping = load_us_gaap()
    assert chart.version == "2026.6" and mapping.version == "2026.7"
    for line in ("commercial_paper", "st_borrowings_total", "st_borrowings_other",
                 "lt_debt_current", "temporary_equity"):
        assert chart.line(line).kind == "instant" and mapping.for_line(line), line


def test_the_replacement_long_term_debt_concept_is_a_judgement_that_ranks_below_the_usual_one():
    _, mapping = load_us_gaap()
    usual, replacement = mapping.for_line("lt_debt")
    assert usual.concept == "us-gaap:LongTermDebtNoncurrent" and not usual.judgement
    assert replacement.concept == "us-gaap:LongTermDebtAndCapitalLeaseObligations"
    assert replacement.judgement and (usual.rank, replacement.rank) == (0, 1)
    assert replacement.unless_tagged == ()


def test_older_coca_cola_loans_and_notes_payable_are_a_short_term_borrowings_candidate():
    _, mapping = load_us_gaap()
    concepts = [c.concept for c in mapping.for_line("st_borrowings_total")]
    assert concepts == ["us-gaap:ShortTermBorrowings", "us-gaap:NotesAndLoansPayableCurrent"]


def test_the_commercial_paper_is_a_candidate_of_no_total():
    _, mapping = load_us_gaap()
    totals = [c.concept for line in ("st_debt", "st_borrowings_total")
              for c in mapping.for_line(line)]
    assert "us-gaap:CommercialPaper" not in totals


def test_the_dividends_per_share_fall_back_to_the_paid_figure_when_none_is_declared():
    _, mapping = load_us_gaap()
    assert [c.concept for c in mapping.for_line("dps")] == [
        "us-gaap:CommonStockDividendsPerShareDeclared",
        "us-gaap:CommonStockDividendsPerShareCashPaid"]


def test_the_replacement_current_maturities_concept_is_a_judgement_and_the_other_borrowings_map():
    _, mapping = load_us_gaap()
    usual, replacement = mapping.for_line("lt_debt_current")
    assert usual.concept == "us-gaap:LongTermDebtCurrent" and not usual.judgement
    assert replacement.concept == "us-gaap:LongTermDebtAndCapitalLeaseObligationsCurrent"
    assert replacement.judgement and (usual.rank, replacement.rank) == (0, 1)
    assert [c.concept for c in mapping.for_line("st_borrowings_other")] == [
        "us-gaap:OtherShortTermBorrowings"]


def test_the_marketable_securities_lines_also_read_the_pre_2018_concepts_as_judgements():
    _, mapping = load_us_gaap()
    for line, usual, legacy in (
            ("marketable_current", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesCurrent"),
            ("marketable_noncurrent", "MarketableSecuritiesNoncurrent",
             "AvailableForSaleSecuritiesNoncurrent")):
        found = {c.concept: c for c in mapping.for_line(line)}
        assert found[f"us-gaap:{legacy}"].judgement, line
        assert found[f"us-gaap:{legacy}"].rank > found[f"us-gaap:{usual}"].rank, line
        # the pre-2018 concept is the unique last rank: never tied with the debt-only variant
        # (a tie shares the previous rank, so uniqueness rules it out: a different value would be a
        # conflict instead of a preference)
        ranks = [c.rank for c in found.values()]
        assert found[f"us-gaap:{legacy}"].rank == max(ranks) and ranks.count(max(ranks)) == 1, line


def test_a_line_can_list_ambiguous_concepts_that_are_never_a_figure_by_themselves(monkeypatch):
    m = _mapping_of(monkeypatch, MAPPING_HEAD + '[line.a]\ncandidates = [{ concept = "X" }]\n'
                                                'ambiguous = ["Z"]')
    assert m.ambiguous_for("a") == ("us-gaap:Z",) and [c.concept for c in m.for_line("a")] == [
        "us-gaap:X"]
    assert _mapping_of(monkeypatch, MAPPING_HEAD + '[line.a]\ncandidates = []').ambiguous_for(
        "a") == ()


def test_marketable_securities_is_ambiguous_for_both_lines_in_the_us_gaap_mapping():
    _, mapping = load_us_gaap()
    for line in ("marketable_current", "marketable_noncurrent"):
        assert mapping.ambiguous_for(line) == ("us-gaap:MarketableSecurities",), line


def test_the_four_concepts_that_measure_something_else_than_their_line_are_judgements():
    _, mapping = load_us_gaap()

    def candidate(line, concept):
        return next(c for c in mapping.for_line(line) if c.concept == f"us-gaap:{concept}")

    wide = [("other_intangibles", "FiniteLivedIntangibleAssetsNet"),
            ("finance_income", "InterestAndOtherIncome"),
            ("capex_ppe", "PaymentsToAcquireProductiveAssets"),
            ("pretax_profit", "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterest"
                              "AndIncomeLossFromEquityMethodInvestments")]
    for line, concept in wide:
        assert candidate(line, concept).judgement, (line, concept)
    # the usual concept of each line stays plain, and ranks first
    for line, usual in [("other_intangibles", "IntangibleAssetsNetExcludingGoodwill"),
                        ("finance_income", "InvestmentIncomeInterest"),
                        ("capex_ppe", "PaymentsToAcquirePropertyPlantAndEquipment"),
                        ("pretax_profit", "IncomeLossFromContinuingOperationsBeforeIncomeTaxes"
                                          "ExtraordinaryItemsNoncontrollingInterest")]:
        first = mapping.for_line(line)[0]
        assert first.concept == f"us-gaap:{usual}" and not first.judgement and first.rank == 0


def test_the_two_totals_of_interest_are_judgement_fallbacks_after_the_plain_concepts():
    _, mapping = load_us_gaap()
    got = [(c.concept, c.judgement) for c in mapping.for_line("interest_expense_debt")]
    assert got == [("us-gaap:InterestExpense", False), ("us-gaap:InterestExpenseDebt", False),
                   ("us-gaap:InterestExpenseNonoperating", True),
                   ("us-gaap:InterestAndDebtExpense", True)]


def test_the_disposal_group_cash_is_a_line_and_the_wider_concepts_walmart_needs_are_judgements():
    chart, mapping = load_us_gaap()
    line = chart.line("cash_disposal_group")
    assert (line.statement, line.kind, line.unit) == ("cf", "instant", "currency")
    assert line.label == "Cash of a disposal group (outside the cash-flow total)"
    [only] = mapping.for_line("cash_disposal_group")
    assert only.concept.endswith("IncludingDisposalGroupAndDiscontinuedOperations") and only.judgement
    amortisation = [(c.concept, c.judgement) for c in mapping.for_line("da_total")]
    assert amortisation[-1] == ("us-gaap:DepreciationAmortizationAndAccretionNet", True)
    assert not any(judgement for _, judgement in amortisation[:-1])
    assert [(c.concept, c.judgement) for c in mapping.for_line("sbc")] == [
        ("us-gaap:ShareBasedCompensation", False),
        ("us-gaap:AllocatedShareBasedCompensationExpense", True)]


PPE_WITH_FINANCE_LEASES = ("us-gaap:PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAsset"
                           "AfterAccumulatedDepreciationAndAmortization")


def test_the_ppe_that_holds_the_finance_lease_assets_is_a_second_candidate_and_a_judgement():
    _, mapping = load_us_gaap()
    assert [(c.concept, c.judgement) for c in mapping.for_line("ppe_net")] == [
        ("us-gaap:PropertyPlantAndEquipmentNet", False), (PPE_WITH_FINANCE_LEASES, True)]
