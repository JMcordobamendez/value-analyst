"""``valor snapshot``: from a cached page to an entry in the run file, offline."""

import fcntl
import functools
import json
import threading
import time
from datetime import date

import pymupdf
import pytest
from run_support import World, report_tables
from secret_urls import LEAKY_URLS

import valor.cli
from valor.cli import main
from valor.http import CachedFetcher, Fetched, SourceRefused, seed_cache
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
    assert {k: v for k, v in after.items() if k not in ("snapshots", "tables")} == {
        k: v for k, v in aapl_world.run.items() if k not in ("snapshots", "tables")}
    before = aapl_world.run["tables"]
    assert {k: v for k, v in after["tables"].items() if k != "sources"} == {
        k: v for k, v in before.items() if k != "sources"}
    ident = after["snapshots"][0]["id"]  # the table of sources now lists it, with its tier
    assert f"| {ident} | C |" in after["tables"]["sources"] and ident not in before["sources"]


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


# ---- round 1 ----------------------------------------------------------------------------------


class Busy:
    """A fetcher that, while it downloads, lets something else change the run file, and that records
    how fresh a cached copy may be (a snapshot is always fetched again)."""

    during = None
    ages: list = []
    body = BODY

    def __init__(self, cache_dir, *, user_agent=None, offline=False):
        pass

    def get(self, url, *, max_age_days=7):
        self.ages.append(max_age_days)
        if Busy.during:
            Busy.during()
        return Fetched(url, Busy.body, date(2026, 10, 22), False)


def test_what_another_process_registered_during_the_download_is_not_lost(aapl_world, tmp_path, capsys,
                                                                         monkeypatch):
    monkeypatch.setattr(valor.cli, "CachedFetcher", Busy)
    run = aapl_world.copy_to(tmp_path)
    other = {"id": "web-0123456789ab", "url": "https://e.com/other", "tier": "A"}

    def meanwhile():
        data = json.loads(run.read_text(encoding="utf-8"))
        data["snapshots"].append(other)
        run.write_text(json.dumps(data), encoding="utf-8")

    monkeypatch.setattr(Busy, "during", meanwhile)
    code = main(["snapshot", URL, "--run", str(run), "--tier", "B"], env=env(tmp_path))
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert [s["id"] for s in load_run(run)["snapshots"]] == sorted([other["id"], out["id"]])


def test_a_snapshot_is_always_fetched_again_not_served_from_an_old_cache(aapl_world, tmp_path, capsys,
                                                                         monkeypatch):
    monkeypatch.setattr(valor.cli, "CachedFetcher", Busy)
    monkeypatch.setattr(Busy, "during", None)
    monkeypatch.setattr(Busy, "ages", [])
    run = aapl_world.copy_to(tmp_path)
    assert main(["snapshot", URL, "--run", str(run), "--tier", "B"], env=env(tmp_path)) == 0
    capsys.readouterr()
    assert Busy.ages == [0]


