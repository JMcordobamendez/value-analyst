"""The FFO of a European property owner, computed by the engine from the profit (spec of 2026-12-27).

It is the profit of the parent's shareholders without everything that is not the year's rents, costs,
interest or tax. It is not cash, and no depreciation is added back.
"""

from __future__ import annotations

# The recorded figures the profit is taken through, in the order of the table: each says by its effect
# whether the profit stands higher (taken off) or lower (put back) because of it.
TERMS = ("fair_value_change", "disposal_and_bargain_gains", "impairments", "financial_value_change",
         "tax_on_adjustments", "jv_adjustments", "minority_adjustments", "hybrid_coupon")
MARGIN = "trading_margin"
PAIR = ("trading_sales", "trading_cost")  # the other way a margin is recorded: sales less their cost
COMPANY = "company_ffo"
