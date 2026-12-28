"""The guide of an insurer followed with the engine, from ``fetch`` to ``check-note``, on an invented company
with the kind forced open. It waits for the tables of
Task 11 and the judgement of Task 14, and says so."""

from __future__ import annotations

import json

import pytest
from esef_support import LEI, fact, year
from pdf_support import NOTE, Page, make_pdf
from test_insurer_fetch import filing
from test_kind_cli import run as kind_run
from test_skill_insurer import PIECE
from test_skill_plan10 import SKILL
from test_skill_real_estate import with_pieces
from test_skill_template import fill

from valor import insurer as filed
from valor import judgements, kinds
from valor.cli import main
from valor.delivery import Delivery, check_template

PAA = "Pasivos medidos por el método de asignación de la prima 380 millones"


@pytest.fixture
def followed(tmp_path, capsys, monkeypatch):
    """Steps 1 to 5 of SKILL.md for an insurer: the refusal, the fetch that names it, the figure its check
    asks for and the run."""
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    start, end = year(2025)
    root = filing(tmp_path, fact(filed.ISSUED_LIABILITIES, 400_000_000, end),
                  fact("ifrs-full:Assets", 1_000_000_000, end))
    code, out = kind_run(capsys, root, "fetch", LEI)
    assert (code, out["error"]) == (3, "out_of_scope"), out
    code, out = kind_run(capsys, root, "fetch", LEI, "--kind", "insurer", "--kind-reason", "p. 12")
    assert code == 0, out
    code, out = kind_run(capsys, root, "report-tables", LEI, "--run", str(root / "early.json"))
    assert (code, out["error"]) == (1, "insurer_check_pending"), out
    pdf = make_pdf(root / "informe.pdf", [Page(title="Pasivos", years=None, note=NOTE,
                                               rows=((PAA, None, None),))])
    code, out = kind_run(capsys, root, "printed-measure", LEI, "--measure", "paa_liabilities",
                         "--fiscal-year", "2025", "--value", "380", "--scale", "millions", "--page", "1",
                         "--quote", PAA, "--pdf", str(pdf), "--reason", "nota de pasivos")
    assert code == 0, out
    path = root / "run.json"
    code, out = kind_run(capsys, root, "report-tables", LEI, "--run", str(path))
    assert code == 0, out
    return root, path, capsys


def test_a_note_made_of_the_template_and_the_insurer_pieces_passes_the_checks(followed):
    root, path, capsys = followed
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["judgements"]["restatements"] = []
    path.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    note = with_pieces((SKILL / "templates" / "note.md").read_text(encoding="utf-8"),
                       PIECE.read_text(encoding="utf-8"))
    written = fill(note, saved)
    for table in ("metrics_insurer", "printed_measures"):
        assert f"{{{{valor-table:{table}}}}}" in written, f"no table `{table}` in the run yet (Task 11)"
    assert "{{valor-table:fcf_bridge}}" not in written, "an insurer is still given an empty bridge (Task 11)"
    assert "{{valor-table:compare}}" not in written
    assert "seguros.reservas" in judgements.KEYS, "the reserves are no judgement of the engine yet (Task 14)"
    assert "[juicio: seguros.reservas=no_lo_se]" in written
    written_to = path.with_suffix(".md")
    written_to.write_text(written, encoding="utf-8")
    env = {"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"}
    assert main(["render-note", str(written_to), str(path)], env=env) == 0, capsys.readouterr().out
    assert main(["check-note", str(written_to), str(path)], env=env) == 0, capsys.readouterr().out
    result = Delivery()
    check_template(written_to.read_text(encoding="utf-8"), saved, result)
    assert [f["code"] for f in result.findings] == ["interrogation_not_written"]  # the one step left
