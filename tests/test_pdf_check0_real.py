"""Check 0 on the real extracts (Task Y1): rows the yield measurement saw refused although they were read
right, through ``checks`` directly. The figures are the text layer's own, as the diagnosis quotes it. The
extracts are not in git (decision 0011): a test whose extract is absent skips, or fails under
``VALOR_REQUIRE_PDF_GOLDEN=1`` (as ``test_pdf_import_golden`` does)."""

import dataclasses
import json
import os
from pathlib import Path

import pytest
from pdf_support import EN, SPACE, acme_candidates

from valor.pdf import checks
from valor.pdf.candidates import load

EXTRACTS = Path(__file__).resolve().parent / "golden" / "pdf"
INDITEX_2018 = ("INDITEX/2018-annual.pdf", 2018, EN,
                dict(period_start="2018-02-01", period_end="2019-01-31",
                     comparative={"period_start": "2017-02-01", "period_end": "2018-01-31"}))
NESTLE_2024 = ("NESTLE/2024-consolidated-fs.pdf", 2024, SPACE, {})
DIAGEO_2026 = ("DIAGEO/2026-financial-statements.pdf", 2026, EN,
               dict(period_start="2025-07-01", period_end="2026-06-30",
                    comparative={"period_start": "2024-07-01", "period_end": "2025-06-30"}))
OTHER = "text_lookup:value_in_other_column"

CASES = [
    # H: the heading is 34 rows above the last line of the balance sheet
    (INDITEX_2018, 3, "TOTAL EQUITY AND LIABILITIES", "21,684", "current", None),
    (INDITEX_2018, 3, "TOTAL EQUITY AND LIABILITIES", "20,231", "comparative", None),
    (INDITEX_2018, 3, "TOTAL EQUITY AND LIABILITIES", "20,231", "current", OTHER),
    # U+2011 as the nil of the current column, and H
    (INDITEX_2018, 4, "Payments relating to acquisitions of treasury shares", "(12)", "comparative", None),
    # H: 28 rows under «Notes 2024 2023»
    (NESTLE_2024, 4, "Total equity", "36 693", "current", None),
    (NESTLE_2024, 4, "Total equity", "36 387", "comparative", None),
    (NESTLE_2024, 4, "Total equity", "36 693", "comparative", OTHER),
    # F: «Cash and cash equivalents 12/16»
    (NESTLE_2024, 3, "Cash and cash equivalents", "5 556", "current", None),
    (NESTLE_2024, 3, "Cash and cash equivalents", "4 816", "comparative", None),
    # C: «30 June 2026 | 30 June 2025 | 30 June 2024»
    (DIAGEO_2026, 1, "Net sales", "19,643", "current", None),
    (DIAGEO_2026, 1, "Net sales", "20,245", "comparative", None),
    (DIAGEO_2026, 1, "Net sales", "20,269", "comparative", OTHER),
    (DIAGEO_2026, 1, "Net sales", "20,269", "current", OTHER),
    (DIAGEO_2026, 1, "Net sales", "19,643", "comparative", OTHER),
    # B: a subtotal ends 30 pt right of «30 June 2026», its details 20 pt left of it; and H, 47 rows down
    (DIAGEO_2026, 2, "Total assets", "46,845", "current", None),
    (DIAGEO_2026, 2, "Total assets", "49,322", "comparative", None),
    (DIAGEO_2026, 2, "Total assets", "46,845", "comparative", OTHER),
    (DIAGEO_2026, 2, "Total equity", "12,954", "current", None),
]


def _extract(name: str, root: Path = EXTRACTS) -> Path:
    """The frozen extract ``name``; a missing one skips, or fails under the gate."""
    pdf = root / name
    if not pdf.exists():
        message = f"the extract {name} is not here (decision 0011: not in git)"
        if os.environ.get("VALOR_REQUIRE_PDF_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return pdf


@pytest.mark.parametrize(("gate", "outcome"), [("1", pytest.fail.Exception), ("", pytest.skip.Exception)])
def test_a_missing_extract_fails_under_the_gate_and_skips_without_it(tmp_path, monkeypatch, gate, outcome):
    monkeypatch.setenv("VALOR_REQUIRE_PDF_GOLDEN", gate)
    # caught as any outcome and then compared: a skip raised where a failure is due must fail this test,
    # not skip it
    with pytest.raises(BaseException, match="not here") as raised:
        _extract("NESTLE/2024-consolidated-fs.pdf", tmp_path)
    assert raised.type is outcome


@pytest.mark.parametrize("report, page, label, printed, column, why", CASES)
def test_a_real_row_is_found_in_its_column(tmp_path, report, page, label, printed, column, why):
    name, year, fmt, overrides = report
    pdf = _extract(name)
    path = tmp_path / "cand.json"
    path.write_text(json.dumps(acme_candidates(pdf, year, fmt, **overrides)), encoding="utf-8")
    got = load(path)
    base = got.candidates[0]
    cand = dataclasses.replace(base, label=label, printed=printed, column=column, page=page,
                               year=year if column == "current" else year - 1)
    verdict = checks.text_lookup(pdf, got.report, cand)
    assert (verdict.ok, verdict.why) == (why is None, why), verdict