def test_registering_the_same_page_again_without_a_date_keeps_the_date(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    run, _ = snapshot(aapl_world, tmp_path, "--tier", "B", "--published", "2019-01-01")
    assert main(["snapshot", URL, "--run", str(run), "--tier", "A"], env=env(tmp_path)) == 0
    capsys.readouterr()
    (entry,) = load_run(run)["snapshots"]
    assert (entry["tier"], entry["published"], entry["stale"]) == ("A", "2019-01-01", True)


def test_two_urls_with_the_same_bytes_leave_one_entry_that_knows_both(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    seed(tmp_path, "https://mirror.com/results")
    run, _ = snapshot(aapl_world, tmp_path, "--tier", "B")
    assert main(["snapshot", "https://mirror.com/results", "--run", str(run), "--tier", "B"],
                env=env(tmp_path)) == 0
    capsys.readouterr()
    (entry,) = load_run(run)["snapshots"]
    assert entry["url"] == URL and entry["urls"] == [URL, "https://mirror.com/results"]


def test_credentials_in_the_url_are_refused_and_never_printed(aapl_world, tmp_path, capsys):
    run, code = snapshot(aapl_world, tmp_path, "--tier", "B", url="https://user:pa55w0rd@example.com/r")
    shown = capsys.readouterr().out
    assert code == 1 and json.loads(shown)["error"] == "snapshot_url" and "pa55w0rd" not in shown
    assert load_run(run)["snapshots"] == []


def test_a_secret_in_the_query_is_hidden_in_the_entry_and_in_the_output(aapl_world, tmp_path, capsys):
    safe = "https://example.com/r?id=7&api_key=<redacted>"
    seed(tmp_path, safe)
    run, code = snapshot(aapl_world, tmp_path, "--tier", "B", url="https://example.com/r?id=7&api_key=SUPERSECRET")
    shown = capsys.readouterr().out
    assert code == 0 and "SUPERSECRET" not in shown and "SUPERSECRET" not in run.read_text(encoding="utf-8")
    assert json.loads(shown)["url"] == safe


def test_a_malformed_url_is_a_usage_error_not_an_internal_one(aapl_world, tmp_path, capsys):
    for url in ("http://[bad", "https://example.com:abc/x"):
        run, code = snapshot(aapl_world, tmp_path, "--tier", "B", url=url)
        assert (code, json.loads(capsys.readouterr().out)["error"]) == (1, "usage"), url
        assert load_run(run)["snapshots"] == []


def test_a_run_file_without_a_snapshots_list_or_with_an_entry_without_id_is_a_run_file_error(
        aapl_world, tmp_path, capsys):
    seed(tmp_path)
    for damaged in ({k: v for k, v in aapl_world.run.items() if k != "snapshots"},
                    {**aapl_world.run, "snapshots": [{"tier": "B"}]}):
        run = aapl_world.copy_to(tmp_path)
        run.write_text(json.dumps(damaged), encoding="utf-8")
        before = run.read_text(encoding="utf-8")
        code = main(["snapshot", URL, "--run", str(run), "--tier", "B"], env=env(tmp_path))
        assert (code, json.loads(capsys.readouterr().out)["error"]) == (1, "run_file")
        assert run.read_text(encoding="utf-8") == before
    assert not (tmp_path / "data" / "snapshots").exists()


def test_a_publication_date_in_the_future_is_a_usage_error_and_stores_nothing(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    run, code = snapshot(aapl_world, tmp_path, "--tier", "B", "--published", "2026-10-23")
    assert (code, json.loads(capsys.readouterr().out)["error"]) == (1, "usage")
    assert load_run(run)["snapshots"] == [] and not (tmp_path / "data" / "snapshots").exists()


def test_a_relative_data_folder_gives_an_absolute_text_path(aapl_world, tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    seed(tmp_path)
    run = aapl_world.copy_to(tmp_path)
    code = main(["snapshot", URL, "--run", str(run), "--tier", "B"],
                env={"VALOR_DATA_DIR": "data", "VALOR_OFFLINE": "1"})
    out = json.loads(capsys.readouterr().out)
    expected = (tmp_path / "data" / "snapshots" / out["id"] / "text.txt").resolve()
    assert code == 0 and out["text_path"] == str(expected)


# ---- round 2 ----------------------------------------------------------------------------------


def test_the_output_of_a_second_snapshot_is_the_entry_that_is_in_the_file(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    seed(tmp_path, "https://mirror.com/results")
    run, _ = snapshot(aapl_world, tmp_path, "--tier", "B", "--published", "2019-01-01")
    capsys.readouterr()
    code = main(["snapshot", "https://mirror.com/results", "--run", str(run), "--tier", "A"],
                env=env(tmp_path))
    out = json.loads(capsys.readouterr().out)
    (entry,) = load_run(run)["snapshots"]
    assert code == 0 and {k: v for k, v in out.items() if k != "run"} == entry
    assert (out["published"], out["stale"], out["urls"]) == ("2019-01-01", True, [URL, "https://mirror.com/results"])


def test_a_url_with_a_line_break_is_a_usage_error_and_the_error_does_not_repeat_it(aapl_world, tmp_path,
                                                                                  capsys):
    run, code = snapshot(aapl_world, tmp_path, "--tier", "B", url="https://example.com/a\nb?key=SUPERSECRET")
    shown = capsys.readouterr().out
    assert (code, json.loads(shown)["error"]) == (1, "usage") and "SUPERSECRET" not in shown


def test_a_url_that_is_not_http_does_not_leak_its_secret_in_the_error(aapl_world, tmp_path, capsys):
    _, code = snapshot(aapl_world, tmp_path, "--tier", "B", url="example.com/doc?api_key=SUPERSECRET")
    shown = capsys.readouterr().out
    assert (code, json.loads(shown)["error"]) == (1, "snapshot_url") and "SUPERSECRET" not in shown


@pytest.mark.parametrize("mode", [fcntl.LOCK_EX, fcntl.LOCK_SH])
def test_a_registration_waits_while_somebody_else_holds_the_lock_of_the_run(aapl_world, tmp_path, capsys,
                                                                            mode):
    seed(tmp_path)
    run = aapl_world.copy_to(tmp_path)
    before = run.read_text(encoding="utf-8")
    result = []
    with open(run.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, mode)
        worker = threading.Thread(target=lambda: result.append(
            main(["snapshot", URL, "--run", str(run), "--tier", "B"], env=env(tmp_path))))
        worker.start()
        time.sleep(1.0)
        assert worker.is_alive() and run.read_text(encoding="utf-8") == before
        fcntl.flock(lock, fcntl.LOCK_UN)
    worker.join(30)
    capsys.readouterr()
    assert result == [0] and len(load_run(run)["snapshots"]) == 1


def test_the_run_is_read_after_the_lock_so_an_entry_added_while_waiting_survives(aapl_world, tmp_path,
                                                                                 capsys):
    seed(tmp_path)
    run = aapl_world.copy_to(tmp_path)
    other = {"id": "web-aaaaaaaaaaaa", "url": "https://e.com/other", "urls": ["https://e.com/other"],
             "tier": "A", "published": None, "fetched_on": "2026-10-22", "stale": None}
    result = []
    with open(run.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        worker = threading.Thread(target=lambda: result.append(
            main(["snapshot", URL, "--run", str(run), "--tier", "B"], env=env(tmp_path))))
        worker.start()
        time.sleep(1.0)
        data = load_run(run)
        data["snapshots"] = [other]  # somebody else registered an entry while the command waits
        run.write_text(json.dumps(data), encoding="utf-8")
        fcntl.flock(lock, fcntl.LOCK_UN)
    worker.join(30)
    capsys.readouterr()
    assert result == [0] and sorted(s["url"] for s in load_run(run)["snapshots"]) == sorted(
        ["https://e.com/other", URL])


def test_the_run_file_is_written_while_the_lock_is_still_held(aapl_world, tmp_path, capsys, monkeypatch):
    seed(tmp_path)
    run = aapl_world.copy_to(tmp_path)
    real = valor.cli.write_json
    held = []

    def write(path, data):
        with open(run.with_suffix(".lock"), "a") as probe:
            try:
                fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
                held.append(False)
            except BlockingIOError:
                held.append(True)
        real(path, data)

    monkeypatch.setattr(valor.cli, "write_json", write)
    assert main(["snapshot", URL, "--run", str(run), "--tier", "B"], env=env(tmp_path)) == 0
    capsys.readouterr()
    assert held == [True]


def test_a_symlink_to_the_run_waits_on_the_same_lock(aapl_world, tmp_path, capsys):
    seed(tmp_path)
    run = aapl_world.copy_to(tmp_path)
    link = tmp_path / "link.json"
    link.symlink_to(run)
    result = []
    with open(run.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        worker = threading.Thread(target=lambda: result.append(
            main(["snapshot", URL, "--run", str(link), "--tier", "B"], env=env(tmp_path))))
        worker.start()
        time.sleep(1.0)
        assert worker.is_alive()
        fcntl.flock(lock, fcntl.LOCK_UN)
    worker.join(30)
    capsys.readouterr()
    assert result == [0]


# ---- round 4: neither the output, nor the run file, nor the cache, whatever the encoding ----------


@pytest.mark.parametrize("url", LEAKY_URLS)
def test_a_secret_behind_any_encoding_reaches_neither_output_nor_run_file_nor_cache(
        aapl_world, tmp_path, capsys, monkeypatch, url):
    asked = []

    def net(address, headers):
        asked.append(address)
        return 200, BODY

    monkeypatch.setattr(valor.cli, "CachedFetcher", functools.partial(CachedFetcher, transport=net))
    run = aapl_world.copy_to(tmp_path)
    online = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "0",
              "VALOR_SEC_USER_AGENT": "Jane Doe jane@example.org"}
    code = main(["snapshot", url, "--run", str(run), "--tier", "B"], env=online)
    shown = capsys.readouterr().out
    assert code == 0 and "<redacted>" in json.loads(shown)["url"]
    assert len(asked) == 1 and "SUPERSECRET" not in asked[0]
    assert "SUPERSECRET" not in shown and "SUPERSECRET" not in run.read_text(encoding="utf-8")
    cached = list((tmp_path / "data" / "cache").glob("*.meta.json"))
    assert cached and all("SUPERSECRET" not in p.read_text(encoding="utf-8") for p in cached)


def test_report_tables_writes_the_run_under_the_lock_a_snapshot_takes(aapl_world, tmp_path, monkeypatch):
    run = aapl_world.copy_to(tmp_path)
    real_read, real_write = valor.cli.snapshots_of, valor.cli.write_json
    held = []

    def probing(call):
        def wrapped(*args):
            with open(run.with_suffix(".lock"), "a") as probe:
                try:
                    fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    held.append(False)
                except BlockingIOError:
                    held.append(True)
            return call(*args)
        return wrapped

    monkeypatch.setattr(valor.cli, "snapshots_of", probing(real_read))
    monkeypatch.setattr(valor.cli, "write_json", probing(real_write))
    report_tables(aapl_world.data_dir, "--run", str(run))
    assert held == [True, True]  # the entries read and the run written, one lock around both


def test_report_tables_makes_the_folder_of_a_new_run_before_it_locks(aapl_world, tmp_path):
    run = tmp_path / "new" / "folder" / "run.json"
    assert report_tables(aapl_world.data_dir, "--run", str(run))["run"] == str(run)
    assert load_run(run)["company_id"] == aapl_world.run["company_id"]
