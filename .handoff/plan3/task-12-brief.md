### Task 12: `valor snapshot`: las fuentes web que una nota puede citar

La spec (investigación cualitativa, «Snapshots») dice que toda página web o documento citado se descarga y se guarda en la corrida (texto normalizado, URL, fecha de descarga, fecha de publicación si la declara, tier), para que `check-note` verifique la cita y para que Josemi pueda releerla; y que una fuente no almacenable (muro de pago, página dinámica) «no se puede citar, solo enlazar como contexto». La spec no nombra el comando que lo hace y su lista de interfaces no lo incluye; el Plan 4 lo necesita, así que lo define esta tarea: `valor snapshot <url> --run RUN --tier A|B|C|D [--published AAAA-MM-DD]`.

Decisiones fuera de la spec:

1. **Id `web-<12 hex>` del SHA-256 de los bytes.** La misma página da el mismo id (registrar dos veces no duplica), una página que cambió da otro, y la nota cita `[cita: web-1a2b3c4d5e6f, …]`. El localizador de una fuente web es ese id, como dice la spec.
2. **Se guarda fuera de la base de datos** (`<datos>/snapshots/<id>/raw.html|pdf` y `text.txt`) y se registra en el fichero de corrida, `snapshots[]`, con id, URL, tier, fecha de publicación, fecha de descarga, tipo, páginas, ruta y SHA-256 del texto, y `stale`. Es lo que la spec llama «en la corrida». `report-tables --run` ya conserva `snapshots` (tarea 9).
3. **Texto de un PDF página a página, con un salto de página (`\f`) entre una y otra.** Es lo que permitirá a la tarea 13 comprobar `p. N` contra la página N. El HTML pasa por `documents.html_to_text`, la misma normalización que los documentos de la SEC.
4. **Se rechaza lo que no da texto citable** (menos de 200 caracteres: un muro de pago, una página montada con scripts, un escaneo) con `snapshot_not_storable` y el mensaje «link it as context instead». No se intenta adivinar un muro de pago más listo que eso: la regla es objetiva y el redactor decide qué hace con el aviso.
5. **`stale` es cierto si la fuente tiene más de tres años** al descargarla (la spec: «anything older than 3 years supporting a current claim is flagged») y nulo si no declara fecha; la nota debe decir entonces que la fecha no consta. El tier lo da quien llama; el motor no juzga la fuente, y las fuentes excluidas (resúmenes de IA, granjas de contenido) son decisión de la skill.
6. **El User-Agent para la web no es el de la SEC.** El de la SEC lleva el correo de Josemi y se enviaría a cualquier sitio; la web recibe `Mozilla/5.0 (compatible; valor-snapshot/0.1; personal research)`. Una prueba lo vigila.
7. **Un comando de ficheros más** (`on_files=True`): sin almacén ni User-Agent de la SEC. El fichero de corrida se lee **antes** de descargar nada, y se escribe de forma atómica al final; una descarga que falla no deja ni carpeta ni entrada.
8. **`pymupdf` pasa de `spikes` a dependencias:** ahora lo importa el motor (y, en la tarea 15, `check-pdf`). Tras el cambio hay que reinstalar el paquete.
9. **Descargas con la caché del motor (`max_age_days=0`)**: la misma página en el mismo día sale de la caché; con `VALOR_OFFLINE=1` (como en las pruebas) solo sirve lo que está en ella y una URL no cacheada es el error `fetch`.

