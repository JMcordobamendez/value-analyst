### Task 2: Los registros de `httpx` no pueden contar la clave ni el contacto

Carry-over 7. `httpx` escribe, a nivel `INFO`, una línea `HTTP Request: GET <url completa> "HTTP/1.1 200 OK"`, y la URL de Alpha Vantage lleva `apikey=...` en la consulta (`quote.py:313`). Hoy no se imprime porque nadie configura `logging`, pero la skill del Plan 4 y cualquier `logging.basicConfig(level=INFO)` lo cambiarían sin que nadie lo note. `httpcore` a nivel `DEBUG` cuenta host y puerto, no cabeceras ni consulta; basta con fijarlo en `WARNING`.

Decisiones fuera de la spec:

1. **Dos defensas, no una:** el nivel de `httpx` y `httpcore` se fija en `WARNING` al importar `valor.http` y otra vez en cada petición (alguien puede bajarlo entre medias), y además el logger `httpx` lleva un filtro que tapa `apikey=`, `token=` y cualquier correo en lo que escriba aunque alguien suba el nivel. El filtro es el cinturón; el nivel, los tirantes.
2. **`quote.http_get` también restablece el nivel.** Es la petición que lleva la clave y la hace `httpx.get` directamente, sin pasar por `valor.http`: un script que solo importe `valor.quote` con `logging.basicConfig(level=INFO)` imprimiría `apikey=...` sin que nadie hubiera instalado el filtro. Por el CLI no ocurre (`cli` importa `valor.http`); la defensa es para quien use el motor como biblioteca.
3. **El filtro cubre solo el logger `httpx`**, que es el único que escribe la URL. Un filtro en `httpcore` no alcanzaría a sus hijos (`httpcore.http11`), y no hace falta porque nunca escribe consultas.

**Files:**
- Modify: `src/valor/http.py`, `src/valor/quote.py`, `tests/test_http.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `valor.redact.redact(text, secrets, tokens=())`.
- Produces: `silence_http_logging() -> None` en `valor.http` (idempotente); `RedactingFilter(logging.Filter)`. Ninguna tarea posterior lo llama; es una defensa de fondo.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_http.py`, sustituye:

```python
from datetime import date, timedelta

import pytest

from valor.http import CachedFetcher, FetchError, OfflineMiss, SourceRefused, seed_cache
```

por:

```python
import logging
from datetime import date, timedelta

import httpx
import pytest

from valor import http as valor_http
from valor.http import CachedFetcher, FetchError, OfflineMiss, SourceRefused, seed_cache
from valor.quote import http_get
```

En `tests/test_http.py`, añade al final:

```python
def _mock_client():
    return httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"x")))


def test_importing_the_fetcher_keeps_the_http_libraries_quiet():
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.DEBUG)  # what a verbose configuration does
    valor_http.silence_http_logging()
    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING


def test_a_real_request_resets_the_level_somebody_lowered(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *a, **k: httpx.Response(200, content=b"x"))
    logging.getLogger("httpx").setLevel(logging.DEBUG)
    valor_http._httpx_transport("https://example.test/q", {})
    assert logging.getLogger("httpx").level == logging.WARNING


def test_the_quote_request_resets_the_level_too(monkeypatch):
    """``fetch_quote`` can be used without the CLI, hence without anyone having imported the fetcher
    first: the request that carries the key keeps the libraries quiet on its own."""
    seen = []

    def get(url, **kwargs):
        seen.append(logging.getLogger("httpx").level)
        return httpx.Response(200, content=b"x")

    monkeypatch.setattr(httpx, "get", get)
    logging.getLogger("httpx").setLevel(logging.DEBUG)
    assert http_get("https://example.test/query?apikey=SECRET123") == b"x"
    assert seen == [logging.WARNING]


def test_httpx_log_lines_never_carry_the_api_key_even_if_the_level_is_raised(caplog):
    valor_http.silence_http_logging()
    with caplog.at_level(logging.INFO, logger="httpx"):  # raises the level: the filter is the barrier
        _mock_client().get("https://example.test/q?function=X&apikey=SECRET123&symbol=KO")
    assert "HTTP Request: GET https://example.test/q" in caplog.text  # it did log the request
    assert "SECRET123" not in caplog.text
    assert "apikey=<redacted>&symbol=KO" in caplog.text  # the rest of the line stays readable


def test_httpx_log_lines_never_carry_an_email(caplog):
    valor_http.silence_http_logging()
    with caplog.at_level(logging.INFO, logger="httpx"):
        _mock_client().get("https://example.test/q?contact=jane@example.com")
    assert "HTTP Request: GET https://example.test/q" in caplog.text  # it did log the request
    assert "jane@example.com" not in caplog.text


def test_silencing_twice_does_not_stack_filters():
    valor_http.silence_http_logging()
    valor_http.silence_http_logging()
    mine = [f for f in logging.getLogger("httpx").filters
            if isinstance(f, valor_http.RedactingFilter)]
    assert len(mine) == 1
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_http.py -k "quiet or lowered or log_lines or silencing"
```

