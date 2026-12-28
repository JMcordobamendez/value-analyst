"""The check of a candidate bank: what is missing is named, the limits refuse, nothing is taken as zero."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from bank_support import YEARS, bank_grid, lines, record, records, tagged
from metric_support import C

from valor import bank, banktags


def test_the_four_inputs_make_a_bank():
    entries = [*records(), record("insurance_liabilities", 2025, absent=True)]
    assert bank.check(bank_grid(entries=entries)) == []


@pytest.mark.parametrize(("without", "phrase"), [
    (("customer_loans", 2024), "los préstamos a clientes netos y sin bonos de 2024"),
    ("insurance_liabilities", "los pasivos por seguros de 2025")])
def test_a_missing_input_is_named(without, phrase):
    entries = [*records(), record("insurance_liabilities", 2025, absent=True)]
    g = bank_grid(entries=[e for e in entries
                           if without not in (e["measure"], (e["measure"], e["fiscal_year"]))])
    missing = bank.check(g)
    assert len(missing) == 1 and missing[0].startswith(phrase), missing


def test_an_insurance_tag_answers_and_the_larger_of_two_counts():
    raw = tagged(InsuranceContractsThatAreLiabilities=(None, None, 100),
                 InsuranceContractsIssuedThatAreLiabilities=(None, None, 7_000_000))
    with pytest.raises(bank.Refused) as refused:
        bank.check(bank_grid(raw=raw))
    assert refused.value.code == "kind_not_ready" and "5,3 %" in str(refused.value)


@pytest.mark.parametrize(("thousands", "code"), [(3_900_000, None), (4_000_000, "kind_not_ready"),
                                                 (20_000_000, "bank_with_insurer")])
def test_the_insurance_limits(thousands, code):
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, thousands=thousands)])
    if code is None:
        assert bank.check(g) == []
        return
    with pytest.raises(bank.Refused) as refused:
        bank.check(g)
    assert refused.value.code == code


def test_a_lender_with_few_loans_is_not_answered():
    entries = [*records(without=("customer_loans",)), record("insurance_liabilities", 2025, absent=True),
               record("customer_loans", 2024, thousands=20_000_000),
               record("customer_loans", 2025, thousands=20_000_000)]
    with pytest.raises(bank.Refused) as refused:
        bank.check(bank_grid(entries=entries))
    assert refused.value.code == "kind_not_ready" and "15,3 %" in str(refused.value)


def test_a_bank_that_lives_on_fees_is_not_answered():
    entries = [*records(), record("insurance_liabilities", 2025, absent=True)]
    raw = tagged(InterestRevenueExpense=(None, 1_000_000, 1_000_000))
    with pytest.raises(bank.Refused) as refused:
        bank.check(bank_grid(entries=entries, raw=raw))
    assert refused.value.code == "kind_not_ready"


def test_the_interest_share_is_the_mean_of_the_two_years():
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, absent=True)],
                  raw=tagged(InterestRevenueExpense=(None, 2_278_408, 300_000)))
    with pytest.raises(bank.Refused) as refused:
        bank.check(g)
    assert refused.value.code == "kind_not_ready" and "44,2 %" in str(refused.value)


def test_a_total_of_assets_that_is_not_there_is_named():
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, absent=True)],
                  chart_lines=lines(total_assets=[D(113_011_600_000), D(121_971_823_000), C(None)]))
    missing = bank.check(g)
    assert len(missing) == 1 and missing[0].startswith("el activo total de 2025"), missing


def test_one_year_of_accounts_is_not_enough():
    short = {name: values[-1:] for name, values in lines().items()}
    from metric_support import facts_of

    from valor.calc import Grid

    missing = bank.check(Grid(facts_of(short, years=YEARS[-1:])))
    assert len(missing) == 1 and missing[0].startswith("dos ejercicios de cuentas"), missing


def test_a_gross_income_that_is_not_positive_is_refused_not_divided():
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, absent=True)],
                  raw=tagged(GrossProfit=(None, -1, 3_046_869)))
    with pytest.raises(bank.Refused) as refused:
        bank.check(g)
    assert refused.value.code == "kind_not_ready" and "no es positivo" in str(refused.value)


# ---- what a person is told: what to record next, and from where ----------

ANSWERED = record("insurance_liabilities", 2025, absent=True)


@pytest.mark.parametrize(("without", "measure", "where"), [
    (("customer_loans", 2024), "customer_loans", "balance consolidado"),
    ("insurance_liabilities", "insurance_liabilities", "--absent")])
def test_a_missing_figure_says_how_to_record_it_and_from_where(without, measure, where):
    entries = [e for e in [*records(), ANSWERED]
               if without not in (e["measure"], (e["measure"], e["fiscal_year"]))]
    (said,) = bank.check(bank_grid(entries=entries))
    assert f"printed-measure, medida {measure}, --perimeter group" in said and where in said, said


@pytest.mark.parametrize("measure", ["net_interest_income", "gross_income"])
def test_a_figure_no_tag_gives_is_asked_from_the_income_statement(measure):
    concept = {"net_interest_income": "InterestRevenueExpense", "gross_income": "GrossProfit"}[measure]
    untagged = tagged(**{concept: (None, None, None)})
    missing = bank.check(bank_grid(entries=[*records(), ANSWERED], raw=untagged))
    assert len(missing) == 2, missing
    for said in missing:
        assert f"medida {measure}" in said and "cuenta de pérdidas y ganancias consolidada" in said, said
        assert "no vale" not in said  # nothing was there to refuse


def test_a_record_that_does_not_count_says_why_it_does_not():
    entries = [*records(), record("insurance_liabilities", 2025, absent=True, group=False)]
    (said,) = bank.check(bank_grid(entries=entries))
    assert "registrada sin decir su perímetro" in said, said


def test_two_tagged_figures_that_disagree_are_said_so():
    from valor import banktags

    raw = tagged(GrossProfit=(None, 2_901_478, 3_046_869))
    raw["2025"]["GrossProfit"] = banktags.CONFLICT
    (said,) = bank.check(bank_grid(entries=[*records(), ANSWERED], raw=raw))
    assert said.startswith("el margen bruto de 2025") and "dos cifras distintas" in said, said


# ---- the review: a record against the tag of insurance ----------

def insured(tag, **answer):
    """A bank whose insurance is tagged at ``tag`` thousands (of 131 million of assets) and recorded too."""
    entries = [*records(), record("insurance_liabilities", 2025, **answer)] if answer else records()
    return bank_grid(entries=entries, raw=tagged(InsuranceContractsThatAreLiabilities=(None, None, tag)))


@pytest.mark.parametrize("answer", [{"absent": True}, {"thousands": 26_000}, {"thousands": 1}],
                         ids=["absent", "wrong-scale", "one"])
def test_a_record_below_the_tag_of_insurance_does_not_let_the_bank_in(answer):
    with pytest.raises(bank.Refused) as refused:
        bank.check(insured(26_000_000, **answer))
    assert refused.value.code == "bank_with_insurer", refused.value
    assert "la etiqueta y lo anotado no coinciden: se toma la mayor" in str(refused.value)


def test_a_record_above_the_tag_of_insurance_counts():
    with pytest.raises(bank.Refused) as refused:
        bank.check(insured(1_000, thousands=26_000_000))
    assert refused.value.code == "bank_with_insurer" and "se toma la mayor" in str(refused.value)


def test_a_record_that_rounds_to_the_tag_is_not_said_to_disagree():
    with pytest.raises(bank.Refused) as refused:
        bank.check(insured(26_000_000, thousands=26_001_000))
    assert "se toma la mayor" not in str(refused.value)
    assert bank.check(insured(1_000, thousands=1_000)) == []


@pytest.mark.parametrize("name", ["InsuranceContractsThatAreLiabilities",
                                  "InsuranceContractsIssuedThatAreLiabilities"])
def test_a_negative_tag_of_insurance_is_a_gap(name):
    (said,) = bank.check(bank_grid(raw=tagged(**{name: (None, None, -26_000_000)})))
    assert said.startswith("los pasivos por seguros de 2025") and "signo contrario" in said, said


# ---- figures that do not fit together ----------

def grid(*, raw=None, loans=None, assets=None, raw_gross=None):
    entries = [e for e in records() if not (loans and e["measure"] == "customer_loans"
                                            and e["fiscal_year"] in loans)]
    entries += [record("customer_loans", y, thousands=v) for y, v in (loans or {}).items()]
    entries.append(record("insurance_liabilities", 2025, absent=True))
    changed = {} if assets is None else {"total_assets": [D(v) * 1000 for v in assets]}
    raw = dict(raw or {})
    if raw_gross is not None:
        raw.setdefault("GrossProfit", (None, raw_gross, raw_gross))
    return bank_grid(entries=entries, raw=tagged(**raw), chart_lines=lines(**changed))


def looked(**changes):
    return bank.check(grid(**changes))


@pytest.mark.parametrize(("changes", "both"), [
    (dict(raw={"GrossProfit": (None, 2_901_478, 3_046)}), ("margen de intereses", "margen bruto")),
    (dict(raw={"InterestRevenueExpense": (None, 2_278_408, 2_237_092_000)}),
     ("margen de intereses", "margen bruto")),
    (dict(raw={"InterestRevenueExpense": (None, 2_278_408, 6_100_000)}),
     ("margen de intereses", "margen bruto")),
    (dict(loans={2025: 140_000_000}), ("préstamos", "activo total")),
    (dict(loans={2025: 80_675_874_000}), ("préstamos", "activo total")),
    (dict(loans={2024: 77_060}), ("préstamos a clientes de 2024", "préstamos a clientes de 2025")),
    (dict(assets=(113_011_600, 121_971_823, 131_018)), ("préstamos", "activo total")),
    (dict(loans={2023: 74_199}), ("préstamos a clientes de 2023", "préstamos a clientes de 2024")),
    (dict(assets=(113_011_600, 20_000_000, 131_018_892), loans={2023: 8_000_000, 2024: 9_000_000,
                                                                2025: 60_000_000}),
     ("activo total de 2024", "activo total de 2025")),
    (dict(raw={"GrossProfit": (None, 2_901_478, 260_000),
               "InterestRevenueExpense": (None, 2_278_408, 200_000)}), ("margen bruto", "activo total")),
    (dict(raw={"GrossProfit": (None, 2_901_478, 27_000_000)}), ("margen bruto", "activo total"))],
    ids=["gross-small", "interest-large", "interest-over-twice", "loans-over-assets", "loans-large",
         "loans-before-small", "assets-small", "third-close", "assets-jump", "gross-under", "gross-over"])
def test_two_figures_that_do_not_fit_are_asked_to_be_looked_at(changes, both):
    said = looked(**changes)
    assert said and all("no encajan" in s for s in said), said
    assert any(all(name in s for name in both) for s in said), said


def test_the_figures_of_a_real_bank_fit():
    assert looked() == []


# ---- the limits, one case at each side ----------

def verdict(g):
    try:
        assert bank.check(g) == []
    except bank.Refused as refused:
        return refused.code, str(refused)
    return None, ""


@pytest.mark.parametrize(("thousands", "code"), [
    (3_930_566, None), (3_930_567, "kind_not_ready"), (19_652_833, "kind_not_ready"),
    (19_652_834, "bank_with_insurer")])
def test_each_side_of_the_insurance_limits(thousands, code):
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, thousands=thousands)])
    got, said = verdict(g)
    assert got == code, said
    if thousands == 3_930_567:
        assert "3,0000" in said and "3,0 % del activo (más del 3 %)" not in said, said
    if thousands == 19_652_834:
        assert "15,0 % del activo (más del 15 %)" not in said, said


@pytest.mark.parametrize(("last", "code"), [(52_407_557, None), (52_407_556, "kind_not_ready")])
def test_each_side_of_the_loans_limit_with_other_loans_the_year_before(last, code):
    entries = [*records(without=("customer_loans",)), record("insurance_liabilities", 2025, absent=True),
               record("customer_loans", 2024, thousands=20_000_000 if code is None else 90_000_000),
               record("customer_loans", 2025, thousands=last)]
    got, said = verdict(bank_grid(entries=entries))
    assert got == code, said
    assert "40,0 %. " not in said and "el 40,0 % del activo" not in said, said


@pytest.mark.parametrize(("last", "code"), [(1_600_000, None), (1_599_999, "kind_not_ready")])
def test_each_side_of_the_interest_limit_with_other_shares_each_year(last, code):
    raw = tagged(GrossProfit=(None, 2_000_000, 4_000_000),
                 InterestRevenueExpense=(None, 1_200_000, last))
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, absent=True)], raw=raw)
    got, said = verdict(g)
    assert got == code, said
    assert "el 50,0 % del margen bruto" not in said, said


def test_assets_of_zero_are_no_assets():
    assets = [D(113_011_600_000), D(121_971_823_000), D(0)]
    (said,) = bank.check(bank_grid(entries=[*records(), record("insurance_liabilities", 2025, absent=True)],
                                   chart_lines=lines(total_assets=assets)))
    assert said.startswith("el activo total de 2025"), said


def test_two_years_that_are_not_in_a_row_are_not_two_years():
    from metric_support import facts_of

    from valor.calc import Grid

    apart = {name: [values[0], values[-1]] for name, values in lines().items()}
    (said,) = bank.check(Grid(facts_of(apart, years=[2023, 2025])))
    assert said.startswith("dos ejercicios de cuentas seguidos"), said


def test_a_negative_interest_margin_asks_for_its_sign():
    said = looked(raw={"InterestRevenueExpense": (None, 2_278_408, -2_237_092)})
    assert len(said) == 1 and "margen de intereses de 2025 es negativo" in said[0], said
    assert "signo" in said[0]


# ---- the second review: every limit, one case at each side ----------

def asked(**changes):
    """The limits that ask for a look, as their identifiers."""
    return {(look.limit, look.year) for look in bank.looks(grid(**changes))}


@pytest.mark.parametrize(("interest", "fits"), [(5_802_956, True), (5_802_957, False)])
def test_each_side_of_twice_the_gross_margin(interest, fits):
    got = asked(raw={"InterestRevenueExpense": (None, 2_278_408, interest)},
                raw_gross=2_901_478)
    assert (("interest_over_gross", 2025) not in got) is fits, got


@pytest.mark.parametrize(("before", "fits"), [(16_135_175, True), (16_135_174, False),
                                              (403_379_370, True), (403_379_371, False)])
def test_each_side_of_five_times_from_close_to_close(before, fits):
    got = asked(loans={2024: before})
    assert (("close_to_close_loans", 2025) not in got) is fits, got


@pytest.mark.parametrize(("assets", "fits"), [(26_203_779, True), (26_203_778, False)])
def test_each_side_of_five_times_for_the_assets(assets, fits):
    got = asked(assets=(113_011_600, assets, 131_018_892), loans={2024: 77_060_329, 2025: 20_000_000})
    assert (("close_to_close_assets", 2025) not in got) is fits, got


@pytest.mark.parametrize(("gross", "fits"), [(262_038, True), (262_037, False),
                                             (26_203_778, True), (26_203_779, False)])
def test_each_side_of_the_gross_margin_on_the_assets(gross, fits):
    got = asked(raw={"GrossProfit": (None, 2_901_478, gross),
                     "InterestRevenueExpense": (None, 2_278_408, 200_000)})
    assert (("gross_on_assets", 2025) not in got) is fits, got


@pytest.mark.parametrize(("recorded", "said"), [(26_130_000, False), (26_131_000, True),
                                                (25_870_000, False), (25_869_000, True)])
def test_each_side_of_the_tolerance_of_half_a_per_cent(recorded, said):
    with pytest.raises(bank.Refused) as refused:
        bank.check(insured(26_000_000, thousands=recorded))
    assert ("se toma la mayor" in str(refused.value)) is said, refused.value


# ---- figures divided by a thousand ----------

@pytest.mark.parametrize(("changes", "limit"), [
    (dict(loans={2023: 74_199, 2024: 77_060, 2025: 80_675}), "loans_scale"),
    (dict(raw={"InterestRevenueExpense": (None, 2_278, 2_237)}), "interest_scale")],
    ids=["loans", "interest"])
def test_a_figure_divided_by_a_thousand_is_looked_at_and_not_refused(changes, limit):
    said = looked(**changes)
    assert said and all("no encajan" in s for s in said), said
    assert (limit, 2025) in asked(**changes)


@pytest.mark.parametrize(("thousands", "asks"), [(131_018, True), (131_019, False)])
def test_a_small_record_of_insurance_with_no_tag_is_looked_at(thousands, asks):
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, thousands=thousands)])
    said = bank.check(g)
    assert bool(said) is asks, said
    if asks:
        assert "seguros" in said[0] and "no encajan" in said[0], said


@pytest.mark.parametrize("answer", [{"absent": True}, {"thousands": 0}], ids=["absent", "zero"])
@pytest.mark.parametrize("figures", [("conflict", None), (None, "conflict"), (-26_000_000, None)],
                         ids=["conflict-one", "conflict-other", "negative"])
def test_an_absent_does_not_pass_over_insurance_tags_that_contradict(answer, figures):
    names = ("InsuranceContractsThatAreLiabilities", "InsuranceContractsIssuedThatAreLiabilities")
    raw = tagged(**{name: (None, None, value) for name, value in zip(names, figures, strict=True)
                    if value not in (None, "conflict")})
    for name, value in zip(names, figures, strict=True):
        if value == "conflict":
            raw.setdefault("2025", {})[name] = banktags.CONFLICT
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, **answer)], raw=raw)
    (said,) = bank.check(g)
    assert said.startswith("los pasivos por seguros de 2025") and "no vale" in said, said


# ---- what a person looked at ----------

def checked(g):
    """The entry ``fetch --checked`` stores for what the check asks of ``g``."""
    items = [look.as_item() for look in bank.looks(g) if not look.never]
    return [{"reason": "seen", "at": "2026-12-27", "items": items}]


HIGH = dict(raw={"InterestRevenueExpense": (None, 2_278_408, 6_100_000)})


def test_what_was_looked_at_is_not_asked_again():
    g = grid(**HIGH)
    assert bank.check(g) and bank.check(g, looked=checked(g)) == []


@pytest.mark.parametrize("changes", [
    dict(raw={"InterestRevenueExpense": (None, 2_278_408, 6_100_001)}),
    dict(raw={"InterestRevenueExpense": (None, 2_278_408, 6_100_000), "GrossProfit": (None, 2_901_478,
                                                                                      3_046_000)}),
    dict(raw={"InterestRevenueExpense": (None, 6_100_000, 6_100_000)})],
    ids=["interest-changes", "gross-changes", "another-year"])
def test_a_figure_that_changes_is_asked_again(changes):
    assert bank.check(grid(**changes), looked=checked(grid(**HIGH)))


def test_a_look_lifts_its_own_limit_only():
    assert bank.check(grid(loans={2025: 140_000_000}, **HIGH), looked=checked(grid(**HIGH)))


@pytest.mark.parametrize(("changes", "code"), [
    (dict(raw={"InterestRevenueExpense": (None, 2_278, 2_237)}), "kind_not_ready"),
    (dict(loans={2023: 74_199, 2024: 77_060, 2025: 80_675}), "kind_not_ready")], ids=["fees", "no-loans"])
def test_a_look_never_lifts_a_refusal_by_kind(changes, code):
    g = grid(**changes)
    with pytest.raises(bank.Refused) as refused:
        bank.check(g, looked=checked(g))
    assert refused.value.code == code


def test_only_what_is_still_so_is_said():
    entry = checked(grid(**HIGH))
    assert bank.still_holds(grid(**HIGH), entry) == entry
    assert bank.still_holds(grid(), entry) == []


# ---- what the real banks showed ----------

def refusal(g):
    with pytest.raises(bank.Refused) as refused:
        bank.check(g)
    return refused.value.code


@pytest.mark.parametrize(("tag_", "code"),
                         [(10_000_000, "kind_not_ready"), (26_000_000, "bank_with_insurer")])
def test_the_tag_of_insurance_refuses_at_once_with_nothing_recorded(tag_, code):
    raw = tagged(InsuranceContractsThatAreLiabilities=(None, None, tag_))
    assert refusal(bank_grid(entries=[], raw=raw)) == code


def test_a_small_tag_of_insurance_still_asks_for_the_figures():
    raw = tagged(InsuranceContractsThatAreLiabilities=(None, None, 3_930_566))
    assert bank.check(bank_grid(entries=[], raw=raw))


def with_bonds(year, quote):
    entries = [e for e in records() if not (e["measure"] == "customer_loans" and e["fiscal_year"] == year)]
    entry = record("customer_loans", year, thousands=80_675_874)
    entries += [{**entry, "quotes": [quote]}, record("insurance_liabilities", 2025, absent=True)]
    return bank_grid(entries=entries)


@pytest.mark.parametrize("year", [2023, 2024, 2025])
def test_a_record_of_loans_that_names_debt_securities_does_not_count(year):
    (said,) = bank.check(with_bonds(year, "Loans and debt securities at amortised cost 80,675,874"))
    assert f"de {year}" in said and "sin bonos" in said and "quítalo" in said, said


# ---- the third round ----------

TAGS = "InsuranceContractsThatAreLiabilities"


@pytest.mark.parametrize("changes", [dict(loans={2025: 196_528_338}), dict(loans={2023: 196_528_338})],
                         ids=["last", "third"])
def test_a_part_larger_than_its_whole_is_never_lifted(changes):
    g = grid(**changes)
    over = [look for look in bank.looks(g) if look.limit == "loans_over_assets"]
    assert over and all(look.never for look in over)
    said = bank.check(g, looked=[{"reason": "x", "at": "2026-12-28",
                                  "items": [look.as_item() for look in bank.looks(g)]}])
    assert any("no puede ser" in s and "--checked" not in s for s in said), said


def test_insurance_larger_than_the_balance_is_never_lifted():
    g = bank_grid(entries=[*records(), record("insurance_liabilities", 2025, thousands=196_528_338)])
    said = bank.check(g, looked=[{"reason": "x", "at": "2026-12-28",
                                  "items": [look.as_item() for look in bank.looks(g)]}])
    assert any("no puede ser" in s for s in said), said


def scaled(*, assets=1, insurance=(None, 1_000, 1_000), entries=()):
    """A candidate with nothing recorded but ``entries``: its assets divided by ``assets``."""
    changed = [D(v) * 1000 / assets for v in (113_011_600, 121_971_823, 131_018_892)]
    return bank_grid(entries=list(entries), raw=tagged(**{TAGS: insurance}),
                     chart_lines=lines(total_assets=changed))


@pytest.mark.parametrize("changes", [
    dict(assets=1000, insurance=(None, 100_000, 100_000)),       # the assets divided: 76,3 per cent
    dict(insurance=(None, 100_000_000, 100_000_000)),            # the tag times a thousand: over half
    dict(insurance=(None, 1_000, 26_000_000)),                   # a jump from the year before
    dict(insurance=(None, 200_000_000, 200_000_000))],           # over the whole balance
    ids=["assets-divided", "tag-over-half", "tag-jumps", "tag-over-all"])
def test_the_scale_is_judged_before_the_tag_refuses(changes):
    said = bank.check(scaled(**changes))
    assert said and any("seguros" in s or "activo total" in s for s in said), said


def test_an_insurer_whose_figures_fit_is_refused_at_once():
    g = scaled(insurance=(None, 25_000_000, 26_000_000))
    assert refusal(g) == "bank_with_insurer"


def test_a_doubt_looked_at_leaves_the_refusal():
    g = scaled(insurance=(None, 100_000_000, 100_000_000))
    with pytest.raises(bank.Refused):
        bank.check(g, looked=checked(g))


def test_each_look_has_an_id_that_changes_with_its_figures_and_is_printed():
    (one,) = bank.looks(grid(**HIGH))
    (two,) = bank.looks(grid(raw={"InterestRevenueExpense": (None, 2_278_408, 6_100_001)}))
    assert one.id != two.id and f"[{one.id}]" in bank.check(grid(**HIGH))[0]


@pytest.mark.parametrize("years", [(1000, 1000, 167), (100, 100, 100)], ids=["a-jump", "the-gross-margin"])
def test_each_judge_of_the_assets_holds_the_refusal_alone(years):
    """Assets too small and a tag over the limit: a jump that the margin does not see, or the reverse."""
    changed = [D(v) * part for v, part in zip((113_011_600, 121_971_823, 131_018_892), years,
                                                     strict=True)]
    g = bank_grid(entries=[], raw=tagged(**{TAGS: (None, 1_000_000, 1_000_000)}),
                  chart_lines=lines(total_assets=changed))
    said = bank.check(g)
    assert len(said) == 1 and "activo total" in said[0], said


def bare(*years):
    """The records, the loans of ``years`` typed with the bare row and no passage."""
    out = [*records(), record("insurance_liabilities", 2025, absent=True)]
    return [{**e, "definition": None} if e["measure"] == "customer_loans" and e["fiscal_year"] in years
            else e for e in out]


@pytest.mark.parametrize("year", [2023, 2024, 2025])
def test_loans_with_no_passage_are_asked_whether_they_hold_debt_securities(year):
    (said,) = bank.check(bank_grid(entries=bare(year)))
    assert f"de {year}" in said and "valores representativos de deuda" in said and "--definition" in said
    assert "--lift" in said, said


def test_a_bank_that_lives_on_fees_answers_the_question_first():
    g = bank_grid(entries=[{**e, "definition": None} if e["measure"] == "customer_loans" else e
                           for e in [*records(), record("insurance_liabilities", 2025, absent=True)]],
                  chart_lines=lines(total_assets=[D(v) * 3000 for v in (113_011_600, 121_971_823,
                                                                       131_018_892)]))
    said = bank.check(g)
    assert any("valores representativos de deuda" in s for s in said), said


def test_a_look_lifts_the_question_and_says_so():
    g = bank_grid(entries=bare(2025))
    (look,) = bank.looks(g)
    assert "sin pasaje" in look.what and bank.check(g, looked=checked(g)) == []