**Files:**
- Create: `src/valor/snapshots.py`, `tests/test_snapshots.py`, `tests/test_snapshot_cli.py`
- Modify: `src/valor/cli.py`, `src/valor/config.py`, `pyproject.toml`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `runfile.load_run`, `write_json`; `documents.html_to_text`, `fold_typography`, `DocumentTooLarge`; `http.CachedFetcher`, `SourceRefused`, `seed_cache` (en las pruebas).
- Produces: `Config.snapshots_dir`. `valor.snapshots`: `TIERS`, `MIN_TEXT`, `STALE_YEARS`, `WEB_USER_AGENT`, `ID_PATTERN`, `SnapshotError(code)`, `snapshot_id(raw)`, `check_url(url)`, `parse_published(text)`, `is_stale(published, fetched_on)`, `extract(raw) -> Extracted(kind, text, pages)`, `store(folder, url, raw, found, *, tier, published, fetched_on) -> entry`, `register(run, entry) -> run`. Códigos de error JSON: `snapshot_url`, `snapshot_not_storable`, `snapshot_unreadable`, `snapshot_refused`, `usage`, `fetch`, `run_file`. La entrada de `snapshots[]`: `{id, url, tier, published, fetched_on, kind, pages, text_path, text_sha256, text_chars, stale}`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_snapshots.py`:

```python
"""Web snapshots: what is stored, what is refused, and the ids a note cites."""

from datetime import date

import pymupdf
import pytest

from valor.snapshots import (
    SnapshotError,
    check_url,
    extract,
    is_stale,
    parse_published,
    register,
    snapshot_id,
    store,
)

LONG = ("La compañía publicó resultados récord y anunció un programa de recompra de acciones de "
        "diez mil millones. " * 4)


def page(body: str) -> bytes:
    return f"<html><head><title>x</title></head><body><h1>Resultados</h1><p>{body}</p></body></html>".encode()


def pdf(*pages: str) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        doc.new_page().insert_textbox(pymupdf.Rect(40, 40, 555, 800), text, fontsize=9)
    return doc.tobytes()


def test_the_id_is_web_and_twelve_hex_digits_of_the_bytes():
    ident = snapshot_id(b"abc")
    assert ident == "web-ba7816bf8f01" and snapshot_id(b"abc") == ident != snapshot_id(b"abd")


def test_a_page_gives_its_text_without_markup():
    found = extract(page(LONG))
    assert found.kind == "html" and found.pages is None
    assert "Resultados" in found.text and "<p>" not in found.text and "recompra" in found.text


def test_a_pdf_gives_one_text_per_page_split_by_a_form_feed():
    found = extract(pdf("Primera pagina. " + "Texto uno. " * 15, "Segunda pagina. " + "Texto dos. " * 15))
    assert (found.kind, found.pages) == ("pdf", 2)
    first, second = found.text.split("\f")
    assert "Primera pagina" in first and "Segunda pagina" in second and "Segunda" not in first


@pytest.mark.parametrize("raw", [b"", page("corto"), pdf("poco"), b"%PDF-1.7 truncated"])
def test_a_source_with_no_text_worth_quoting_is_refused(raw):
    with pytest.raises(SnapshotError) as caught:
        extract(raw)
    assert caught.value.code in ("snapshot_not_storable", "snapshot_unreadable")


def test_a_paywall_notice_is_not_storable_and_says_to_link_it():
    with pytest.raises(SnapshotError, match="link it as context") as caught:
        extract(page("Suscríbete para seguir leyendo."))
    assert caught.value.code == "snapshot_not_storable"


@pytest.mark.parametrize("url", ["ftp://x.org/a", "x.org/a", "https://", "file:///etc/passwd", ""])
def test_only_http_urls_are_snapshotted(url):
    with pytest.raises(SnapshotError) as caught:
        check_url(url)
    assert caught.value.code == "snapshot_url"
    assert check_url("https://example.com/a?b=1") == "https://example.com/a?b=1"


def test_the_publication_date_is_a_date_or_nothing():
    assert parse_published(None) is None and parse_published("2024-02-29") == date(2024, 2, 29)
    for bad in ("2024-13-01", "29/02/2024", "ayer"):
        with pytest.raises(SnapshotError) as caught:
            parse_published(bad)
        assert caught.value.code == "usage"