Esperado: `5 failed`: cuatro con `AttributeError: module 'valor.http' has no attribute 'silence_http_logging'` y una con `assert 10 == 30` (tras la petición de cotización el nivel del registro de `httpx` sigue en `DEBUG`).

- [ ] **Step 3: Implementar**

En `src/valor/http.py`, sustituye:

```python
import hashlib
import json
import os
import time
```

por:

```python
import hashlib
import json
import logging
import os
import re
import time
```

En `src/valor/http.py`, sustituye:

```python
def _httpx_transport(url: str, headers: dict[str, str]) -> tuple[int, bytes]:
    try:
```

por:

```python
_QUERY_SECRET = re.compile(r"(?i)\b(apikey|api_key|access_token|token)=[^&\s\"']+")


class RedactingFilter(logging.Filter):
    """httpx logs the full URL of every request at INFO, and the Alpha Vantage URL carries the key in
    its query. Whatever the level somebody sets, the line that leaves has no key and no e-mail."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(_QUERY_SECRET.sub(r"\1=<redacted>", record.getMessage()), [])
        record.args = ()
        return True


def silence_http_logging() -> None:
    """Keep httpx and httpcore at WARNING and put the redacting filter on httpx (once)."""
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
    log = logging.getLogger("httpx")
    if not any(isinstance(f, RedactingFilter) for f in log.filters):
        log.addFilter(RedactingFilter())


silence_http_logging()


def _httpx_transport(url: str, headers: dict[str, str]) -> tuple[int, bytes]:
    silence_http_logging()  # somebody may have lowered the level since the import
    try:
```

En `src/valor/quote.py`, sustituye:

```python
import httpx

TOLERANCE = Decimal("0.01")
```

por:

```python
import httpx

from valor.http import silence_http_logging

TOLERANCE = Decimal("0.01")
```

En `src/valor/quote.py`, sustituye:

```python
    try:
        r = httpx.get(url, timeout=30.0)
```

por:

```python
    silence_http_logging()  # the URL holds the key: whoever lowered the log level cannot print it
    try:
        r = httpx.get(url, timeout=30.0)
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_http.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = 'record.msg = redact(_QUERY_SECRET.sub(r"\1=<redacted>", record.getMessage()), [])'
new = 'record.msg = redact(record.getMessage(), [])'
tests = ["tests/test_http.py"]
note = "the filter leaves the api key in the line"

[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = "    silence_http_logging()  # somebody may have lowered the level since the import\n"
new = ""
tests = ["tests/test_http.py"]
note = "a real request does not reset the level"

[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = "        logging.getLogger(name).setLevel(logging.WARNING)"
new = "        logging.getLogger(name).setLevel(logging.INFO)"
tests = ["tests/test_http.py"]
note = "the libraries are left at INFO"

[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = "    if not any(isinstance(f, RedactingFilter) for f in log.filters):\n        log.addFilter(RedactingFilter())"
new = "    log.addFilter(RedactingFilter())"
tests = ["tests/test_http.py"]
note = "a filter is added on every call"

[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = "        record.args = ()\n"
new = ""
tests = ["tests/test_http.py"]
note = "the original arguments are formatted again over the redacted message"

[[mutation]]
task = "p3-2"
file = "src/valor/quote.py"
old = "    silence_http_logging()  # the URL holds the key: whoever lowered the log level cannot print it\n"
new = ""
tests = ["tests/test_http.py"]
note = "the quote request does not reset the level somebody lowered"

[[mutation]]
task = "p3-2"
file = "src/valor/http.py"
old = "record.msg = redact(_QUERY_SECRET.sub(r\"\\1=<redacted>\", record.getMessage()), [])"
new = "record.msg = _QUERY_SECRET.sub(r\"\\1=<redacted>\", record.getMessage())"
tests = ["tests/test_http.py"]
note = "the filter leaves a contact e-mail in the line"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-2
```

Esperado: siete líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Una sale `KILLED (error: TypeError)`: la de los argumentos originales; sin `record.args = ()`, `logging` vuelve a dar formato al mensaje ya redactado con los argumentos de antes, y formatear un texto sin marcadores con ellos lanza `TypeError` en la prueba, no una aserción.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/http.py tests/test_http.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "fix(http): the httpx logs can never carry the API key or a contact"
```

Esperado: todo en verde.

