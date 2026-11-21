"""The sources a note may cite: an AI summary is refused when it is stored, and the run lists every
source with its tier, date and age (spec, "Source tiers, shown with every citation")."""

import json

import pytest
from run_support import World

from valor.cli import main
from valor.http import seed_cache
from valor.report import RUN_ORDER, sources_tables, with_sources
from valor.snapshots import SnapshotError, check_url, excluded, refuse_excluded

PAGE = ("<html><body><h1>Análisis</h1><p>" + "La compañía mantuvo su cuota de mercado en el segmento. " * 6
        + "</p></body></html>").encode()


@pytest.mark.parametrize("host, why", [
    ("chatgpt.com", "ai_answer_engine"), ("www.perplexity.ai", "ai_answer_engine"),
    ("gemini.google.com", "ai_answer_engine"), ("CLAUDE.AI", "ai_answer_engine"),
    ("grok.com", "ai_answer_engine"), ("chat.deepseek.com", "ai_answer_engine"),
    ("meta.ai", "ai_answer_engine"), ("chat.mistral.ai", "ai_answer_engine"), ("duck.ai", "ai_answer_engine"),
    ("notebooklm.google.com", "ai_answer_engine"), ("aistudio.google.com", "ai_answer_engine"),
    ("gemini.google", "ai_answer_engine"), ("copilot.cloud.microsoft", "ai_answer_engine"),
    ("chat.qwen.ai", "ai_answer_engine"), ("www.kimi.com", "ai_answer_engine"),
    ("grokipedia.com", "ai_generated_encyclopedia"), ("pi.ai", "ai_answer_engine"),
    ("example.com", None), ("google.com", None), ("notperplexity.ai", None), ("ai", None),
    ("x.com", None), ("huggingface.co", None), ("kagi.com", None)])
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
    assert "| 0000320193-23-000106 | A | informe SEC | sec.gov | 2023-11-03 | 2026-10-21 | oficial |" in table
    assert aapl_world.run["order"][-1] == "sources"
    assert "\n|---|---|---|---|---|---|---|\n" in table  # words, not figures: none is right-aligned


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


@pytest.mark.parametrize("url", [
    "https://grok.com/share/x", "https://chat.deepseek.com/a/chat/s/1", "https://meta.ai/s/1",
    "https://grokipedia.com/page/Apple", "https://kagi.com/assistant", "https://kagi.com/assistant/abc",
    "https://x.com/i/grok/share/x", "https://huggingface.co/chat/c/1", "https://share.google/aimode/x",
    "https://g.co/gemini/share/abc", "https://example.com/assistant/thread/1",
    "https://ＣＨＡＴＧＰＴ.com/share/1",  # full-width letters: the host the client will resolve
    "https://chatgpt%2Ecom/share/1", "https://chatgpt。com/share/1", "https://WWW.Perplexity.AI./x",
])
def test_the_ways_to_reach_an_ai_assistant_are_all_refused(url):
    with pytest.raises(SnapshotError) as caught:
        check_url(url)
    assert caught.value.code == "snapshot_excluded"
    with pytest.raises(SnapshotError):
        refuse_excluded(url)


@pytest.mark.parametrize("url", [
    "https://x.com/someone/status/1", "https://huggingface.co/blog/post", "https://kagi.com/",
    "https://example.com/assistants-guide", "https://example.com/the/assistant", "https://g.co/kgs/abc",
    "https://share.google/abc"])
def test_a_page_that_only_looks_like_one_is_left_to_the_skill(url):
    assert check_url(url) == url
    refuse_excluded(url)


def test_a_redirect_to_an_excluded_host_is_refused_and_nothing_is_stored(monkeypatch):
    import httpx

    from valor import http

    class Hop:
        def __init__(self, url):
            self.url = httpx.URL(url)
            self.status_code, self.content, self.history = 200, PAGE, []

    final = Hop("https://chatgpt.com/share/abc")
    final.history = [Hop("https://bit.ly/x")]
    monkeypatch.setattr(http.httpx, "get", lambda *a, **k: final)
    with pytest.raises(SnapshotError) as caught:
        http._httpx_transport("https://bit.ly/x", {}, guard=refuse_excluded)
    assert caught.value.code == "snapshot_excluded"
    final.url = httpx.URL("https://example.org/page")
    assert http._httpx_transport("https://bit.ly/x", {}, guard=refuse_excluded) == (200, PAGE)
    assert http._httpx_transport("https://bit.ly/x", {}) == (200, PAGE)  # no guard: as it was
    final.url = httpx.URL("https://chatgpt.com/share/abc")
    with http.guarding(refuse_excluded), pytest.raises(SnapshotError):
        http._httpx_transport("https://bit.ly/x", {})  # the command's way: a guard for the whole fetch
    assert http._httpx_transport("https://bit.ly/x", {}) == (200, PAGE)  # and only while it runs