@pytest.mark.parametrize("published, expected", [
    (None, None), (date(2023, 10, 22), False), (date(2023, 10, 21), True),
    (date(2020, 2, 29), True), (date(2023, 2, 28), True)])
def test_a_source_older_than_three_years_is_flagged(published, expected):
    assert is_stale(published, date(2026, 10, 22)) is expected


def test_a_leap_day_has_a_limit_in_a_year_without_one():
    assert is_stale(date(2024, 2, 29), date(2027, 2, 28)) is False
    assert is_stale(date(2024, 2, 29), date(2027, 3, 1)) is True


def test_the_files_and_the_entry_of_a_stored_page(tmp_path):
    raw = page(LONG)
    entry = store(tmp_path / "snapshots", "https://example.com/r", raw, extract(raw), tier="B",
                  published=date(2026, 10, 1), fetched_on=date(2026, 10, 22))
    folder = tmp_path / "snapshots" / entry["id"]
    assert (folder / "raw.html").read_bytes() == raw
    assert (folder / "text.txt").read_text(encoding="utf-8") == extract(raw).text
    assert entry["text_path"] == str(folder / "text.txt") and len(entry["text_sha256"]) == 64
    assert {k: entry[k] for k in ("url", "tier", "published", "fetched_on", "kind", "stale")} == {
        "url": "https://example.com/r", "tier": "B", "published": "2026-10-01",
        "fetched_on": "2026-10-22", "kind": "html", "stale": False}
    assert entry["text_chars"] == len(extract(raw).text)
    assert sorted(p.name for p in folder.iterdir()) == ["raw.html", "text.txt"]  # no .tmp left


def test_a_pdf_is_kept_as_a_pdf(tmp_path):
    raw = pdf("Una pagina. " + "Texto largo de prueba. " * 12)
    entry = store(tmp_path, "https://example.com/r.pdf", raw, extract(raw), tier="A", published=None,
                  fetched_on=date(2026, 10, 22))
    assert (tmp_path / entry["id"] / "raw.pdf").read_bytes() == raw
    assert (entry["kind"], entry["pages"], entry["published"], entry["stale"]) == ("pdf", 1, None, None)


def test_registering_twice_replaces_and_never_duplicates():
    run = {"snapshots": [{"id": "web-bbbbbbbbbbbb", "tier": "C"}]}
    first = register(run, {"id": "web-aaaaaaaaaaaa", "tier": "B"})
    again = register(first, {"id": "web-aaaaaaaaaaaa", "tier": "A"})
    assert [(s["id"], s["tier"]) for s in again["snapshots"]] == [
        ("web-aaaaaaaaaaaa", "A"), ("web-bbbbbbbbbbbb", "C")]
    assert run["snapshots"] == [{"id": "web-bbbbbbbbbbbb", "tier": "C"}]  # the argument is not changed
```

Fichero `tests/test_snapshot_cli.py`:

```python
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
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_snapshots.py tests/test_snapshot_cli.py
```

Esperado: `1 error` de recogida: `ModuleNotFoundError: No module named 'valor.snapshots'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/snapshots.py`:

```python
"""Web snapshots: a page or document that a note quotes, stored so the quote can be checked.

``valor snapshot <url> --run RUN --tier A|B|C|D`` fetches the URL, keeps the bytes and a normalised
text beside the data folder (``snapshots/<id>/``) and registers the snapshot in the run file, which
is where ``check-note`` finds it (spec, "Snapshots"). The id is ``web-`` and twelve hex digits of the
SHA-256 of the bytes: the same page gives the same id, a page that changed gives a new one, and a
note cites ``[cita: web-1a2b3c4d5e6f, ...]``. A PDF is read page by page, with a form feed
(``\\f``) between pages, so a locator ``p. N`` can be checked against page N. A source that gives no
text (a paywall, a page built by scripts, a scan) is refused: it can be linked, never quoted.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pymupdf

from valor.documents import DocumentTooLarge, fold_typography, html_to_text

TIERS = ("A", "B", "C", "D")
MIN_TEXT = 200  # characters: under this there is nothing worth quoting
STALE_YEARS = 3  # spec, "Recency": older than this supporting a current claim is flagged
WEB_USER_AGENT = "Mozilla/5.0 (compatible; valor-snapshot/0.1; personal research)"
ID_PREFIX = "web-"
ID_PATTERN = re.compile(r"web-[0-9a-f]{12}")


class SnapshotError(Exception):
    """A source that cannot be stored; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Extracted:
    kind: str  # "html" | "pdf"
    text: str
    pages: int | None


