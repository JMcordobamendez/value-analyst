"""The sources a note may cite: an AI summary is refused when it is stored, and the run lists every
source with its tier, date and age (spec, "Source tiers, shown with every citation")."""

import json

import pytest
from run_support import World

from valor.cli import main
from valor.http import seed_cache
from valor.report import RUN_ORDER, sources_tables, with_sources
from valor.snapshots import SnapshotError, check_url, excluded

PAGE = ("<html><body><h1>Análisis</h1><p>" + "La compañía mantuvo su cuota de mercado en el segmento. " * 6
        + "</p></body></html>").encode()


@pytest.mark.parametrize("host, why", [
    ("chatgpt.com", "ai_answer_engine"), ("www.perplexity.ai", "ai_answer_engine"),
    ("gemini.google.com", "ai_answer_engine"), ("CLAUDE.AI", "ai_answer_engine"),
    ("example.com", None), ("google.com", None), ("notperplexity.ai", None), ("ai", None)])
def test_an_excluded_host_is_known_with_its_subdomains_and_nothing_else(host, why):
    assert excluded(host) == why


def test_an_answer_engine_is_refused_before_anything_is_fetched():
    with pytest.raises(SnapshotError) as caught:
        check_url("https://www.perplexity.ai/search/apple-moat")
    assert caught.value.code == "snapshot_excluded"
    assert check_url("https://example.com/a") == "https://example.com/a"


def test_the_command_refuses_an_excluded_source_and_the_run_is_untouched(aapl_world: World, tmp_path, capsys):
    run = aapl_world.copy_to(tmp_path)
    before = run.read_bytes()
    capsys.readouterr()
    code = main(["snapshot", "https://chatgpt.com/share/abc", "--run", str(run), "--tier", "C"],
                env={"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"})
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "snapshot_excluded"
    assert run.read_bytes() == before


def test_the_run_of_apple_lists_its_filing_as_a_tier_a_source(aapl_world: World):
    table = aapl_world.run["tables"]["sources"]
    assert "| 0000320193-23-000106 | A | informe SEC | sec.gov | 2023-11-03 | — | oficial |" in table
    assert aapl_world.run["order"][-1] == "sources"


def test_a_snapshot_is_listed_with_its_tier_its_date_and_its_age(aapl_world: World, tmp_path, capsys):
    url = "https://www.example.org/analisis"
    seed_cache(tmp_path / "data" / "cache", url, PAGE, "2026-10-22")
    run = aapl_world.copy_to(tmp_path)
    environ = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    assert main(["snapshot", url, "--run", str(run), "--tier", "C", "--published", "2020-01-15"],
                env=environ) == 0
    saved = json.loads(run.read_text(encoding="utf-8"))
    ident = saved["snapshots"][0]["id"]
    row = f"| {ident} | C | web | example.org | 2020-01-15 | 2026-10-22 | más de 3 años |"
    assert row in saved["tables"]["sources"]
    assert saved["order"] == list(saved["tables"])


def test_a_source_without_a_date_says_so():
    (block,) = sources_tables([], [{"id": "web-000000000001", "tier": "B", "kind": "html",
                                    "url": "https://e.com/x", "published": None, "fetched_on": "2026-10-22",
                                    "stale": None}]).values()
    assert "| web-000000000001 | B | web | e.com | sin fecha | 2026-10-22 | sin fecha |" in block


def test_making_the_sources_again_drops_the_old_parts_and_keeps_the_run_order():
    many = [{"id": f"web-{i:012x}", "tier": "C", "url": "https://e.com", "stale": False} for i in range(60)]
    tables = with_sources({"graham": "g", "summary_figures": "s"}, [], many)
    assert [n for n in tables if not n.startswith("sources")] == ["summary_figures", "graham"]
    assert len([n for n in tables if n.startswith("sources_")]) >= 2
    again = with_sources(tables, [], many[:1])
    assert list(again) == ["summary_figures", "graham", "sources"]
    assert list(with_sources({"graham": "g"}, [], [])) == ["graham"]
    assert RUN_ORDER[-1] == "sources"
