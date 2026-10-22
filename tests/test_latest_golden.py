"""``valor latest`` on the frozen real fixtures: the store keeps a not_tagged marker row for every
untagged line-year, which a hand-built world has to be told to emit. No network."""

from decimal import Decimal

import pytest
from golden_support import fetch_and_read, golden_cache, run_offline

# ticker -> (last twelve months capex, last twelve months FCF before the separation), in dollars
LTM = {"AAPL": (10_041_000_000, 136_683_000_000), "KO": (2_069_000_000, 12_562_000_000)}


@pytest.mark.parametrize("ticker", sorted(LTM))
def test_the_last_twelve_months_of_a_real_company_with_no_capitalised_intangibles(
        capsys, tmp_path, ticker):
    fetch_and_read(capsys, tmp_path, golden_cache(ticker), ticker)
    out = run_offline(capsys, tmp_path, "latest", ticker)
    assert out["available"] is True
    capex, fcf = LTM[ticker]
    got = out["ltm"]["lines"]
    assert Decimal(got["capex"]["value"]) == capex, got["capex"]
    assert Decimal(got["fcf_before_split"]["value"]) == fcf, got["fcf_before_split"]