def snapshot_id(raw: bytes) -> str:
    return ID_PREFIX + hashlib.sha256(raw).hexdigest()[:12]


def check_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise SnapshotError("snapshot_url", f"{url!r} is not an http(s) URL")
    return url


def parse_published(text: str | None) -> date | None:
    if text is None:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise SnapshotError("usage", f"--published must be YYYY-MM-DD, not {text!r}") from None


def is_stale(published: date | None, fetched_on: date) -> bool | None:
    """``None`` when the page states no date: the note must say so, not guess."""
    if published is None:
        return None
    try:
        limit = published.replace(year=published.year + STALE_YEARS)
    except ValueError:  # 29 February
        limit = published.replace(year=published.year + STALE_YEARS, day=28)
    return fetched_on > limit


def _pdf_text(raw: bytes) -> Extracted:
    try:
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            if doc.needs_pass:
                raise SnapshotError("snapshot_unreadable", "the PDF is encrypted")
            pages = []
            for page in doc:
                lines = (re.sub(r"[ \t\r\v]+", " ", fold_typography(line)).strip()
                         for line in page.get_text("text").split("\n"))
                pages.append("\n".join(line for line in lines if line))
    except SnapshotError:
        raise
    except Exception as exc:  # pymupdf raises its own family for a broken file
        raise SnapshotError("snapshot_unreadable", f"the PDF cannot be read ({exc})") from exc
    return Extracted("pdf", "\f".join(pages) + "\n", len(pages))


def extract(raw: bytes) -> Extracted:
    """The text of what was fetched, and refuse what has none worth quoting."""
    try:
        found = _pdf_text(raw) if raw.lstrip()[:5] == b"%PDF-" else Extracted("html", html_to_text(raw), None)
    except DocumentTooLarge as exc:
        raise SnapshotError("snapshot_not_storable", f"the document is too large to store ({exc})") from exc
    if len(found.text.replace("\f", "").strip()) < MIN_TEXT:
        raise SnapshotError(
            "snapshot_not_storable",
            f"only {len(found.text.strip())} characters of text: a paywall, a page built by scripts or "
            "a scan. It cannot be quoted; link it as context instead")
    return found


def _write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def store(folder: Path, url: str, raw: bytes, found: Extracted, *, tier: str, published: date | None,
          fetched_on: date) -> dict[str, Any]:
    """Write ``<folder>/<id>/raw.<ext>`` and ``text.txt``; the entry to register in the run."""
    ident = snapshot_id(raw)
    where = folder / ident
    _write_bytes(where / f"raw.{'pdf' if found.kind == 'pdf' else 'html'}", raw)
    text = found.text.encode("utf-8")
    _write_bytes(where / "text.txt", text)
    return {"id": ident, "url": url, "tier": tier,
            "published": published.isoformat() if published else None,
            "fetched_on": fetched_on.isoformat(), "kind": found.kind, "pages": found.pages,
            "text_path": str(where / "text.txt"), "text_sha256": hashlib.sha256(text).hexdigest(),
            "text_chars": len(found.text), "stale": is_stale(published, fetched_on)}


def register(run: dict[str, Any], entry: dict[str, Any]) -> dict[str, Any]:
    """The run with ``entry`` in its snapshots: replacing the one with its id, never duplicating."""
    kept = [s for s in run["snapshots"] if s["id"] != entry["id"]]
    return {**run, "snapshots": sorted([*kept, entry], key=lambda s: s["id"])}
