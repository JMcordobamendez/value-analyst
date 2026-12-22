"""The chart lines the skill names exist (Plan 10). Apart from the text pins, so that their mutation rows
do not hang on the engine's chart."""

import tomllib

from test_skill_plan10 import ROOT, SKILL


def test_every_chart_line_the_contract_names_is_in_the_chart():
    contract = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))
    chart = tomllib.loads((ROOT / "src" / "valor" / "data" / "chart.toml").read_text(encoding="utf-8"))
    assert set(contract["vocabulary"]["chart"]) <= {line["id"] for line in chart["lines"]}