def test_the_command_refuses_a_short_link_that_leads_to_an_assistant(aapl_world: World, tmp_path, capsys,
                                                                     monkeypatch):
    import datetime

    import httpx

    import valor.cli
    from valor import http

    class Hop:
        def __init__(self, url):
            self.url = httpx.URL(url)
            self.status_code, self.content, self.history = 200, PAGE, []

    final = Hop("https://chatgpt.com/share/abc")
    final.history = [Hop("https://bit.ly/x")]
    monkeypatch.setattr(http.httpx, "get", lambda *a, **k: final)

    class Linking:
        def __init__(self, *args, **kwargs):
            pass

        def get(self, url, max_age_days=None):
            status, body = http._httpx_transport(url, {})
            return http.Fetched(url, body, datetime.date(2026, 10, 22), False)

    monkeypatch.setattr(valor.cli, "CachedFetcher", Linking)
    run = aapl_world.copy_to(tmp_path)
    before = run.read_bytes()
    capsys.readouterr()
    code = main(["snapshot", "https://bit.ly/x", "--run", str(run), "--tier", "C"],
                env={"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"})
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "snapshot_excluded"
    assert run.read_bytes() == before


def test_a_filing_whose_text_is_not_stored_is_not_called_official_and_citable():
    (block,) = sources_tables(
        [{"id": "0000000000-00-000001", "kind": "sec_filing", "url": "https://www.sec.gov/a",
          "filed": "2020-01-01", "text_sha256": None},
         {"id": "0000000000-00-000002", "kind": "sec_filing", "url": "https://www.sec.gov/b",
          "filed": "2021-01-01", "text_sha256": "ab" * 32}], []).values()
    assert "| 0000000000-00-000001 | A | informe SEC | sec.gov | 2020-01-01 | — | texto no guardado |" \
        in block
    assert "| 0000000000-00-000002 | A | informe SEC | sec.gov | 2021-01-01 | — | oficial |" in block


def test_a_snapshot_kept_from_two_addresses_names_both_hosts():
    (block,) = sources_tables([], [{"id": "web-000000000001", "tier": "C", "kind": "html",
                                    "url": "https://www.one.com/x", "urls": ["https://www.one.com/x",
                                                                            "https://two.org/y",
                                                                            "https://one.com/z"],
                                    "published": "2025-01-01", "fetched_on": "2026-10-22",
                                    "stale": False}]).values()
    assert "| web-000000000001 | C | web | one.com; two.org | 2025-01-01 | 2026-10-22 | reciente |" in block


def test_the_downloaded_column_prints_the_fetch_date_and_a_dash_when_there_is_none():
    (block,) = sources_tables(
        [{"id": "A1", "kind": "esef_report", "url": "https://filings.example/a", "filed": "2025-03-01",
          "fetched_on": "2026-11-21", "text_sha256": "ab" * 32},
         {"id": "A2", "kind": "pdf_report", "url": "pdf:" + "cd" * 32, "filed": None,
          "text_sha256": None}], []).values()
    assert "| A1 | A | informe ESEF | filings.example | 2025-03-01 | 2026-11-21 | oficial |" in block
    assert "| A2 | A | informe PDF | — | — | — | texto no guardado |" in block


def test_the_sources_table_reads_the_address_of_a_pdf_report_and_survives_one_that_does_not_parse():
    pdf = {"id": "A1", "kind": "pdf_report", "url": "pdf:" + "ab" * 32, "filed": None,
           "text_sha256": "ab" * 32}
    (block,) = sources_tables([{**pdf, "address": "https://www.afm.example/x"},
                               {**pdf, "id": "A2", "address": "http://[abc/x.pdf"},
                               {**pdf, "id": "A3", "url": "http://[abc/x.pdf"}], []).values()
    assert "| A1 | A | informe PDF | afm.example |" in block
    assert "| A2 | A | informe PDF | — |" in block and "| A3 | A | informe PDF | — |" in block
    assert "[abc" not in block


def test_a_pdf_report_in_the_table_brings_a_note_on_its_date_and_address():
    pdf = {"id": "A1", "kind": "pdf_report", "url": "pdf:" + "ab" * 32, "text_sha256": "ab" * 32}
    note = "«Descargada» de un informe PDF es la fecha de su importación y su dirección es la que se declaró"
    (with_pdf,) = sources_tables([pdf], []).values()
    (without,) = sources_tables([{**pdf, "kind": "sec_filing"}], []).values()
    assert note in with_pdf and "importación" not in without