```

En `src/valor/config.py`, sustituye:

```python
        return self.data_dir / "documents"
```

por:

```python
        return self.data_dir / "documents"

    @property
    def snapshots_dir(self) -> Path:
        return self.data_dir / "snapshots"
```

En `pyproject.toml`, sustituye:

```toml
requires-python = ">=3.11"
dependencies = ["httpx>=0.27", "lxml>=6"]

[project.optional-dependencies]
dev = ["pytest>=8", "ruff>=0.6", "pypdf>=4", "reportlab>=4", "pillow>=10.1"]
spikes = ["weasyprint>=62", "pymupdf>=1.24"]
```

por:

```toml
requires-python = ">=3.11"
dependencies = ["httpx>=0.27", "lxml>=6", "pymupdf>=1.24"]

[project.optional-dependencies]
dev = ["pytest>=8", "ruff>=0.6", "pypdf>=4", "reportlab>=4", "pillow>=10.1"]
spikes = ["weasyprint>=62"]
```

En `src/valor/cli.py`, sustituye:

```python
from valor.config import Config, ConfigError, load_config, require_user_agent
from valor.http import CachedFetcher, FetchError
from valor.latest import latest
```

por:

```python
from valor.config import Config, ConfigError, load_config, require_user_agent
from valor.http import CachedFetcher, FetchError, SourceRefused
from valor.latest import latest
```

En `src/valor/cli.py`, sustituye:

```python
from valor.sec.client import CompanyMatch, SecClient, UnsupportedQuery, is_financial_sic
from valor.store import AmbiguousCompany, Company, QuoteRow, Store, StoreError
```

por:

```python
from valor.sec.client import CompanyMatch, SecClient, UnsupportedQuery, is_financial_sic
from valor.snapshots import (
    TIERS,
    WEB_USER_AGENT,
    SnapshotError,
    check_url,
    extract,
    parse_published,
    register,
    store,
)
from valor.store import AmbiguousCompany, Company, QuoteRow, Store, StoreError
```

En `src/valor/cli.py`, sustituye:

```python

def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

por:

