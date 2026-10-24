"""``valor snapshot``: from a cached page to an entry in the run file, offline."""

import json

import pymupdf
from run_support import World

import valor.cli
from valor.cli import main
from valor.http import SourceRefused, seed_cache
from valor.runfile import load_run

URL = "https://example.com/results"
BODY = ("<html><body><h1>Resultados</h1><p>" + "La compañía publicó resultados récord y anunció una "
        "recompra de acciones. " * 5 + "</p></body></html>").encode()


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def seed(tmp_path, url=URL, body=BODY):
    seed_cache(tmp_path / "data" / "cache", url, body, "2026-10-22")


def snapshot(world: World, tmp_path, *extra, url=URL):
    run = world.copy_to(tmp_path)
    return run, main(["snapshot", url, "--run", str(run), *extra], env=env(tmp_path))


def test_a_cached_page_is_stored_and_registered_in_the_run_file(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    run, code = snapshot(aapl_world, tmp_path, "--tier", "B", "--published", "2026-10-01")
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["id"].startswith("web-") and len(out["id"]) == 16
    assert (out["tier"], out["published"], out["fetched_on"], out["kind"], out["stale"]) == (
        "B", "2026-10-01", "2026-10-22", "html", False)
    assert out["run"] == str(run)
    (entry,) = load_run(run)["snapshots"]
    assert entry == {k: v for k, v in out.items() if k != "run"}
    folder = tmp_path / "data" / "snapshots" / out["id"]
    assert "recompra" in (folder / "text.txt").read_text(encoding="utf-8") and (folder / "raw.html").is_file()


def test_the_other_parts_of_the_run_file_are_left_as_they_were(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    run, _ = snapshot(aapl_world, tmp_path, "--tier", "C")
    capsys.readouterr()
    after = load_run(run)
    assert {k: v for k, v in after.items() if k != "snapshots"} == {
        k: v for k, v in aapl_world.run.items() if k != "snapshots"}


def test_the_same_page_twice_is_one_entry_and_a_changed_page_is_another(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    run, _ = snapshot(aapl_world, tmp_path, "--tier", "B")
    main(["snapshot", URL, "--run", str(run), "--tier", "A"], env=env(tmp_path))
    assert [(s["tier"]) for s in load_run(run)["snapshots"]] == ["A"]
    seed(tmp_path, body=BODY.replace(b"anunci", b"retir"))
    main(["snapshot", URL, "--run", str(run), "--tier", "A"], env=env(tmp_path))
    capsys.readouterr()
    assert len(load_run(run)["snapshots"]) == 2


def test_a_pdf_keeps_its_pages(aapl_world, tmp_path, capsys):
    doc = pymupdf.open()
    for n in ("uno", "dos"):
        text = f"Pagina {n}. " + "Texto de prueba. " * 20
        doc.new_page().insert_textbox(pymupdf.Rect(40, 40, 555, 800), text, fontsize=9)
    seed(tmp_path, "https://example.com/r.pdf", doc.tobytes())
    _, code = snapshot(aapl_world, tmp_path, "--tier", "A", url="https://example.com/r.pdf")
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and (out["kind"], out["pages"]) == ("pdf", 2)
    assert (tmp_path / "data" / "snapshots" / out["id"] / "raw.pdf").is_file()


def test_an_old_publication_date_is_flagged_in_the_entry(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    snapshot(aapl_world, tmp_path, "--tier", "C", "--published", "2019-05-01")
    assert json.loads(capsys.readouterr().out)["stale"] is True


def test_the_refusals_are_json_errors_and_leave_nothing_behind(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    seed(tmp_path, "https://example.com/paywall", b"<html><body>Suscribete.</body></html>")
    cases = [
        (["--tier", "E"], URL, "usage"),
        ([], URL, "usage"),
        (["--tier", "B", "--published", "2026-13-01"], URL, "usage"),
        (["--tier", "B"], "ftp://example.com/x", "snapshot_url"),
        (["--tier", "B"], "https://example.com/paywall", "snapshot_not_storable"),
        (["--tier", "B"], "https://example.com/not-cached", "fetch"),
    ]
    for extra, url, error in cases:
        run, code = snapshot(aapl_world, tmp_path, *extra, url=url)
        out = json.loads(capsys.readouterr().out)
        assert (code, out["error"]) == (1, error), (extra, url, out)
        assert load_run(run)["snapshots"] == []
    assert not (tmp_path / "data" / "snapshots").exists()


def test_a_file_that_is_not_a_run_is_refused_before_anything_is_fetched(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    bad = tmp_path / "x.json"
    bad.write_text("{}", encoding="utf-8")
    code = main(["snapshot", URL, "--run", str(bad), "--tier", "B"], env=env(tmp_path))
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"
    assert not (tmp_path / "data" / "snapshots").exists()


def test_it_needs_neither_the_store_nor_the_sec_user_agent(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    _, code = snapshot(aapl_world, tmp_path, "--tier", "B")
    capsys.readouterr()
    assert code == 0 and not (tmp_path / "data" / "valor.sqlite").exists()


class Refusing:
    """A fetcher whose site says 403, and a record of the User-Agent it was built with."""

    agents: list = []

    def __init__(self, cache_dir, *, user_agent=None, offline=False):
        self.agents.append(user_agent)

    def get(self, url, *, max_age_days=7):
        raise SourceRefused(f"{url}: HTTP 403; the source refused the request (check VALOR_SEC_USER_AGENT)")


def test_a_site_that_refuses_is_said_so_and_never_gets_the_sec_contact(aapl_world, tmp_path, capsys,
                                                                       monkeypatch):
    monkeypatch.setattr(valor.cli, "CachedFetcher", Refusing)
    run = aapl_world.copy_to(tmp_path)
    contact = {**env(tmp_path), "VALOR_SEC_USER_AGENT": "Jane Doe jane@example.org"}
    code = main(["snapshot", URL, "--run", str(run), "--tier", "B"], env=contact)
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "snapshot_refused" and "link it as context" in out["message"]
    assert "VALOR_SEC_USER_AGENT" not in out["message"]
    assert Refusing.agents and all(a and "@" not in a and "jane" not in a.lower() for a in Refusing.agents)
