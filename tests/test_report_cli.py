import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import valor.quote as market
from valor.cli import main
from valor.report import TABLE_ORDER
from valor.store import Store

from factories import seed_acme


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache", interim=True)
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, 21, 10, 0, next(ticks), tzinfo=UTC))


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def fetched(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    rows = [(date(2020, 10, 4) + timedelta(days=7 * k), Decimal("1.2")) for k in range(52)]
    Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite").replace_fx("USD", rows, "2026-10-21")


def test_report_tables_needs_a_fetched_company(capsys, env):
    code, out = run(capsys, env, "report-tables", "ACME")
    assert code == 1 and out["error"] == "not_fetched"


def test_report_tables_gives_every_table_in_order_and_the_same_bytes_twice(capsys, env):
    fetched(capsys, env)
    code, first = run(capsys, env, "report-tables", "ACME")
    _, second = run(capsys, env, "report-tables", "ACME")
    assert code == 0 and first == second
    # `restatements` exists only if some figure was restated: it may or may not be there
    assert [n for n in first["order"] if n != "restatements"] == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements")]
    assert first["markdown"] == "\n\n".join(first["tables"][n] for n in first["order"])
    text = first["tables"]["accounts_is"]
    assert text.startswith("<!-- valor-table:accounts_is -->\n**Cuenta de resultados (millones de USD")
    assert "| Revenue |" in text
    assert "latest_note" not in first and "latest_quarter" in first["tables"]


def test_the_tables_are_the_figures_the_other_commands_print(capsys, env):
    fetched(capsys, env)
    _, out = run(capsys, env, "report-tables", "ACME", "--min-revenue-eur", "100")
    _, quarter = run(capsys, env, "latest", "ACME")
    revenue = Decimal(quarter["quarter"]["lines"]["revenue"]["current"]["value"]) / 1_000_000
    assert f"| Ventas | {revenue:.1f}".replace(".", ",") in out["tables"]["latest_quarter"]
    _, graham = run(capsys, env, "graham", "ACME", "--min-revenue-eur", "100")
    size = next(line for line in out["tables"]["graham"].splitlines() if "Tamaño" in line)
    assert size.startswith("| Tamaño: ventas de al menos 100 millones de euros | Cumple |")
    assert next(c for c in graham["criteria"] if c["id"] == "size")["verdict"] == "pass"
    assert (f"- Superados {graham['passed']} de {graham['of']}; cubiertos {graham['covered']}; "
            f"no superados {graham['failed']}; desconocidos {graham['unknown']}"
            ) in out["tables"]["graham"]


def test_the_peers_add_the_comparison_and_say_who_is_not_covered(capsys, env):
    fetched(capsys, env)
    _, out = run(capsys, env, "report-tables", "ACME", "--peers", "NOPE")
    assert out["order"][-1] == "compare"
    assert "- No cubierta: NOPE (not_fetched:" in out["tables"]["compare"]
    assert "| Ventas |" in out["tables"]["compare"]


def test_a_peer_named_twice_or_the_company_itself_is_not_covered_as_a_duplicate(capsys, env):
    fetched(capsys, env)
    _, out = run(capsys, env, "report-tables", "ACME", "--peers", "ACME", "NOPE", "NOPE")
    text = out["tables"]["compare"]
    assert "- No cubierta: ACME (duplicate)" in text
    assert text.count("- No cubierta: NOPE (") == 1  # listed once, as in `valor compare`
    _, plain = run(capsys, env, "compare", "ACME", "ACME", "NOPE", "NOPE")
    assert [c["company"] for c in plain["not_covered"]] == ["ACME", "NOPE"]


def test_report_tables_takes_the_options_of_metrics_and_graham(capsys, env):
    fetched(capsys, env)
    _, out = run(capsys, env, "report-tables", "ACME", "--years", "2", "--min-revenue-eur", "100",
                 "--peers", "ACME")
    assert out["tables"]["accounts_is"].splitlines()[3] == "| Línea | 2020 | 2021 |"
    assert out["tables"]["metrics_returns"].splitlines()[3] == "| Métrica | 2020 | 2021 |"
    assert "ventas de al menos 100 millones de euros" in out["tables"]["graham"]
    code, out = run(capsys, env, "report-tables", "ACME", "--fcf-window", "6", "--lynch", "cyclical")
    assert code == 1 and out["error"] == "usage" and "at least 7" in out["message"]
    code, out = run(capsys, env, "report-tables", "ACME", "--fcf-window", "7", "--lynch", "cyclical")
    assert code == 0  # a window longer than the history is a gap in the yields, not an error
    assert "insufficient_history" in out["tables"]["summary_figures"]
    for years in ("0", "101"):  # the Plan 1 bounds of --years
        code, out = run(capsys, env, "report-tables", "ACME", "--years", years)
        assert code == 1 and out["error"] == "usage"
    for minimum in ("0", "-5", "abc"):  # as in `valor graham`
        code, out = run(capsys, env, "report-tables", "ACME", "--min-revenue-eur", minimum)
        assert code == 1 and out["error"] == "usage"


def test_without_an_interim_report_the_note_says_so_instead_of_a_table(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", interim=False)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "report-tables", "ACME")
    assert out["latest_note"] == "no interim report after the last annual report"
    assert not any(name.startswith("latest_") for name in out["order"])