```python

def cmd_snapshot(config: Config, args: argparse.Namespace) -> None:
    """Fetch a web page or document, keep it, and register it in the run file so a note can quote
    it with ``[cita: <id>, ...]``. The run file is read first: nothing is fetched or stored for a
    run that is not one."""
    if args.tier not in TIERS:
        raise CliError("usage", f"--tier must be one of {', '.join(TIERS)}, not {args.tier!r}")
    run_path = Path(args.run)
    run = load_run(run_path)
    try:
        published = parse_published(args.published)
        url = check_url(args.url)
        fetcher = CachedFetcher(config.cache_dir, user_agent=WEB_USER_AGENT, offline=config.offline)
        try:
            got = fetcher.get(url, max_age_days=0)
        except SourceRefused as exc:
            raise SnapshotError(
                "snapshot_refused", f"{url}: the site refused the request (HTTP 403 or 429); it cannot "
                "be stored, so it cannot be quoted: link it as context") from exc
        entry = store(config.snapshots_dir, url, got.body, extract(got.body), tier=args.tier,
                      published=published, fetched_on=got.fetched_on)
    except SnapshotError as exc:
        raise CliError(exc.code, str(exc)) from exc
    write_json(run_path, register(run, entry))
    _emit({**entry, "run": str(run_path)})


def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

En `src/valor/cli.py`, sustituye:

```python
    s.set_defaults(func=cmd_render_note, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

por:

```python
    s.set_defaults(func=cmd_render_note, on_files=True)
    s = sub.add_parser("snapshot", help="store a web page or document so a note can quote it")
    s.add_argument("url", help="the page or document to fetch and store")
    s.add_argument("--run", required=True, help="the run file written by `report-tables --run`")
    s.add_argument("--tier", required=True, help="source tier: A official, B company, C independent, "
                                                  "D voices of customers and employees")
    s.add_argument("--published", help="publication date, YYYY-MM-DD, when the page states it")
    s.set_defaults(func=cmd_snapshot, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

```bash
.venv/bin/pip install -q -e ".[dev]"
```

Esperado: termina sin errores (si `pymupdf` ya estaba instalado, no cambia nada).

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_snapshots.py tests/test_snapshot_cli.py tests/test_config.py
.venv/bin/ruff check -q .
```

Esperado: 32 pruebas nuevas pasan, las de configuración siguen pasando y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "hashlib.sha256(raw).hexdigest()[:12]"
new = "hashlib.sha256(raw).hexdigest()[:11]"
tests = ["tests/test_snapshots.py", "tests/test_snapshot_cli.py"]
note = "the id is one digit short"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "if len(found.text.replace(\"\\f\", \"\").strip()) < MIN_TEXT:"
new = "if False:"
tests = ["tests/test_snapshots.py", "tests/test_snapshot_cli.py"]
note = "a page with no text is stored"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "\"\\f\".join(pages)"
new = "\"\\n\".join(pages)"
tests = ["tests/test_snapshots.py"]
note = "the pages of a PDF are not told apart"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "return fetched_on > limit"
new = "return fetched_on >= limit"
tests = ["tests/test_snapshots.py"]
note = "a source of exactly three years is flagged"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "limit = published.replace(year=published.year + STALE_YEARS, day=28)"
new = "limit = published.replace(year=published.year + STALE_YEARS, day=29)"
tests = ["tests/test_snapshots.py"]
note = "a leap day crashes three years later"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "kept = [s for s in run[\"snapshots\"] if s[\"id\"] != entry[\"id\"]]"
new = "kept = list(run[\"snapshots\"])"
tests = ["tests/test_snapshots.py", "tests/test_snapshot_cli.py"]
note = "the same snapshot is registered twice"

[[mutation]]
task = "p3-12"
file = "src/valor/snapshots.py"
old = "if parts.scheme not in (\"http\", \"https\") or not parts.netloc:"
new = "if not parts.netloc and False:"
tests = ["tests/test_snapshots.py"]
note = "any scheme is fetched"

[[mutation]]
task = "p3-12"
file = "src/valor/cli.py"
old = "    run = load_run(run_path)\n    try:\n        published = parse_published(args.published)"
new = "    run = {\"snapshots\": []}\n    try:\n        published = parse_published(args.published)"
tests = ["tests/test_snapshot_cli.py"]
note = "a file that is not a run is fetched for and overwritten"

[[mutation]]
task = "p3-12"
file = "src/valor/cli.py"
old = "if args.tier not in TIERS:"
new = "if False:"
tests = ["tests/test_snapshot_cli.py"]
note = "any tier is accepted"

[[mutation]]
task = "p3-12"
file = "src/valor/cli.py"
old = "except SourceRefused as exc:"
new = "except KeyError as exc:"
tests = ["tests/test_snapshot_cli.py"]
note = "a refusing site is reported as a plain fetch error"

[[mutation]]
task = "p3-12"
file = "src/valor/cli.py"
old = "user_agent=WEB_USER_AGENT"
new = "user_agent=config.sec_user_agent"
tests = ["tests/test_snapshot_cli.py"]
note = "the SEC contact address goes to any website"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-12
```

Esperado: once líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Tres salen `KILLED (error: …)`: el mutante rompe el camino y la prueba lo ve como excepción (`ValueError` al partir un texto sin saltos de página y al calcular el límite de un 29 de febrero, `KeyError` al saltarse la validación del tier).

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/snapshots.py src/valor/config.py src/valor/cli.py pyproject.toml tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(snapshots): valor snapshot stores a web source so a note can quote it"
```

Esperado: ningún `failed` y `ruff` sin salida.

