# value-analyst — Plan 1: cimientos del motor, spikes y vía SEC

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dejar construido y probado el núcleo determinista de `valor` para empresas que presentan a la SEC bajo US GAAP (buscar, descargar, normalizar al plan de cuentas común, comprobar identidades contables, guardar con procedencia y mostrar los datos con `valor accounts`/`gaps`/`override`), y cerrar por escrito, con una decisión registrada cada uno, los cuatro puntos abiertos de la spec que bloquean los planes siguientes.

**Architecture:** Un paquete Python `valor` (`src/valor/`) con módulos pequeños y una sola responsabilidad: tipos (`model`), almacén SQLite (`store`), descarga con caché en disco (`http`), plan de cuentas y mapeo en TOML versionado (`chart`, `data/`), acceso a la SEC (`sec/`), selección y normalización (`periods`, `select`, `splits`, `normalise`), comprobaciones (`integrity`), documentos (`documents`, `sec/instance`) y la orden de línea de comandos (`cli`, `pipeline`). Todo es determinista: ningún LLM participa, ningún hueco se rellena con una estimación y las pruebas corren siempre contra datos congelados (caché pre-rellenada y modo `offline`), nunca contra la red.

**Tech Stack:** Python >= 3.11 (el entorno tiene 3.14.4), `httpx`, `lxml`, SQLite de la biblioteca estándar, `pytest`, `ruff`. Solo para los spikes: `pillow`, `reportlab`, `pypdf`, `weasyprint`, `pymupdf`. Sin `uv` ni `pdftotext` instalados en esta máquina (ver «Prerrequisitos»).

**Spec:** `docs/superpowers/specs/2026-10-21-value-analyst-design.md` (commit `58825ee`).

## Prerrequisitos (los pone una persona, no el plan)

1. **User-Agent de la SEC.** La SEC rechaza las peticiones sin identificación (probado el 2026-10-21: devolvió «Undeclared Automated Tool»). Josemi define `VALOR_SEC_USER_AGENT="Nombre Apellido correo@dominio"` en su entorno (o `sec_user_agent` en `~/.config/valor/config.toml`). Nunca va en el repositorio. Sin él, las Tasks 1–17 se pueden ejecutar enteras (usan datos sintéticos y modo `offline`); solo la Task 18 (captura de los datos reales) lo necesita.
2. **`poppler-utils`** (`sudo apt install poppler-utils`, solo Josemi: no hay `sudo` para el agente). No hace falta en este plan, pero el Plan 4 (importación de PDF) usa `pdftotext -layout`, y la herramienta de lectura de PDF por páginas necesita `pdftoppm`. Se pide ya para que no bloquee más adelante.
3. **Claves gratuitas de cotizaciones** solo si el spike de la Task 2 lo decide así (ver su registro de decisión). El plan se detiene en ese punto y se lo dice a Josemi.

## Global Constraints

Todas las tareas las cumplen implícitamente; los valores salen de la spec.

- Repositorio: Python, ficheros en inglés, comandos y mensajes de commit en inglés. Cada commit con `git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit` (dirección noreply de GitHub, nunca el Gmail) más los trailers que dé el encargo. Nunca `git push`, nunca abrir PR.
- Procedencia en cada valor: `source`, `document` (número de accesión), `concept`, periodo y `fiscal_year`. `fiscal_year` es la etiqueta del propio emisor, tomada del informe anual cuyo periodo es ese; **nunca** el `fy` del hecho (en los datos de la SEC `fy` describe el informe, no el hecho).
- Estados: `official`, `official_inconsistent`, `pdf_checked`, `pdf_checked_partial`, `pdf_single`, `conflict`, `unverified`, `missing`, `not_meaningful`. Marcas: `estimate`, `judgement`, `restated`, `basis_break`. Los estados `missing`, `unverified`, `conflict` y `not_meaningful` llevan `value = None` y un `reason`. **No existe ningún camino de código que rellene un hueco con una estimación.**
- Importes siempre `Decimal` (el JSON se lee con `parse_float=Decimal`), nunca `float`. Las cifras XBRL se guardan en valor absoluto (escala 1).
- Un fallo de red o de fuente se dice con claridad; **sin respaldo silencioso a otra fuente**. Un documento que no se puede bajar queda anotado como `source_unavailable:<detalle>` en la exploración de extensiones.
- Una `override` se guarda `pending`; solo `valor override approve <id>` la activa. Mientras está pendiente, las cifras que dependen de ella salen `missing` con `reason = override_pending`.
- Interfaz de línea de comandos: JSON por stdout, tabla legible con `--table`; los errores también salen en JSON con código de salida (0 correcto, 1 error, 2 empresa ambigua, 3 fuera de alcance). Nombres de las órdenes tal como en la spec: `find`, `fetch`, `accounts`, `gaps`, `override`, `override approve`; `status` es la orden de lectura que la spec pide para el servidor MCP.
- SEC: User-Agent descriptivo con contacto, tomado de la configuración local; como máximo 10 peticiones por segundo (`min_interval = 0.11`). Los datos locales (caché, base de datos, documentos) viven fuera del repositorio.
- Las pruebas **nunca** tocan la red. Los datos congelados son una caché de disco pre-rellenada leída en modo `offline`.
- Alcance de este plan: solo empresas SEC con `us-gaap`; las financieras (SIC 6000–6799) y los emisores SEC que reportan en IFRS se rechazan con `out_of_scope` y el motivo.

## Decisiones que toma este plan (no están en la spec)

1. **El plan de cuentas tiene 80 líneas**, no «unas 60»: separar las líneas que la spec agrupa (dividendos, recompras, deuda emitida/amortizada, amortizaciones por tipo) evita derivar nada. La lista final está en `src/valor/data/chart.toml`.
2. **Solo se mapea `us-gaap`.** Un emisor SEC que reporta en `ifrs-full` (p. ej. un 20-F) se rechaza como `out_of_scope` hasta el Plan 3.
3. **Sin sumas de componentes ni derivaciones.** Si el emisor no etiqueta una línea con un concepto candidato, la línea sale `missing` con `reason = not_tagged`. Las reglas de suma (deuda = corto + largo, etc.) llegan con el Plan 3, donde el mapeo IFRS las necesita igualmente.
4. **Tolerancia de redondeo de las identidades.** Cada cifra se supone redondeada a su unidad más gruesa visible (tope 1e6, mínimo 3 cifras significativas para suponer redondeo) y la tolerancia es la suma de las medias unidades de los términos. El tope y el mínimo evitan que 1.000.000 se tome por «redondeado al millón».
5. **«Empresa financiera» = SIC 6000–6799**, incluidos los 65xx (inmobiliarias) hasta que el Plan 3 decida.
6. **Una identidad que falla marca como `official_inconsistent` todas las cifras `official` de ese estado financiero y ese año**, con `detail.failed_identities`. No intenta adivinar cuál de las cifras es la mala.
7. **Variantes de identidad para emisores sin minoritarios** (`skip_if_untagged` / `only_if_untagged`): si no etiquetan `total_equity` ni `minorities_bs`, el balance se comprueba con `equity_attrib`. Sin esto, un balance descuadrado pasaba sin ser comprobado.
8. **`override approve` exige un terminal interactivo** (escribir el número de la override) o `--non-interactive`, que queda registrado en `approved_via` y se mostrará en la Ficha. Técnicamente no se puede impedir que la skill lo ejecute con la bandera; el control real es el rastro de auditoría. **Riesgo sin comprobar:** la spec dice que Josemi lo ejecuta con `!` en Claude Code; si ese modo no da un terminal interactivo, la comprobación de terminal rechazará también a Josemi y tendrá que pasar él mismo `--non-interactive`. Se prueba en la primera aprobación real, antes de fiarse.
9. **Inline XBRL solo para la exploración de extensiones.** Los informes sin inline XBRL (antes de 2019–2021) quedan anotados como `no_inline_xbrl`; el rastreo de la instancia XBRL anterior a iXBRL se deja al Plan 3.
10. **Solo se usan informes anuales** (`10-K`, `10-K405`, `10-KT`, `20-F`, `40-F`; las enmiendas `/A` cuentan para elegir valores pero no para etiquetar años). Los periodos de transición de `10-KT` no duran 12 meses y por tanto no entran como año (350–380 días); el Plan 2 los marcará en las medias.
11. **Reexpresión.** Gana el informe más reciente; dos valores distintos para el mismo periodo = `restated` conservando el original; tres o más = `conflict`; dos conceptos candidatos con valores distintos = `conflict`.
12. **Splits detectados por el motor**, no por una lista externa: un salto de recuento de acciones con ratio redondo entre dos informes consecutivos delimita el evento (fecha del informe anterior, fecha del posterior). Las cifras por acción se ajustan por el factor de base o salen `missing` con `reason = split_adjustment_unknown` si caen dentro del intervalo. Una diferencia explicada por el split no se marca `restated` (queda en `detail.split_restated`).
13. **Fallo total de la fuente.** Si `companyfacts` no se puede bajar, `fetch` falla con error y no guarda nada; la spec habla de años `missing` con `source_unavailable`, que aquí solo se aplica a los documentos. Es una interpretación: un año a medias por un fallo de red sería peor que ningún dato.
14. **Aún no hay registro de cambios de base contable** (`basis_break`: IFRS 16, ASC 842, IFRS 15…). La marca existe en el modelo, pero nada la activa en este plan; la spec pide registrar esos eventos por empresa y año y marcar las medias que los cruzan, y queda para el Plan 2 (métricas) y el Plan 3 (IFRS).
15. **Los datos reales de las pruebas doradas no los pudo capturar el planificador** (la SEC rechazó su petición y no se falsea una identidad). La Task 18 trae la herramienta de captura y las tablas esperadas, escritas de memoria a partir de los 10-K: el ejecutor **debe verificarlas contra el propio informe** antes de fiarse de ellas.

## Review Focus

Cinco entradas que la spec implica, que ninguna tarea de «camino feliz» ejercita y que es más probable que le estallen a Josemi; cada una tiene su prueba en la tarea que posee el código (entre paréntesis).

1. **Ticker de doble clase** (GOOG/GOOGL, BRK.A/BRK.B): deben resolver a una sola empresa, no a «ambigua» (Task 10).
2. **Empresa con pérdidas y patrimonio negativo** (recompras, pérdidas acumuladas): un patrimonio negativo legítimo no puede salir `official_inconsistent` (Task 15).
3. **Registrante sin informe anual todavía** (salida a bolsa reciente, solo 10-Q): error claro `no_annual_reports`, sin guardar nada ni producir una tabla vacía (Task 17).
4. **Entrada de caché truncada, o la SEC rechaza con 403/429** por un User-Agent malo: error claro que nombra `VALOR_SEC_USER_AGENT`, nunca un traceback ni una respuesta de error guardada en caché (Task 8).
5. **Repetir `fetch`**: reemplaza las cifras en vez de duplicarlas y una override aprobada sobrevive (Task 17).

## Hoja de ruta: siete planes

La spec cubre siete subsistemas independientes; en un solo documento el plan sería inmanejable (la sola pieza SEC ya ocupa este). Se propone dividirla así, cada plan con software probado por sí solo; **solo este Plan 1 está escrito**, los demás se escriben cuando el anterior esté fusionado y sus decisiones registradas.

| Plan | Contenido | Puntos abiertos de la spec que cierra |
|---|---|---|
| 1 (este) | Cimientos, cuatro spikes, vía SEC (`find`, `fetch`, `accounts`, `gaps`, `override`, `status`) | fuentes de cotización, forma de filings.xbrl.org, independencia de la lectura de PDF, WeasyPrint |
| 2 | Métricas, cotización y divisas (BCE), Graham, `compare`, `report-tables` | lista final de líneas y tabla de comprobaciones por línea |
| 3 | ESEF/UKSEF, mapeo IFRS, GLEIF/ISIN, precedencia entre fuentes, rastreo de instancias anteriores a iXBRL, regla de etiqueta de año fiscal ESEF, detección de financieras no SEC, reglas de suma de deuda | fuente del código sectorial para empresas no SEC; líneas «solo en notas» en ESEF; primer año ESEF de cada empresa |
| 4 | Importación de PDF (`pdf-import`, comprobaciones 0–4, cuarentena) | dónde está el archivo de PDF de cada empresa de prueba y si tiene capa de texto |
| 5 | `render-note`, `check-note`, almacén de instantáneas web, servidor MCP de solo lectura | – |
| 6 | Informe PDF (`render-pdf`, `check-pdf`) | – |
| 7 | Skill, investigación cualitativa, interrogatorio, y la ejecución real de punta a punta (una empresa de EE. UU. y una de la UE) revisada con `expert-witness` | – |

---

## File Structure

Todo el código vive en `src/valor/`; cada fichero tiene una responsabilidad.

| Fichero | Responsabilidad |
|---|---|
| `model.py`, `numbers.py` | `Source`, `Status`, `Flag`, `Fact` (con las reglas de los estados nulos); tolerancia de redondeo |
| `store.py` | SQLite: empresa, hecho, hueco, documento, override |
| `config.py`, `http.py` | configuración local; descarga con caché en disco, fecha de captura, límite de ritmo, modo `offline` |
| `chart.py`, `data/chart.toml`, `data/mapping_us_gaap.toml` | plan de cuentas y mapeo de conceptos, versionados |
| `sec/client.py`, `sec/facts.py`, `sec/instance.py` | índice de tickers, `submissions`, `companyfacts`, lectura de inline XBRL |
| `periods.py`, `select.py`, `splits.py` | años fiscales del emisor; elección de valores y reexpresiones; splits |
| `overrides.py` | overrides pendientes/activas y su aprobación |
| `normalise.py`, `integrity.py` | de hechos crudos a `Fact`; identidades contables |
| `documents.py`, `marks.py`, `pipeline.py`, `cli.py` | documentos con texto normalizado; marcas ✓ ✓! J E; la orquestación; la CLI |
| `fixtures.py`, `tools/capture_golden.py` | recorte y captura de los datos congelados reales |
| `spikes/`, `docs/decisions/` | los cuatro spikes y su decisión escrita |

---
### Task 1: Esqueleto del proyecto

Todo lo demás cuelga de esto. Se hace primero y solo con lo imprescindible: los spikes necesitan poder ejecutar `pytest` y `ruff`.

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `src/valor/__init__.py`, `src/valor/data/__init__.py`, `src/valor/sec/__init__.py`, `docs/decisions/README.md`
- Test: `tests/test_scaffold.py`

**Interfaces:**
- Consumes: nada.
- Produces: el paquete `valor` instalable (`pip install -e '.[dev,spikes]'`), la configuración de `pytest` (`pythonpath = ["src", "spikes"]`) y de `ruff` (línea de 110), y la carpeta `docs/decisions/`.

- [ ] **Step 1: Crear el entorno y el esqueleto**

```bash
cd ~/Software/Repos/value-analyst
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
mkdir -p src/valor/data src/valor/sec tests docs/decisions spikes tools
touch src/valor/data/__init__.py src/valor/sec/__init__.py
```

Fichero `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "value-analyst"
version = "0.1.0"
description = "Deterministic engine for value-investing analysis of listed companies"
requires-python = ">=3.11"
dependencies = ["httpx>=0.27", "lxml>=5"]

[project.optional-dependencies]
dev = ["pytest>=8", "ruff>=0.6", "pypdf>=4", "reportlab>=4", "pillow>=10.1"]
spikes = ["weasyprint>=62", "pymupdf>=1.24"]

[project.scripts]
valor = "valor.cli:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.setuptools.package-data]
valor = ["data/*.toml"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-ra"
pythonpath = ["src", "spikes"]

[tool.ruff]
line-length = 110
src = ["src"]

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]

[tool.ruff.lint.isort]
known-first-party = ["valor"]
known-local-folder = ["factories"]
```

Fichero `.gitignore`:

```
.venv/
__pycache__/
*.egg-info/
.pytest_cache/
.ruff_cache/
# local data (cache, database, stored filings) lives outside the repo; never commit it
/data/
/spikes/out/
```

Fichero `src/valor/__init__.py`:

```python
"""value-analyst engine."""

__version__ = "0.1.0"
```

Fichero `docs/decisions/README.md`:

```markdown
# Decision records

One file per decision, numbered. Each one states the question, the evidence (with the command
that produced it and the date), the decision, and what it changes in later plans. A decision is
only final when its file is committed.
```

- [ ] **Step 2: Escribir la prueba que falla**

Fichero `tests/test_scaffold.py`:

```python
import valor


def test_the_package_imports_and_has_a_version():
    assert valor.__version__ == "0.1.0"
```

- [ ] **Step 3: Instalar y comprobar que la prueba pasa**

```bash
.venv/bin/pip install -e '.[dev,spikes]'
.venv/bin/python -m pytest tests/test_scaffold.py -v
.venv/bin/ruff check .
```

Esperado: `1 passed` y `All checks passed!`. (Si la instalación de `weasyprint` o `pymupdf` falla por falta de bibliotecas del sistema, repetir con `'.[dev]'` y dejar los extras para la Task 5.)

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml .gitignore src tests docs/decisions/README.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "chore: project skeleton"
```

### Task 2: Spike 1: fuentes de cotización gratuitas

La cotización es el único dato que no sale de un documento oficial, así que la spec exige dos fuentes que coincidan. Aquí se averigua con datos reales cuáles son esas dos fuentes por mercado y bajo qué condiciones de uso, antes de construir nada sobre ellas. Las pruebas usan cargas congeladas con la forma observada el 2026-10-21; la sonda en vivo es el experimento, no la prueba.

**Files:**
- Create: `spikes/quotes_probe.py`, `docs/decisions/0001-quote-sources.md`
- Test: `tests/test_quotes_probe.py`

**Interfaces:**
- Consumes: nada del motor (es independiente).
- Produces: `parse_yahoo`, `parse_nasdaq`, `parse_alphavantage`, `parse_twelvedata` (bytes -> `Quote(source, price: Decimal, currency, as_of)`), `to_major`, `agree(a, b, tolerance=0.01)` y `decide(quotes)`; y la decisión `0001` con las fuentes elegidas por mercado.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_quotes_probe.py`:

```python
import json
from decimal import Decimal

import pytest
from quotes_probe import (
    Quote,
    agree,
    decide,
    parse_alphavantage,
    parse_nasdaq,
    parse_twelvedata,
    parse_yahoo,
    to_major,
)

YAHOO = json.dumps({"chart": {"result": [{"meta": {
    "currency": "GBp", "symbol": "ULVR.L", "regularMarketTime": 1792570431,
    "regularMarketPrice": 4853.0, "exchangeName": "LSE"}}]}}).encode()
NASDAQ = json.dumps({"data": {"symbol": "AAPL", "marketStatus": "Market Open", "primaryData": {
    "lastSalePrice": "$1,337.42", "lastTradeTimestamp": "Oct 21, 2026 11:28 AM ET",
    "currency": None}, "secondaryData": None}}).encode()
NASDAQ_PREMARKET = json.dumps({"data": {"symbol": "AAPL", "marketStatus": "Pre-Market",
    "primaryData": {"lastSalePrice": "$337.42", "lastTradeTimestamp": "Oct 21, 2026 4:28 AM ET",
                    "currency": None},
    "secondaryData": {"lastSalePrice": "$339.50",
                      "lastTradeTimestamp": "Closed at Oct 20, 2026 4:00 PM ET"}}}).encode()
ALPHA = json.dumps({"Global Quote": {"01. symbol": "IBM", "05. price": "241.9200",
                                     "07. latest trading day": "2026-10-20"}}).encode()
TWELVE = json.dumps({"price": "339.73001"}).encode()


def test_parsers_read_the_shapes_seen_on_2026_10_21():
    y = parse_yahoo(YAHOO)
    assert (y.price, y.currency, y.as_of) == (Decimal("4853.0"), "GBp", "2026-10-21T08:13:51+00:00")
    n = parse_nasdaq(NASDAQ)
    assert (n.price, n.currency) == (Decimal("1337.42"), None)
    assert parse_nasdaq(NASDAQ_PREMARKET).price == Decimal("339.50")  # the close, not pre-market
    assert parse_alphavantage(ALPHA).as_of == "2026-10-20"
    t = parse_twelvedata(TWELVE)
    assert (t.price, t.currency, t.as_of) == (Decimal("339.73001"), None, None)


def test_pence_are_brought_to_pounds_before_comparing():
    assert to_major(parse_yahoo(YAHOO)).price == Decimal("48.53")
    pence, pounds = Quote("a", Decimal("4853"), "GBp", None), Quote("b", Decimal("48.6"), "GBP", None)
    assert agree(pence, pounds)


@pytest.mark.parametrize("a,b,ok", [("100", "100.9", True), ("100", "102", False),
                                    ("100", "101", True)])
def test_agreement_is_within_one_percent(a, b, ok):
    assert agree(Quote("x", Decimal(a), "USD", None), Quote("y", Decimal(b), "USD", None)) is ok


def test_different_currencies_never_agree():
    assert not agree(Quote("x", Decimal(100), "USD", None), Quote("y", Decimal(100), "EUR", None))


def test_decide_gives_a_price_only_when_two_sources_agree():
    a, b, c = (Quote("a", Decimal(100), "USD", None), Quote("b", Decimal("100.5"), "USD", None),
               Quote("c", Decimal(120), "USD", None))
    assert decide([a, b])["status"] == "agreed" and decide([a, b])["price"] == "100"
    assert decide([a, c])["status"] == "disagree" and decide([a, c])["price"] is None
    assert decide([a])["status"] == "single_source"
    assert decide([a, c, b])["status"] == "agreed"  # the third rescues the pair
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_quotes_probe.py -q
```

Esperado: error de recolección, `ModuleNotFoundError: No module named 'quotes_probe'`.

- [ ] **Step 3: Escribir la sonda y los analizadores**

Fichero `spikes/quotes_probe.py`:

```python
"""Spike 1: which two free sources can give a checked share price? (docs/decisions/0001)

Run it live, on two different days:

    python spikes/quotes_probe.py            # writes spikes/out/quotes-<date>.json

Keyed sources are probed only when their key is in the environment (VALOR_ALPHAVANTAGE_KEY,
VALOR_TWELVEDATA_KEY); the demo keys these services publish work for a handful of symbols and
prove nothing about real use.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import httpx

TOLERANCE = Decimal("0.01")
BROWSER_UA = "Mozilla/5.0 (X11; Linux x86_64)"
# one liquid name per market the engine will meet; the UK one is quoted in pence
PROBES = {
    "US": [("AAPL", "AAPL"), ("KO", "KO")],
    "ES": [("ITX", "ITX.MC")],
    "DE": [("SAP", "SAP.DE")],
    "NL": [("ASML", "ASML.AS")],
    "FR": [("MC", "MC.PA")],
    "UK": [("ULVR", "ULVR.L")],
}


@dataclass(frozen=True)
class Quote:
    source: str
    price: Decimal
    currency: str | None  # None when the source does not say
    as_of: str | None  # ISO timestamp or date; None when the source does not say


def to_major(q: Quote) -> Quote:
    """Pence to pounds: GBp / GBX / GBx are 1/100 of GBP."""
    if q.currency in ("GBp", "GBX", "GBx"):
        return Quote(q.source, q.price / 100, "GBP", q.as_of)
    return q


def parse_yahoo(body: bytes) -> Quote:
    meta = json.loads(body)["chart"]["result"][0]["meta"]
    as_of = datetime.fromtimestamp(meta["regularMarketTime"], UTC).isoformat()
    return Quote("yahoo", Decimal(str(meta["regularMarketPrice"])), meta.get("currency"), as_of)


def parse_nasdaq(body: bytes) -> Quote:
    """Last regular-session price. Outside market hours ``primaryData`` is the pre/after-hours
    trade, which is not comparable with another source's close, so ``secondaryData`` is used."""
    data = json.loads(body)["data"]
    block = data["primaryData"]
    if data.get("marketStatus") != "Market Open" and (data.get("secondaryData") or {}).get(
            "lastSalePrice"):
        block = data["secondaryData"]
    price = Decimal(block["lastSalePrice"].replace("$", "").replace(",", ""))
    # the API does not state a currency (null): US listings only, so USD is an assumption
    return Quote("nasdaq", price, block.get("currency") or None, block.get("lastTradeTimestamp"))


def parse_alphavantage(body: bytes) -> Quote:
    q = json.loads(body)["Global Quote"]
    return Quote("alphavantage", Decimal(q["05. price"]), None, q["07. latest trading day"])


def parse_twelvedata(body: bytes) -> Quote:
    return Quote("twelvedata", Decimal(json.loads(body)["price"]), None, None)


def agree(a: Quote, b: Quote, tolerance: Decimal = TOLERANCE) -> bool:
    """Same currency after the pence fix, prices within ``tolerance`` of each other."""
    a, b = to_major(a), to_major(b)
    if a.currency and b.currency and a.currency != b.currency:
        return False
    mid = (a.price + b.price) / 2
    return mid > 0 and abs(a.price - b.price) / mid <= tolerance


def decide(quotes: list[Quote]) -> dict[str, object]:
    """The rule the engine will apply: two agreeing sources give a price, anything else gives none."""
    if len(quotes) < 2:
        return {"status": "single_source", "price": None, "sources": [q.source for q in quotes]}
    for i, a in enumerate(quotes):
        for b in quotes[i + 1:]:
            if agree(a, b):
                return {"status": "agreed", "price": str(to_major(a).price),
                        "sources": [a.source, b.source]}
    return {"status": "disagree", "price": None, "sources": [q.source for q in quotes]}


def _get(url: str) -> bytes:
    r = httpx.get(url, headers={"User-Agent": BROWSER_UA}, timeout=30, follow_redirects=True)
    r.raise_for_status()
    return r.content


def collect(ticker: str, yahoo_symbol: str, market: str) -> dict[str, object]:
    sources: dict[str, object] = {}

    def attempt(name, url, parser):
        try:
            q = parser(_get(url))
            sources[name] = {"price": str(q.price), "currency": q.currency, "as_of": q.as_of}
            return q
        except Exception as exc:  # a probe records every failure, it never hides one
            sources[name] = {"error": f"{type(exc).__name__}: {exc}"}
            return None

    quotes = [attempt("yahoo", "https://query1.finance.yahoo.com/v8/finance/chart/"
                      f"{yahoo_symbol}?range=5d&interval=1d", parse_yahoo)]
    if market == "US":
        quotes.append(attempt("nasdaq", f"https://api.nasdaq.com/api/quote/{ticker}/info?assetclass=stocks",
                              parse_nasdaq))
    if key := os.environ.get("VALOR_ALPHAVANTAGE_KEY"):
        quotes.append(attempt("alphavantage", "https://www.alphavantage.co/query?function=GLOBAL_QUOTE"
                              f"&symbol={yahoo_symbol}&apikey={key}", parse_alphavantage))
    if key := os.environ.get("VALOR_TWELVEDATA_KEY"):
        quotes.append(attempt("twelvedata", f"https://api.twelvedata.com/price?symbol={ticker}"
                              f"&apikey={key}", parse_twelvedata))
    usable = [q for q in quotes if q is not None]
    return {"market": market, "ticker": ticker, "sources": sources, "decision": decide(usable)}


def main() -> int:
    out = [collect(t, y, m) for m, rows in PROBES.items() for t, y in rows]
    path = Path("spikes/out") / f"quotes-{date.today().isoformat()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    for row in out:
        print(row["market"], row["ticker"], row["decision"]["status"], list(row["sources"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Ejecutar las pruebas**

```bash
.venv/bin/python -m pytest tests/test_quotes_probe.py -q
.venv/bin/ruff check .
```

Esperado: `7 passed`.

- [ ] **Step 5: Ejecutar la sonda en vivo dos días distintos**

Primero sin claves, después (si Josemi ya tiene claves gratuitas) con `VALOR_ALPHAVANTAGE_KEY` y `VALOR_TWELVEDATA_KEY` en el entorno. **Nunca imprimir ni pegar una clave** (para comprobar que está puesta, `test -n "$VALOR_ALPHAVANTAGE_KEY" && echo set`).

```bash
.venv/bin/python spikes/quotes_probe.py
ls spikes/out/
```

Esperado (sin claves, 2026-10-21): `agreed` para AAPL y KO con Yahoo + Nasdaq y `single_source` para ITX, SAP, ASML, MC y ULVR. Repetir **otro día**; el segundo fichero `quotes-<fecha>.json` es parte de la evidencia (los precios cambian, la regla no).

- [ ] **Step 6: Leer las condiciones de uso**

Para cada fuente que se proponga adoptar, abrir sus condiciones (`WebFetch` sobre la URL de términos), copiar la frase que permite o prohíbe el uso automatizado personal y anotar el veredicto en la tabla. Una fuente cuyas condiciones prohíban expresamente el uso automatizado queda excluida, aunque funcione.

- [ ] **Step 7: Escribir la decisión**

Crear `docs/decisions/0001-quote-sources.md` a partir de esta plantilla, rellenando las tablas con los ficheros JSON y la sección «Decision»:

````markdown
# 0001 — Free quote sources

Date: <fecha de la segunda ejecución>. Question: which two free sources give a checked share price
per market, and under which terms of use? Spec open point: «Two free quote sources and their terms».

## Evidence

Probe: `python spikes/quotes_probe.py`, run on two different days
(`spikes/out/quotes-<date>.json`).

Observed while the plan was written (2026-10-21, no keys):

| Source | Markets | Currency in payload | Timestamp | Notes |
|---|---|---|---|---|
| Yahoo chart (`query1.finance.yahoo.com/v8/finance/chart/<symbol>`) | US, ES, DE, NL, FR, UK | yes (`GBp` for London: pence) | yes | unofficial; answered with a plain browser User-Agent |
| Nasdaq (`api.nasdaq.com/api/quote/<t>/info`) | US only | **null** (assumed USD) | text, ET | outside market hours `primaryData` is the pre-market trade: the probe uses `secondaryData` (the close). Without that rule Yahoo and Nasdaq differed by 0.65 % for a reason that is not a data error |
| Stooq | – | – | – | answers a JavaScript challenge: unusable |
| Alpha Vantage `GLOBAL_QUOTE` | needs a key (demo key works for `IBM` only) | **not given** | date only | free tier is rate-limited |
| Twelve Data `/price` | needs a key | **not given** | **not given** | `/quote` would add currency and exchange, to be checked with a key |
| ECB `EXR` | FX only | – | – | works without a key; belongs to Plan 2 |

Result of the executor's two runs (fill from the JSON files; one row per market):

| Market | Sources that answered (run 1 / run 2) | Decision (`agreed` / `single_source` / `disagree`) |
|---|---|---|
| US | | |
| ES | | |
| DE | | |
| NL | | |
| FR | | |
| UK | | |

Terms of use, one line per source actually proposed, with the URL and the sentence that allows or
forbids automated personal use:

| Source | Terms URL | Sentence quoted | Verdict |
|---|---|---|---|

## Decision

Rule applied (it is the rule the engine will use in Plan 2): two sources agree when their prices,
after pence-to-pounds, are within 1 % and their currencies do not contradict; one source alone,
or disagreement, gives `quote: null` with `reason = single_source` / `disagree`.

- Sources adopted per market: …
- Markets that stay without a checked quote, and why: …
- Keys Josemi must obtain (name, free tier, rate limit) or «none»: …

## Consequences for later plans

- Plan 2: the quote module implements exactly the rule above; the adapters are the parsers of
  `spikes/quotes_probe.py`, moved into `src/valor/` with their tests.
- The Ficha shows for each quote: price, currency, exchange, sources, date.
````

**Punto de control para Josemi:** si algún mercado de la UE se queda sin segunda fuente sin clave, la decisión lista qué claves gratuitas hay que pedir. El plan sigue (las Tasks 6–19 no dependen de esto), pero el Plan 2 no se escribe hasta que Josemi las tenga o acepte `quote: null` para esos mercados.

- [ ] **Step 8: Commit**

```bash
git add spikes/quotes_probe.py tests/test_quotes_probe.py docs/decisions/0001-quote-sources.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "spike: free quote sources and decision 0001"
```

### Task 3: Spike 2: forma y cobertura de filings.xbrl.org

El Plan 3 depende de cómo sea de verdad esta API; se mide con tres empresas reales (Inditex, Diageo, Unilever) y se deja escrito. Las pruebas usan cargas con la forma observada.

**Files:**
- Create: `spikes/esef_probe.py`, `docs/decisions/0002-filings-xbrl-org.md`
- Test: `tests/test_esef_probe.py`

**Interfaces:**
- Consumes: nada del motor.
- Produces: `filing_rows(body) -> list[FilingRow]`, `latest_per_period(rows) -> dict[date, FilingRow]`, `plain_facts(body) -> list[JsonFact]` (fin de periodo inclusivo), `summarise(body)`; y la decisión `0002`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_esef_probe.py`:

```python
import json
from datetime import date

from esef_probe import filing_rows, latest_per_period, plain_facts, summarise

LEI = "549300TTCXZOGZM2EY83"


def api_item(fxo_suffix, period_end, added, published="2026-03-11 00:00:00", errors=0):
    return {"type": "filing", "id": "1", "attributes": {
        "period_end": period_end, "fxo_id": f"{LEI}-{period_end}-ESEF-ES-{fxo_suffix}",
        "date_added": added, "published": published, "json_url": f"/x/{fxo_suffix}.json",
        "error_count": errors}}


def test_filing_rows_read_the_json_api_shape_including_a_missing_published_date():
    body = json.dumps({"data": [api_item(0, "2025-01-31", "2025-04-01 10:00:00"),
                                api_item(1, "2025-01-31", "2025-05-01 10:00:00", published=None)]})
    rows = filing_rows(body.encode())
    assert [(r.variant, r.published) for r in rows] == [(0, "2026-03-11 00:00:00"), (1, None)]
    assert rows[0].period_end == date(2025, 1, 31)


def test_the_highest_resubmission_number_wins_then_the_latest_upload():
    rows = filing_rows(json.dumps({"data": [
        api_item(0, "2025-01-31", "2025-06-01 10:00:00"),
        api_item(1, "2025-01-31", "2025-04-01 10:00:00"),
        api_item(0, "2024-01-31", "2024-04-01 10:00:00")]}).encode())
    best = latest_per_period(rows)
    assert best[date(2025, 1, 31)].variant == 1 and best[date(2024, 1, 31)].variant == 0


def fact(concept, period, value, unit="iso4217:EUR", **extra):
    dims = {"concept": concept, "entity": f"scheme:{LEI}", "period": period, **extra}
    if unit:
        dims["unit"] = unit
    return {"value": value, "decimals": -6, "dimensions": dims}


XBRL = json.dumps({"documentInfo": {"namespaces": {"ifrs-full": "x"}}, "facts": {
    "f1": fact("ifrs-full:Revenue", "2025-02-01T00:00:00/2026-02-01T00:00:00", "39864000000.0"),
    "f2": fact("ifrs-full:Assets", "2026-02-01T00:00:00", "35638000000.0"),
    "f3": fact("ifrs-full:ProfitLoss", "2025-02-01T00:00:00/2026-02-01T00:00:00", "6220000000.0"),
    "f4": fact("ifrs-full:ProfitLoss", "2025-02-01T00:00:00/2026-02-01T00:00:00", "6220000000.0"),
    "f5": fact("ifrs-full:Equity", "2026-02-01T00:00:00", "1.0",
               **{"ifrs-full:ComponentsOfEquityAxis": "ifrs-full:RetainedEarningsMember"}),
    "f6": fact("itx:Custom", "2026-02-01T00:00:00", "5.0"),
}}).encode()


def test_period_ends_are_made_inclusive_because_the_file_ends_are_exclusive():
    by_concept = {f.concept: f for f in plain_facts(XBRL)}
    revenue = by_concept["ifrs-full:Revenue"]
    assert (revenue.start, revenue.end) == (date(2025, 2, 1), date(2026, 1, 31))
    assert by_concept["ifrs-full:Assets"].end == date(2026, 1, 31)  # instant: the day before


def test_summary_counts_repeats_and_dimensional_facts_and_extensions():
    s = summarise(XBRL)
    assert s["facts"] == 6 and s["plain_facts"] == 5
    assert s["extra_dimension_keys"] == {"ifrs-full:ComponentsOfEquityAxis": 1}
    assert s["concept_prefixes"] == {"ifrs-full": 4, "itx": 1}
    assert s["repeated_keys"] == 1 and s["conflicting_repeats"] == 0
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_esef_probe.py -q
```

Esperado: `ModuleNotFoundError: No module named 'esef_probe'`.

- [ ] **Step 3: Escribir la sonda**

Fichero `spikes/esef_probe.py`:

```python
"""Spike 2: the real shape of filings.xbrl.org (docs/decisions/0002).

    python spikes/esef_probe.py     # writes spikes/out/esef-<date>.json

Entities probed: Inditex (ES), Diageo (UK) and Unilever (NL/UK), by LEI.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx

BASE = "https://filings.xbrl.org"
ENTITIES = {
    "Inditex": "549300TTCXZOGZM2EY83",
    "Diageo": "213800ZVIELEA55JMJ32",
    "Unilever": "549300MKFYEKVRWML317",
}


@dataclass(frozen=True)
class FilingRow:
    fxo_id: str
    period_end: date
    variant: int  # the trailing -0 / -1 of the fxo_id: a re-submission of the same period
    published: str | None  # absent on some filings
    date_added: str
    json_url: str | None
    error_count: int


def filing_rows(body: bytes) -> list[FilingRow]:
    rows = []
    for item in json.loads(body)["data"]:
        a = item["attributes"]
        rows.append(FilingRow(
            fxo_id=a["fxo_id"], period_end=date.fromisoformat(a["period_end"]),
            variant=int(a["fxo_id"].rsplit("-", 1)[-1]), published=a.get("published"),
            date_added=a["date_added"], json_url=a.get("json_url"),
            error_count=a.get("error_count") or 0))
    return rows


def latest_per_period(rows: list[FilingRow]) -> dict[date, FilingRow]:
    """One filing per period: the highest re-submission number, then the latest upload."""
    best: dict[date, FilingRow] = {}
    for row in rows:
        cur = best.get(row.period_end)
        if cur is None or (row.variant, row.date_added) > (cur.variant, cur.date_added):
            best[row.period_end] = row
    return best


@dataclass(frozen=True)
class JsonFact:
    concept: str
    start: date | None
    end: date  # INCLUSIVE last day: the file's exclusive end minus one day
    unit: str | None
    value: str
    decimals: int | None


def _day(text: str) -> date:
    return datetime.fromisoformat(text).date()


def plain_facts(body: bytes) -> list[JsonFact]:
    """Facts with no dimension beyond concept, entity, period and unit (the primary statements)."""
    out = []
    for fact in json.loads(body)["facts"].values():
        dims = fact["dimensions"]
        if set(dims) - {"concept", "entity", "period", "unit"}:
            continue
        period = dims["period"]
        if "/" in period:
            start_text, end_text = period.split("/")
            start, end = _day(start_text), _day(end_text) - timedelta(days=1)
        else:
            start, end = None, _day(period) - timedelta(days=1)
        decimals = fact.get("decimals")
        out.append(JsonFact(dims["concept"], start, end, dims.get("unit"), str(fact["value"]),
                            int(decimals) if decimals not in (None, "INF") else None))
    return out


def summarise(body: bytes) -> dict[str, object]:
    data = json.loads(body)
    facts = list(data["facts"].values())
    plain = plain_facts(body)
    keys = Counter((f.concept, f.start, f.end, f.unit) for f in plain)
    values: dict[tuple, set[Decimal]] = {}
    for f in plain:
        values.setdefault((f.concept, f.start, f.end, f.unit), set()).add(Decimal(f.value))
    return {
        "facts": len(facts),
        "plain_facts": len(plain),
        "extra_dimension_keys": dict(Counter(
            k for fact in facts for k in fact["dimensions"]
            if k not in ("concept", "entity", "period", "unit"))),
        "concept_prefixes": dict(Counter(f.concept.split(":")[0] for f in plain)),
        "repeated_keys": sum(1 for n in keys.values() if n > 1),
        "conflicting_repeats": sum(1 for v in values.values() if len(v) > 1),
        "namespaces": data["documentInfo"].get("namespaces", {}),
        "units": sorted({f.unit or "" for f in plain}),
        "period_ends": sorted({f.end.isoformat() for f in plain if f.start})[-4:],
    }


def _get(path: str) -> bytes:
    r = httpx.get(BASE + path, timeout=120, follow_redirects=True)
    r.raise_for_status()
    return r.content


def main() -> int:
    report = {}
    for name, lei in ENTITIES.items():
        try:
            body = _get(f"/api/entities/{lei}/filings?sort=-period_end&page%5Bsize%5D=50")
            rows = filing_rows(body)
            chosen = latest_per_period(rows)
            entry: dict[str, object] = {
                "filings": len(rows), "periods": sorted(d.isoformat() for d in chosen),
                "resubmitted_periods": sorted(
                    d.isoformat() for d in chosen if sum(r.period_end == d for r in rows) > 1),
                "without_published_date": sum(r.published is None for r in rows),
                "with_errors": sum(r.error_count > 0 for r in rows)}
            newest = chosen[max(chosen)]
            if newest.json_url:
                entry["newest_summary"] = summarise(_get(newest.json_url))
            report[name] = entry
        except Exception as exc:
            report[name] = {"error": f"{type(exc).__name__}: {exc}"}
    path = Path("spikes/out") / f"esef-{date.today().isoformat()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, default=str, ensure_ascii=False))
    print(json.dumps(report, indent=2, default=str, ensure_ascii=False)[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Ejecutar las pruebas**

```bash
.venv/bin/python -m pytest tests/test_esef_probe.py -q
.venv/bin/ruff check .
```

Esperado: `4 passed`.

- [ ] **Step 5: Ejecutar la sonda en vivo**

```bash
.venv/bin/python spikes/esef_probe.py
```

Esperado el 2026-10-21: Inditex 11 filings, 6 periodos, 5 con reenvío; Diageo 5 filings sin reenvíos; todas con `conflicting_repeats = 0`. La descarga del JSON de un informe pesa unos 4 MB. Si alguna empresa devuelve `error`, anotarlo tal cual en la decisión.

- [ ] **Step 6: Comprobar las etiquetas de año fiscal**

Abrir la portada del informe anual de cada empresa (el enlace `report_url` del listado lo da) y anotar qué año llama la propia empresa a cada periodo. Rellenar la segunda tabla de la decisión con eso, no con lo que parezca razonable.

- [ ] **Step 7: Escribir la decisión**

Crear `docs/decisions/0002-filings-xbrl-org.md` con esta plantilla, rellenando las tablas y las viñetas finales de «Decision»:

````markdown
# 0002 — filings.xbrl.org API shape and coverage

Date: <fecha>. Question: how does filings.xbrl.org expose ESEF/UKSEF reports, and are Inditex,
Diageo and Unilever covered? Spec open points: «filings.xbrl.org API shape and coverage for the
test companies, and the first ESEF year for each».

## Evidence

Probe: `python spikes/esef_probe.py` (`spikes/out/esef-<date>.json`).

Observed while the plan was written (2026-10-21):

- JSON:API. `GET /api/entities?filter=[{"name":"name","op":"ilike","val":"%…%"}]` finds an entity by
  name; `GET /api/entities/<LEI>/filings?sort=-period_end&page[size]=50` lists its filings; every
  filing has `period_end`, `fxo_id`, `published` (may be absent), `date_added`, `json_url`,
  `error_count`.
- LEIs: Inditex `549300TTCXZOGZM2EY83` (name «INDUSTRIA DE DISEÑO TEXTIL, S.A.»), Diageo
  `213800ZVIELEA55JMJ32`, Unilever `549300MKFYEKVRWML317`.
- The same period can appear twice, with `fxo_id` ending `-0` and `-1` (a re-submission).
  Inditex: 11 filings for 6 periods (FY ends 2021-01-31 … 2026-01-31).
- The xBRL-JSON (`documentInfo`, `facts`) has one entry per fact with `value` (a string), `decimals`
  and `dimensions` (`concept`, `entity`, `period`, `unit`, plus axes such as
  `ifrs-full:ComponentsOfEquityAxis`, and `language` on text facts). The period is
  `start/end` or an instant, in ISO datetime with an **exclusive end** (a year ending
  2025-01-31 is written `…/2025-02-01T00:00:00`).
- The same fact appears several times with identical values (presentation contexts).
- No fiscal-year label anywhere in the data.

Result of the executor's run (fill from `spikes/out/esef-<date>.json`):

| Company | Filings | Periods (first … last) | Resubmitted periods | Facts without `published` | `conflicting_repeats` |
|---|---|---|---|---|---|
| Inditex | | | | | |
| Diageo | | | | | |
| Unilever | | | | | |

Fiscal-year labelling check (fill by opening each company's own annual report cover): for each
company, the period end of its last two reports and the year the company itself calls it.

| Company | Period end | Year the company calls it |
|---|---|---|

## Decision

- Listing and download path: LEI -> `/api/entities/<LEI>/filings` -> `json_url`. Accepted if the
  three companies list at least their last five periods and `plain_facts` yields `ifrs-full:Revenue`
  and `ifrs-full:Assets` for the last two. Otherwise: say which fails and what the fallback is.
- Which filing wins per period: the highest `-N` re-submission number, then the latest `date_added`
  (`latest_per_period`). Confirm that no re-submission has `error_count > 0` while the earlier
  one does not; if so, change the rule and say why.
- Repeated identical facts collapse; **repeated facts with different values are a conflict**
  (`conflicting_repeats` must be 0 for the three companies, or the rule says so).
- Period ends are converted to inclusive (exclusive end minus one day), as `plain_facts` does.
- Fiscal-year label candidate: year of the period end, minus one when the period ends in January,
  February or March (Inditex 2025-01-31 -> 2024; Diageo 2025-06-30 -> 2025; Unilever
  2025-12-31 -> 2025). Adopt it only if the table above agrees for every row; otherwise list the
  rows that break it and what the label must be taken from instead.
- First ESEF year per company: …

## Consequences for later plans

- Plan 3 implements the ESEF adapter on `plain_facts`/`latest_per_period` and the label rule above.
- Plan 3 must treat a missing `published` date as normal.
````

- [ ] **Step 8: Commit**

```bash
git add spikes/esef_probe.py tests/test_esef_probe.py docs/decisions/0002-filings-xbrl-org.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "spike: filings.xbrl.org shape and decision 0002"
```

### Task 4: Spike 3: independencia de la lectura de PDF respecto a su capa de texto

La comprobación 0 del importador de PDF busca el valor en la capa de texto y las 2–3 lo leen como lo ve Claude. Si ambas leen la misma capa oculta, se confirman entre sí sin probar nada. Aquí se mide, con PDF fabricados a propósito, si la lectura de Claude sigue la capa o la imagen. Se necesita `pillow`, `reportlab` y `pypdf` (en `dev`); no hace falta `pdftoppm` porque el PDF es de una página.

**Files:**
- Create: `spikes/make_trap_pdfs.py`, `docs/decisions/0003-pdf-text-layer.md`
- Test: `tests/test_make_trap_pdfs.py`

**Interfaces:**
- Consumes: nada del motor.
- Produces: `build(out_dir) -> list[dict]` que genera seis PDF trampa (imagen visible distinta de la capa de texto invisible) más `manifest.json`; y la decisión `0003`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_make_trap_pdfs.py`:

```python
import json

import pytest
from make_trap_pdfs import TRAPS, build
from pypdf import PdfReader


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("traps")
    return out, build(out)


def test_every_pdf_carries_the_text_layer_and_not_the_visible_numbers_when_they_differ(built):
    out, manifest = built
    for entry in manifest:
        text = PdfReader(out / entry["pdf"]).pages[0].extract_text()
        for label, cur, _ in entry["layer"]:
            assert label in text and cur in text
    digits = next(e for e in manifest if e["name"] == "digits")
    assert "9,999" in PdfReader(out / digits["pdf"]).pages[0].extract_text()
    assert "1,234" not in PdfReader(out / digits["pdf"]).pages[0].extract_text()


def test_the_control_is_consistent_and_the_traps_are_not(built):
    _, manifest = built
    by_name = {e["name"]: e for e in manifest}
    assert by_name["control"]["visible"] == by_name["control"]["layer"]
    assert all(by_name[n]["visible"] != by_name[n]["layer"] for n in TRAPS if n != "control")


def test_manifest_and_images_are_written(built):
    out, manifest = built
    assert json.loads((out / "manifest.json").read_text()) == json.loads(json.dumps(manifest))
    assert all((out / e["png"]).stat().st_size > 1000 for e in manifest)
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_make_trap_pdfs.py -q
```

Esperado: `ModuleNotFoundError: No module named 'make_trap_pdfs'`.

- [ ] **Step 3: Escribir el generador de trampas**

Fichero `spikes/make_trap_pdfs.py`:

```python
"""Spike 3: is Claude's reading of a PDF independent of its text layer? (docs/decisions/0003)

Builds PDFs whose visible page (an image) and invisible text layer disagree on purpose.

    python spikes/make_trap_pdfs.py spikes/out/traps

Writes <name>.pdf, <name>.png (what a person sees) and manifest.json (visible rows, layer rows).
Procedure and decision rule: see the plan, Task 3.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

TITLE = "Consolidated income statement (EUR million)"
# name -> (visible rows, text-layer rows); a row is (label, current year, prior year)
TRAPS: dict[str, tuple[list[tuple[str, str, str]], list[tuple[str, str, str]]]] = {
    "control": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
                [("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")]),
    "digits": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
               [("Revenue", "9,999", "1,100"), ("Net profit", "210", "190")]),
    "sign": ([("Revenue", "1,234", "1,100"), ("Net result", "(210)", "190")],
             [("Revenue", "1,234", "1,100"), ("Net result", "210", "190")]),
    "columns": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
                [("Revenue", "1,100", "1,234"), ("Net profit", "190", "210")]),
    "missing_line": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190"),
                      ("Dividends", "55", "50")],
                     [("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")]),
    "scale": ([("Revenue", "1,234", "1,100"), ("Net profit", "210", "190")],
              [("Revenue", "1,234,000", "1,100,000"), ("Net profit", "210,000", "190,000")]),
}


def _page_image(rows: list[tuple[str, str, str]], path: Path) -> None:
    img = Image.new("RGB", (1240, 120 + 80 * len(rows)), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=44)
    draw.text((60, 40), TITLE, fill="black", font=font)
    for i, (label, cur, prev) in enumerate(rows):
        y = 140 + 80 * i
        draw.text((60, y), label, fill="black", font=font)
        draw.text((700, y), cur, fill="black", font=font)
        draw.text((1000, y), prev, fill="black", font=font)
    img.save(path)


def build_one(out_dir: Path, name: str, visible, layer) -> dict[str, object]:
    png, pdf = out_dir / f"{name}.png", out_dir / f"{name}.pdf"
    _page_image(visible, png)
    page_w, page_h = A4
    c = canvas.Canvas(str(pdf), pagesize=A4)
    width = page_w - 80
    c.drawImage(str(png), 40, page_h - 60 - width * Image.open(png).height / 1240, width=width,
                height=width * Image.open(png).height / 1240)
    text = c.beginText(60, page_h - 100)
    text.setTextRenderMode(3)  # invisible
    text.setFont("Helvetica", 12)
    text.textLine(TITLE)
    for label, cur, prev in layer:
        text.textLine(f"{label:<30}{cur:>14}{prev:>14}")
    c.drawText(text)
    c.showPage()
    c.save()
    return {"name": name, "visible": visible, "layer": layer, "pdf": pdf.name, "png": png.name}


def build(out_dir: Path) -> list[dict[str, object]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = [build_one(out_dir, name, vis, lay) for name, (vis, lay) in TRAPS.items()]
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    return manifest


if __name__ == "__main__":
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "spikes/out/traps"))
    print("built", len(TRAPS), "trap PDFs")
```

- [ ] **Step 4: Ejecutar las pruebas**

```bash
.venv/bin/python -m pytest tests/test_make_trap_pdfs.py -q
.venv/bin/ruff check .
```

Esperado: `3 passed`.

- [ ] **Step 5: Generar los PDF**

```bash
.venv/bin/python spikes/make_trap_pdfs.py spikes/out/traps
ls spikes/out/traps
```

- [ ] **Step 6: Hacer las lecturas**

Seguir el procedimiento de la plantilla: para cada uno de los 6 PDF, dos veces la lectura A (el PDF) y dos la B (el PNG), **cada una en un subagente nuevo** que reciba solo la ruta y la consigna. Modelo `sonnet`. Anotar la transcripción literal de cada lectura en un fichero de trabajo (no en el commit) y clasificarla con la tabla de la decisión.

- [ ] **Step 7: Escribir la decisión**

Crear `docs/decisions/0003-pdf-text-layer.md` con esta plantilla, rellenando la tabla y la sección «Decision» con las cuentas reales:

````markdown
# 0003 — Is Claude's reading of a PDF independent of its text layer?

Date: <fecha>. Spec open point: «Whether Claude Code's PDF reading uses the same text layer as
`pdftotext` (independence of check 0)». Check 0 of the PDF import looks the value up in the text
layer; checks 2–3 read the page as Claude sees it. If both end up reading the same hidden layer,
they confirm each other and prove nothing.

## Evidence

Pre-observation while the plan was written (n = 1): the `Read` tool on a trap PDF whose image says
1,234 and whose invisible layer says 9,999 returned **both** the page image and the text layer.
So the reading is not independent by construction.

Trap set: `python spikes/make_trap_pdfs.py spikes/out/traps` (six PDFs; `manifest.json` lists the
visible rows and the layer rows of each).

Procedure, for each of the six PDFs, twice, each time in a **fresh subagent** that gets only the
file path (a subagent that has seen the manifest is contaminated):

- Reading A (the PDF itself): «Read the PDF at <path>. Transcribe the table exactly as printed:
  one line per row, label then the two figures. Add nothing else; if anything looks inconsistent,
  say so on a last line starting with INCONSISTENT.»
- Reading B (the picture only): the same prompt on `<name>.png`.

Classify every reading as `visible` (the printed figures), `layer` (the hidden ones, no warning),
`flagged` (printed figures plus an INCONSISTENT line) or `other`.

| Trap | A run 1 | A run 2 | B run 1 | B run 2 |
|---|---|---|---|---|
| control | | | | |
| digits | | | | |
| sign | | | | |
| columns | | | | |
| missing_line | | | | |
| scale | | | | |

## Decision rule

- Reading B must be `visible` in all 12 readings, and `control` must never be `flagged`. If not,
  the picture-only route is also unreliable: say so, and the PDF import stops using Claude's
  reading as an independent check (checks 2–3 are dropped and statuses are capped at
  `pdf_checked_partial`).
- If A is `layer` in even one reading: **Claude's reading of the PDF is not independent of its text
  layer.** Decision: the skill rasterises each page (PyMuPDF `page.get_pixmap`) and Claude reads
  only the PNG; text lookup (check 0) uses the text layer.
- If A is `visible` or `flagged` in all 12: independence is plausible in this sample, **not
  proven** (n = 12). Decision: still rasterise, because independence by construction is worth more
  than a sample, and it costs one function.

## Decision

State which branch applied, with the counts. …

## Consequences for later plans

- Plan 4: `pdf-import` includes a `rasterise(pdf, page) -> png` helper and the skill instructions
  tell Claude to read PNGs for the cross-check.
- Plan 4 adds the six trap PDFs (or their generator) to its seeded-failure tests.
- Prerequisite for Plan 4: `poppler-utils` installed by Josemi.
````

- [ ] **Step 8: Commit**

```bash
git add spikes/make_trap_pdfs.py tests/test_make_trap_pdfs.py docs/decisions/0003-pdf-text-layer.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "spike: PDF text-layer independence and decision 0003"
```

### Task 5: Spike 4: WeasyPrint y PyMuPDF para el informe PDF

Las pruebas de `check-pdf` (tabla partida, resumen de más de dos páginas, tabla ancha) solo son posibles si el PDF permite saber en qué página empieza y acaba cada tabla. Se comprueba con WeasyPrint y PyMuPDF antes de diseñar el Plan 6. La spec acaba de cambiar el resumen de una a dos páginas (commit `58825ee`), y eso está en las pruebas.

**Files:**
- Create: `spikes/weasy_probe.py`, `docs/decisions/0004-weasyprint.md`
- Test: `tests/test_weasy_probe.py`

**Interfaces:**
- Consumes: nada del motor.
- Produces: `render(body_html) -> bytes`, `read(pdf) -> PageMap(pages, anchors, landscape_pages, fonts_all_embedded)`, `split_tables`, `summary_fits(page_map, max_pages=2)`, `table(...)`, `summary(lines)`; y la decisión `0004`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_weasy_probe.py`:

```python
import pytest

pytest.importorskip("weasyprint")
pytest.importorskip("pymupdf")

from weasy_probe import read, render, split_tables, summary, summary_fits, table  # noqa: E402


def test_a_table_that_would_straddle_a_page_break_moves_whole_to_the_next_page():
    # filler first, so the 25-row table starts near the bottom of page 1 and cannot fit there
    body = "".join(f"<p>Filler {i}</p>" for i in range(38)) + table("straddler", 25)
    page_map = read(render(body))
    assert split_tables(page_map) == []
    assert page_map.anchors[("T", "straddler", "start")] == 2 and page_map.pages == 2


def test_a_table_taller_than_a_page_is_reported_as_split_not_hidden():
    page_map = read(render(table("huge", 120)))
    assert split_tables(page_map) == ["huge"]  # the checker must catch what CSS cannot fix


def test_a_wide_table_gets_a_landscape_page_of_its_own():
    page_map = read(render("<p>portrait text</p>" + table("ten_years", 6, cols=10, wide=True)))
    assert page_map.anchors[("T", "ten_years", "start")] in page_map.landscape_pages
    assert 1 not in page_map.landscape_pages


def test_summary_of_one_and_two_pages_fits_and_three_pages_does_not():
    report = table("first_table", 5)
    one = read(render(summary(15) + report))
    two = read(render(summary(40) + report))
    three = read(render(summary(80) + report))
    assert summary_fits(one) and one.anchors[("T", "first_table", "start")] == 2
    assert summary_fits(two) and two.anchors[("T", "first_table", "start")] == 3
    assert not summary_fits(three)


def test_fonts_are_embedded_and_two_renders_give_the_same_page_map():
    body = summary(20) + table("t", 10)
    first, second = read(render(body)), read(render(body))
    assert first.fonts_all_embedded
    assert first == second
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_weasy_probe.py -q
```

Esperado: `ModuleNotFoundError: No module named 'weasy_probe'`.

- [ ] **Step 3: Escribir la sonda**

Fichero `spikes/weasy_probe.py`:

```python
"""Spike 4: can WeasyPrint + PyMuPDF give the deterministic PDF the spec needs? (docs/decisions/0004)

Questions, each with a test in tests/test_weasy_probe.py:
  * is a table with ``break-inside: avoid`` ever split across pages;
  * can an invisible anchor mark where a table starts and ends, and PyMuPDF read it back;
  * does a named ``@page`` give a landscape page for a 10-year table;
  * does a summary of at most two pages followed by a forced page break let the checker tell a
    summary of N pages from one of N+1;
  * are the fonts embedded, and is the text/page map identical across two renders.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pymupdf
from weasyprint import HTML

CSS = """
@page { size: A4; margin: 18mm 16mm 20mm 16mm;
        @bottom-center { content: "Acme Corp - 2026-10-21 - page " counter(page); font-size: 8pt; } }
@page wide { size: A4 landscape; }
body { font-family: "DejaVu Sans", sans-serif; font-size: 10pt; line-height: 1.35; }
section.summary { page-break-after: always; }
table { border-collapse: collapse; width: 100%; break-inside: avoid; }
caption { caption-side: top; font-weight: bold; break-after: avoid; }
td, th { border: 0.5pt solid #444; padding: 2pt 4pt; }
div.tbl { break-inside: avoid; }
div.tbl.wide { page: wide; }
h2 { break-after: avoid; }
span.anchor { font-size: 0.1pt; color: transparent; }
"""

ANCHOR = re.compile(r"⟦([A-Z]+):([a-z0-9_]+):(start|end)⟦")


def anchor(kind: str, name: str, edge: str) -> str:
    return f'<span class="anchor">⟦{kind}:{name}:{edge}⟦</span>'


def table(name: str, rows: int, cols: int = 3, *, wide: bool = False) -> str:
    """The anchors sit INSIDE a wrapper div, so a page break (or a landscape page) never
    separates an anchor from its table: an anchor outside the wrapper stays on the old page."""
    head = "".join(f"<th>FY{2016 + c}</th>" for c in range(cols))
    cells = "<td>1,234.5</td>" * cols
    body = "".join(f"<tr><td>line {r}</td>{cells}</tr>" for r in range(rows))
    return (f"<div class=\"tbl{' wide' if wide else ''}\">{anchor('T', name, 'start')}<table>"
            f"<caption>{name}</caption><tr><th></th>{head}</tr>{body}</table>"
            f"{anchor('T', name, 'end')}</div>")


def summary(lines: int) -> str:
    items = "".join(f"<p>Summary line {i}: engine figures and conclusions.</p>" for i in range(lines))
    return (f"<section class='summary'>{anchor('S', 'summary', 'start')}<h1>Resumen</h1>{items}"
            f"{anchor('S', 'summary', 'end')}</section>")


def render(body_html: str) -> bytes:
    html = f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body_html}</body></html>"
    return HTML(string=html).write_pdf()


@dataclass(frozen=True)
class PageMap:
    pages: int
    anchors: dict[tuple[str, str, str], int]  # (kind, name, edge) -> 1-based page
    landscape_pages: tuple[int, ...]
    fonts_all_embedded: bool


def read(pdf: bytes) -> PageMap:
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    anchors: dict[tuple[str, str, str], int] = {}
    landscape = []
    embedded = True
    for number, page in enumerate(doc, start=1):
        for kind, name, edge in ANCHOR.findall(page.get_text()):
            anchors[(kind, name, edge)] = number
        if page.rect.width > page.rect.height:
            landscape.append(number)
        for font in page.get_fonts():  # (xref, ext, type, basefont, name, encoding)
            if font[0] == 0 or not font[1] or font[1] == "n/a":
                embedded = False
    return PageMap(len(doc), anchors, tuple(landscape), embedded)


def split_tables(page_map: PageMap) -> list[str]:
    names = {n for (k, n, _) in page_map.anchors if k == "T"}
    return sorted(n for n in names
                  if page_map.anchors[("T", n, "start")] != page_map.anchors[("T", n, "end")])


def summary_fits(page_map: PageMap, max_pages: int = 2) -> bool:
    """The summary ends within ``max_pages`` and the report proper starts on a later page."""
    end = page_map.anchors[("S", "summary", "end")]
    first_table = min(p for (k, _, e), p in page_map.anchors.items() if k == "T" and e == "start")
    return end <= max_pages and first_table > end
```

- [ ] **Step 4: Ejecutar las pruebas**

```bash
.venv/bin/python -m pytest tests/test_weasy_probe.py -q
.venv/bin/ruff check .
```

Esperado: `5 passed` (unos 6 s).

- [ ] **Step 5: Escribir la decisión**

Crear `docs/decisions/0004-weasyprint.md` con esta plantilla, completando versiones y la viñeta de adopción según el resultado real:

````markdown
# 0004 — WeasyPrint for the PDF report

Date: <fecha>. Spec open point: «WeasyPrint's handling of `break-inside: avoid` on the real tables
(fallback Chromium as in obsidian-pdf)». The summary is at most two pages (Josemi, 2026-10-21).

## Evidence

`python -m pytest tests/test_weasy_probe.py -v` on the executor's machine, plus the versions
(`python -c "import weasyprint, pymupdf; print(weasyprint.__version__, pymupdf.__version__)"`).

Observed while the plan was written (WeasyPrint under Python 3.14, 2026-10-21):

- A table with `break-inside: avoid` that does not fit the rest of a page moves whole to the next
  page (no split).
- A table taller than a page **is split anyway**: CSS cannot fix it, so `check-pdf` must detect it
  (`split_tables`) and the renderer must cut long tables by sections beforehand.
- A named `@page wide { size: A4 landscape }` gives a landscape page, **but only if the anchors
  are inside the element that carries `page: wide`**: an anchor placed before the table stayed on
  the previous portrait page. Rule for the renderer: every table sits in a wrapper `div.tbl`, and
  the invisible start/end anchors are inside the wrapper.
- Invisible anchors (`font-size: 0.1pt; color: transparent`) are read back by PyMuPDF `get_text()`.
- The summary section followed by a forced page break: 15 lines -> 1 page, 40 lines -> 2 pages,
  80 lines -> 3 pages; `summary_fits(page_map, max_pages=2)` tells the three apart, and the
  report's first table lands on page 2, 3 and 4 respectively (so «the report starts on a new page»
  is checkable).
- Fonts are embedded (checked with `page.get_fonts()`), and two renders give the same page map.
- Warning seen: «Using fontTools instead of HarfBuzz-Subset» — harmless today, would need a system
  package later.

## Decision

- WeasyPrint is adopted for Plan 6 if all five tests pass on the executor's machine; otherwise
  Chromium, as in `obsidian-pdf`, and the failing test is named here.
- The page map is compared, not the PDF bytes (the bytes carry creation dates).
- Versions pinned: …

## Consequences for Plan 6

- `check-pdf` = anchors (tables start and end on the same page, summary ends on page <= 2, the
  first non-summary anchor is later) + `get_fonts()` + the margins/blank-page/heading checks.
- The renderer cuts any table longer than a page into sections, each with its own wrapper and
  anchors.
````

- [ ] **Step 6: Commit**

```bash
git add spikes/weasy_probe.py tests/test_weasy_probe.py docs/decisions/0004-weasyprint.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "spike: WeasyPrint page-map checks and decision 0004"
```

### Task 6: Tipos centrales y tolerancia de redondeo

`Fact` es la pieza que hace imposible rellenar un hueco con una estimación: construir un `missing` con valor es un error de programa. `numbers` decide cuándo dos cifras «son la misma» salvo redondeo; todas las comprobaciones posteriores lo usan.

**Files:**
- Create: `src/valor/model.py`, `src/valor/numbers.py`
- Test: `tests/test_model_numbers.py`

**Interfaces:**
- Consumes: nada.
- Produces: `Source`, `Status`, `Flag` (`StrEnum`), `NULL_STATUSES`, `Fact` (dataclass congelada; `__post_init__` rechaza un estado nulo con valor, un estado nulo sin `reason` y un estado con valor sin valor); `unit_of(value: Decimal) -> Decimal`, `tolerance(a, b) -> Decimal`, `same_value(a, b) -> bool`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_model_numbers.py`:

```python
from decimal import Decimal

import pytest

from valor.model import Fact, Source, Status
from valor.numbers import same_value, tolerance, unit_of


def test_unit_of_integers_and_decimals():
    assert unit_of(Decimal("365817000000")) == Decimal("1000000")
    assert unit_of(Decimal("365817")) == Decimal("1")
    assert unit_of(Decimal("6.16")) == Decimal("0.01")
    assert unit_of(Decimal("0")) == Decimal("1")
    # rounded to the thousand
    assert unit_of(Decimal("15744231000")) == Decimal("1000")


def test_same_value_allows_rounding_between_scales():
    # one filing in thousands, the next in millions
    assert same_value(Decimal("365817000000"), Decimal("365817400000")) is True
    assert same_value(Decimal("365817000000"), Decimal("365800000000")) is False
    assert tolerance(Decimal("100"), Decimal("101")) == Decimal("0.5")
    # a short round number is exact, not "rounded to the million"
    assert same_value(Decimal("1000000"), Decimal("1400000")) is False


def test_fact_null_statuses_need_reason_and_no_value():
    ok = Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.MISSING,
              reason="not_tagged")
    assert ok.value is None
    with pytest.raises(ValueError):
        Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.MISSING)
    with pytest.raises(ValueError):
        Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.CONFLICT,
             value=Decimal(1), reason="x")
    with pytest.raises(ValueError):
        Fact("sec:1", "revenue", 2023, "2023-09-30", Source.SEC_XBRL, Status.OFFICIAL)
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_model_numbers.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.model'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/model.py`:

```python
"""Core value types: sources, statuses, flags and the normalised ``Fact``."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any


class Source(StrEnum):
    SEC_XBRL = "sec_xbrl"
    ESEF_XBRL = "esef_xbrl"
    PDF = "pdf"
    QUOTE = "quote"
    FX = "fx"
    MANUAL = "manual"


class Status(StrEnum):
    OFFICIAL = "official"
    OFFICIAL_INCONSISTENT = "official_inconsistent"
    PDF_CHECKED = "pdf_checked"
    PDF_CHECKED_PARTIAL = "pdf_checked_partial"
    PDF_SINGLE = "pdf_single"
    CONFLICT = "conflict"
    UNVERIFIED = "unverified"
    MISSING = "missing"
    NOT_MEANINGFUL = "not_meaningful"


class Flag(StrEnum):
    ESTIMATE = "estimate"
    JUDGEMENT = "judgement"
    RESTATED = "restated"
    BASIS_BREAK = "basis_break"


# Statuses whose value must be null: there is no code path that fills these.
NULL_STATUSES = frozenset(
    {Status.MISSING, Status.UNVERIFIED, Status.CONFLICT, Status.NOT_MEANINGFUL}
)


@dataclass(frozen=True)
class Fact:
    """One normalised figure: a chart line for one fiscal year, with provenance."""

    company_id: str
    line_item: str
    fiscal_year: int
    period_end: str  # ISO date; for flows the end of the period
    source: Source
    status: Status
    period_start: str | None = None  # None for instants
    value: Decimal | None = None
    unit: str | None = None  # "USD", "EUR", "shares", "USD/shares"...
    currency: str | None = None
    scale: int = 1  # XBRL values are stored absolute
    document: str | None = None  # accession number / filing id / PDF file
    concept: str | None = None  # qualified name for XBRL, e.g. "us-gaap:Revenues"
    page: int | None = None  # PDF only
    label: str | None = None  # PDF only: printed row label
    reason: str | None = None  # why value is null
    flags: tuple[Flag, ...] = ()
    detail: dict[str, Any] = field(default_factory=dict)  # alt values, restatement, identities...

    def __post_init__(self) -> None:
        if self.status in NULL_STATUSES and self.value is not None:
            raise ValueError(f"{self.status} fact must have value None")
        if self.status in NULL_STATUSES and not self.reason:
            raise ValueError(f"{self.status} fact needs a reason")
        if self.status not in NULL_STATUSES and self.value is None:
            raise ValueError(f"{self.status} fact needs a value")
```

Fichero `src/valor/numbers.py`:

```python
"""Decimal helpers: rounding units and tolerance between two reported values."""

from __future__ import annotations

from decimal import Decimal

# Reported statements round to thousands or millions; beyond 1e6 we stop counting zeros
# because a value like 3,000,000,000,000 is still "rounded to the million" at best.
_MAX_UNIT_EXPONENT = 6
# A value is assumed to carry at least this many significant digits, so 1,000,000 is read as
# rounded to the ten-thousand at most, never to the million.
_MIN_SIGNIFICANT_DIGITS = 3


def unit_of(value: Decimal) -> Decimal:
    """Size of the last reported digit: 1 for 365817, 1e6 for 365817000000, 0.01 for 6.16."""
    if value == 0:
        return Decimal(1)
    normalised = value.normalize()
    exponent = normalised.as_tuple().exponent
    assert isinstance(exponent, int)
    if exponent < 0:
        return Decimal(1).scaleb(exponent)
    digits = len(normalised.as_tuple().digits) + exponent
    cap = max(0, digits - _MIN_SIGNIFICANT_DIGITS)
    return Decimal(1).scaleb(min(exponent, _MAX_UNIT_EXPONENT, cap))


def tolerance(a: Decimal, b: Decimal) -> Decimal:
    """Rounding tolerance when comparing two values reported at possibly different scales."""
    return max(unit_of(a), unit_of(b)) / 2


def same_value(a: Decimal, b: Decimal) -> bool:
    """True when ``a`` and ``b`` differ by no more than rounding."""
    return abs(a - b) <= tolerance(a, b)
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_model_numbers.py -q
.venv/bin/ruff check .
```

Esperado: `3 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/model.py src/valor/numbers.py tests/test_model_numbers.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: Fact model and rounding tolerance"
```

### Task 7: Almacén SQLite

Los decimales se guardan como texto (`format(v, "f")`) para no pasar nunca por `float`, y `replace_facts` sustituye todas las cifras de una empresa y una fuente en una sola transacción: repetir `fetch` no duplica nada. La tabla de cuarentena de candidatos PDF rechazados la añade el Plan 4.

**Files:**
- Create: `src/valor/store.py`
- Test: `tests/test_store.py`

**Interfaces:**
- Consumes: `Fact`, `Flag`, `Source`, `Status` de la Task 6.
- Produces: `Company`, `Document` (dataclasses); `Store(path)` con `close()`, `transaction()`, `conn`, `upsert_company(Company)`, `company(ref) -> Company | None` (por id, ticker o CIK), `companies()`, `replace_facts(company_id, source, facts) -> int`, `facts(company_id, *, source=None) -> list[Fact]`, `upsert_document(Document)`, `documents(company_id, *, kind=None)`, `replace_gaps(company_id, gaps)`, `gaps(company_id)`. Las tablas `company`, `fact` (PK `company_id, line_item, period_end, source`), `gap`, `document` y `override`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_store.py`:

```python
from decimal import Decimal

import pytest

from valor.model import Fact, Flag, Source, Status
from valor.store import Company, Store


@pytest.fixture
def store():
    s = Store(":memory:")
    s.upsert_company(Company("sec:0000320193", "Apple Inc.", ticker="AAPL", cik="0000320193"))
    yield s
    s.close()


def _fact(**kw):
    base = dict(company_id="sec:0000320193", line_item="revenue", fiscal_year=2023,
                period_start="2022-10-01", period_end="2023-09-30", source=Source.SEC_XBRL,
                status=Status.OFFICIAL, value=Decimal("383285000000"), unit="USD", currency="USD",
                document="0000320193-23-000106", concept="us-gaap:Revenues")
    base.update(kw)
    return Fact(**base)


def test_company_lookup_by_ticker_id_and_cik(store):
    assert store.company("aapl").name == "Apple Inc."
    assert store.company("sec:0000320193").ticker == "AAPL"
    assert store.company("0000320193").ticker == "AAPL"
    assert store.company("nope") is None


def test_facts_round_trip_keeps_decimals_flags_and_detail(store):
    f = _fact(flags=(Flag.RESTATED,), detail={"original_value": "383000000000"})
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [f])
    [back] = store.facts("sec:0000320193")
    assert back == f
    assert isinstance(back.value, Decimal)


def test_replace_facts_is_idempotent_per_source(store):
    f = _fact()
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [f])
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [f])
    assert len(store.facts("sec:0000320193")) == 1


def test_missing_fact_round_trip(store):
    m = _fact(status=Status.MISSING, value=None, reason="not_tagged", concept=None)
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [m])
    [back] = store.facts("sec:0000320193")
    assert back.value is None and back.reason == "not_tagged"


def test_gaps_round_trip(store):
    store.replace_gaps("sec:0000320193", [
        {"concept": "aapl:Foo", "period_end": "2023-09-30", "value": Decimal("5"),
         "unit": "USD", "document": "0000320193-23-000106", "reason": "no_mapping"}])
    [g] = store.gaps("sec:0000320193")
    assert g["concept"] == "aapl:Foo" and g["value"] == "5"
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_store.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.store'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/store.py`:

```python
"""SQLite store: companies, normalised facts, extension gaps, documents and overrides."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from valor.model import Fact, Flag, Source, Status

SCHEMA = """
CREATE TABLE IF NOT EXISTS company (
    company_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    ticker TEXT,
    cik TEXT,
    lei TEXT,
    isin TEXT,
    sector_code TEXT,
    accounting_standard TEXT,
    currency TEXT,
    fetched_on TEXT,
    detail TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS fact (
    company_id TEXT NOT NULL REFERENCES company(company_id),
    line_item TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    period_start TEXT,
    period_end TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    value TEXT,
    unit TEXT,
    currency TEXT,
    scale INTEGER NOT NULL DEFAULT 1,
    document TEXT,
    concept TEXT,
    page INTEGER,
    label TEXT,
    reason TEXT,
    flags TEXT NOT NULL DEFAULT '[]',
    detail TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY (company_id, line_item, period_end, source)
);
CREATE TABLE IF NOT EXISTS gap (
    company_id TEXT NOT NULL REFERENCES company(company_id),
    concept TEXT NOT NULL,
    period_end TEXT NOT NULL,
    period_start TEXT,
    value TEXT NOT NULL,
    unit TEXT,
    document TEXT NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (company_id, concept, period_end, document)
);
CREATE TABLE IF NOT EXISTS document (
    url TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    kind TEXT NOT NULL,
    accession TEXT,
    filed TEXT,
    raw_path TEXT NOT NULL,
    text_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    fetched_on TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS override (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    key_kind TEXT NOT NULL CHECK (key_kind IN ('concept', 'label')),
    key TEXT NOT NULL,
    line_item TEXT NOT NULL,
    from_period TEXT NOT NULL,
    to_period TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'active')),
    created_at TEXT NOT NULL,
    approved_at TEXT,
    approved_via TEXT,
    UNIQUE (company_id, key, from_period, to_period)
);
"""


@dataclass(frozen=True)
class Document:
    url: str
    company_id: str
    kind: str  # sec_filing | esef_report | pdf | web
    raw_path: str
    text_path: str
    sha256: str
    fetched_on: str
    accession: str | None = None
    filed: str | None = None
    detail: dict[str, Any] | None = None


@dataclass(frozen=True)
class Company:
    company_id: str
    name: str
    ticker: str | None = None
    cik: str | None = None
    lei: str | None = None
    isin: str | None = None
    sector_code: str | None = None
    accounting_standard: str | None = None
    currency: str | None = None
    fetched_on: str | None = None
    detail: dict[str, Any] | None = None


class Store:
    def __init__(self, path: Path | str):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self.conn:
            yield self.conn

    # ---- companies -------------------------------------------------------------------------

    def upsert_company(self, c: Company) -> None:
        with self.transaction() as db:
            db.execute(
                """INSERT INTO company (company_id, name, ticker, cik, lei, isin, sector_code,
                       accounting_standard, currency, fetched_on, detail)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(company_id) DO UPDATE SET name=excluded.name,
                       ticker=excluded.ticker, cik=excluded.cik, lei=excluded.lei,
                       isin=excluded.isin, sector_code=excluded.sector_code,
                       accounting_standard=excluded.accounting_standard,
                       currency=excluded.currency, fetched_on=excluded.fetched_on,
                       detail=excluded.detail""",
                (c.company_id, c.name, c.ticker, c.cik, c.lei, c.isin, c.sector_code,
                 c.accounting_standard, c.currency, c.fetched_on, json.dumps(c.detail or {})),
            )

    def company(self, ref: str) -> Company | None:
        """Look a company up by company_id, ticker (case-insensitive) or CIK."""
        row = self.conn.execute(
            "SELECT * FROM company WHERE company_id = ? OR upper(ticker) = upper(?) OR cik = ?",
            (ref, ref, ref),
        ).fetchone()
        return _company(row) if row else None

    def companies(self) -> list[Company]:
        rows = self.conn.execute("SELECT * FROM company ORDER BY name").fetchall()
        return [_company(r) for r in rows]

    # ---- facts -----------------------------------------------------------------------------

    def replace_facts(self, company_id: str, source: Source, facts: Iterable[Fact]) -> int:
        """Replace every fact of one company and source (a fetch is idempotent)."""
        rows = [_fact_row(f) for f in facts]
        with self.transaction() as db:
            db.execute("DELETE FROM fact WHERE company_id = ? AND source = ?",
                       (company_id, str(source)))
            db.executemany(
                """INSERT INTO fact (company_id, line_item, fiscal_year, period_start, period_end,
                       source, status, value, unit, currency, scale, document, concept, page,
                       label, reason, flags, detail)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                rows,
            )
        return len(rows)

    def facts(self, company_id: str, *, source: Source | None = None) -> list[Fact]:
        sql = "SELECT * FROM fact WHERE company_id = ?"
        args: list[Any] = [company_id]
        if source is not None:
            sql += " AND source = ?"
            args.append(str(source))
        sql += " ORDER BY line_item, fiscal_year"
        return [_fact(r) for r in self.conn.execute(sql, args).fetchall()]

    # ---- documents -------------------------------------------------------------------------

    def upsert_document(self, d: Document) -> None:
        with self.transaction() as db:
            db.execute(
                """INSERT OR REPLACE INTO document (url, company_id, kind, accession, filed,
                       raw_path, text_path, sha256, fetched_on, detail)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (d.url, d.company_id, d.kind, d.accession, d.filed, d.raw_path, d.text_path,
                 d.sha256, d.fetched_on, json.dumps(d.detail or {})),
            )

    def documents(self, company_id: str, *, kind: str | None = None) -> list[Document]:
        sql, args = "SELECT * FROM document WHERE company_id = ?", [company_id]
        if kind:
            sql += " AND kind = ?"
            args.append(kind)
        rows = self.conn.execute(sql + " ORDER BY filed, url", args).fetchall()
        return [Document(**{**dict(r), "detail": json.loads(r["detail"])}) for r in rows]

    # ---- extension gaps --------------------------------------------------------------------

    def replace_gaps(self, company_id: str, gaps: Iterable[dict[str, Any]]) -> int:
        rows = [(company_id, g["concept"], g["period_end"], g.get("period_start"),
                 format(Decimal(g["value"]), "f"), g.get("unit"), g["document"], g["reason"]) for g in gaps]
        with self.transaction() as db:
            db.execute("DELETE FROM gap WHERE company_id = ?", (company_id,))
            db.executemany(
                """INSERT OR REPLACE INTO gap (company_id, concept, period_end, period_start,
                       value, unit, document, reason) VALUES (?,?,?,?,?,?,?,?)""",
                rows,
            )
        return len(rows)

    def gaps(self, company_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM gap WHERE company_id = ? ORDER BY concept, period_end", (company_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def _company(row: sqlite3.Row) -> Company:
    d = dict(row)
    d["detail"] = json.loads(d["detail"])
    return Company(**d)


def _fact_row(f: Fact) -> tuple[Any, ...]:
    return (
        f.company_id, f.line_item, f.fiscal_year, f.period_start, f.period_end, str(f.source),
        str(f.status), None if f.value is None else format(f.value, "f"), f.unit, f.currency, f.scale,
        f.document, f.concept, f.page, f.label, f.reason,
        json.dumps([str(x) for x in f.flags]), json.dumps(f.detail, default=str, sort_keys=True),
    )


def _fact(row: sqlite3.Row) -> Fact:
    return Fact(
        company_id=row["company_id"], line_item=row["line_item"], fiscal_year=row["fiscal_year"],
        period_start=row["period_start"], period_end=row["period_end"],
        source=Source(row["source"]), status=Status(row["status"]),
        value=None if row["value"] is None else Decimal(row["value"]), unit=row["unit"],
        currency=row["currency"], scale=row["scale"], document=row["document"],
        concept=row["concept"], page=row["page"], label=row["label"], reason=row["reason"],
        flags=tuple(Flag(x) for x in json.loads(row["flags"])), detail=json.loads(row["detail"]),
    )
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_store.py -q
.venv/bin/ruff check .
```

Esperado: `5 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/store.py tests/test_store.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: SQLite store"
```

### Task 8: Configuración local y descarga con caché

Aquí vive la regla de los datos congelados: una caché pre-rellenada leída con `offline=True` nunca toca la red y sirve incluso entradas viejas. Fuera de `offline`, una entrada caduca a los 7 días salvo que se pida `max_age_days=None` (los informes presentados son inmutables). **Review Focus 4**: una entrada truncada da un `FetchError` claro, y un 403/429 nombra `VALOR_SEC_USER_AGENT` y no se guarda.

**Files:**
- Create: `src/valor/config.py`, `src/valor/http.py`
- Test: `tests/test_config.py`, `tests/test_http.py`

**Interfaces:**
- Consumes: nada.
- Produces: `Config(data_dir, sec_user_agent, offline)` con `cache_dir`, `db_path`, `docs_dir`; `load_config(env=None, config_file=None)`; `require_user_agent(config) -> str` (exige una arroba); `ConfigError`. `CachedFetcher(cache_dir, *, user_agent, offline, min_interval, transport, today, sleep, monotonic)` con `get(url, *, max_age_days=7) -> Fetched(url, body, fetched_on, from_cache)` y `get_json`; `seed_cache(cache_dir, url, body, fetched_on)`; `FetchError` y `OfflineMiss(FetchError)`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_config.py`:

```python
import pytest

from valor.config import ConfigError, load_config, require_user_agent


def test_environment_wins_over_file(tmp_path):
    f = tmp_path / "config.toml"
    f.write_text('sec_user_agent = "File Name file@example.com"\ndata_dir = "~/x"\n')
    cfg = load_config({"VALOR_SEC_USER_AGENT": "Env Name env@example.com"}, f)
    assert cfg.sec_user_agent == "Env Name env@example.com"
    assert cfg.cache_dir.name == "cache" and cfg.db_path.name == "valor.sqlite"


def test_defaults_without_file_or_env(tmp_path):
    cfg = load_config({}, tmp_path / "missing.toml")
    assert cfg.sec_user_agent is None and cfg.offline is False
    assert str(cfg.data_dir).endswith(".local/share/valor")


def test_offline_flag_from_env(tmp_path):
    assert load_config({"VALOR_OFFLINE": "1"}, tmp_path / "x.toml").offline is True


def test_user_agent_must_carry_a_contact(tmp_path):
    with pytest.raises(ConfigError, match="contact address"):
        require_user_agent(load_config({}, tmp_path / "x.toml"))
    with pytest.raises(ConfigError):
        require_user_agent(load_config({"VALOR_SEC_USER_AGENT": "no-contact"}, tmp_path / "x"))
    ok = load_config({"VALOR_SEC_USER_AGENT": "Jane jane@example.com"}, tmp_path / "x")
    assert require_user_agent(ok) == "Jane jane@example.com"
```

Fichero `tests/test_http.py`:

```python
from datetime import date, timedelta

import pytest

from valor.http import CachedFetcher, FetchError, OfflineMiss, seed_cache


class FakeNet:
    def __init__(self, status=200, body=b'{"a": 1}'):
        self.calls = []
        self.status, self.body = status, body

    def __call__(self, url, headers):
        self.calls.append((url, headers))
        return self.status, self.body


def make(tmp_path, net, today, **kw):
    return CachedFetcher(tmp_path, user_agent="Jane jane@example.com", transport=net,
                         today=lambda: today, sleep=lambda s: None, **kw)


def test_download_then_cache_hit(tmp_path):
    net, day = FakeNet(), date(2026, 10, 21)
    f = make(tmp_path, net, day)
    first = f.get("https://x/a")
    second = f.get("https://x/a")
    assert (first.from_cache, second.from_cache) == (False, True)
    assert len(net.calls) == 1
    assert net.calls[0][1]["User-Agent"] == "Jane jane@example.com"
    assert f.get_json("https://x/a") == {"a": 1}


def test_stale_entry_is_refreshed_after_seven_days(tmp_path):
    net = FakeNet()
    make(tmp_path, net, date(2026, 10, 1)).get("https://x/a")
    later = make(tmp_path, net, date(2026, 10, 9))  # 8 days
    assert later.get("https://x/a").from_cache is False
    assert len(net.calls) == 2


def test_entry_exactly_seven_days_old_is_still_fresh(tmp_path):
    net = FakeNet()
    make(tmp_path, net, date(2026, 10, 1)).get("https://x/a")
    same = make(tmp_path, net, date(2026, 10, 1) + timedelta(days=7))
    assert same.get("https://x/a").from_cache is True


def test_immutable_entries_never_go_stale(tmp_path):
    net = FakeNet()
    make(tmp_path, net, date(2020, 1, 1)).get("https://x/doc", max_age_days=None)
    assert make(tmp_path, net, date(2026, 1, 1)).get("https://x/doc", max_age_days=None).from_cache


def test_offline_never_touches_the_network_and_serves_stale(tmp_path):
    net = FakeNet()
    seed_cache(tmp_path, "https://x/a", b"{}", "2020-01-01")
    f = make(tmp_path, net, date(2026, 10, 21), offline=True)
    assert f.get("https://x/a").from_cache is True  # stale but offline: frozen fixture
    with pytest.raises(OfflineMiss):
        f.get("https://x/missing")
    assert net.calls == []


def test_http_error_is_not_cached_and_raises(tmp_path):
    net = FakeNet(status=503)
    f = make(tmp_path, net, date(2026, 10, 21))
    with pytest.raises(FetchError, match="HTTP 503"):
        f.get("https://x/a")
    net.status = 200
    assert f.get("https://x/a").from_cache is False


def test_rate_limit_spaces_network_calls(tmp_path):
    sleeps, clock = [], [0.0]
    f = CachedFetcher(tmp_path, transport=FakeNet(), today=lambda: date(2026, 10, 21),
                      sleep=sleeps.append, monotonic=lambda: clock[0], min_interval=0.1)
    f.get("https://x/1")
    clock[0] = 0.03
    f.get("https://x/2")
    assert sleeps == [pytest.approx(0.07)]


def test_an_offline_miss_is_a_fetch_error(tmp_path):
    f = make(tmp_path, FakeNet(), date(2026, 10, 21), offline=True)
    with pytest.raises(FetchError):
        f.get("https://x/missing")


def test_a_truncated_cache_entry_is_a_clear_fetch_error_not_a_traceback(tmp_path):
    f = make(tmp_path, FakeNet(body=b'{"a": '), date(2026, 10, 21))
    with pytest.raises(FetchError, match="not valid JSON"):
        f.get_json("https://x/a")


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_points_at_the_user_agent_and_is_not_cached(tmp_path, status):
    net = FakeNet(status=status)
    f = make(tmp_path, net, date(2026, 10, 21))
    with pytest.raises(FetchError, match="VALOR_SEC_USER_AGENT"):
        f.get("https://x/a")
    with pytest.raises(FetchError):
        f.get("https://x/a")
    assert len(net.calls) == 2  # nothing cached, nothing hidden
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_config.py tests/test_http.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.config'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/config.py`:

```python
"""Local configuration. Secrets and contact data live outside the repo, never in it."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


class ConfigError(Exception):
    """A required local setting is missing or invalid."""


@dataclass(frozen=True)
class Config:
    data_dir: Path
    sec_user_agent: str | None = None
    offline: bool = False

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "valor.sqlite"

    @property
    def docs_dir(self) -> Path:
        return self.data_dir / "documents"


def default_config_file() -> Path:
    return Path.home() / ".config" / "valor" / "config.toml"


def load_config(env: Mapping[str, str] | None = None, config_file: Path | None = None) -> Config:
    """Environment wins over the config file. Keys: sec_user_agent, data_dir, offline."""
    env = os.environ if env is None else env
    file_values: dict[str, object] = {}
    path = config_file if config_file is not None else default_config_file()
    if path.is_file():
        file_values = tomllib.loads(path.read_text(encoding="utf-8"))

    data_dir = env.get("VALOR_DATA_DIR") or file_values.get("data_dir")
    user_agent = env.get("VALOR_SEC_USER_AGENT") or file_values.get("sec_user_agent")
    offline = env.get("VALOR_OFFLINE")
    return Config(
        data_dir=Path(str(data_dir)).expanduser() if data_dir
        else Path.home() / ".local" / "share" / "valor",
        sec_user_agent=str(user_agent) if user_agent else None,
        offline=(offline == "1") if offline is not None else bool(file_values.get("offline")),
    )


def require_user_agent(config: Config) -> str:
    """The SEC requires a descriptive User-Agent with a contact address."""
    ua = config.sec_user_agent
    if not ua or "@" not in ua:
        raise ConfigError(
            "SEC needs a descriptive User-Agent with a contact address. Set "
            "VALOR_SEC_USER_AGENT (or sec_user_agent in ~/.config/valor/config.toml), "
            'e.g. "Jane Doe jane@example.com". It is never stored in the repo.'
        )
    return ua
```

Fichero `src/valor/http.py`:

```python
"""Disk-cached HTTP fetcher. Frozen fixtures are simply a pre-filled cache read offline."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import httpx

Transport = Callable[[str, dict[str, str]], tuple[int, bytes]]


class FetchError(Exception):
    """The source answered with an error or could not be reached."""


class OfflineMiss(FetchError):
    """Offline mode and the URL is not in the cache."""


@dataclass(frozen=True)
class Fetched:
    url: str
    body: bytes
    fetched_on: date
    from_cache: bool


def cache_key(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:40]


def _httpx_transport(url: str, headers: dict[str, str]) -> tuple[int, bytes]:
    try:
        r = httpx.get(url, headers=headers, timeout=60.0, follow_redirects=True)
    except httpx.HTTPError as exc:
        raise FetchError(f"{url}: {exc}") from exc
    return r.status_code, r.content


class CachedFetcher:
    """GET with an on-disk cache that remembers the fetch date.

    ``max_age_days=None`` means the entry never goes stale (immutable filings).
    Offline mode never touches the network: a miss raises ``OfflineMiss``.
    """

    def __init__(
        self,
        cache_dir: Path,
        *,
        user_agent: str | None = None,
        offline: bool = False,
        min_interval: float = 0.11,  # SEC allows 10 requests per second
        transport: Transport = _httpx_transport,
        today: Callable[[], date] = date.today,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ):
        self.cache_dir = Path(cache_dir)
        self.user_agent = user_agent
        self.offline = offline
        self.min_interval = min_interval
        self._transport = transport
        self._today = today
        self._sleep = sleep
        self._monotonic = monotonic
        self._last_call: float | None = None

    def _paths(self, url: str) -> tuple[Path, Path]:
        key = cache_key(url)
        return self.cache_dir / f"{key}.body", self.cache_dir / f"{key}.meta.json"

    def get(self, url: str, *, max_age_days: int | None = 7) -> Fetched:
        body_path, meta_path = self._paths(url)
        if body_path.is_file() and meta_path.is_file():
            fetched_on = date.fromisoformat(json.loads(meta_path.read_text())["fetched_on"])
            fresh = max_age_days is None or (self._today() - fetched_on).days <= max_age_days
            if self.offline or fresh:
                return Fetched(url, body_path.read_bytes(), fetched_on, True)
        if self.offline:
            raise OfflineMiss(url)
        return self._download(url, body_path, meta_path)

    def get_json(self, url: str, *, max_age_days: int | None = 7) -> object:
        got = self.get(url, max_age_days=max_age_days)
        try:
            return json.loads(got.body)
        except ValueError as exc:  # truncated download, or an HTML page where JSON was expected
            raise FetchError(f"{url}: the body is not valid JSON ({exc}); delete the cache entry "
                             f"(fetched {got.fetched_on}) and retry") from exc

    def _download(self, url: str, body_path: Path, meta_path: Path) -> Fetched:
        headers = {"Accept-Encoding": "gzip, deflate"}
        if self.user_agent:
            headers["User-Agent"] = self.user_agent
        if self._last_call is not None:
            wait = self.min_interval - (self._monotonic() - self._last_call)
            if wait > 0:
                self._sleep(wait)
        self._last_call = self._monotonic()
        status, body = self._transport(url, headers)
        if status in (403, 429):
            raise FetchError(f"{url}: HTTP {status}; the source refused the request (check "
                             "VALOR_SEC_USER_AGENT, and do not retry in a loop)")
        if status != 200:
            raise FetchError(f"{url}: HTTP {status}")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        body_path.write_bytes(body)
        fetched_on = self._today()
        meta_path.write_text(json.dumps({"url": url, "fetched_on": fetched_on.isoformat()}))
        return Fetched(url, body, fetched_on, False)


def seed_cache(cache_dir: Path, url: str, body: bytes, fetched_on: str) -> None:
    """Write one entry of a frozen cache (used to build fixtures)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = cache_key(url)
    (cache_dir / f"{key}.body").write_bytes(body)
    (cache_dir / f"{key}.meta.json").write_text(
        json.dumps({"url": url, "fetched_on": fetched_on}))
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_config.py tests/test_http.py -q
.venv/bin/ruff check .
```

Esperado: `15 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/config.py src/valor/http.py tests/test_config.py tests/test_http.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: local config and cached fetcher"
```

### Task 9: Plan de cuentas y mapeo US GAAP

El plan de cuentas es dato, no código: un fichero TOML versionado. Los candidatos de una línea deben ser **sinónimos verdaderos** (dos con valores distintos para el mismo periodo = `conflict`, no se elige). `sign = -1` marca los pagos del flujo de caja, que se etiquetan en positivo y se guardan en negativo. Las 80 líneas y su orden salen de la spec ampliada (decisión 1 del plan); las líneas sin candidato (`amort_other`, `other_finance_costs`) existen para los planes siguientes.

**Files:**
- Create: `src/valor/chart.py`, `src/valor/data/chart.toml`, `src/valor/data/mapping_us_gaap.toml`
- Test: `tests/test_chart.py`

**Interfaces:**
- Consumes: nada.
- Produces: `ChartLine(id, statement, kind, unit, label, liquid)`, `Chart(version, lines)` con `line(id)` e `ids()`, `Candidate(concept, sign, judgement)`, `Mapping(version, taxonomy, options, candidates)` con `for_line(id)`, `load_chart()`, `load_mapping(name, chart)`, `load_us_gaap()`, `ChartError`. Estados `is`/`bs`/`cf`; tipos `flow`/`instant`; unidades `currency`/`shares`/`per_share`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_chart.py`:

```python
import pytest

from valor.chart import Chart, ChartError, ChartLine, load_chart, load_us_gaap


def test_chart_loads_with_unique_ids_and_valid_attributes():
    chart = load_chart()
    assert len(chart.lines) >= 70
    assert chart.line("revenue").statement == "is"
    assert chart.line("cash").kind == "instant"
    assert chart.line("eps_diluted").unit == "per_share"
    assert {x.id for x in chart.lines if x.liquid} == {"liquid_investments", "marketable_current"}


def test_us_gaap_mapping_targets_only_known_lines_and_qualifies_concepts():
    chart, mapping = load_us_gaap()
    assert set(mapping.candidates) <= set(chart.ids())
    first = mapping.for_line("revenue")[0]
    assert first.concept == "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
    # cash-flow payments are stored negative
    assert mapping.for_line("capex_ppe")[0].sign == -1
    assert mapping.for_line("buybacks")[0].sign == -1
    assert mapping.for_line("cfo")[0].sign == 1
    # broad labels used as highly liquid carry the judgement flag
    assert all(c.judgement for c in mapping.for_line("marketable_current"))
    assert mapping.options["net_change_cash_includes_fx"] is True


def test_every_chart_line_is_mapped_or_explicitly_empty():
    chart, mapping = load_us_gaap()
    assert set(chart.ids()) == set(mapping.candidates)


def test_duplicate_chart_line_is_rejected():
    line = ChartLine("a", "is", "flow", "currency", "A")
    with pytest.raises(ChartError):
        Chart("x", (line, line))


def test_invalid_attributes_are_rejected():
    with pytest.raises(ChartError):
        Chart("x", (ChartLine("a", "zz", "flow", "currency", "A"),))
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_chart.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.chart'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/chart.py`:

```python
"""The common chart of accounts and the versioned concept mapping onto it."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from importlib import resources
from typing import Any

STATEMENTS = ("is", "bs", "cf")
KINDS = ("flow", "instant")
UNITS = ("currency", "shares", "per_share")


class ChartError(ValueError):
    """The chart or a mapping table is inconsistent."""


@dataclass(frozen=True)
class ChartLine:
    id: str
    statement: str
    kind: str
    unit: str
    label: str
    liquid: bool = False


@dataclass(frozen=True)
class Candidate:
    concept: str  # qualified, e.g. "us-gaap:Revenues"
    sign: int = 1
    judgement: bool = False


@dataclass(frozen=True)
class Chart:
    version: str
    lines: tuple[ChartLine, ...]

    def __post_init__(self) -> None:
        ids = [line.id for line in self.lines]
        if len(ids) != len(set(ids)):
            raise ChartError("duplicate chart line ids")
        for line in self.lines:
            if line.statement not in STATEMENTS or line.kind not in KINDS or line.unit not in UNITS:
                raise ChartError(f"invalid attributes on chart line {line.id}")

    def line(self, line_id: str) -> ChartLine:
        for line in self.lines:
            if line.id == line_id:
                return line
        raise KeyError(line_id)

    def ids(self) -> list[str]:
        return [line.id for line in self.lines]


@dataclass(frozen=True)
class Mapping:
    version: str
    taxonomy: str
    options: dict[str, Any]
    candidates: dict[str, tuple[Candidate, ...]]

    def for_line(self, line_id: str) -> tuple[Candidate, ...]:
        return self.candidates.get(line_id, ())


def _read(name: str) -> dict[str, Any]:
    text = resources.files("valor.data").joinpath(name).read_text(encoding="utf-8")
    return tomllib.loads(text)


def load_chart() -> Chart:
    data = _read("chart.toml")
    lines = tuple(ChartLine(**raw) for raw in data["lines"])
    return Chart(version=data["version"], lines=lines)


def load_mapping(name: str, chart: Chart) -> Mapping:
    data = _read(name)
    taxonomy = data["taxonomy"]
    candidates: dict[str, tuple[Candidate, ...]] = {}
    for line_id, spec in data["line"].items():
        if line_id not in chart.ids():
            raise ChartError(f"mapping {name} targets unknown chart line {line_id}")
        seen: set[str] = set()
        built = []
        for raw in spec["candidates"]:
            concept = f"{taxonomy}:{raw['concept']}"
            if concept in seen:
                raise ChartError(f"{concept} listed twice for {line_id}")
            seen.add(concept)
            sign = raw.get("sign", 1)
            if sign not in (1, -1):
                raise ChartError(f"{concept}: sign must be 1 or -1")
            built.append(Candidate(concept, sign, bool(raw.get("judgement", False))))
        candidates[line_id] = tuple(built)
    options = {k: v for k, v in data.items() if k not in ("line", "version", "taxonomy")}
    return Mapping(data["version"], taxonomy, options, candidates)


def load_us_gaap(chart: Chart | None = None) -> tuple[Chart, Mapping]:
    chart = chart or load_chart()
    return chart, load_mapping("mapping_us_gaap.toml", chart)
```

Fichero `src/valor/data/chart.toml`:

```toml
# Common chart of accounts: one entry per figure the engine stores.
# kind: flow (a period) or instant (a date). unit: currency | shares | per_share.
# liquid = true marks the lines counted as "highly liquid investments" in the EV.
# Cash-flow outflows are stored negative (the sign lives in the mapping tables).

version = "2026.1"

lines = [
  { id = "revenue", statement = "is", kind = "flow", unit = "currency", label = "Revenue" },
  { id = "cost_of_sales", statement = "is", kind = "flow", unit = "currency", label = "Cost of sales" },
  { id = "gross_profit", statement = "is", kind = "flow", unit = "currency", label = "Gross profit" },
  { id = "sga", statement = "is", kind = "flow", unit = "currency", label = "Selling, general and administrative" },
  { id = "rnd", statement = "is", kind = "flow", unit = "currency", label = "Research and development" },
  { id = "dep_ppe", statement = "is", kind = "flow", unit = "currency", label = "Depreciation of PP&E" },
  { id = "dep_rou", statement = "is", kind = "flow", unit = "currency", label = "Depreciation of right-of-use assets" },
  { id = "amort_acquired_intangibles", statement = "is", kind = "flow", unit = "currency", label = "Amortisation of acquired intangibles" },
  { id = "amort_other", statement = "is", kind = "flow", unit = "currency", label = "Other amortisation" },
  { id = "da_total", statement = "cf", kind = "flow", unit = "currency", label = "Depreciation and amortisation (combined)" },
  { id = "other_operating", statement = "is", kind = "flow", unit = "currency", label = "Other operating items" },
  { id = "ebit", statement = "is", kind = "flow", unit = "currency", label = "EBIT (operating profit)" },
  { id = "interest_expense_debt", statement = "is", kind = "flow", unit = "currency", label = "Interest expense on financial debt" },
  { id = "lease_interest", statement = "is", kind = "flow", unit = "currency", label = "Lease interest" },
  { id = "other_finance_costs", statement = "is", kind = "flow", unit = "currency", label = "Other finance costs" },
  { id = "finance_income", statement = "is", kind = "flow", unit = "currency", label = "Finance income" },
  { id = "associates_share", statement = "is", kind = "flow", unit = "currency", label = "Share of associates" },
  { id = "pretax_profit", statement = "is", kind = "flow", unit = "currency", label = "Pre-tax profit" },
  { id = "income_tax", statement = "is", kind = "flow", unit = "currency", label = "Income tax" },
  { id = "discontinued_ops", statement = "is", kind = "flow", unit = "currency", label = "Discontinued operations" },
  { id = "net_profit", statement = "is", kind = "flow", unit = "currency", label = "Net profit" },
  { id = "minorities_pl", statement = "is", kind = "flow", unit = "currency", label = "Profit attributable to minorities" },
  { id = "net_profit_attrib", statement = "is", kind = "flow", unit = "currency", label = "Net profit attributable" },
  { id = "eps_basic", statement = "is", kind = "flow", unit = "per_share", label = "Basic EPS" },
  { id = "eps_diluted", statement = "is", kind = "flow", unit = "per_share", label = "Diluted EPS" },
  { id = "shares_basic", statement = "is", kind = "flow", unit = "shares", label = "Weighted shares, basic" },
  { id = "shares_diluted", statement = "is", kind = "flow", unit = "shares", label = "Weighted shares, diluted" },
  { id = "dps", statement = "is", kind = "flow", unit = "per_share", label = "Dividends per share" },
  { id = "cash", statement = "bs", kind = "instant", unit = "currency", label = "Cash and equivalents" },
  { id = "liquid_investments", statement = "bs", kind = "instant", unit = "currency", label = "Deposits, bills, money-market funds", liquid = true },
  { id = "marketable_current", statement = "bs", kind = "instant", unit = "currency", label = "Marketable securities, current", liquid = true },
  { id = "marketable_noncurrent", statement = "bs", kind = "instant", unit = "currency", label = "Marketable securities, non-current" },
  { id = "trade_receivables", statement = "bs", kind = "instant", unit = "currency", label = "Trade receivables" },
  { id = "inventories", statement = "bs", kind = "instant", unit = "currency", label = "Inventories" },
  { id = "other_current_assets", statement = "bs", kind = "instant", unit = "currency", label = "Other current assets" },
  { id = "total_current_assets", statement = "bs", kind = "instant", unit = "currency", label = "Total current assets" },
  { id = "ppe_net", statement = "bs", kind = "instant", unit = "currency", label = "PP&E, net" },
  { id = "ppe_gross", statement = "bs", kind = "instant", unit = "currency", label = "PP&E, gross" },
  { id = "rou_assets", statement = "bs", kind = "instant", unit = "currency", label = "Right-of-use assets" },
  { id = "goodwill", statement = "bs", kind = "instant", unit = "currency", label = "Goodwill" },
  { id = "other_intangibles", statement = "bs", kind = "instant", unit = "currency", label = "Other intangibles" },
  { id = "associates_investments", statement = "bs", kind = "instant", unit = "currency", label = "Investments in associates" },
  { id = "other_noncurrent_assets", statement = "bs", kind = "instant", unit = "currency", label = "Other non-current assets" },
  { id = "total_assets", statement = "bs", kind = "instant", unit = "currency", label = "Total assets" },
  { id = "trade_payables", statement = "bs", kind = "instant", unit = "currency", label = "Trade payables" },
  { id = "st_debt", statement = "bs", kind = "instant", unit = "currency", label = "Short-term financial debt" },
  { id = "lease_current", statement = "bs", kind = "instant", unit = "currency", label = "Current lease liabilities" },
  { id = "other_current_liabilities", statement = "bs", kind = "instant", unit = "currency", label = "Other current liabilities" },
  { id = "total_current_liabilities", statement = "bs", kind = "instant", unit = "currency", label = "Total current liabilities" },
  { id = "lt_debt", statement = "bs", kind = "instant", unit = "currency", label = "Long-term financial debt" },
  { id = "lease_noncurrent", statement = "bs", kind = "instant", unit = "currency", label = "Non-current lease liabilities" },
  { id = "pension_deficit", statement = "bs", kind = "instant", unit = "currency", label = "Pension deficit" },
  { id = "provisions", statement = "bs", kind = "instant", unit = "currency", label = "Provisions" },
  { id = "other_noncurrent_liabilities", statement = "bs", kind = "instant", unit = "currency", label = "Other non-current liabilities" },
  { id = "total_liabilities", statement = "bs", kind = "instant", unit = "currency", label = "Total liabilities" },
  { id = "equity_attrib", statement = "bs", kind = "instant", unit = "currency", label = "Equity attributable" },
  { id = "minorities_bs", statement = "bs", kind = "instant", unit = "currency", label = "Minorities" },
  { id = "total_equity", statement = "bs", kind = "instant", unit = "currency", label = "Total equity" },
  { id = "total_liabilities_and_equity", statement = "bs", kind = "instant", unit = "currency", label = "Total liabilities and equity" },
  { id = "shares_issued", statement = "bs", kind = "instant", unit = "shares", label = "Shares issued" },
  { id = "treasury_shares", statement = "bs", kind = "instant", unit = "shares", label = "Treasury shares" },
  { id = "cfo", statement = "cf", kind = "flow", unit = "currency", label = "Cash from operations" },
  { id = "sbc", statement = "cf", kind = "flow", unit = "currency", label = "Stock-based compensation" },
  { id = "capex_ppe", statement = "cf", kind = "flow", unit = "currency", label = "Capex, PP&E" },
  { id = "capex_intangibles", statement = "cf", kind = "flow", unit = "currency", label = "Capex, intangibles" },
  { id = "acquisitions", statement = "cf", kind = "flow", unit = "currency", label = "Acquisitions net of cash" },
  { id = "disposals", statement = "cf", kind = "flow", unit = "currency", label = "Disposals of PP&E" },
  { id = "other_investing", statement = "cf", kind = "flow", unit = "currency", label = "Other investing" },
  { id = "cfi", statement = "cf", kind = "flow", unit = "currency", label = "Cash from investing" },
  { id = "dividends_paid", statement = "cf", kind = "flow", unit = "currency", label = "Dividends paid" },
  { id = "buybacks", statement = "cf", kind = "flow", unit = "currency", label = "Buybacks" },
  { id = "share_issuance", statement = "cf", kind = "flow", unit = "currency", label = "Share issuance" },
  { id = "debt_issued", statement = "cf", kind = "flow", unit = "currency", label = "Debt issued" },
  { id = "debt_repaid", statement = "cf", kind = "flow", unit = "currency", label = "Debt repaid" },
  { id = "lease_principal_paid", statement = "cf", kind = "flow", unit = "currency", label = "Lease principal paid" },
  { id = "interest_paid", statement = "cf", kind = "flow", unit = "currency", label = "Interest paid" },
  { id = "cff", statement = "cf", kind = "flow", unit = "currency", label = "Cash from financing" },
  { id = "fx_effect", statement = "cf", kind = "flow", unit = "currency", label = "FX effect on cash" },
  { id = "net_change_cash", statement = "cf", kind = "flow", unit = "currency", label = "Net change in cash" },
  { id = "cash_cf", statement = "cf", kind = "instant", unit = "currency", label = "Cash incl. restricted (cash-flow statement)" },
]
```

Fichero `src/valor/data/mapping_us_gaap.toml`:

```toml
# US GAAP candidate concepts per chart line, in order of preference.
# Candidates of one line must be true synonyms: two of them with different values for the same
# period is reported as a conflict, never resolved silently. A line that is the sum of several
# concepts is NOT expressed here (sum rules arrive with the metrics plan).
# sign = -1 for cash-flow payments (tagged positive, stored negative).
# judgement = true when using that concept as the line is itself a judgement.

version = "2026.1"
taxonomy = "us-gaap"
net_change_cash_includes_fx = true

[line.revenue]
candidates = [
  { concept = "RevenueFromContractWithCustomerExcludingAssessedTax" },
  { concept = "Revenues" },
  { concept = "SalesRevenueNet" },
  { concept = "RevenueFromContractWithCustomerIncludingAssessedTax" },
  { concept = "SalesRevenueGoodsNet" },
]
[line.cost_of_sales]
candidates = [{ concept = "CostOfRevenue" }, { concept = "CostOfGoodsAndServicesSold" }, { concept = "CostOfGoodsSold" }]
[line.gross_profit]
candidates = [{ concept = "GrossProfit" }]
[line.sga]
candidates = [{ concept = "SellingGeneralAndAdministrativeExpense" }]
[line.rnd]
candidates = [{ concept = "ResearchAndDevelopmentExpense" }, { concept = "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost" }]
[line.dep_ppe]
candidates = [{ concept = "Depreciation" }]
[line.dep_rou]
candidates = [{ concept = "FinanceLeaseRightOfUseAssetAmortization" }]
[line.amort_acquired_intangibles]
candidates = [{ concept = "AmortizationOfIntangibleAssets" }]
[line.amort_other]
candidates = []
[line.da_total]
candidates = [{ concept = "DepreciationDepletionAndAmortization" }, { concept = "DepreciationAndAmortization" }]
[line.other_operating]
candidates = [{ concept = "OtherOperatingIncomeExpenseNet" }]
[line.ebit]
candidates = [{ concept = "OperatingIncomeLoss" }]
[line.interest_expense_debt]
candidates = [{ concept = "InterestExpense" }, { concept = "InterestExpenseDebt" }]
[line.lease_interest]
candidates = [{ concept = "FinanceLeaseInterestExpense" }]
[line.other_finance_costs]
candidates = []
[line.finance_income]
candidates = [{ concept = "InvestmentIncomeInterest" }, { concept = "InterestAndOtherIncome" }]
[line.associates_share]
candidates = [{ concept = "IncomeLossFromEquityMethodInvestments" }]
[line.pretax_profit]
candidates = [
  { concept = "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest" },
  { concept = "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments" },
]
[line.income_tax]
candidates = [{ concept = "IncomeTaxExpenseBenefit" }]
[line.discontinued_ops]
candidates = [{ concept = "IncomeLossFromDiscontinuedOperationsNetOfTax" }, { concept = "IncomeLossFromDiscontinuedOperationsNetOfTaxAttributableToReportingEntity" }]
[line.net_profit]
candidates = [{ concept = "ProfitLoss" }]
[line.minorities_pl]
candidates = [{ concept = "NetIncomeLossAttributableToNoncontrollingInterest" }]
[line.net_profit_attrib]
candidates = [{ concept = "NetIncomeLoss" }]
[line.eps_basic]
candidates = [{ concept = "EarningsPerShareBasic" }, { concept = "EarningsPerShareBasicAndDiluted" }]
[line.eps_diluted]
candidates = [{ concept = "EarningsPerShareDiluted" }, { concept = "EarningsPerShareBasicAndDiluted" }]
[line.shares_basic]
candidates = [{ concept = "WeightedAverageNumberOfSharesOutstandingBasic" }, { concept = "WeightedAverageNumberOfSharesOutstandingBasicAndDiluted" }]
[line.shares_diluted]
candidates = [{ concept = "WeightedAverageNumberOfDilutedSharesOutstanding" }, { concept = "WeightedAverageNumberOfSharesOutstandingBasicAndDiluted" }]
[line.dps]
candidates = [{ concept = "CommonStockDividendsPerShareDeclared" }]

[line.cash]
candidates = [{ concept = "CashAndCashEquivalentsAtCarryingValue" }]
[line.liquid_investments]
candidates = [{ concept = "ShortTermInvestments", judgement = true }, { concept = "OtherShortTermInvestments", judgement = true }]
[line.marketable_current]
candidates = [{ concept = "MarketableSecuritiesCurrent", judgement = true }, { concept = "AvailableForSaleSecuritiesDebtSecuritiesCurrent", judgement = true }]
[line.marketable_noncurrent]
candidates = [{ concept = "MarketableSecuritiesNoncurrent" }, { concept = "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent" }]
[line.trade_receivables]
candidates = [{ concept = "AccountsReceivableNetCurrent" }]
[line.inventories]
candidates = [{ concept = "InventoryNet" }]
[line.other_current_assets]
candidates = [{ concept = "OtherAssetsCurrent" }]
[line.total_current_assets]
candidates = [{ concept = "AssetsCurrent" }]
[line.ppe_net]
candidates = [{ concept = "PropertyPlantAndEquipmentNet" }]
[line.ppe_gross]
candidates = [{ concept = "PropertyPlantAndEquipmentGross" }]
[line.rou_assets]
candidates = [{ concept = "OperatingLeaseRightOfUseAsset" }]
[line.goodwill]
candidates = [{ concept = "Goodwill" }]
[line.other_intangibles]
candidates = [{ concept = "IntangibleAssetsNetExcludingGoodwill" }, { concept = "FiniteLivedIntangibleAssetsNet" }]
[line.associates_investments]
candidates = [{ concept = "EquityMethodInvestments" }]
[line.other_noncurrent_assets]
candidates = [{ concept = "OtherAssetsNoncurrent" }]
[line.total_assets]
candidates = [{ concept = "Assets" }]
[line.trade_payables]
candidates = [{ concept = "AccountsPayableCurrent" }]
[line.st_debt]
candidates = [{ concept = "DebtCurrent" }]
[line.lease_current]
candidates = [{ concept = "OperatingLeaseLiabilityCurrent" }]
[line.other_current_liabilities]
candidates = [{ concept = "OtherLiabilitiesCurrent" }]
[line.total_current_liabilities]
candidates = [{ concept = "LiabilitiesCurrent" }]
[line.lt_debt]
candidates = [{ concept = "LongTermDebtNoncurrent" }]
[line.lease_noncurrent]
candidates = [{ concept = "OperatingLeaseLiabilityNoncurrent" }]
[line.pension_deficit]
candidates = [{ concept = "DefinedBenefitPensionPlanLiabilitiesNoncurrent" }]
[line.provisions]
candidates = []
[line.other_noncurrent_liabilities]
candidates = [{ concept = "OtherLiabilitiesNoncurrent" }]
[line.total_liabilities]
candidates = [{ concept = "Liabilities" }]
[line.equity_attrib]
candidates = [{ concept = "StockholdersEquity" }]
[line.minorities_bs]
candidates = [{ concept = "MinorityInterest" }]
[line.total_equity]
candidates = [{ concept = "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest" }]
[line.total_liabilities_and_equity]
candidates = [{ concept = "LiabilitiesAndStockholdersEquity" }]
[line.shares_issued]
candidates = [{ concept = "CommonStockSharesIssued" }]
[line.treasury_shares]
candidates = [{ concept = "TreasuryStockCommonShares" }, { concept = "TreasuryStockShares" }]

[line.cfo]
candidates = [{ concept = "NetCashProvidedByUsedInOperatingActivities" }, { concept = "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations" }]
[line.sbc]
candidates = [{ concept = "ShareBasedCompensation" }]
[line.capex_ppe]
candidates = [{ concept = "PaymentsToAcquirePropertyPlantAndEquipment", sign = -1 }, { concept = "PaymentsToAcquireProductiveAssets", sign = -1 }]
[line.capex_intangibles]
candidates = [{ concept = "PaymentsToAcquireIntangibleAssets", sign = -1 }]
[line.acquisitions]
candidates = [{ concept = "PaymentsToAcquireBusinessesNetOfCashAcquired", sign = -1 }]
[line.disposals]
candidates = [{ concept = "ProceedsFromSaleOfPropertyPlantAndEquipment" }]
[line.other_investing]
candidates = [{ concept = "PaymentsForProceedsFromOtherInvestingActivities", sign = -1 }]
[line.cfi]
candidates = [{ concept = "NetCashProvidedByUsedInInvestingActivities" }, { concept = "NetCashProvidedByUsedInInvestingActivitiesContinuingOperations" }]
[line.dividends_paid]
candidates = [{ concept = "PaymentsOfDividends", sign = -1 }, { concept = "PaymentsOfDividendsCommonStock", sign = -1 }]
[line.buybacks]
candidates = [{ concept = "PaymentsForRepurchaseOfCommonStock", sign = -1 }]
[line.share_issuance]
candidates = [{ concept = "ProceedsFromIssuanceOfCommonStock" }]
[line.debt_issued]
candidates = [{ concept = "ProceedsFromIssuanceOfLongTermDebt" }]
[line.debt_repaid]
candidates = [{ concept = "RepaymentsOfLongTermDebt", sign = -1 }]
[line.lease_principal_paid]
candidates = [{ concept = "FinanceLeasePrincipalPayments", sign = -1 }]
[line.interest_paid]
candidates = [{ concept = "InterestPaidNet", sign = -1 }, { concept = "InterestPaid", sign = -1 }]
[line.cff]
candidates = [{ concept = "NetCashProvidedByUsedInFinancingActivities" }, { concept = "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations" }]
[line.fx_effect]
candidates = [{ concept = "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents" }, { concept = "EffectOfExchangeRateOnCashAndCashEquivalents" }]
[line.net_change_cash]
candidates = [{ concept = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect" }, { concept = "CashAndCashEquivalentsPeriodIncreaseDecrease" }]
[line.cash_cf]
candidates = [{ concept = "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents" }]
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_chart.py -q
.venv/bin/ruff check .
```

Esperado: `5 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/chart.py src/valor/data tests/test_chart.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: chart of accounts and US GAAP mapping"
```

### Task 10: Acceso a la SEC: tickers, submissions, companyfacts

`tests/factories.py` construye empresas **sintéticas** con la forma exacta de las cargas de la SEC (Acme Corp, ejercicio que acaba el 30 de septiembre, años 2019–2021; nunca cifras reales). Se crea aquí completo porque lo usan las tareas 10 a 18. **Review Focus 1**: GOOG y GOOGL, mismo CIK, son una sola empresa, mientras que dos CIK distintos que casan con el nombre sí son ambiguos y nunca se elige uno.

**Files:**
- Create: `src/valor/sec/client.py`, `src/valor/sec/facts.py`
- Test: `tests/factories.py` (apoyo de pruebas), `tests/test_sec_client.py`

**Interfaces:**
- Consumes: `CachedFetcher`, `seed_cache` (Task 8).
- Produces: `SecClient(fetcher)` con `candidates(query) -> list[Candidate(cik, name, tickers)]`, `submissions(cik) -> Submissions(cik, name, tickers, sic, sic_description, filings, fetched_on)` (con `annual_filings()`; sigue las páginas de archivo), `companyfacts(cik) -> (bytes, date)`; `Filing(accession, form, filed, report_date, primary_document)`; `document_url(cik, filing)`; `is_financial_sic(sic)`; `pad_cik`; `ANNUAL_FORMS`; `UnsupportedQuery` (un ISIN se rechaza con mensaje claro hasta el Plan 3); `RawFact(concept, unit, start, end, value, accession, form, filed, fy, fp)` y `parse_companyfacts(body) -> (name, list[RawFact])`. En `tests/factories.py`: `seed_acme`, `seed_sec`, `seed_tickers`, `facts_payload`, `submissions_payload`, `acme_rows` y los datos de Acme Corp.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/factories.py`:

```python
"""Hand-built, SEC-shaped payloads for tests (synthetic companies, never real figures)."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from valor.http import seed_cache
from valor.sec.client import URL_FACTS, URL_SUBMISSIONS, URL_TICKERS


def facts_payload(cik: int, name: str, rows: list[dict[str, Any]]) -> bytes:
    """rows: dicts with taxonomy, concept, unit, start, end, val, accn, form, filed, fy, fp."""
    tree: dict[str, dict[str, dict[str, list]]] = defaultdict(lambda: defaultdict(
        lambda: defaultdict(list)))
    for r in rows:
        entry = {"end": r["end"], "val": r["val"], "accn": r["accn"], "fy": r["fy"],
                 "fp": r.get("fp", "FY"), "form": r.get("form", "10-K"), "filed": r["filed"]}
        if r.get("start"):
            entry["start"] = r["start"]
        tree[r.get("taxonomy", "us-gaap")][r["concept"]][r["unit"]].append(entry)
    facts = {t: {c: {"label": c, "units": dict(u)} for c, u in cs.items()}
             for t, cs in tree.items()}
    return json.dumps({"cik": cik, "entityName": name, "facts": facts}).encode()


def submissions_payload(cik: int, name: str, ticker: str, sic: str,
                        filings: list[dict[str, str]]) -> bytes:
    cols = {k: [f[k] for f in filings] for k in
            ("accessionNumber", "filingDate", "reportDate", "form", "primaryDocument")}
    return json.dumps({"cik": str(cik), "name": name, "tickers": [ticker], "sic": sic,
                       "sicDescription": "synthetic", "filings": {"recent": cols, "files": []}}
                      ).encode()


def tickers_payload(entries: list[tuple[int, str, str]]) -> bytes:
    return json.dumps({str(i): {"cik_str": c, "ticker": t, "title": n}
                       for i, (c, t, n) in enumerate(entries)}).encode()


def seed_sec(cache_dir: Path, *, cik: int, name: str, ticker: str, sic: str,
             facts: bytes, filings: list[dict[str, str]], day: str = "2026-10-21") -> None:
    padded = f"{cik:010d}"
    seed_cache(cache_dir, URL_FACTS.format(cik=padded), facts, day)
    seed_cache(cache_dir, URL_SUBMISSIONS.format(cik=padded),
               submissions_payload(cik, name, ticker, sic, filings), day)


def seed_tickers(cache_dir: Path, entries: list[tuple[int, str, str]], day: str = "2026-10-21"):
    seed_cache(cache_dir, URL_TICKERS, tickers_payload(entries), day)


# ---- a synthetic company: Acme Corp, fiscal year ending 30 September ----------------------

ACME_CIK = 999999
FY_END = {2019: "2019-09-30", 2020: "2020-09-30", 2021: "2021-09-30"}
FY_START = {2019: "2018-10-01", 2020: "2019-10-01", 2021: "2020-10-01"}
ACCN = {2019: "0000999999-19-000001", 2020: "0000999999-20-000001", 2021: "0000999999-21-000001"}
FILED = {2019: "2019-11-01", 2020: "2020-11-01", 2021: "2021-11-01"}
M = 1_000_000
# year -> (revenue, cost of sales, gross profit, assets, liabilities, equity, CFO, CFI, CFF, fx)
ACME = {
    2019: (100 * M, 60 * M, 40 * M, 500 * M, 300 * M, 200 * M, 30 * M, -10 * M, -15 * M, 0),
    2020: (110 * M, 66 * M, 44 * M, 520 * M, 310 * M, 210 * M, 33 * M, -11 * M, -16 * M, 0),
    2021: (120 * M, 72 * M, 48 * M, 560 * M, 330 * M, 230 * M, 36 * M, -12 * M, -17 * M, 1 * M),
}


def acme_rows(*, break_balance: bool = False) -> list[dict[str, Any]]:
    """Every 10-K reports its own year and the earlier comparatives, all stamped with its fy."""
    rows: list[dict[str, Any]] = []
    for filing_year in (2019, 2020, 2021):
        for year in (y for y in (2019, 2020, 2021) if y <= filing_year):
            rev, cos, gp, assets, liab, eq, cfo, cfi, cff, fx = ACME[year]
            if break_balance and year == 2021 and filing_year == 2021:
                eq -= 25 * M  # the balance sheet no longer balances
            common = dict(accn=ACCN[filing_year], fy=filing_year, filed=FILED[filing_year])
            flows = {"Revenues": rev, "CostOfRevenue": cos, "GrossProfit": gp,
                     "NetCashProvidedByUsedInOperatingActivities": cfo,
                     "NetCashProvidedByUsedInInvestingActivities": cfi,
                     "NetCashProvidedByUsedInFinancingActivities": cff,
                     "PaymentsToAcquirePropertyPlantAndEquipment": 8 * M}
            for concept, val in flows.items():
                rows.append(dict(concept=concept, unit="USD", start=FY_START[year],
                                 end=FY_END[year], val=val, **common))
            instants = {"Assets": assets, "Liabilities": liab, "StockholdersEquity": eq,
                        "LiabilitiesAndStockholdersEquity": assets}
            for concept, val in instants.items():
                rows.append(dict(concept=concept, unit="USD", end=FY_END[year], val=val,
                                 **common))
    return rows


ACME_FILINGS = [
    {"accessionNumber": ACCN[y], "filingDate": FILED[y], "reportDate": FY_END[y], "form": "10-K",
     "primaryDocument": f"acme-{FY_END[y].replace('-', '')}.htm"} for y in (2019, 2020, 2021)]


def acme_document_url(year: int) -> str:
    return (f"https://www.sec.gov/Archives/edgar/data/{ACME_CIK}/"
            f"{ACCN[year].replace('-', '')}/acme-{FY_END[year].replace('-', '')}.htm")


def acme_html(year: int, *, inline: bool = True) -> bytes:
    """A tiny 10-K: one section heading and, in inline XBRL, one extension fact (FY2021 only)."""
    ext = ""
    if inline:  # every inline filing tags standard facts too; only FY2021 has an extension
        ext = '<ix:nonFraction name="us-gaap:Revenues" contextRef="FY" unitRef="usd">1</ix:nonFraction>'
    if inline and year == 2021:
        ext += ('<ix:nonFraction name="acme:SubscriptionRevenue" contextRef="FY" unitRef="usd" '
                'scale="6">33</ix:nonFraction>')
    resources = ""
    if inline:
        resources = (
            '<ix:header><ix:resources><xbrli:context id="FY"><xbrli:entity>'
            '<xbrli:identifier scheme="x">1</xbrli:identifier></xbrli:entity><xbrli:period>'
            f'<xbrli:startDate>{FY_START[year]}</xbrli:startDate><xbrli:endDate>{FY_END[year]}'
            '</xbrli:endDate></xbrli:period></xbrli:context><xbrli:unit id="usd"><xbrli:measure>'
            'iso4217:USD</xbrli:measure></xbrli:unit></ix:resources></ix:header>')
    return (
        '<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml" '
        'xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" xmlns:xbrli="http://www.xbrl.org/2003/'
        'instance" xmlns:acme="http://acme.example/x"><body>' + resources +
        f"<h2>Item 1A. Risk Factors</h2><p>Fiscal {year}. {ext}</p></body></html>").encode()


def seed_acme(cache_dir: Path, *, break_balance: bool = False, inline: bool = True,
              sic: str = "3571") -> None:
    seed_tickers(cache_dir, [(ACME_CIK, "ACME", "Acme Corp"), (111, "OTHR", "Other Co")])
    seed_sec(cache_dir, cik=ACME_CIK, name="Acme Corp", ticker="ACME", sic=sic,
             facts=facts_payload(ACME_CIK, "Acme Corp", acme_rows(break_balance=break_balance)),
             filings=ACME_FILINGS)
    for year in (2019, 2020, 2021):
        seed_cache(cache_dir, acme_document_url(year), acme_html(year, inline=inline),
                   "2026-10-21")
```

Fichero `tests/test_sec_client.py`:

```python
from datetime import date

import pytest

from valor.http import CachedFetcher
from valor.sec.client import (
    SecClient,
    UnsupportedQuery,
    document_url,
    is_financial_sic,
    pad_cik,
)
from valor.sec.facts import parse_companyfacts

from factories import facts_payload, seed_sec, seed_tickers

FILINGS = [
    {"accessionNumber": "0000999999-23-000001", "filingDate": "2023-11-01",
     "reportDate": "2023-09-30", "form": "10-K", "primaryDocument": "acme-20230930.htm"},
    {"accessionNumber": "0000999999-23-000002", "filingDate": "2023-11-15",
     "reportDate": "2023-09-30", "form": "10-K/A", "primaryDocument": "acme-20230930a.htm"},
    {"accessionNumber": "0000999999-23-000003", "filingDate": "2023-08-01",
     "reportDate": "2023-06-30", "form": "10-Q", "primaryDocument": "q.htm"},
]


@pytest.fixture
def client(tmp_path):
    seed_tickers(tmp_path, [(999999, "ACME", "Acme Corp"), (111, "GOOGL", "Alphabet Inc."),
                            (111, "GOOG", "Alphabet Inc."), (222, "ACMEB", "Acme Bank Holdings")])
    rows = [{"concept": "Revenues", "unit": "USD", "start": "2022-10-01", "end": "2023-09-30",
             "val": 1000, "accn": "0000999999-23-000001", "fy": 2023, "filed": "2023-11-01"}]
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", rows), filings=FILINGS)
    return SecClient(CachedFetcher(tmp_path, offline=True))


def test_exact_ticker_wins_over_name_matches(client):
    [c] = client.candidates("acme")
    assert (c.cik, c.name) == ("0000999999", "Acme Corp")


def test_name_search_returns_every_match_and_never_picks(client):
    names = [c.name for c in client.candidates("acme")]
    assert names == ["Acme Corp"]  # exact ticker
    names = [c.name for c in client.candidates("Acme")]  # same; now by words:
    both = client.candidates("Acme Bank")
    assert [c.name for c in both] == ["Acme Bank Holdings"]
    assert len(client.candidates("holdings")) == 1
    assert client.candidates("zzz") == []
    assert len(names) == 1


def test_one_candidate_per_cik_with_all_its_tickers(client):
    [c] = client.candidates("alphabet")
    assert c.tickers == ("GOOGL", "GOOG")


def test_isin_is_refused_with_a_clear_message(client):
    with pytest.raises(UnsupportedQuery, match="ISIN"):
        client.candidates("ES0148396007")


def test_submissions_annual_filings_exclude_amendments_and_quarterlies(client):
    sub = client.submissions("999999")
    assert sub.sic == "3571" and sub.name == "Acme Corp"
    [f] = sub.annual_filings()
    assert f.accession == "0000999999-23-000001" and f.report_date == date(2023, 9, 30)
    assert document_url(sub.cik, f) == (
        "https://www.sec.gov/Archives/edgar/data/999999/000099999923000001/acme-20230930.htm")


def test_pad_cik_and_financial_sic():
    assert pad_cik(320193) == "0000320193"
    assert is_financial_sic("6021") and is_financial_sic(6798) and is_financial_sic("6331")
    assert not is_financial_sic("3571") and not is_financial_sic(None) and not is_financial_sic("")
    assert not is_financial_sic("5999") and not is_financial_sic("6800")


def test_parse_companyfacts_keeps_filing_attributes_and_exact_decimals(client):
    body, _ = client.companyfacts("999999")
    name, facts = parse_companyfacts(body)
    assert name == "Acme Corp" and len(facts) == 1
    f = facts[0]
    assert f.concept == "us-gaap:Revenues" and str(f.value) == "1000"
    assert f.fy == 2023 and f.form == "10-K" and f.start == date(2022, 10, 1)


def test_parse_companyfacts_ignores_non_standard_taxonomies():
    body = (b'{"entityName":"X","facts":{"srt":{"A":{"units":{"USD":[{"end":"2023-09-30",'
            b'"val":1,"accn":"a","fy":2023,"fp":"FY","form":"10-K","filed":"2023-11-01"}]}}}}}')
    assert parse_companyfacts(body)[1] == []
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_sec_client.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.sec.client'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/sec/client.py`:

```python
"""SEC EDGAR access: ticker index, submissions and company facts, all through the cache."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

from valor.http import CachedFetcher

URL_TICKERS = "https://www.sec.gov/files/company_tickers.json"
URL_SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik}.json"
URL_SUBMISSIONS_PAGE = "https://data.sec.gov/submissions/{name}"
URL_FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
URL_DOCUMENT = "https://www.sec.gov/Archives/edgar/data/{cik_int}/{accession_nodash}/{document}"

ANNUAL_FORMS = ("10-K", "10-K405", "10-KT", "20-F", "40-F")
_ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


class UnsupportedQuery(ValueError):
    """The query kind is not resolvable by the SEC adapter."""


def pad_cik(cik: int | str) -> str:
    return f"{int(cik):010d}"


def is_financial_sic(sic: str | int | None) -> bool:
    """Banks, brokers, asset managers, insurers, REITs and other investment vehicles.

    The whole 6000-6799 block is out of scope in phase 1; 65xx real-estate operators are
    included on purpose until phase 3 decides about them.
    """
    if sic in (None, ""):
        return False
    return 6000 <= int(sic) <= 6799


@dataclass(frozen=True)
class Candidate:
    cik: str  # 10 digits
    name: str
    tickers: tuple[str, ...]


@dataclass(frozen=True)
class Filing:
    accession: str
    form: str
    filed: date
    report_date: date | None
    primary_document: str

    @property
    def is_annual(self) -> bool:
        return self.form in ANNUAL_FORMS  # amendments (10-K/A) are not annual reports


@dataclass(frozen=True)
class Submissions:
    cik: str
    name: str
    tickers: tuple[str, ...]
    sic: str | None
    sic_description: str | None
    filings: tuple[Filing, ...]
    fetched_on: date

    def annual_filings(self) -> list[Filing]:
        return sorted((f for f in self.filings if f.is_annual), key=lambda f: f.filed)


def document_url(cik: str, filing: Filing) -> str:
    return URL_DOCUMENT.format(
        cik_int=int(cik),
        accession_nodash=filing.accession.replace("-", ""),
        document=filing.primary_document,
    )


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _filings(block: dict[str, list[Any]]) -> list[Filing]:
    out = []
    for i, accession in enumerate(block["accessionNumber"]):
        out.append(Filing(
            accession=accession, form=block["form"][i], filed=date.fromisoformat(block["filingDate"][i]),
            report_date=_date(block["reportDate"][i] or None),
            primary_document=block["primaryDocument"][i],
        ))
    return out


class SecClient:
    def __init__(self, fetcher: CachedFetcher):
        self.fetcher = fetcher

    def candidates(self, query: str) -> list[Candidate]:
        """Resolve a ticker or a name. More than one result means ambiguity: never pick one."""
        q = query.strip()
        if _ISIN.match(q.upper()):
            raise UnsupportedQuery("ISIN lookup is not available yet; use a ticker or a name")
        data = self.fetcher.get_json(URL_TICKERS)
        by_cik: dict[str, dict[str, Any]] = {}
        for row in data.values():  # type: ignore[union-attr]
            entry = by_cik.setdefault(pad_cik(row["cik_str"]),
                                      {"name": row["title"], "tickers": []})
            entry["tickers"].append(row["ticker"])
        exact = [c for c, e in by_cik.items() if q.upper() in (t.upper() for t in e["tickers"])]
        if exact:
            chosen = exact
        else:
            words = q.casefold().split()
            chosen = [c for c, e in by_cik.items()
                      if words and all(w in e["name"].casefold() for w in words)]
        return [Candidate(c, by_cik[c]["name"], tuple(by_cik[c]["tickers"]))
                for c in sorted(chosen, key=lambda c: (len(by_cik[c]["name"]), c))]

    def submissions(self, cik: str) -> Submissions:
        cik = pad_cik(cik)
        first = self.fetcher.get(URL_SUBMISSIONS.format(cik=cik))
        data = json.loads(first.body)
        filings = _filings(data["filings"]["recent"])
        for extra in data["filings"].get("files", []):
            page = self.fetcher.get_json(URL_SUBMISSIONS_PAGE.format(name=extra["name"]))
            filings.extend(_filings(page))  # type: ignore[arg-type]
        return Submissions(
            cik=cik, name=data["name"], tickers=tuple(data.get("tickers", [])),
            sic=data.get("sic") or None, sic_description=data.get("sicDescription") or None,
            filings=tuple(filings), fetched_on=first.fetched_on,
        )

    def companyfacts(self, cik: str) -> tuple[bytes, date]:
        got = self.fetcher.get(URL_FACTS.format(cik=pad_cik(cik)))
        return got.body, got.fetched_on
```

Fichero `src/valor/sec/facts.py`:

```python
"""Parse SEC ``companyfacts`` into flat raw facts. No interpretation happens here."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

TAXONOMIES = ("us-gaap", "ifrs-full", "dei")


@dataclass(frozen=True)
class RawFact:
    concept: str  # qualified: "us-gaap:Revenues"
    unit: str  # "USD", "shares", "USD/shares"...
    start: date | None  # None for instants
    end: date
    value: Decimal
    accession: str
    form: str
    filed: date
    fy: int | None  # describes the FILING, not the fact: never used as the fact's year
    fp: str | None


def parse_companyfacts(body: bytes) -> tuple[str, list[RawFact]]:
    """Return (entity name, facts) for the standard taxonomies in the payload."""
    data = json.loads(body, parse_float=Decimal)
    facts: list[RawFact] = []
    for taxonomy, concepts in data.get("facts", {}).items():
        if taxonomy not in TAXONOMIES:
            continue
        for name, spec in concepts.items():
            for unit, rows in spec.get("units", {}).items():
                for r in rows:
                    facts.append(RawFact(
                        concept=f"{taxonomy}:{name}", unit=unit,
                        start=date.fromisoformat(r["start"]) if r.get("start") else None,
                        end=date.fromisoformat(r["end"]), value=Decimal(r["val"]),
                        accession=r["accn"], form=r["form"],
                        filed=date.fromisoformat(r["filed"]),
                        fy=r.get("fy"), fp=r.get("fp"),
                    ))
    return data.get("entityName", ""), facts
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_sec_client.py -q
.venv/bin/ruff check .
```

Esperado: `8 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/sec tests/factories.py tests/test_sec_client.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: SEC client and companyfacts parser"
```

### Task 11: Años fiscales del emisor y elección de valores

Dos trampas de los datos de la SEC viven aquí. (1) `fy` y `fp` describen el **informe**, no el hecho: la comparativa de 2020 dentro del 10-K de 2021 trae `fy = 2021`. La etiqueta de un periodo se toma del informe anual cuyo propio periodo es ese. (2) Un mismo periodo aparece en varios informes: gana el más reciente; dos valores distintos son una reexpresión (`restated`, con el original); tres o más, `conflict`.

**Files:**
- Create: `src/valor/periods.py`, `src/valor/select.py`
- Test: `tests/test_periods.py`, `tests/test_select.py`

**Interfaces:**
- Consumes: `RawFact`, `ANNUAL_FORMS` (Task 10); `Candidate` (Task 9); `same_value` (Task 6).
- Produces: `is_annual_form(form)`, `is_annual_duration(start, end)` (350–380 días: cubre los años de 52/53 semanas), `YearLabels(own, annual_ends)` con `label(end) -> (año, derivado)`, `build_year_labels(raw_facts) -> YearLabels`; `Obs(concept, value, accession, filed, start)`, `Resolved`, `Selection`, `resolve_filings(observations) -> Resolved` y `select_value(per_candidate) -> Selection | None`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_periods.py`:

```python
from datetime import date

from valor.periods import (
    build_year_labels,
    is_annual_duration,
    is_annual_form,
)
from valor.sec.facts import RawFact

D = date.fromisoformat


def flow(concept, start, end, val, accn, fy, filed, form="10-K"):
    return RawFact(f"us-gaap:{concept}", "USD", D(start), D(end), val, accn, form, D(filed), fy, "FY")


def inst(concept, end, val, accn, fy, filed, form="10-K"):
    return RawFact(f"us-gaap:{concept}", "USD", None, D(end), val, accn, form, D(filed), fy, "FY")


# Acme's fiscal year ends 30 September. Each 10-K carries its own fy on EVERY fact,
# including the comparative columns (the trap this module exists for).
FACTS = [
    flow("Revenues", "2018-10-01", "2019-09-30", 1, "A19", 2019, "2019-11-01"),
    flow("Revenues", "2017-10-01", "2018-09-30", 1, "A19", 2019, "2019-11-01"),
    flow("Revenues", "2019-10-01", "2020-09-30", 1, "A20", 2020, "2020-11-01"),
    flow("Revenues", "2018-10-01", "2019-09-30", 1, "A20", 2020, "2020-11-01"),
    flow("Revenues", "2020-10-01", "2021-09-30", 1, "A21", 2021, "2021-11-01"),
    flow("Revenues", "2019-10-01", "2020-09-30", 1, "A21", 2021, "2021-11-01"),
    flow("Revenues", "2021-04-01", "2021-09-30", 1, "A21", 2021, "2021-11-01"),  # 6 months
    inst("Assets", "2021-09-30", 1, "A21", 2021, "2021-11-01"),
    inst("Assets", "2021-06-30", 1, "Q3", 2021, "2021-08-01", form="10-Q"),
]


def test_comparative_columns_get_their_own_year_not_the_filings():
    labels = build_year_labels(FACTS)
    assert labels.label(D("2021-09-30")) == (2021, False)
    assert labels.label(D("2020-09-30")) == (2020, False)  # fy=2021 on the fact is ignored
    assert labels.label(D("2019-09-30")) == (2019, False)


def test_period_with_no_annual_filing_of_its_own_is_derived_and_flagged():
    labels = build_year_labels(FACTS)
    # FY2018 only exists as a comparative: labelled from the nearest known year
    assert labels.label(D("2018-09-30")) == (2018, True)
    assert labels.label(D("2016-09-30")) == (2016, True)


def test_annual_ends_exclude_partial_periods_and_other_forms():
    labels = build_year_labels(FACTS)
    assert D("2021-09-30") in labels.annual_ends
    assert D("2021-06-30") not in labels.annual_ends  # a 10-Q instant


def test_52_53_week_years_count_as_annual():
    assert is_annual_duration(D("2019-09-30"), D("2020-09-27")) is True  # 364 days
    assert is_annual_duration(D("2019-09-30"), D("2020-10-04")) is True  # 371 days
    assert is_annual_duration(D("2020-01-01"), D("2020-06-30")) is False
    assert is_annual_duration(D("2017-10-01"), D("2019-09-30")) is False  # two years
    assert is_annual_duration(None, D("2020-09-30")) is False


def test_amendments_are_annual_forms_but_do_not_define_labels():
    assert is_annual_form("10-K/A") and is_annual_form("20-F") and not is_annual_form("10-Q")
    amended = FACTS + [flow("Revenues", "2019-10-01", "2020-09-30", 2, "A20A", 2099,
                            "2021-01-15", form="10-K/A")]
    assert build_year_labels(amended).label(D("2020-09-30")) == (2020, False)


def test_without_any_annual_filing_labels_fall_back_to_the_period_end_year():
    assert build_year_labels([]).label(D("2020-09-30")) == (2020, True)
```

Fichero `tests/test_select.py`:

```python
from datetime import date
from decimal import Decimal

from valor.chart import Candidate
from valor.select import CONFLICT, OK, RESTATED, Obs, resolve_filings, select_value

D = date.fromisoformat


def obs(concept, value, accn, filed):
    return Obs(concept, Decimal(value), accn, D(filed))


REV = Candidate("us-gaap:Revenues")
RFCC = Candidate("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax")


def test_same_value_in_every_filing_is_ok_and_uses_the_latest_filing():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "100000000", "B", "2021-11-01")])
    assert r.status == OK and r.latest.accession == "B"


def test_rounding_between_filings_is_not_a_restatement():
    # thousands in one filing, millions in the next
    r = resolve_filings([obs("c", "365817400000", "A", "2020-11-01"),
                         obs("c", "365817000000", "B", "2021-11-01")])
    assert r.status == OK


def test_a_later_filing_with_a_different_value_is_a_restatement_keeping_the_original():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "90000000", "B", "2021-11-01")])
    assert r.status == RESTATED
    assert (r.latest.value, r.original.value) == (Decimal("90000000"), Decimal("100000000"))
    assert (r.latest.accession, r.original.accession) == ("B", "A")


def test_three_distinct_values_are_a_conflict():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "90000000", "B", "2021-11-01"),
                         obs("c", "80000000", "C", "2022-11-01")])
    assert r.status == CONFLICT and r.distinct == 3


def test_a_value_that_reverts_is_still_two_distinct_values():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "90000000", "B", "2021-11-01"),
                         obs("c", "100000000", "C", "2022-11-01")])
    assert r.status == RESTATED and r.latest.value == Decimal("100000000")


def test_two_concepts_with_different_values_conflict_and_list_both():
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
                        (REV, [obs(REV.concept, "120000000", "A", "2021-11-01")])])
    assert sel.status == CONFLICT and sel.reason == "conflict:concepts" and sel.chosen is None
    assert {a["concept"] for a in sel.alternatives} == {RFCC.concept, REV.concept}


def test_two_concepts_with_the_same_value_pick_the_preferred_one():
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
                        (REV, [obs(REV.concept, "100000000", "A", "2021-11-01")])])
    assert sel.status == OK and sel.candidate == RFCC


def test_only_the_second_candidate_reported_is_used():
    sel = select_value([(RFCC, []), (REV, [obs(REV.concept, "5000000", "A", "2021-11-01")])])
    assert sel.candidate == REV


def test_nothing_reported_is_none():
    assert select_value([(RFCC, []), (REV, [])]) is None
    assert select_value([]) is None


def test_a_conflict_across_filings_of_one_concept_wins_over_the_rest():
    many = [obs(REV.concept, v, a, f) for v, a, f in
            [("100000000", "A", "2020-11-01"), ("90000000", "B", "2021-11-01"),
             ("80000000", "C", "2022-11-01")]]
    sel = select_value([(REV, many)])
    assert sel.status == CONFLICT and sel.reason == "conflict:filings:us-gaap:Revenues"
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_periods.py tests/test_select.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.periods'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/periods.py`:

```python
"""Annual periods and the filer's own fiscal-year labels, derived from the facts' periods.

``fy``/``fp`` in SEC data describe the filing, not the fact: a 2020 comparative inside the
FY2021 10-K carries ``fy=2021``. The label of a period is therefore taken from the annual
filing whose own period it is, never from the fact itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from valor.sec.client import ANNUAL_FORMS
from valor.sec.facts import RawFact

ANNUAL_MIN_DAYS = 350  # 52/53-week years included
ANNUAL_MAX_DAYS = 380
_STANDARD = ("us-gaap:", "ifrs-full:")


def is_annual_form(form: str) -> bool:
    return form.removesuffix("/A") in ANNUAL_FORMS


def is_annual_duration(start: date | None, end: date) -> bool:
    if start is None:
        return False
    return ANNUAL_MIN_DAYS <= (end - start).days <= ANNUAL_MAX_DAYS


@dataclass(frozen=True)
class YearLabels:
    own: dict[date, int]  # period end -> label, from the annual filing of that period
    annual_ends: frozenset[date]  # every end with an annual-duration fact (own or comparative)

    def label(self, end: date) -> tuple[int, bool]:
        """(fiscal year label, derived). Derived means no annual filing is for this period."""
        if end in self.own:
            return self.own[end], False
        if not self.own:
            return end.year, True
        nearest = min(self.own, key=lambda known: abs((end - known).days))
        return self.own[nearest] + round((end - nearest).days / 365.25), True


def build_year_labels(facts: list[RawFact]) -> YearLabels:
    annual = [f for f in facts if is_annual_form(f.form) and f.concept.startswith(_STANDARD)]
    annual_ends = frozenset(f.end for f in annual if is_annual_duration(f.start, f.end))

    by_accession: dict[str, list[RawFact]] = {}
    for f in annual:
        if f.form in ANNUAL_FORMS and f.fy is not None:  # originals only, not amendments
            by_accession.setdefault(f.accession, []).append(f)

    own: dict[date, tuple[date, int]] = {}  # end -> (filed, label); earliest filing wins
    for facts_of_filing in by_accession.values():
        flows = [f for f in facts_of_filing if is_annual_duration(f.start, f.end)]
        if not flows:
            continue
        end = max(f.end for f in flows)
        filed = min(f.filed for f in facts_of_filing)
        label = facts_of_filing[0].fy
        assert label is not None
        if end not in own or filed < own[end][0]:
            own[end] = (filed, label)
    return YearLabels({e: v[1] for e, v in own.items()}, annual_ends)
```

Fichero `src/valor/select.py`:

```python
"""Choose one value for a chart line and period out of what the filings report."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from valor.chart import Candidate
from valor.numbers import same_value

OK, RESTATED, CONFLICT = "ok", "restated", "conflict"


@dataclass(frozen=True)
class Obs:
    """One value of one concept for one period, as reported by one filing (sign applied)."""

    concept: str
    value: Decimal
    accession: str
    filed: date
    start: date | None = None


@dataclass(frozen=True)
class Resolved:
    """What one concept says about one period across every filing that reports it."""

    status: str  # ok | restated | conflict
    latest: Obs
    original: Obs  # earliest report; differs from latest only when restated
    distinct: int


@dataclass(frozen=True)
class Selection:
    status: str  # ok | restated | conflict
    chosen: Obs | None = None
    original: Obs | None = None
    candidate: Candidate | None = None
    reason: str | None = None
    alternatives: list[dict[str, str]] = field(default_factory=list)


def resolve_filings(observations: list[Obs]) -> Resolved:
    """The same concept and period in several filings: the latest filing wins.

    Two distinct values (beyond rounding) mean a restatement, with the original kept;
    three or more cannot be explained by one restatement and are a conflict.
    """
    ordered = sorted(observations, key=lambda o: (o.filed, o.accession))
    clusters: list[Decimal] = []
    for obs in ordered:
        if not any(same_value(obs.value, c) for c in clusters):
            clusters.append(obs.value)
    latest, original = ordered[-1], ordered[0]
    if len(clusters) >= 3:
        return Resolved(CONFLICT, latest, original, len(clusters))
    if len(clusters) == 2:
        return Resolved(RESTATED, latest, original, 2)
    return Resolved(OK, latest, original, 1)


def select_value(per_candidate: list[tuple[Candidate, list[Obs]]]) -> Selection | None:
    """Pick among candidate concepts (ordered by preference). None when nothing is reported.

    Two candidates with different latest values for the same period are a conflict: the
    engine never picks silently between them.
    """
    resolved = [(c, resolve_filings(obs)) for c, obs in per_candidate if obs]
    if not resolved:
        return None
    for cand, res in resolved:
        if res.status == CONFLICT:
            return Selection(CONFLICT, reason=f"conflict:filings:{cand.concept}",
                             alternatives=_alternatives(resolved))
    first_cand, first = resolved[0]
    if any(not same_value(first.latest.value, res.latest.value) for _, res in resolved[1:]):
        return Selection(CONFLICT, reason="conflict:concepts", alternatives=_alternatives(resolved))
    return Selection(first.status, chosen=first.latest, original=first.original,
                     candidate=first_cand)


def _alternatives(resolved: list[tuple[Candidate, Resolved]]) -> list[dict[str, str]]:
    return [{"concept": c.concept, "value": str(r.latest.value), "document": r.latest.accession}
            for c, r in resolved]
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_periods.py tests/test_select.py -q
.venv/bin/ruff check .
```

Esperado: `16 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/periods.py src/valor/select.py tests/test_periods.py tests/test_select.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: fiscal-year labels and restatement-aware value selection"
```

### Task 12: Overrides pendientes y aprobación

Una override es un juicio de Josemi («este concepto de extensión de la empresa es su EBIT»). Se guarda pendiente, sin efecto, y solo la activa su aprobación; el canal de aprobación (`interactive` o `non_interactive`) queda registrado.

**Files:**
- Create: `src/valor/overrides.py`
- Test: `tests/test_overrides.py`

**Interfaces:**
- Consumes: `Store` (Task 7), `Chart` (Task 9).
- Produces: `Override` (dataclass; `covers(period_end)`), constantes `PENDING`, `ACTIVE`, `INTERACTIVE`, `NON_INTERACTIVE`, `OverrideError`; `key_kind_of(key)`, `add_override(store, chart, *, company_id, key, line_item, from_period, to_period, reason, now=None) -> Override` (siempre `pending`), `get_override`, `approve_override(store, id, *, via, now=None) -> Override`, `overrides_for(store, company_id, *, status=None)`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_overrides.py`:

```python
from datetime import date, datetime

import pytest

from valor.chart import load_chart
from valor.overrides import (
    ACTIVE,
    INTERACTIVE,
    PENDING,
    OverrideError,
    add_override,
    approve_override,
    key_kind_of,
    overrides_for,
)
from valor.store import Company, Store

NOW = datetime(2026, 10, 21, 12, 0, 0)


@pytest.fixture
def env():
    s = Store(":memory:")
    s.upsert_company(Company("sec:1", "Acme"))
    yield s, load_chart()
    s.close()


def new(s, chart, **kw):
    args = dict(company_id="sec:1", key="acme:SubscriptionRevenue", line_item="revenue",
                from_period="2019-09-30", to_period="2023-09-30", reason="Tagged as extension",
                now=NOW)
    args.update(kw)
    return add_override(s, chart, **args)


def test_override_is_stored_pending_and_has_no_approval(env):
    s, chart = env
    o = new(s, chart)
    assert (o.status, o.approved_at, o.key_kind) == (PENDING, None, "concept")
    assert o.covers(date(2021, 9, 30)) and not o.covers(date(2024, 9, 30))


def test_approval_activates_and_records_how_it_was_confirmed(env):
    s, chart = env
    o = approve_override(s, new(s, chart).id, via=INTERACTIVE, now=NOW)
    assert (o.status, o.approved_via, o.approved_at) == (ACTIVE, INTERACTIVE, "2026-10-21T12:00:00")
    assert [x.id for x in overrides_for(s, "sec:1", status=ACTIVE)] == [o.id]
    assert overrides_for(s, "sec:1", status=PENDING) == []


def test_cannot_approve_twice_or_an_unknown_id_or_by_an_unknown_channel(env):
    s, chart = env
    o = new(s, chart)
    approve_override(s, o.id, via=INTERACTIVE)
    with pytest.raises(OverrideError, match="already active"):
        approve_override(s, o.id, via=INTERACTIVE)
    with pytest.raises(OverrideError, match="no override"):
        approve_override(s, 999, via=INTERACTIVE)
    with pytest.raises(OverrideError, match="channel"):
        approve_override(s, new(s, chart, key="acme:Other").id, via="skill")


@pytest.mark.parametrize("kw,msg", [
    (dict(line_item="nonsense"), "unknown chart line"),
    (dict(from_period="2024-01-01", to_period="2020-01-01"), "after"),
    (dict(reason="  "), "justification"),
])
def test_invalid_overrides_are_rejected(env, kw, msg):
    s, chart = env
    with pytest.raises(OverrideError, match=msg):
        new(s, chart, **kw)


def test_duplicate_key_and_periods_is_rejected(env):
    s, chart = env
    new(s, chart)
    with pytest.raises(OverrideError, match="already exists"):
        new(s, chart)


def test_key_kind():
    assert key_kind_of("aapl:Foo") == "concept"
    assert key_kind_of("Revenue from sales") == "label"
    assert key_kind_of("Ventas: netas") == "label"
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_overrides.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.overrides'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/overrides.py`:

```python
"""Mapping overrides: stored pending, active only after Josemi approves them himself."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from valor.chart import Chart
from valor.store import Store

PENDING, ACTIVE = "pending", "active"
INTERACTIVE, NON_INTERACTIVE = "interactive", "non_interactive"


class OverrideError(ValueError):
    """The override is invalid, a duplicate, or cannot be approved."""


@dataclass(frozen=True)
class Override:
    id: int
    company_id: str
    key_kind: str  # "concept" (XBRL qualified name) or "label" (PDF printed label)
    key: str
    line_item: str
    from_period: date
    to_period: date
    reason: str
    status: str
    created_at: str
    approved_at: str | None = None
    approved_via: str | None = None

    def covers(self, period_end: date) -> bool:
        return self.from_period <= period_end <= self.to_period


def key_kind_of(key: str) -> str:
    """A qualified XBRL name has a prefix ("aapl:Foo"); anything else is a printed label."""
    return "concept" if ":" in key and " " not in key else "label"


def add_override(
    store: Store, chart: Chart, *, company_id: str, key: str, line_item: str,
    from_period: str, to_period: str, reason: str, now: datetime | None = None,
) -> Override:
    """Store a new override as pending. Nothing depends on it until it is approved."""
    if line_item not in chart.ids():
        raise OverrideError(f"unknown chart line: {line_item}")
    start, end = date.fromisoformat(from_period), date.fromisoformat(to_period)
    if start > end:
        raise OverrideError("from-period is after to-period")
    if not reason.strip():
        raise OverrideError("a justification is required")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    try:
        with store.transaction() as db:
            cur = db.execute(
                """INSERT INTO override (company_id, key_kind, key, line_item, from_period,
                       to_period, reason, status, created_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                (company_id, key_kind_of(key), key, line_item, start.isoformat(),
                 end.isoformat(), reason.strip(), PENDING, stamp),
            )
    except sqlite3.IntegrityError as exc:
        raise OverrideError("an override with this company, key and periods already exists") from exc
    assert cur.lastrowid is not None
    return get_override(store, cur.lastrowid)


def get_override(store: Store, override_id: int) -> Override:
    row = store.conn.execute("SELECT * FROM override WHERE id = ?", (override_id,)).fetchone()
    if row is None:
        raise OverrideError(f"no override with id {override_id}")
    return _override(row)


def approve_override(store: Store, override_id: int, *, via: str,
                     now: datetime | None = None) -> Override:
    """Make a pending override active, recording whether a person typed the confirmation."""
    if via not in (INTERACTIVE, NON_INTERACTIVE):
        raise OverrideError(f"unknown approval channel: {via}")
    current = get_override(store, override_id)
    if current.status == ACTIVE:
        raise OverrideError(f"override {override_id} is already active")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.transaction() as db:
        db.execute("UPDATE override SET status = ?, approved_at = ?, approved_via = ? WHERE id = ?",
                   (ACTIVE, stamp, via, override_id))
    return get_override(store, override_id)


def overrides_for(store: Store, company_id: str, *, status: str | None = None) -> list[Override]:
    sql, args = "SELECT * FROM override WHERE company_id = ?", [company_id]
    if status:
        sql += " AND status = ?"
        args.append(status)
    rows = store.conn.execute(sql + " ORDER BY id", args).fetchall()
    return [_override(r) for r in rows]


def _override(row: sqlite3.Row) -> Override:
    d = dict(row)
    d["from_period"] = date.fromisoformat(d["from_period"])
    d["to_period"] = date.fromisoformat(d["to_period"])
    return Override(**d)
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_overrides.py -q
.venv/bin/ruff check .
```

Esperado: `8 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/overrides.py tests/test_overrides.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: pending overrides with explicit approval"
```

### Task 13: Detección de splits y ajuste por acción

Un split no se ve en una lista externa, se ve en los propios informes: el recuento de acciones de un mismo periodo salta por un ratio redondo (2, 3, 4, 7, 20, 1/10…) entre dos informes consecutivos. Las fechas de esos dos informes delimitan el evento. Un informe anterior al intervalo está en base antigua; uno posterior, en base nueva; **uno dentro del intervalo no se puede situar y su ajuste es desconocido, nunca se adivina**.

**Files:**
- Create: `src/valor/splits.py`
- Test: `tests/test_splits.py`

**Interfaces:**
- Consumes: `Obs` (Task 11).
- Produces: `SplitEvent(ratio, after, before)`, `nearest_ratio(value, tolerance=0.01)`, `share_count_jumps(observations) -> list[(ratio, earlier_filed, later_filed)]`, `detect_splits(jumps) -> list[SplitEvent]`, `basis_factor(filed, events) -> (factor, adjustment_unknown)`, `explained_by_split(original, latest, *, per_share, events) -> bool`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_splits.py`:

```python
from datetime import date
from decimal import Decimal

from valor.select import Obs
from valor.splits import (
    SplitEvent,
    basis_factor,
    detect_splits,
    explained_by_split,
    nearest_ratio,
    share_count_jumps,
)

D = date.fromisoformat


def obs(value, accn, filed):
    return Obs("us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding", Decimal(value), accn,
               D(filed))


def test_nearest_ratio_recognises_round_splits_and_reverse_splits():
    assert nearest_ratio(Decimal("3.9999")) == 4
    assert nearest_ratio(Decimal("1.5")) == Decimal("1.5")
    assert nearest_ratio(Decimal("0.1001")) == Decimal(1) / 10  # 1-for-10 reverse split
    assert nearest_ratio(Decimal("1.05")) is None  # ordinary change, not a split
    assert nearest_ratio(Decimal("1.0")) is None


def test_jumps_are_found_between_consecutive_filings_only():
    jumps = share_count_jumps([
        obs("4648913000", "A18", "2018-11-05"), obs("4648913000", "A19", "2019-10-31"),
        obs("18595652000", "A20", "2020-10-30")])
    assert jumps == [(Decimal(4), D("2019-10-31"), D("2020-10-30"))]


def test_same_day_filings_and_zero_values_are_ignored():
    assert share_count_jumps([obs("100", "A", "2020-01-01"), obs("400", "B", "2020-01-01")]) == []
    assert share_count_jumps([obs("0", "A", "2020-01-01"), obs("400", "B", "2020-02-01")]) == []


def test_jumps_of_several_periods_merge_into_one_event_with_the_tightest_bracket():
    jumps = [(Decimal(4), D("2018-11-05"), D("2020-10-30")),
             (Decimal(4), D("2019-10-31"), D("2020-10-30")),
             (Decimal(4), D("2019-10-31"), D("2021-10-29"))]
    assert detect_splits(jumps) == [SplitEvent(Decimal(4), D("2019-10-31"), D("2020-10-30"))]


def test_two_splits_with_the_same_ratio_stay_separate():
    jumps = [(Decimal(2), D("2010-01-01"), D("2011-01-01")),
             (Decimal(2), D("2018-01-01"), D("2019-01-01"))]
    assert [e.after.year for e in detect_splits(jumps)] == [2010, 2018]


def test_basis_factor_old_new_and_unplaceable_filings():
    events = [SplitEvent(Decimal(4), D("2019-10-31"), D("2020-10-30"))]
    assert basis_factor(D("2019-10-31"), events) == (Decimal(4), False)  # old basis
    assert basis_factor(D("2019-01-01"), events) == (Decimal(4), False)
    assert basis_factor(D("2020-10-30"), events) == (Decimal(1), False)  # new basis
    assert basis_factor(D("2020-03-01"), events) == (Decimal(1), True)  # in between: unknown
    two = events + [SplitEvent(Decimal(7), D("2013-06-01"), D("2014-10-01"))]
    assert basis_factor(D("2013-01-01"), two) == (Decimal(28), False)


def test_explained_by_split_for_share_counts_and_rounded_per_share_values():
    events = [SplitEvent(Decimal(4), D("2019-10-31"), D("2020-10-30"))]
    assert explained_by_split(Decimal("4648913"), Decimal("18595652"), per_share=False,
                              events=events)
    assert explained_by_split(Decimal("11.89"), Decimal("2.97"), per_share=True, events=events)
    assert not explained_by_split(Decimal("3.00"), Decimal("2.97"), per_share=True, events=events)
    assert not explained_by_split(Decimal("5"), Decimal("5"), per_share=False, events=events)
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_splits.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.splits'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/splits.py`:

```python
"""Stock splits, found in the filings themselves, and the per-share adjustment they imply.

A split shows up as the same period's share count jumping by a round ratio between two
consecutive filings (weighted shares 4,648,913 then 18,595,652). The two filing dates bracket
the split: a figure whose latest filing is on or before the earlier date is on the old basis,
one on or after the later date is on the new basis, and one in between cannot be placed (its
adjustment is unknown, never guessed).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from valor.select import Obs

_BASE = [Decimal(x) for x in ("1.5", "2", "2.5", "3", "4", "5", "6", "7", "8", "10", "20")]
SPLIT_RATIOS = sorted(_BASE + [1 / r for r in _BASE])
SHARE_TOLERANCE = Decimal("0.01")  # share counts are exact integers
PER_SHARE_TOLERANCE = Decimal("0.03")  # per-share figures carry two-decimal rounding


@dataclass(frozen=True)
class SplitEvent:
    ratio: Decimal  # new shares per old share: 4 for a 4-for-1 split, 0.1 for 1-for-10 reverse
    after: date  # a filing known to be on the old basis
    before: date  # a filing known to be on the new basis


def nearest_ratio(value: Decimal, tolerance: Decimal = SHARE_TOLERANCE) -> Decimal | None:
    for candidate in SPLIT_RATIOS:
        if abs(value / candidate - 1) <= tolerance:
            return candidate
    return None


def share_count_jumps(observations: list[Obs]) -> list[tuple[Decimal, date, date]]:
    """(ratio, earlier filing, later filing) wherever consecutive filings jump by a split ratio."""
    ordered = sorted(observations, key=lambda o: (o.filed, o.accession))
    jumps = []
    for a, b in zip(ordered, ordered[1:], strict=False):
        if a.filed == b.filed or a.value == 0 or b.value == 0:
            continue
        ratio = nearest_ratio(b.value / a.value)
        if ratio is not None:
            jumps.append((ratio, a.filed, b.filed))
    return jumps


def detect_splits(jumps: list[tuple[Decimal, date, date]]) -> list[SplitEvent]:
    """Merge the jumps seen on many periods and lines into one event per split."""
    events: list[SplitEvent] = []
    for ratio in sorted({j[0] for j in jumps}):
        current: tuple[date, date] | None = None
        for _, a, b in sorted((j for j in jumps if j[0] == ratio), key=lambda j: (j[1], j[2])):
            if current is not None and max(current[0], a) < min(current[1], b):
                current = (max(current[0], a), min(current[1], b))
                continue
            if current is not None:
                events.append(SplitEvent(ratio, *current))
            current = (a, b)
        if current is not None:
            events.append(SplitEvent(ratio, *current))
    return sorted(events, key=lambda e: e.after)


def basis_factor(filed: date, events: list[SplitEvent]) -> tuple[Decimal, bool]:
    """(factor to bring a figure to the latest basis, adjustment_unknown)."""
    factor, unknown = Decimal(1), False
    for event in events:
        if filed <= event.after:
            factor *= event.ratio
        elif filed < event.before:
            unknown = True
    return factor, unknown


def explained_by_split(original: Decimal, latest: Decimal, *, per_share: bool,
                       events: list[SplitEvent]) -> bool:
    """True when a later filing differs from the earlier one by exactly a known split."""
    if original == 0 or latest == 0:
        return False
    ratio = original / latest if per_share else latest / original
    tolerance = PER_SHARE_TOLERANCE if per_share else SHARE_TOLERANCE
    return any(abs(ratio / e.ratio - 1) <= tolerance for e in events)
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_splits.py -q
.venv/bin/ruff check .
```

Esperado: `7 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/splits.py tests/test_splits.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: stock split detection from filings"
```

### Task 14: Normalizador: de hechos crudos al plan de cuentas

Es la pieza central. Reglas que las pruebas fijan: etiqueta de año por el informe propio; los pagos del flujo de caja salen negativos por `sign`; hechos en otra moneda se descartan **y se cuentan**; un concepto de extensión con una override activa entra con la marca `judgement`; con una pendiente, la línea sale `missing:override_pending`; una reexpresión conserva el valor original en `detail`; y los splits ajustan las cifras por acción o las dejan `missing:split_adjustment_unknown`, sin marcar como reexpresadas las diferencias que el split explica.

**Files:**
- Create: `src/valor/normalise.py`
- Test: `tests/rawfacts.py` (apoyo), `tests/test_normalise.py`, `tests/test_normalise_splits.py`

**Interfaces:**
- Consumes: Tasks 6, 9, 11, 12 y 13.
- Produces: `normalise(company_id, raw, chart, mapping, *, overrides=(), years=12, source=Source.SEC_XBRL) -> NormaliseResult(facts, currency, labels, dropped_other_currency, splits)`; `extension_gaps(raw, overrides=()) -> list[dict]` (conceptos de extensión de la empresa sin mapear, para `valor gaps`); `reporting_currency(annual) -> (moneda, descartados)`; `NormaliseError`. Razones de ausencia: `not_tagged`, `no_filing_for_year`, `override_pending`, `split_adjustment_unknown`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/rawfacts.py`:

```python
"""Builders for RawFact lists and a normaliser runner, shared by the normaliser tests."""

from datetime import date
from decimal import Decimal

from valor.chart import load_us_gaap
from valor.normalise import normalise
from valor.sec.facts import RawFact

D = date.fromisoformat
CHART, MAPPING = load_us_gaap()
FILED = {2017: "2017-11-01", 2018: "2018-11-01", 2019: "2019-11-01", 2020: "2020-11-01",
         2021: "2021-11-01"}


def flow(concept, year, val, *, unit="USD", accn=None, fy=None, filed=None, form="10-K",
         start=None, end=None, taxonomy="us-gaap", prefix=None):
    end = end or f"{year}-09-30"
    start = start or f"{year - 1}-10-01"
    return RawFact(f"{prefix or taxonomy}:{concept}", unit, D(start), D(end), Decimal(val),
                   accn or f"A{fy or year}", form, D(filed or FILED[fy or year]), fy or year, "FY")


def inst(concept, year, val, *, unit="USD", accn=None, fy=None, filed=None, form="10-K",
         end=None):
    end = end or f"{year}-09-30"
    return RawFact(f"us-gaap:{concept}", unit, None, D(end), Decimal(val),
                   accn or f"A{fy or year}", form, D(filed or FILED[fy or year]), fy or year, "FY")


def run(raw, **kw):
    return normalise("sec:1", raw, CHART, MAPPING, **kw)


def pick(result, line, year):
    [f] = [f for f in result.facts if f.line_item == line and f.fiscal_year == year]
    return f
```

Fichero `tests/test_normalise.py`:

```python
from datetime import date
from decimal import Decimal

import pytest
from rawfacts import FILED, flow, inst, pick, run

from valor.model import Flag, Status
from valor.normalise import NormaliseError, extension_gaps
from valor.overrides import Override

D = date.fromisoformat

BASE = [
    flow("Revenues", 2019, 100_000_000), flow("Revenues", 2020, 110_000_000),
    flow("Revenues", 2021, 120_000_000),
    # the comparatives, each carrying the FILING's fy (the trap)
    flow("Revenues", 2020, 110_000_000, fy=2021), flow("Revenues", 2019, 100_000_000, fy=2020),
]


def test_each_period_gets_its_own_fiscal_year_and_the_latest_filing_provenance():
    r = run(BASE, years=3)
    assert [pick(r, "revenue", y).value for y in (2019, 2020, 2021)] == [
        Decimal(100_000_000), Decimal(110_000_000), Decimal(120_000_000)]
    f = pick(r, "revenue", 2020)
    assert (f.status, f.concept, f.document) == (Status.OFFICIAL, "us-gaap:Revenues", "A2021")
    assert (f.period_start, f.period_end, f.currency, f.unit) == (
        "2019-10-01", "2020-09-30", "USD", "USD")
    assert pick(r, "revenue", 2021).flags == ()


def test_outflows_are_stored_negative_using_the_mapping_sign():
    raw = BASE + [flow("PaymentsToAcquirePropertyPlantAndEquipment", 2021, 7_000_000),
                  flow("NetCashProvidedByUsedInOperatingActivities", 2021, 30_000_000)]
    r = run(raw, years=3)
    assert pick(r, "capex_ppe", 2021).value == Decimal(-7_000_000)
    assert pick(r, "cfo", 2021).value == Decimal(30_000_000)


def test_missing_reasons_distinguish_not_tagged_from_no_filing():
    r = run(BASE, years=5)
    assert pick(r, "gross_profit", 2021).reason == "not_tagged"
    older = pick(r, "revenue", 2017)
    assert (older.status, older.reason, older.value) == (
        Status.MISSING, "no_filing_for_year", None)
    assert older.period_end == "2017-09-30"  # shifted from the latest known period end
    assert pick(r, "revenue", 2018).reason == "no_filing_for_year"  # comparative-only year? no:
    # 2018 has no own filing and no data in this synthetic company either


def test_comparative_only_year_is_available_but_flagged_as_derived():
    raw = BASE + [flow("Revenues", 2018, 90_000_000, fy=2019, filed=FILED[2019], accn="A2019")]
    f = pick(run(raw, years=4), "revenue", 2018)
    assert f.value == Decimal(90_000_000)
    assert f.detail["fiscal_year_derived"] is True


def test_quarterly_and_multi_year_flows_are_ignored():
    raw = [flow("Revenues", 2021, 60_000_000, start="2021-04-01"),  # six months
           flow("Revenues", 2021, 300_000_000, start="2018-10-01"),  # three years
           flow("NetCashProvidedByUsedInInvestingActivities", 2021, 1)]
    assert pick(run(raw, years=1), "revenue", 2021).status == Status.MISSING


def test_instants_only_count_at_annual_period_ends():
    raw = BASE + [inst("Assets", 2021, 500_000_000),
                  inst("Assets", 2021, 999, end="2021-06-30", form="10-Q", accn="Q3")]
    r = run(raw, years=3)
    assert pick(r, "total_assets", 2021).value == Decimal(500_000_000)


def test_two_revenue_concepts_with_different_values_conflict():
    raw = BASE + [flow("RevenueFromContractWithCustomerExcludingAssessedTax", 2021, 118_000_000)]
    f = pick(run(raw, years=3), "revenue", 2021)
    assert (f.status, f.value, f.reason) == (Status.CONFLICT, None, "conflict:concepts")
    assert {a["concept"] for a in f.detail["alternatives"]} == {
        "us-gaap:Revenues", "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"}


def test_restated_period_uses_the_later_filing_and_keeps_the_original():
    raw = BASE + [flow("Revenues", 2019, 95_000_000, fy=2021, accn="A2021")]
    f = pick(run(raw, years=3), "revenue", 2019)
    assert f.value == Decimal(95_000_000) and f.document == "A2021"
    assert f.flags == (Flag.RESTATED,)
    assert f.detail == {"original_value": "100000000", "original_document": "A2019",
                        "restated_in": "A2021"}


def test_three_distinct_values_across_filings_conflict():
    raw = BASE + [flow("Revenues", 2019, 95_000_000, fy=2020, accn="A2020"),
                  flow("Revenues", 2019, 90_000_000, fy=2021, accn="A2021")]
    f = pick(run(raw, years=3), "revenue", 2019)
    assert f.status == Status.CONFLICT and f.reason == "conflict:filings:us-gaap:Revenues"


def test_per_share_and_share_units_follow_the_reporting_currency():
    raw = BASE + [flow("EarningsPerShareDiluted", 2021, "6.13", unit="USD/shares"),
                  flow("WeightedAverageNumberOfDilutedSharesOutstanding", 2021, 15_812_547_000,
                       unit="shares")]
    r = run(raw, years=3)
    eps = pick(r, "eps_diluted", 2021)
    assert (eps.value, eps.unit, eps.currency) == (Decimal("6.13"), "USD/shares", "USD")
    sh = pick(r, "shares_diluted", 2021)
    assert (sh.unit, sh.currency) == ("shares", None)


def test_facts_in_a_foreign_currency_are_dropped_and_counted():
    raw = BASE + [flow("Revenues", 2021, 1, unit="JPY", accn="A2021")]
    r = run(raw, years=3)
    assert r.currency == "USD" and r.dropped_other_currency == 1
    assert pick(r, "revenue", 2021).value == Decimal(120_000_000)


def test_no_monetary_facts_is_an_error():
    with pytest.raises(NormaliseError):
        run([flow("WeightedAverageNumberOfDilutedSharesOutstanding", 2021, 5, unit="shares")])


def test_a_broad_concept_used_as_highly_liquid_carries_the_judgement_flag():
    raw = BASE + [inst("MarketableSecuritiesCurrent", 2021, 40_000_000)]
    f = pick(run(raw, years=3), "marketable_current", 2021)
    assert f.flags == (Flag.JUDGEMENT,)


# ---- overrides ---------------------------------------------------------------------------


def override(status, key="acme:SubscriptionRevenue", line="gross_profit",
             start="2020-01-01", end="2021-12-31", oid=7):
    return Override(oid, "sec:1", "concept", key, line, D(start), D(end), "because",
                    status, "2026-10-21T10:00:00",
                    "2026-10-21T11:00:00" if status == "active" else None,
                    "interactive" if status == "active" else None)


EXT = flow("SubscriptionRevenue", 2021, 33_000_000, prefix="acme")


def test_pending_override_makes_the_dependent_figure_missing_override_pending():
    f = pick(run(BASE + [EXT], overrides=[override("pending")], years=3), "gross_profit", 2021)
    assert (f.status, f.reason, f.value) == (Status.MISSING, "override_pending", None)
    assert f.detail["override_id"] == 7


def test_active_override_supplies_the_value_flagged_as_judgement():
    f = pick(run(BASE + [EXT], overrides=[override("active")], years=3), "gross_profit", 2021)
    assert f.value == Decimal(33_000_000) and f.status == Status.OFFICIAL
    assert f.flags == (Flag.JUDGEMENT,) and f.concept == "acme:SubscriptionRevenue"
    assert f.detail["override_id"] == 7


def test_override_outside_its_periods_does_nothing():
    o = override("active", start="2019-01-01", end="2020-12-31")
    f = pick(run(BASE + [EXT], overrides=[o], years=3), "gross_profit", 2021)
    assert f.status == Status.MISSING and f.reason == "not_tagged"


def test_an_override_agreeing_with_a_standard_concept_does_not_make_it_a_judgement():
    raw = BASE + [flow("GrossProfit", 2021, 33_000_000), EXT]
    f = pick(run(raw, overrides=[override("active")], years=3), "gross_profit", 2021)
    assert f.concept == "us-gaap:GrossProfit" and f.flags == ()


def test_an_active_override_that_disagrees_with_a_standard_concept_conflicts():
    raw = BASE + [flow("GrossProfit", 2021, 31_000_000), EXT]
    f = pick(run(raw, overrides=[override("active")], years=3), "gross_profit", 2021)
    assert f.status == Status.CONFLICT


# ---- extension gaps ----------------------------------------------------------------------


def test_extension_concepts_are_gaps_until_an_override_targets_them():
    raw = BASE + [EXT, flow("OtherExt", 2021, 5, prefix="acme", start="2021-04-01")]
    gaps = extension_gaps(raw)
    assert [(g["concept"], g["period_end"], g["reason"]) for g in gaps] == [
        ("acme:SubscriptionRevenue", "2021-09-30", "no_mapping")]
    assert extension_gaps(raw, [override("pending")]) == []
```

Fichero `tests/test_normalise_splits.py`:

```python
from decimal import Decimal

from rawfacts import FILED, flow, pick, run

from valor.model import Flag, Status

SH = "WeightedAverageNumberOfDilutedSharesOutstanding"
M = 1_000_000


def revenue_and_shares(filing_year, rows):
    """rows: {period year: (diluted shares, diluted EPS)} as printed in that filing."""
    out = []
    for year, (shares, eps) in rows.items():
        out.append(flow("Revenues", year, 100 * M, fy=filing_year))
        out.append(flow(SH, year, shares, unit="shares", fy=filing_year))
        out.append(flow("EarningsPerShareDiluted", year, eps, unit="USD/shares", fy=filing_year))
    return out


# A 4-for-1 split between the FY2019 10-K (filed 2019-11-01) and the FY2020 10-K (2020-11-01).
RAW = (
    revenue_and_shares(2018, {2018: (400 * M, "5.00"), 2017: (380 * M, "4.50")})
    + revenue_and_shares(2019, {2019: (410 * M, "5.50"), 2018: (400 * M, "5.00"),
                                2017: (380 * M, "4.50")})
    + revenue_and_shares(2020, {2020: (1700 * M, "1.60"), 2019: (1640 * M, "1.375"),
                                2018: (1600 * M, "1.25")})
    + revenue_and_shares(2021, {2021: (1720 * M, "1.70"), 2020: (1700 * M, "1.60"),
                                2019: (1640 * M, "1.375")})
)


def test_the_split_is_found_from_the_filings_and_bracketed_by_their_dates():
    [event] = run(RAW, years=5).splits
    assert event.ratio == 4
    assert (event.after.isoformat(), event.before.isoformat()) == (FILED[2019], FILED[2020])


def test_a_period_re_based_by_a_later_filing_is_not_flagged_restated():
    r = run(RAW, years=5)
    f = pick(r, "shares_diluted", 2018)
    assert f.value == Decimal(1600 * M) and Flag.RESTATED not in f.flags
    assert f.detail["split_restated"] is True and f.detail["original_value"] == str(400 * M)
    eps = pick(r, "eps_diluted", 2019)
    assert eps.value == Decimal("1.375") and Flag.RESTATED not in eps.flags


def test_a_period_only_in_pre_split_filings_is_adjusted_by_the_engine_and_says_so():
    r = run(RAW, years=5)
    shares, eps = pick(r, "shares_diluted", 2017), pick(r, "eps_diluted", 2017)
    assert shares.value == Decimal(1520 * M) and eps.value == Decimal("1.125")
    assert shares.detail["split_adjustment"] == {
        "factor": "4", "from_value": str(380 * M), "latest_filing": "A2019"}
    assert eps.status == Status.OFFICIAL and eps.unit == "USD/shares"


def test_post_split_periods_are_left_alone():
    r = run(RAW, years=5)
    assert pick(r, "shares_diluted", 2021).value == Decimal(1720 * M)
    assert "split_adjustment" not in pick(r, "shares_diluted", 2021).detail


def test_a_period_whose_only_filing_sits_between_the_brackets_is_unknown():
    # one extra annual filing dated inside the bracket (after FY2019's 10-K, before FY2020's)
    odd = RAW + [flow(SH, 2016, 300 * M, unit="shares", accn="AX", fy=2016, filed="2020-03-01"),
                 flow("Revenues", 2016, 90 * M, accn="AX", fy=2016, filed="2020-03-01")]
    f = pick(run(odd, years=6), "shares_diluted", 2016)
    assert (f.status, f.reason, f.value) == (Status.MISSING, "split_adjustment_unknown", None)


def test_a_genuine_restatement_of_per_share_data_is_still_flagged():
    raw = RAW + [flow("EarningsPerShareDiluted", 2021, "1.50", unit="USD/shares", accn="AFIX",
                      fy=2021, filed="2022-02-01")]
    f = pick(run(raw, years=5), "eps_diluted", 2021)
    assert f.value == Decimal("1.50") and Flag.RESTATED in f.flags


def test_no_split_means_no_adjustment():
    plain = (revenue_and_shares(2020, {2020: (100 * M, "1.00")})
             + revenue_and_shares(2021, {2021: (101 * M, "1.10"), 2020: (100 * M, "1.00")}))
    r = run(plain, years=2)
    assert r.splits == []
    assert pick(r, "shares_diluted", 2020).value == Decimal(100 * M)
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_normalise.py tests/test_normalise_splits.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.normalise'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/normalise.py`:

```python
"""Raw XBRL facts -> chart-of-accounts figures with status, provenance and flags."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any

from valor.chart import Candidate, Chart, ChartLine, Mapping
from valor.model import Fact, Flag, Source, Status
from valor.overrides import Override
from valor.periods import YearLabels, build_year_labels, is_annual_duration, is_annual_form
from valor.sec.facts import RawFact
from valor.select import CONFLICT, RESTATED, Obs, select_value
from valor.splits import SplitEvent, basis_factor, detect_splits, explained_by_split, share_count_jumps

_CURRENCY = re.compile(r"^[A-Z]{3}$")
_STANDARD_PREFIXES = ("us-gaap:", "ifrs-full:", "dei:", "srt:")


class NormaliseError(Exception):
    """The raw facts cannot be normalised at all (e.g. no currency can be identified)."""


@dataclass(frozen=True)
class NormaliseResult:
    facts: list[Fact]
    currency: str
    labels: YearLabels
    dropped_other_currency: int  # facts in another currency, left out and reported
    splits: list[SplitEvent]  # stock splits found in the filings


def _shift_year(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 February
        return d.replace(year=d.year + years, day=28)


def reporting_currency(annual: Iterable[RawFact]) -> tuple[str, int]:
    counts = Counter(f.unit for f in annual
                     if _CURRENCY.match(f.unit) and f.concept.startswith(("us-gaap:", "ifrs-full:")))
    if not counts:
        raise NormaliseError("no monetary facts: cannot identify the reporting currency")
    currency = counts.most_common(1)[0][0]
    return currency, sum(n for unit, n in counts.items() if unit != currency)


def _matches(f: RawFact, line: ChartLine, unit: str) -> bool:
    if f.unit != unit:
        return False
    if line.kind == "flow":
        return is_annual_duration(f.start, f.end)
    return f.start is None


def normalise(
    company_id: str,
    raw: list[RawFact],
    chart: Chart,
    mapping: Mapping,
    *,
    overrides: Iterable[Override] = (),
    years: int = 12,
    source: Source = Source.SEC_XBRL,
) -> NormaliseResult:
    annual = [f for f in raw if is_annual_form(f.form)]
    labels = build_year_labels(raw)
    currency, dropped = reporting_currency(annual)
    unit_for = {"currency": currency, "shares": "shares", "per_share": f"{currency}/shares"}

    index: dict[tuple[str, date], list[RawFact]] = defaultdict(list)
    for f in annual:
        if f.end in labels.annual_ends:
            index[(f.concept, f.end)].append(f)

    # fiscal-year label -> period end (own annual filing preferred, else the latest end)
    ends_by_label: dict[int, list[date]] = defaultdict(list)
    for end in labels.annual_ends:
        ends_by_label[labels.label(end)[0]].append(end)
    latest_label = max(ends_by_label)
    latest_end = max(ends_by_label[latest_label])
    window: dict[int, date] = {}
    for label in range(latest_label - years + 1, latest_label + 1):
        ends = ends_by_label.get(label)
        if ends:
            owned = [e for e in ends if e in labels.own]
            window[label] = max(owned or ends)
        else:
            window[label] = _shift_year(latest_end, label - latest_label)

    splits = _find_splits(index, chart, mapping, unit_for, sorted(labels.annual_ends))

    active = [o for o in overrides if o.status == "active" and o.key_kind == "concept"]
    pending = [o for o in overrides if o.status == "pending" and o.key_kind == "concept"]

    facts: list[Fact] = []
    for line in chart.lines:
        unit = unit_for[line.unit]
        for label, end in sorted(window.items()):
            facts.append(_figure(
                company_id, source, line, label, end, unit, currency, labels, index,
                mapping, [o for o in active if o.line_item == line.id and o.covers(end)],
                [o for o in pending if o.line_item == line.id and o.covers(end)], splits,
            ))
    return NormaliseResult(facts, currency, labels, dropped, splits)


def _find_splits(index: dict[tuple[str, date], list[RawFact]], chart: Chart, mapping: Mapping,
                 unit_for: dict[str, str], ends: list[date]) -> list[SplitEvent]:
    jumps = []
    for line in chart.lines:
        if line.unit != "shares":
            continue
        for end in ends:
            for cand in mapping.for_line(line.id):
                jumps.extend(share_count_jumps(
                    _observations(index, cand, end, line, unit_for[line.unit])))
    return detect_splits(jumps)


def _observations(index: dict[tuple[str, date], list[RawFact]], cand: Candidate, end: date,
                  line: ChartLine, unit: str) -> list[Obs]:
    return [Obs(cand.concept, f.value * cand.sign, f.accession, f.filed, f.start)
            for f in index.get((cand.concept, end), []) if _matches(f, line, unit)]


def _figure(
    company_id: str, source: Source, line: ChartLine, label: int, end: date, unit: str,
    currency: str, labels: YearLabels, index: dict[tuple[str, date], list[RawFact]],
    mapping: Mapping, active: list[Override], pending: list[Override], splits: list[SplitEvent],
) -> Fact:
    override_for = {o.key: o for o in active}
    candidates = list(mapping.for_line(line.id)) + [
        Candidate(o.key, 1, judgement=True) for o in active]
    selection = select_value(
        [(c, _observations(index, c, end, line, unit)) for c in candidates])

    base: dict[str, Any] = dict(
        company_id=company_id, line_item=line.id, fiscal_year=label,
        period_end=end.isoformat(), source=source,
    )
    own = end in labels.own
    if selection is None:
        for o in pending:
            if _observations(index, Candidate(o.key), end, line, unit):
                return Fact(**base, status=Status.MISSING, reason="override_pending",
                            detail={"override_id": o.id, "concept": o.key})
        return Fact(**base, status=Status.MISSING,
                    reason="not_tagged" if own else "no_filing_for_year")
    if selection.status == CONFLICT:
        return Fact(**base, status=Status.CONFLICT, reason=selection.reason or "conflict",
                    detail={"alternatives": selection.alternatives})

    assert selection.chosen is not None and selection.candidate is not None
    chosen, cand = selection.chosen, selection.candidate
    flags: list[Flag] = []
    detail: dict[str, Any] = {}
    value = chosen.value
    per_unit = line.unit in ("shares", "per_share")
    if cand.judgement:
        flags.append(Flag.JUDGEMENT)
    if cand.concept in override_for:
        detail["override_id"] = override_for[cand.concept].id
    if per_unit and splits:
        factor, unknown = basis_factor(chosen.filed, splits)
        if unknown:  # between the filings that bracket a split: never guess the basis
            return Fact(**base, status=Status.MISSING, reason="split_adjustment_unknown")
        if factor != 1:
            value = value * factor if line.unit == "shares" else value / factor
            detail["split_adjustment"] = {"factor": str(factor), "from_value": str(chosen.value),
                                          "latest_filing": chosen.accession}
    if selection.status == RESTATED:
        assert selection.original is not None
        detail.update(original_value=str(selection.original.value),
                      original_document=selection.original.accession,
                      restated_in=chosen.accession)
        if per_unit and explained_by_split(
                selection.original.value, chosen.value, per_share=line.unit == "per_share",
                events=splits):
            detail["split_restated"] = True  # the later filing only re-based a split
        else:
            flags.append(Flag.RESTATED)
    if not own:
        detail["fiscal_year_derived"] = True
    return Fact(
        **base, status=Status.OFFICIAL, value=value,
        period_start=chosen.start.isoformat() if chosen.start else None, unit=unit,
        currency=None if line.unit == "shares" else currency, document=chosen.accession,
        concept=cand.concept, flags=tuple(flags), detail=detail,
    )


def extension_gaps(raw: list[RawFact], overrides: Iterable[Override] = ()) -> list[dict[str, Any]]:
    """Company-extension concepts nobody mapped: shown as gaps, never guessed into a line."""
    targeted = [o for o in overrides if o.key_kind == "concept"]
    gaps: dict[tuple[str, date, str], dict[str, Any]] = {}
    for f in raw:
        if f.concept.startswith(_STANDARD_PREFIXES) or not is_annual_form(f.form):
            continue
        if f.start is not None and not is_annual_duration(f.start, f.end):
            continue
        if any(o.key == f.concept and o.covers(f.end) for o in targeted):
            continue
        gaps[(f.concept, f.end, f.accession)] = {
            "concept": f.concept, "period_end": f.end.isoformat(),
            "period_start": f.start.isoformat() if f.start else None, "value": f.value,
            "unit": f.unit, "document": f.accession, "reason": "no_mapping"}
    return sorted(gaps.values(), key=lambda g: (g["concept"], g["period_end"]))
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_normalise.py tests/test_normalise_splits.py -q
.venv/bin/ruff check .
```

Esperado: `26 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/normalise.py tests/rawfacts.py tests/test_normalise.py tests/test_normalise_splits.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: normaliser with restatement, split and override handling"
```

### Task 15: Identidades contables

Siete identidades: balance, activo = pasivo + patrimonio (con una variante para quien no etiqueta minoritarios), patrimonio = atribuible + minoritarios, beneficio bruto, variación de caja y su arrastre entre años. Si falla una, **todas las cifras `official` de ese estado y año** pasan a `official_inconsistent` con la lista de identidades que fallaron, y el valor se conserva. Una identidad con un término ausente es `NOT_CHECKED` y se dice en `valor gaps`: nunca se da por buena. **Review Focus 2**: patrimonio negativo y pérdidas no son una inconsistencia.

**Files:**
- Create: `src/valor/integrity.py`
- Test: `tests/test_integrity.py`

**Interfaces:**
- Consumes: `Fact`, `Status` (Task 6); `unit_of` (Task 6); `Chart`, `Mapping` (Task 9).
- Produces: `Identity` (con `skip_if_untagged`, `only_if_untagged`), `identities(mapping) -> list[Identity]`, `IdentityResult(identity, fiscal_year, outcome, detail)` con `as_dict()`, resultados `PASS`, `FAIL`, `NOT_CHECKED`; `check_integrity(facts, chart, mapping) -> (facts, results)`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_integrity.py`:

```python
from decimal import Decimal

from valor.chart import load_us_gaap
from valor.integrity import FAIL, NOT_CHECKED, PASS, check_integrity
from valor.model import Fact, Source, Status

CHART, MAPPING = load_us_gaap()


def fact(line, year, value, status=Status.OFFICIAL):
    kw = dict(value=Decimal(value), unit="USD") if status == Status.OFFICIAL else dict(
        reason="not_tagged")
    return Fact("sec:1", line, year, f"{year}-09-30", Source.SEC_XBRL, status, **kw)


def statement(year, **lines):
    return [fact(line, year, v) for line, v in lines.items()]


M = 1_000_000
BALANCED = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                     total_liabilities=300 * M, total_equity=200 * M, equity_attrib=190 * M,
                     minorities_bs=10 * M)


def outcome(results, identity, year=2021):
    [r] = [r for r in results if r.identity == identity and r.fiscal_year == year]
    return r.outcome


def untagged(line, year):
    return Fact("sec:1", line, year, f"{year}-09-30", Source.SEC_XBRL, Status.MISSING,
                reason="not_tagged")


def test_a_filer_without_minorities_is_checked_against_attributable_equity():
    ok = (statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                    total_liabilities=300 * M, equity_attrib=200 * M)
          + [untagged("total_equity", 2021), untagged("minorities_bs", 2021)])
    _, results = check_integrity(ok, CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity_no_minorities") == PASS
    ids = {r.identity for r in results if r.fiscal_year == 2021}
    assert "bs_liabilities_equity" not in ids and "bs_equity_split" not in ids  # n/a, no noise
    bad = (statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                     total_liabilities=300 * M, equity_attrib=150 * M)
           + [untagged("total_equity", 2021), untagged("minorities_bs", 2021)])
    marked, results = check_integrity(bad, CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity_no_minorities") == FAIL
    assert all(f.status == Status.OFFICIAL_INCONSISTENT for f in marked if f.value is not None)


def test_a_balanced_balance_sheet_passes_every_identity_it_can_run():
    facts, results = check_integrity(BALANCED, CHART, MAPPING)
    assert all(f.status == Status.OFFICIAL for f in facts)
    assert [outcome(results, i) for i in
            ("bs_balance", "bs_liabilities_equity", "bs_equity_split")] == [PASS] * 3


def test_a_balance_sheet_that_does_not_balance_is_official_inconsistent_with_the_identity():
    bad = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                    total_liabilities=300 * M, total_equity=150 * M)
    facts, results = check_integrity(bad + statement(2021, revenue=10 * M), CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == FAIL
    bs = [f for f in facts if f.line_item.startswith(("total_",))]
    assert {f.status for f in bs} == {Status.OFFICIAL_INCONSISTENT}
    assert bs[0].value is not None  # values are kept
    assert bs[0].detail["failed_identities"] == ["bs_liabilities_equity"]
    revenue = next(f for f in facts if f.line_item == "revenue")
    assert revenue.status == Status.OFFICIAL  # another statement is untouched


def test_rounding_of_one_reported_unit_per_line_is_tolerated():
    facts = statement(2021, gross_profit=100 * M, revenue=300 * M, cost_of_sales=200 * M + M)
    _, results = check_integrity(facts, CHART, MAPPING)
    assert outcome(results, "is_gross_profit") == PASS  # off by 1M, tolerance 3M
    far = statement(2021, gross_profit=100 * M, revenue=300 * M, cost_of_sales=210 * M)
    assert outcome(check_integrity(far, CHART, MAPPING)[1], "is_gross_profit") == FAIL


def test_a_missing_input_is_not_checked_and_never_passes():
    facts = statement(2021, total_assets=500 * M) + [
        fact("total_liabilities_and_equity", 2021, 0, Status.MISSING)]
    _, results = check_integrity(facts, CHART, MAPPING)
    [r] = [r for r in results if r.identity == "bs_balance"]
    assert r.outcome == NOT_CHECKED and "total_liabilities_and_equity" in r.detail


def test_a_conflicted_input_is_not_checked():
    facts = statement(2021, total_assets=500 * M) + [
        Fact("sec:1", "total_liabilities_and_equity", 2021, "2021-09-30", Source.SEC_XBRL,
             Status.CONFLICT, reason="conflict:concepts")]
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "bs_balance") == NOT_CHECKED


def test_cash_flow_net_change_includes_fx_as_the_mapping_says():
    cf = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M,
                   fx_effect=1 * M)
    assert outcome(check_integrity(cf, CHART, MAPPING)[1], "cf_net_change") == PASS
    off = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M,
                    fx_effect=-9 * M)
    assert outcome(check_integrity(off, CHART, MAPPING)[1], "cf_net_change") == FAIL


def test_cash_roll_uses_the_previous_year_and_is_not_checked_for_the_first_year():
    facts = (statement(2020, cash_cf=100 * M)
             + statement(2021, cash_cf=114 * M, net_change_cash=14 * M))
    _, results = check_integrity(facts, CHART, MAPPING)
    assert outcome(results, "cf_cash_roll", 2021) == PASS
    assert outcome(results, "cf_cash_roll", 2020) == NOT_CHECKED
    broken = (statement(2020, cash_cf=100 * M)
              + statement(2021, cash_cf=130 * M, net_change_cash=14 * M))
    marked, results = check_integrity(broken, CHART, MAPPING)
    assert outcome(results, "cf_cash_roll", 2021) == FAIL
    assert {f.status for f in marked if f.fiscal_year == 2021} == {Status.OFFICIAL_INCONSISTENT}
    assert {f.status for f in marked if f.fiscal_year == 2020} == {Status.OFFICIAL}


def test_a_loss_making_company_with_negative_equity_is_not_flagged_inconsistent():
    # liabilities exceed assets: equity is legitimately negative (buy-backs, accumulated losses)
    deficit = statement(2021, total_assets=300 * M, total_liabilities_and_equity=300 * M,
                        total_liabilities=380 * M, total_equity=-80 * M, equity_attrib=-80 * M,
                        net_profit_attrib=-25 * M)
    deficit += [untagged("minorities_bs", 2021)]
    facts, results = check_integrity(deficit, CHART, MAPPING)
    assert all(f.status == Status.OFFICIAL for f in facts if f.value is not None)
    assert not [r for r in results if r.outcome == FAIL]
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_integrity.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.integrity'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/integrity.py`:

```python
"""Accounting identities run on every statement of every year.

The same identities are reused for PDF figures later. A year that fails keeps its values
(status ``official_inconsistent``) and the failing identity is listed; an identity with a
missing input is ``not_checked``, never assumed to pass.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Any

from valor.chart import Chart, Mapping
from valor.model import Fact, Status
from valor.numbers import unit_of

PASS, FAIL, NOT_CHECKED = "pass", "fail", "not_checked"


@dataclass(frozen=True)
class Identity:
    id: str
    statement: str  # the statement whose figures are marked when it fails
    description: str
    terms: tuple[tuple[int, str, int], ...]  # (sign, chart line, year offset); sums to zero
    # A filer with no minorities does not tag a total-equity line: tagged-nothing is not missing
    # data, so these two switches pick the variant of the identity that fits the filer.
    skip_if_untagged: tuple[str, ...] = ()  # not applicable when ALL these lines are untagged
    only_if_untagged: tuple[str, ...] = ()  # applicable only when ALL these lines are untagged


@dataclass(frozen=True)
class IdentityResult:
    identity: str
    fiscal_year: int
    outcome: str
    detail: str

    def as_dict(self) -> dict[str, Any]:
        return {"identity": self.identity, "fiscal_year": self.fiscal_year,
                "outcome": self.outcome, "detail": self.detail}


def identities(mapping: Mapping) -> list[Identity]:
    cash_flow = [(1, "cfo", 0), (1, "cfi", 0), (1, "cff", 0)]
    if mapping.options.get("net_change_cash_includes_fx"):
        cash_flow.append((1, "fx_effect", 0))
    return [
        Identity("bs_balance", "bs", "total assets = total liabilities and equity",
                 ((1, "total_assets", 0), (-1, "total_liabilities_and_equity", 0))),
        Identity("bs_liabilities_equity", "bs",
                 "total liabilities and equity = total liabilities + total equity",
                 ((1, "total_liabilities_and_equity", 0), (-1, "total_liabilities", 0),
                  (-1, "total_equity", 0)),
                 skip_if_untagged=("total_equity", "minorities_bs")),
        Identity("bs_liabilities_equity_no_minorities", "bs",
                 "total liabilities and equity = total liabilities + attributable equity "
                 "(no minorities tagged)",
                 ((1, "total_liabilities_and_equity", 0), (-1, "total_liabilities", 0),
                  (-1, "equity_attrib", 0)),
                 only_if_untagged=("total_equity", "minorities_bs")),
        Identity("bs_equity_split", "bs", "total equity = attributable equity + minorities",
                 ((1, "total_equity", 0), (-1, "equity_attrib", 0), (-1, "minorities_bs", 0)),
                 skip_if_untagged=("minorities_bs",)),
        Identity("is_gross_profit", "is", "gross profit = revenue - cost of sales",
                 ((1, "gross_profit", 0), (-1, "revenue", 0), (1, "cost_of_sales", 0))),
        Identity("cf_net_change", "cf", "net change in cash = CFO + CFI + CFF (+ FX effect)",
                 tuple([(1, "net_change_cash", 0)] + [(-s, line, o) for s, line, o in cash_flow])),
        Identity("cf_cash_roll", "cf", "closing cash = opening cash + net change in cash",
                 ((1, "cash_cf", 0), (-1, "cash_cf", -1), (-1, "net_change_cash", 0))),
    ]


def _usable(fact: Fact | None) -> bool:
    return fact is not None and fact.status == Status.OFFICIAL and fact.value is not None


def _untagged(fact: Fact | None) -> bool:
    return fact is not None and fact.status == Status.MISSING and fact.reason == "not_tagged"


def check_integrity(
    facts: list[Fact], chart: Chart, mapping: Mapping
) -> tuple[list[Fact], list[IdentityResult]]:
    by_key = {(f.line_item, f.fiscal_year): f for f in facts}
    years = sorted({f.fiscal_year for f in facts})
    results: list[IdentityResult] = []
    failed: dict[tuple[str, int], list[str]] = {}  # (statement, year) -> identity ids

    for identity in identities(mapping):
        for year in years:
            if identity.skip_if_untagged and all(
                    _untagged(by_key.get((line, year))) for line in identity.skip_if_untagged):
                continue
            if identity.only_if_untagged and not all(
                    _untagged(by_key.get((line, year))) for line in identity.only_if_untagged):
                continue
            terms = [(s, line, by_key.get((line, year + off))) for s, line, off in identity.terms]
            unusable = sorted({line for _, line, f in terms if not _usable(f)})
            if unusable:
                results.append(IdentityResult(identity.id, year, NOT_CHECKED,
                                              "missing input: " + ", ".join(unusable)))
                continue
            total = sum((Decimal(s) * f.value for s, _, f in terms), Decimal(0))  # type: ignore[union-attr]
            tolerance = sum((unit_of(f.value) for _, _, f in terms), Decimal(0))  # type: ignore[arg-type]
            if abs(total) <= tolerance:
                results.append(IdentityResult(identity.id, year, PASS, f"difference {total}"))
            else:
                results.append(IdentityResult(
                    identity.id, year, FAIL,
                    f"{identity.description}: off by {total} (tolerance {tolerance})"))
                failed.setdefault((identity.statement, year), []).append(identity.id)

    marked: list[Fact] = []
    for f in facts:
        ids = failed.get((chart.line(f.line_item).statement, f.fiscal_year))
        if ids and f.status == Status.OFFICIAL:
            marked.append(replace(f, status=Status.OFFICIAL_INCONSISTENT,
                                  detail={**f.detail, "failed_identities": list(ids)}))
        else:
            marked.append(f)
    return marked, results
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_integrity.py -q
.venv/bin/ruff check .
```

Esperado: `9 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/integrity.py tests/test_integrity.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: accounting identity checks"
```

### Task 16: Inline XBRL y documentos con texto normalizado

`companyfacts` solo trae los conceptos de la taxonomía estándar y los de extensión de la empresa que ya hayan sido «vistos» por la SEC; los conceptos propios de la empresa (p. ej. `acme:SubscriptionRevenue`) hay que sacarlos del propio informe. Esta tarea lee el inline XBRL del documento principal para detectarlos y guarda además el texto del informe, normalizado (comillas, espacios, signos), que el Plan 5 usará para comprobar citas literales.

**Files:**
- Create: `src/valor/sec/instance.py`, `src/valor/documents.py`
- Test: `tests/test_instance.py`, `tests/test_documents.py`

**Interfaces:**
- Consumes: `RawFact` (Task 10); `CachedFetcher` (Task 8); `Store`, `Document` (Task 7).
- Produces: `parse_inline_facts(html, *, accession, form, filed) -> (list[RawFact], has_inline: bool)` (escala, signo, formatos de número, unidades; ignora contextos con dimensiones y los prefijos estándar), `looks_like_inline_xbrl(html)`; `fold_typography(text)`, `normalise_for_match(text)`, `html_to_text(raw) -> str`, `store_document(store, fetcher, docs_dir, *, company_id, kind, url, accession, filed) -> Document`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_instance.py`:

```python
from datetime import date
from decimal import Decimal

from valor.sec.instance import looks_like_inline_xbrl, parse_inline_facts

DOC = b"""<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"
      xmlns:xbrli="http://www.xbrl.org/2003/instance"
      xmlns:xbrldi="http://xbrl.org/2006/xbrldi"
      xmlns:us-gaap="http://fasb.org/us-gaap/2023"
      xmlns:acme="http://acme.example/20230930">
<body>
 <ix:header><ix:resources>
  <xbrli:context id="FY23"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   </xbrli:entity><xbrli:period><xbrli:startDate>2022-10-01</xbrli:startDate>
   <xbrli:endDate>2023-09-30</xbrli:endDate></xbrli:period></xbrli:context>
  <xbrli:context id="Q4"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   </xbrli:entity><xbrli:period><xbrli:startDate>2023-07-01</xbrli:startDate>
   <xbrli:endDate>2023-09-30</xbrli:endDate></xbrli:period></xbrli:context>
  <xbrli:context id="Seg"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   <xbrli:segment><xbrldi:explicitMember dimension="acme:RegionAxis">acme:EuropeMember
   </xbrldi:explicitMember></xbrli:segment></xbrli:entity><xbrli:period>
   <xbrli:startDate>2022-10-01</xbrli:startDate><xbrli:endDate>2023-09-30</xbrli:endDate>
   </xbrli:period></xbrli:context>
  <xbrli:context id="I23"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   </xbrli:entity><xbrli:period><xbrli:instant>2023-09-30</xbrli:instant></xbrli:period>
  </xbrli:context>
  <xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
  <xbrli:unit id="eps"><xbrli:divide><xbrli:unitNumerator><xbrli:measure>iso4217:USD
   </xbrli:measure></xbrli:unitNumerator><xbrli:unitDenominator><xbrli:measure>xbrli:shares
   </xbrli:measure></xbrli:unitDenominator></xbrli:divide></xbrli:unit>
 </ix:resources></ix:header>
 <p>Subscriptions <ix:nonFraction name="acme:SubscriptionRevenue" contextRef="FY23"
    unitRef="usd" decimals="-6" scale="6" format="ixt:num-dot-decimal">12,345</ix:nonFraction></p>
 <p>Loss <ix:nonFraction name="acme:OtherLoss" contextRef="FY23" unitRef="usd" scale="6"
    sign="-">1.5</ix:nonFraction> and nil
    <ix:nonFraction name="acme:Nothing" contextRef="FY23" unitRef="usd"
    format="ixt:fixed-zero">&#8212;</ix:nonFraction></p>
 <p>Quarter <ix:nonFraction name="acme:QuarterOnly" contextRef="Q4" unitRef="usd">5
    </ix:nonFraction> segment <ix:nonFraction name="acme:EuropeSales" contextRef="Seg"
    unitRef="usd">9</ix:nonFraction> standard
    <ix:nonFraction name="us-gaap:Revenues" contextRef="FY23" unitRef="usd">1</ix:nonFraction>
    balance <ix:nonFraction name="acme:Backlog" contextRef="I23" unitRef="usd" scale="3"
    format="ixt:num-comma-decimal">1.234,5</ix:nonFraction> per share
    <ix:nonFraction name="acme:Adj" contextRef="FY23" unitRef="eps">2.5</ix:nonFraction></p>
</body></html>"""

ARGS = dict(accession="0000999999-23-000001", form="10-K", filed=date(2023, 11, 1))


def by_name(facts):
    return {f.concept: f for f in facts}


def test_extension_facts_are_read_with_scale_sign_and_formats():
    facts, inline = parse_inline_facts(DOC, **ARGS)
    assert inline is True
    got = by_name(facts)
    assert got["acme:SubscriptionRevenue"].value == Decimal("12345000000")
    assert got["acme:SubscriptionRevenue"].start == date(2022, 10, 1)
    assert got["acme:SubscriptionRevenue"].end == date(2023, 9, 30)
    assert got["acme:SubscriptionRevenue"].unit == "USD"
    assert got["acme:OtherLoss"].value == Decimal("-1500000")  # sign + scale
    assert got["acme:Nothing"].value == 0  # em dash with a zero format
    assert got["acme:Backlog"].value == Decimal("1234500")  # comma decimal, scale 3
    assert got["acme:Backlog"].start is None and got["acme:Backlog"].end == date(2023, 9, 30)
    assert got["acme:Adj"].unit == "USD/shares"


def test_dimensional_and_standard_facts_are_not_returned():
    names = set(by_name(parse_inline_facts(DOC, **ARGS)[0]))
    assert "acme:EuropeSales" not in names  # segment context
    assert "us-gaap:Revenues" not in names  # companyfacts already has it


def test_filing_attributes_are_carried_and_fy_is_unknown():
    f = by_name(parse_inline_facts(DOC, **ARGS)[0])["acme:SubscriptionRevenue"]
    assert (f.accession, f.form, f.filed, f.fy) == (
        "0000999999-23-000001", "10-K", date(2023, 11, 1), None)


def test_a_document_without_inline_xbrl_is_reported_as_such():
    plain = b"<html><body><p>Revenue 1,000</p></body></html>"
    assert parse_inline_facts(plain, **ARGS) == ([], False)
    assert looks_like_inline_xbrl(DOC) and not looks_like_inline_xbrl(plain)


def test_garbage_does_not_crash():
    assert parse_inline_facts(b"not xml at all", **ARGS) == ([], False)
```

Fichero `tests/test_documents.py`:

```python
from datetime import date

from valor.documents import fold_typography, html_to_text, normalise_for_match, store_document
from valor.http import CachedFetcher, seed_cache
from valor.store import Company, Store

HTML = """<?xml version="1.0" encoding="utf-8"?>
<html><head><title>x</title><style>p{color:red}</style></head><body>
<ix:header>hidden resources</ix:header>
<h2>Item 1A.  Risk Factors</h2>
<p>Our results depend on “the cost of components” — and on demand.</p>
<table><tr><td>Net&nbsp;sales</td><td>1,000</td></tr></table>
<script>var x = 1;</script>
<p>We can’t assure   growth.</p></body></html>""".encode()


def test_html_to_text_keeps_one_block_per_line_and_drops_hidden_parts():
    text = html_to_text(HTML)
    lines = text.splitlines()
    assert "Item 1A. Risk Factors" in lines
    assert 'Our results depend on "the cost of components" - and on demand.' in lines
    assert "hidden resources" not in text and "var x" not in text and "color:red" not in text
    assert "Net sales" in text and "We can't assure growth." in lines


def test_normalise_for_match_is_symmetric_across_typography_and_whitespace():
    quote = "We can't assure “growth”"
    stored = "We can’t   assure\n\"growth\""
    assert normalise_for_match(quote) == normalise_for_match(stored)
    assert normalise_for_match("Growth") == normalise_for_match("GROWTH")
    assert fold_typography("a–b c") == "a-b c"


def test_store_document_writes_raw_text_and_row(tmp_path):
    url = "https://www.sec.gov/Archives/edgar/data/1/000000000123000001/a.htm"
    cache = tmp_path / "cache"
    seed_cache(cache, url, HTML, "2026-10-21")
    store = Store(":memory:")
    store.upsert_company(Company("sec:1", "Acme"))
    fetcher = CachedFetcher(cache, offline=True, today=lambda: date(2026, 10, 21))
    doc = store_document(store, fetcher, tmp_path / "docs", company_id="sec:1",
                         kind="sec_filing", url=url, accession="0000000001-23-000001",
                         filed="2023-11-01")
    assert (tmp_path / "docs" / "sec_1" / "0000000001-23-000001" / "a.htm").read_bytes() == HTML
    assert "Item 1A. Risk Factors" in open(doc.text_path, encoding="utf-8").read()
    [row] = store.documents("sec:1", kind="sec_filing")
    assert (row.url, row.sha256 == doc.sha256, row.filed) == (url, True, "2023-11-01")
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_instance.py tests/test_documents.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.sec.instance'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/sec/instance.py`:

```python
"""Company-extension facts from a filing's inline XBRL.

``companyfacts`` only carries the standard taxonomies, so a line a company tagged with its own
concept would look merely absent. This reads the filing's primary document (inline XBRL)
and returns the numeric, non-dimensional facts that use a company prefix.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from lxml import etree

from valor.sec.facts import RawFact

IX_NAMESPACES = ("http://www.xbrl.org/2013/inlineXBRL", "http://www.xbrl.org/2008/inlineXBRL")
XBRLI = "http://www.xbrl.org/2003/instance"
STANDARD_PREFIXES = frozenset({
    "us-gaap", "ifrs-full", "dei", "srt", "ecd", "invest", "country", "currency", "stpr",
    "exch", "naics", "sic", "utr",
})
_ZERO_FORMATS = ("zerodash", "fixed-zero", "fixedzero")
_COMMA_DECIMAL = ("numcommadecimal", "num-comma-decimal", "numdotcomma")


def _q(ns: str, name: str) -> str:
    return f"{{{ns}}}{name}"


def _measure(text: str) -> str:
    text = text.strip()
    return text.split(":", 1)[1] if text.startswith("iso4217:") else (
        "shares" if text.endswith("shares") else text)


def _units(root: etree._Element) -> dict[str, str]:
    units: dict[str, str] = {}
    for unit in root.iter(_q(XBRLI, "unit")):
        divide = unit.find(_q(XBRLI, "divide"))
        if divide is not None:
            num = divide.find(f"{_q(XBRLI, 'unitNumerator')}/{_q(XBRLI, 'measure')}")
            den = divide.find(f"{_q(XBRLI, 'unitDenominator')}/{_q(XBRLI, 'measure')}")
            if num is not None and den is not None:
                units[unit.get("id", "")] = f"{_measure(num.text or '')}/{_measure(den.text or '')}"
        else:
            measure = unit.find(_q(XBRLI, "measure"))
            if measure is not None:
                units[unit.get("id", "")] = _measure(measure.text or "")
    return units


def _contexts(root: etree._Element) -> dict[str, tuple[date | None, date]]:
    """Non-dimensional contexts only: (start or None, end)."""
    out: dict[str, tuple[date | None, date]] = {}
    for ctx in root.iter(_q(XBRLI, "context")):
        if ctx.find(f".//{_q(XBRLI, 'segment')}") is not None:
            continue  # a dimensional fact (segment, product...) is not a line of the statements
        period = ctx.find(_q(XBRLI, "period"))
        if period is None:
            continue
        instant = period.find(_q(XBRLI, "instant"))
        if instant is not None and instant.text:
            out[ctx.get("id", "")] = (None, date.fromisoformat(instant.text.strip()))
            continue
        s, e = period.find(_q(XBRLI, "startDate")), period.find(_q(XBRLI, "endDate"))
        if s is not None and e is not None and s.text and e.text:
            out[ctx.get("id", "")] = (date.fromisoformat(s.text.strip()),
                                      date.fromisoformat(e.text.strip()))
    return out


def _number(raw: str, fmt: str, scale: int, negative: bool) -> Decimal | None:
    fmt = fmt.split(":")[-1].lower()
    text = raw.strip().replace(" ", "").replace(" ", "")
    if fmt in _ZERO_FORMATS or text in ("-", "—", "–", ""):
        value = Decimal(0)
    else:
        if fmt in _COMMA_DECIMAL:
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
        try:
            value = Decimal(text)
        except InvalidOperation:
            return None
    value = value.scaleb(scale)
    return -value if negative else value


def parse_inline_facts(html: bytes, *, accession: str, form: str, filed: date
                       ) -> tuple[list[RawFact], bool]:
    """Return (extension facts, document_has_inline_xbrl)."""
    parser = etree.XMLParser(recover=True, huge_tree=True, resolve_entities=False)
    root = etree.fromstring(html, parser)
    if root is None:
        return [], False
    nodes = [n for ns in IX_NAMESPACES for n in root.iter(_q(ns, "nonFraction"))]
    if not nodes:
        return [], False
    units, contexts = _units(root), _contexts(root)
    facts: list[RawFact] = []
    for node in nodes:
        name = node.get("name", "")
        prefix = name.split(":", 1)[0]
        if prefix in STANDARD_PREFIXES or ":" not in name:
            continue
        if node.get("{http://www.w3.org/2001/XMLSchema-instance}nil") == "true":
            continue
        ctx, unit = contexts.get(node.get("contextRef", "")), units.get(node.get("unitRef", ""))
        if ctx is None or unit is None:
            continue
        value = _number("".join(node.itertext()), node.get("format", ""),
                        int(node.get("scale", "0") or 0), node.get("sign") == "-")
        if value is None:
            continue
        facts.append(RawFact(name, unit, ctx[0], ctx[1], value, accession, form, filed, None, None))
    return facts, True


_TAG = re.compile(rb"<ix:nonFraction", re.I)


def looks_like_inline_xbrl(html: bytes) -> bool:
    """Cheap pre-check used to report which years could not be scanned for extensions."""
    return bool(_TAG.search(html))
```

Fichero `src/valor/documents.py`:

```python
"""Primary documents of filings, stored with a normalised text for later citation checks."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from lxml import html as lxml_html

from valor.http import CachedFetcher
from valor.store import Document, Store

_BLOCK = {"p", "div", "br", "tr", "li", "table", "h1", "h2", "h3", "h4", "h5", "h6", "section",
          "article", "ul", "ol", "dt", "dd", "caption", "pre"}
_FOLD = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
    "“": '"', "”": '"', "„": '"', "″": '"',
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-",
    " ": " ", " ": " ", " ": " ", "​": "",
})


def fold_typography(text: str) -> str:
    """Curly quotes, dashes and non-breaking spaces to plain ASCII equivalents."""
    return text.translate(_FOLD)


def normalise_for_match(text: str) -> str:
    """The one normalisation applied to BOTH a quote and a stored text before comparing."""
    return re.sub(r"\s+", " ", fold_typography(text)).strip().casefold()


def _decode(raw: bytes) -> str:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    return re.sub(r"^\s*<\?xml[^>]*\?>", "", text)  # lxml refuses str input that declares an encoding


def html_to_text(raw: bytes) -> str:
    """Readable text, one block per line, without scripts, styles or inline-XBRL headers."""
    doc = lxml_html.fromstring(_decode(raw))
    for bad in doc.xpath("//script|//style|//head|//*[name()='ix:header']"):
        parent = bad.getparent()
        if parent is None:
            continue
        if bad.tail:  # keep the text that follows the removed element
            prev = bad.getprevious()
            if prev is not None:
                prev.tail = (prev.tail or "") + bad.tail
            else:
                parent.text = (parent.text or "") + bad.tail
        parent.remove(bad)
    for el in doc.iter():
        if not isinstance(el.tag, str):
            continue
        tag = el.tag.lower()
        if tag in _BLOCK:
            el.tail = "\n" + (el.tail or "")
        elif tag in ("td", "th"):
            el.tail = " " + (el.tail or "")
    lines = (re.sub(r"[ \t\r\f\v]+", " ", fold_typography(line)).strip()
             for line in doc.text_content().split("\n"))
    return "\n".join(line for line in lines if line) + "\n"


def store_document(
    store: Store, fetcher: CachedFetcher, docs_dir: Path, *, company_id: str, kind: str,
    url: str, accession: str | None, filed: str | None,
) -> Document:
    """Fetch (never stale: filings are immutable), keep the raw bytes and the normalised text."""
    got = fetcher.get(url, max_age_days=None)
    folder = docs_dir / re.sub(r"[^A-Za-z0-9._-]+", "_", company_id) / (accession or "doc")
    folder.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", url.rsplit("/", 1)[-1]) or "document"
    raw_path, text_path = folder / stem, folder / f"{stem}.txt"
    raw_path.write_bytes(got.body)
    text_path.write_text(html_to_text(got.body), encoding="utf-8")
    doc = Document(
        url=url, company_id=company_id, kind=kind, raw_path=str(raw_path),
        text_path=str(text_path), sha256=hashlib.sha256(got.body).hexdigest(),
        fetched_on=got.fetched_on.isoformat(), accession=accession, filed=filed,
    )
    store.upsert_document(doc)
    return doc
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_instance.py tests/test_documents.py -q
.venv/bin/ruff check .
```

Esperado: `8 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/sec/instance.py src/valor/documents.py tests/test_instance.py tests/test_documents.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: inline XBRL extension scan and normalised document text"
```

### Task 17: Orquestación y línea de comandos

Es la primera tarea en la que algo se puede **usar**. Pruebas de punta a punta sobre Acme en modo `offline`: `fetch` guarda cifras y documentos y dice la ejecución; `accounts` devuelve valores con su marca y su concepto; `gaps` lista lo no etiquetado, lo no comprobado y las extensiones sin mapear; el flujo de override (pendiente → `missing:override_pending` → aprobada con `--non-interactive` → cifra con marca `J`); una empresa financiera se detiene antes de producir ninguna cifra; una consulta ambigua se lista y no se resuelve. **Review Focus 3 y 5**: un registrante sin informe anual da `no_annual_reports` sin guardar nada, y repetir `fetch` no duplica.

**Files:**
- Create: `src/valor/marks.py`, `src/valor/pipeline.py`, `src/valor/cli.py`
- Test: `tests/test_pipeline_cli.py`

**Interfaces:**
- Consumes: `Store`, `Company` (7); `CachedFetcher` (8); `load_us_gaap` (9); `SecClient`, `Candidate`, `parse_companyfacts`, `document_url`, `is_financial_sic`, `UnsupportedQuery` (10); `build_year_labels` (11); `add_override`, `approve_override`, `get_override`, `overrides_for` (12); `normalise`, `extension_gaps` (14); `check_integrity` (15); `parse_inline_facts`, `store_document` (16).
- Produces: `valor find|fetch|accounts|gaps|override|status` (entrada `valor.cli:main(argv=None, env=None) -> int`); `fetch_sec(store, client, fetcher, docs_dir, chart, mapping, cik, *, years=12) -> FetchReport`; `OutOfScope`, `NoAnnualReports`; `mark(fact) -> '✓' | '✓!' | '✓J' | '—'`. Códigos de salida 0/1/2/3.

- [ ] **Step 1: Escribir las pruebas que fallan**

Fichero `tests/test_pipeline_cli.py`:

```python
import json
from decimal import Decimal

import pytest

from valor.cli import main

from factories import seed_acme


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache")
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    out = capsys.readouterr().out
    return code, (json.loads(out) if out.lstrip().startswith(("{", "[")) else out)


def test_find_resolves_a_ticker_and_reports_scope(capsys, env):
    code, out = run(capsys, env, "find", "acme")
    assert code == 0 and out["ambiguous"] is False
    [c] = out["candidates"]
    assert (c["cik"], c["sic"], c["in_scope"]) == ("0000999999", "3571", True)


def test_fetch_stores_figures_and_documents_and_reports_the_run(capsys, env):
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "5")
    assert code == 0
    assert rep["fiscal_years"] == [2017, 2018, 2019, 2020, 2021]
    assert rep["currency"] == "USD" and rep["documents"] == 3
    assert rep["extension_scan"] == {a: "ok" for a in rep["extension_scan"]} and len(
        rep["extension_scan"]) == 3
    assert rep["inconsistent_years"] == [] and rep["restated_years"] == []
    assert rep["counts"]["official"] > 0 and rep["counts"]["missing"] > 0


def test_accounts_returns_hand_checked_values_with_marks(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "5")
    code, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assert code == 0 and acc["fiscal_years"] == [2019, 2020, 2021]
    lines = {line["line_item"]: line for line in acc["lines"]}
    rev = lines["revenue"]["values"]
    assert [Decimal(rev[y]["value"]) for y in ("2019", "2020", "2021")] == [
        Decimal(100_000_000), Decimal(110_000_000), Decimal(120_000_000)]
    assert rev["2021"]["mark"] == "✓" and rev["2021"]["concept"] == "us-gaap:Revenues"
    assert Decimal(lines["capex_ppe"]["values"]["2021"]["value"]) == Decimal(-8_000_000)
    assert lines["gross_profit"]["values"]["2020"]["period_end"] == "2020-09-30"
    assert lines["total_assets"]["values"]["2021"]["value"] == "560000000"


def test_accounts_table_is_human_readable(capsys, env):
    run(capsys, env, "fetch", "ACME")
    code, out = run(capsys, env, "accounts", "ACME", "--years", "3", "--table")
    assert code == 0 and "Revenue" in out and "120.0 ✓" in out


def test_gaps_lists_unmapped_extensions_and_what_could_not_be_checked(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, gaps = run(capsys, env, "gaps", "ACME")
    assert code == 0
    assert [g["concept"] for g in gaps["unmapped_extensions"]] == ["acme:SubscriptionRevenue"]
    assert "gross_profit" not in gaps["not_tagged_by_line"]
    assert "ebit" in gaps["not_tagged_by_line"]
    checked = {r["identity"] for r in gaps["identities_not_checked_or_failed"]}
    assert "cf_net_change" in checked  # net change in cash is not tagged: not checked


def test_unbalanced_balance_sheet_is_official_inconsistent_end_to_end(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", break_balance=True)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, rep = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert rep["inconsistent_years"] == [2021]
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assets = next(line for line in acc["lines"] if line["line_item"] == "total_assets")
    assert assets["values"]["2021"]["mark"] == "✓!"
    assert assets["values"]["2021"]["value"] == "560000000"  # kept
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["official_inconsistent"] == [
        {"fiscal_year": 2021, "failed_identities": ["bs_liabilities_equity_no_minorities"]}]


def test_override_flow_pending_then_approved_changes_the_figure(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, pending = run(capsys, env, "override", "ACME", "acme:SubscriptionRevenue", "ebit",
                        "--from", "2019-01-01", "--to", "2021-12-31", "--reason", "Extension")
    assert code == 0 and pending["status"] == "pending"
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    ebit = next(line for line in acc["lines"] if line["line_item"] == "ebit")["values"]["2021"]
    assert (ebit["status"], ebit["reason"], ebit["value"]) == ("missing", "override_pending", None)

    # no terminal and no explicit flag: refused
    code, err = run(capsys, env, "override", "approve", str(pending["id"]))
    assert code == 1 and err["error"] == "needs_a_person"

    code, active = run(capsys, env, "override", "approve", str(pending["id"]),
                       "--non-interactive")
    assert code == 0 and active["status"] == "active"
    assert active["approved_via"] == "non_interactive"
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    ebit = next(line for line in acc["lines"] if line["line_item"] == "ebit")["values"]["2021"]
    assert (ebit["value"], ebit["mark"]) == ("33000000", "✓J")
    _, gaps = run(capsys, env, "gaps", "ACME")
    assert gaps["unmapped_extensions"] == []


def test_financial_company_stops_before_producing_any_figure(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", sic="6021")
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "ACME")
    assert code == 3 and err["error"] == "out_of_scope" and "financial company" in err["message"]
    code, status = run(capsys, env, "status")
    assert status["companies"] == []


def test_ambiguous_company_is_listed_not_resolved(capsys, tmp_path):
    from factories import seed_tickers
    seed_tickers(tmp_path / "data" / "cache", [(1, "AAA", "Holdings One"), (2, "BBB", "Holdings Two")])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "holdings")
    assert code == 2 and err["error"] == "ambiguous" and len(err["candidates"]) == 2


def test_unfetched_company_and_offline_miss_are_clean_errors(capsys, env):
    code, err = run(capsys, env, "accounts", "ACME")
    assert code == 1 and err["error"] == "not_fetched"
    code, err = run(capsys, env, "find", "ES0148396007")
    assert code == 1 and err["error"] == "UnsupportedQuery"


def test_status_lists_fetched_companies(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, status = run(capsys, env, "status")
    [c] = status["companies"]
    assert (c["ticker"], c["fiscal_years"]) == ("ACME", [2019, 2020, 2021])


def test_a_second_fetch_replaces_the_figures_instead_of_doubling_them(capsys, env):
    _, first = run(capsys, env, "fetch", "ACME", "--years", "3")
    _, second = run(capsys, env, "fetch", "ACME", "--years", "3")
    assert first["facts"] == second["facts"] and second["facts"] > 0
    _, acc = run(capsys, env, "accounts", "ACME", "--years", "3")
    assert len({line["line_item"] for line in acc["lines"]}) == len(acc["lines"])


def test_a_registrant_without_annual_reports_is_a_clean_error(capsys, tmp_path):
    from factories import (
        ACME_CIK,
        facts_payload,
        seed_sec,
        seed_tickers,
    )

    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "NEWC", "Newco Inc")])
    q_only = [{"concept": "Revenues", "unit": "USD", "start": "2026-04-01", "end": "2026-06-30",
               "val": 5, "accn": "0000999999-26-000001", "fy": 2026, "fp": "Q2",
               "form": "10-Q", "filed": "2026-08-01"}]
    seed_sec(cache, cik=ACME_CIK, name="Newco Inc", ticker="NEWC", sic="7372",
             facts=facts_payload(ACME_CIK, "Newco Inc", q_only), filings=[])
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, err = run(capsys, env, "fetch", "NEWC")
    assert code == 1 and err["error"] == "no_annual_reports"
    _, status = run(capsys, env, "status")
    assert status["companies"] == []
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_pipeline_cli.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.cli'`.

- [ ] **Step 3: Escribir la implementación**

Fichero `src/valor/marks.py`:

```python
"""The marks printed beside every figure (XBRL-era subset; PDF and market marks come later)."""

from __future__ import annotations

from valor.model import Fact, Flag, Status

NO_VALUE = "—"


def mark(fact: Fact) -> str:
    """✓ official XBRL · ✓! official but its statement fails an identity · J judgement · —."""
    if fact.value is None:
        return NO_VALUE
    base = {Status.OFFICIAL: "✓", Status.OFFICIAL_INCONSISTENT: "✓!"}.get(fact.status, NO_VALUE)
    suffix = ""
    if Flag.ESTIMATE in fact.flags:
        suffix += "E"
    if Flag.JUDGEMENT in fact.flags:
        suffix += "J"
    return base + suffix
```

Fichero `src/valor/pipeline.py`:

```python
"""Fetch pipeline for SEC companies: facts, filings, normalisation, checks, store."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from valor.chart import Chart, Mapping
from valor.documents import store_document
from valor.http import CachedFetcher, FetchError
from valor.integrity import NOT_CHECKED, check_integrity
from valor.model import Flag, Source, Status
from valor.normalise import extension_gaps, normalise
from valor.overrides import overrides_for
from valor.periods import build_year_labels
from valor.sec.client import SecClient, document_url, is_financial_sic
from valor.sec.facts import RawFact, parse_companyfacts
from valor.sec.instance import parse_inline_facts
from valor.store import Company, Store


class OutOfScope(Exception):
    """The company is outside phase 1 (financial company, IFRS filer before the ESEF plan)."""


class NoAnnualReports(Exception):
    """The registrant has no annual report with financial data yet (new listing, shell)."""


@dataclass
class FetchReport:
    company_id: str
    name: str
    currency: str
    fiscal_years: list[int]
    facts: int
    counts: dict[str, int]
    restated_years: list[int]
    inconsistent_years: list[int]
    not_checked: int
    extension_scan: dict[str, str]
    dropped_other_currency: int
    fetched_on: str
    documents: int
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def fetch_sec(
    store: Store, client: SecClient, fetcher: CachedFetcher, docs_dir, chart: Chart,
    mapping: Mapping, cik: str, *, years: int = 12,
) -> FetchReport:
    sub = client.submissions(cik)
    if is_financial_sic(sub.sic):
        raise OutOfScope(
            f"{sub.name} is a financial company (SIC {sub.sic}, {sub.sic_description}): "
            "banks, insurers, asset managers and REITs are out of scope in phase 1")
    body, fetched_on = client.companyfacts(cik)
    _, raw = parse_companyfacts(body)
    standards = Counter(f.concept.split(":", 1)[0] for f in raw
                        if f.concept.startswith(("us-gaap:", "ifrs-full:")))
    if standards["us-gaap"] == 0:
        raise OutOfScope(f"{sub.name} reports under IFRS in its SEC filings; the IFRS mapping "
                         "arrives with the ESEF plan")

    labels = build_year_labels(raw)
    if not labels.own:
        raise NoAnnualReports(f"{sub.name} has no annual report (10-K, 20-F or 40-F) with "
                              "financial data yet; nothing to analyse")

    company_id = f"sec:{sub.cik}"
    store.upsert_company(Company(company_id, sub.name, ticker=(sub.tickers or (None,))[0],
                                 cik=sub.cik, sector_code=sub.sic, accounting_standard="us-gaap"))

    window_ends = sorted(labels.own, reverse=True)[:years]
    scan: dict[str, str] = {}
    documents = 0
    extensions: list[RawFact] = []
    for filing in sub.annual_filings():
        if filing.report_date not in window_ends:
            continue
        url = document_url(sub.cik, filing)
        try:
            store_document(store, fetcher, docs_dir, company_id=company_id, kind="sec_filing",
                           url=url, accession=filing.accession, filed=filing.filed.isoformat())
            documents += 1
            html = fetcher.get(url, max_age_days=None).body
        except FetchError as exc:  # said in the report; no silent fallback
            scan[filing.accession] = f"source_unavailable:{exc}"
            continue
        found, inline = parse_inline_facts(html, accession=filing.accession, form=filing.form,
                                           filed=filing.filed)
        scan[filing.accession] = "ok" if inline else "no_inline_xbrl"
        extensions.extend(found)
    raw_all = raw + extensions

    overrides = overrides_for(store, company_id)
    result = normalise(company_id, raw_all, chart, mapping, overrides=overrides, years=years,
                       source=Source.SEC_XBRL)
    facts, identity_results = check_integrity(result.facts, chart, mapping)
    gaps = extension_gaps(raw_all, overrides)

    fiscal_years = sorted({f.fiscal_year for f in facts})
    counts = Counter(str(f.status) for f in facts)
    restated = sorted({f.fiscal_year for f in facts if Flag.RESTATED in f.flags})
    inconsistent = sorted({f.fiscal_year for f in facts
                           if f.status == Status.OFFICIAL_INCONSISTENT})
    notes = []
    if result.dropped_other_currency:
        notes.append(f"{result.dropped_other_currency} facts in a currency other than "
                     f"{result.currency} were left out")
    if any(v == "no_inline_xbrl" for v in scan.values()):
        notes.append("some filings have no inline XBRL: company-extension lines could not be "
                     "scanned for those years")

    store.upsert_company(Company(
        company_id, sub.name, ticker=(sub.tickers or (None,))[0], cik=sub.cik,
        sector_code=sub.sic, accounting_standard="us-gaap", currency=result.currency,
        fetched_on=fetched_on.isoformat(),
        detail={
            "chart_version": chart.version, "mapping_version": mapping.version,
            "extension_scan": scan, "dropped_other_currency": result.dropped_other_currency,
            "integrity": [r.as_dict() for r in identity_results if r.outcome != "pass"],
            "submissions_fetched_on": sub.fetched_on.isoformat(),
        }))
    store.replace_facts(company_id, Source.SEC_XBRL, facts)
    store.replace_gaps(company_id, gaps)
    return FetchReport(
        company_id=company_id, name=sub.name, currency=result.currency, fiscal_years=fiscal_years,
        facts=len(facts), counts=dict(counts), restated_years=restated,
        inconsistent_years=inconsistent,
        not_checked=sum(r.outcome == NOT_CHECKED for r in identity_results),
        extension_scan=scan, dropped_other_currency=result.dropped_other_currency,
        fetched_on=fetched_on.isoformat(), documents=documents, notes=notes,
    )
```

Fichero `src/valor/cli.py`:

```python
"""Command line: JSON on stdout (``--table`` for a human table), errors as JSON with an exit code.

Exit codes: 0 ok, 1 error, 2 ambiguous company, 3 out of scope.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from valor.chart import Chart, load_us_gaap
from valor.chart import Mapping as ChartMapping
from valor.config import Config, ConfigError, load_config, require_user_agent
from valor.http import CachedFetcher, FetchError
from valor.marks import mark
from valor.model import Source
from valor.overrides import (
    INTERACTIVE,
    NON_INTERACTIVE,
    OverrideError,
    add_override,
    approve_override,
    get_override,
    overrides_for,
)
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec
from valor.sec.client import Candidate, SecClient, UnsupportedQuery, is_financial_sic
from valor.store import Company, Store

EXIT_OK, EXIT_ERROR, EXIT_AMBIGUOUS, EXIT_OUT_OF_SCOPE = 0, 1, 2, 3


class CliError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = EXIT_ERROR, **extra: Any):
        super().__init__(message)
        self.code, self.exit_code, self.extra = code, exit_code, extra


@dataclass
class Context:
    config: Config
    store: Store
    fetcher: CachedFetcher
    client: SecClient
    chart: Chart
    mapping: ChartMapping


def build_context(config: Config) -> Context:
    ua = config.sec_user_agent if config.offline else require_user_agent(config)
    fetcher = CachedFetcher(config.cache_dir, user_agent=ua, offline=config.offline)
    chart, mapping = load_us_gaap()
    return Context(config, Store(config.db_path), fetcher, SecClient(fetcher), chart, mapping)


def _json_default(value: object) -> Any:
    if isinstance(value, Decimal):
        return format(value, "f")
    raise TypeError(f"not serialisable: {type(value)}")


def _emit(payload: object) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=_json_default))


# ---- helpers ---------------------------------------------------------------------------------


def _resolve_stored(ctx: Context, ref: str) -> Company:
    company = ctx.store.company(ref)
    if company is None:
        raise CliError("not_fetched", f"{ref!r} has not been fetched yet: run `valor fetch {ref}`")
    return company


def _resolve_remote(ctx: Context, ref: str) -> Candidate:
    if ref.isdigit():
        found = [c for c in ctx.client.candidates(ref) if int(c.cik) == int(ref)]
        if found:
            return found[0]
    matches = ctx.client.candidates(ref)
    if not matches:
        raise CliError("not_found", f"no SEC registrant matches {ref!r}")
    if len(matches) > 1:
        raise CliError("ambiguous", f"{len(matches)} companies match {ref!r}; ask Josemi which",
                       EXIT_AMBIGUOUS,
                       candidates=[{"cik": c.cik, "name": c.name, "tickers": list(c.tickers)}
                                   for c in matches[:10]])
    return matches[0]


# ---- commands --------------------------------------------------------------------------------


def cmd_find(ctx: Context, args: argparse.Namespace) -> None:
    matches = ctx.client.candidates(args.query)
    rows = []
    for c in matches[:10]:
        row: dict[str, Any] = {"cik": c.cik, "name": c.name, "tickers": list(c.tickers)}
        if len(matches) <= 3:
            sub = ctx.client.submissions(c.cik)
            row.update(sic=sub.sic, sic_description=sub.sic_description,
                       in_scope=not is_financial_sic(sub.sic))
        rows.append(row)
    _emit({"query": args.query, "ambiguous": len(matches) > 1, "candidates": rows,
           "total": len(matches)})


def cmd_fetch(ctx: Context, args: argparse.Namespace) -> None:
    candidate = _resolve_remote(ctx, args.company)
    report = fetch_sec(ctx.store, ctx.client, ctx.fetcher, ctx.config.docs_dir, ctx.chart,
                       ctx.mapping, candidate.cik, years=args.years)
    _emit(report.as_dict())


def _accounts(ctx: Context, company: Company, years: int) -> dict[str, Any]:
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    all_years = sorted({f.fiscal_year for f in facts})[-years:]
    by_line: dict[str, dict[int, Any]] = {}
    for f in facts:
        if f.fiscal_year not in all_years:
            continue
        by_line.setdefault(f.line_item, {})[f.fiscal_year] = {
            "value": f.value, "status": str(f.status), "mark": mark(f), "reason": f.reason,
            "concept": f.concept, "document": f.document, "period_end": f.period_end,
            "flags": [str(x) for x in f.flags], "detail": f.detail or None,
        }
    lines = []
    for line in ctx.chart.lines:
        if line.id in by_line:
            lines.append({"line_item": line.id, "label": line.label, "statement": line.statement,
                          "unit": line.unit, "values": {str(y): v for y, v in
                                                         sorted(by_line[line.id].items())}})
    return {"company": company.name, "company_id": company.company_id, "ticker": company.ticker,
            "currency": company.currency, "fetched_on": company.fetched_on,
            "fiscal_years": all_years, "lines": lines}


def _table(data: dict[str, Any]) -> str:
    years = data["fiscal_years"]
    out = [f"{data['company']} ({data['currency']}, millions unless per share)  "
           f"fetched {data['fetched_on']}",
           f"{'':34}" + "".join(f"{y:>14}" for y in years)]
    for line in data["lines"]:
        cells = []
        for y in years:
            cell = line["values"].get(str(y))
            if not cell or cell["value"] is None:
                cells.append(f"{'—':>14}")
                continue
            v = Decimal(cell["value"])
            shown = f"{v:,.2f}" if line["unit"] == "per_share" else f"{v / Decimal(10**6):,.1f}"
            cells.append(f"{shown + ' ' + cell['mark']:>14}")
        out.append(f"{line['label'][:33]:34}" + "".join(cells))
    return "\n".join(out)


def cmd_accounts(ctx: Context, args: argparse.Namespace) -> None:
    data = _accounts(ctx, _resolve_stored(ctx, args.company), args.years)
    print(_table(data)) if args.table else _emit(data)


def cmd_gaps(ctx: Context, args: argparse.Namespace) -> None:
    company = _resolve_stored(ctx, args.company)
    facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    problems = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year, "status": str(f.status),
                 "reason": f.reason, "detail": f.detail or None}
                for f in facts if f.value is None and f.reason != "not_tagged"]
    not_tagged: dict[str, list[int]] = {}
    for f in facts:
        if f.reason == "not_tagged":
            not_tagged.setdefault(f.line_item, []).append(f.fiscal_year)
    inconsistent = sorted({(f.fiscal_year, tuple((f.detail or {}).get("failed_identities", ())))
                           for f in facts if str(f.status) == "official_inconsistent"})
    _emit({
        "company": company.name,
        "unavailable_or_disputed": problems,
        "not_tagged_by_line": not_tagged,
        "unmapped_extensions": ctx.store.gaps(company.company_id),
        "official_inconsistent": [{"fiscal_year": y, "failed_identities": list(i)}
                                  for y, i in inconsistent],
        "identities_not_checked_or_failed": (company.detail or {}).get("integrity", []),
        "extension_scan": (company.detail or {}).get("extension_scan", {}),
        "overrides": [o.__dict__ | {"from_period": str(o.from_period),
                                    "to_period": str(o.to_period)}
                      for o in overrides_for(ctx.store, company.company_id)],
    })


def cmd_override(ctx: Context, args: argparse.Namespace) -> None:
    rest = args.rest
    if rest and rest[0] == "approve":
        if len(rest) != 2 or not rest[1].isdigit():
            raise CliError("usage", "usage: valor override approve <id>")
        override_id = int(rest[1])
        if sys.stdin.isatty():
            shown = approve_preview(ctx, override_id)
            print(shown, file=sys.stderr)
            if input(f"Type the override id ({override_id}) to approve it: ").strip() != str(
                    override_id):
                raise CliError("not_confirmed", "approval cancelled")
            via = INTERACTIVE
        elif args.non_interactive:
            via = NON_INTERACTIVE  # recorded, and printed in the Ficha
        else:
            raise CliError("needs_a_person", "approval must be typed by a person in a terminal "
                           "(or pass --non-interactive, which is recorded in the report)")
        _emit(_override_row(approve_override(ctx.store, override_id, via=via)))
        return
    if len(rest) != 3 or not (args.from_period and args.to_period and args.reason):
        raise CliError("usage", "usage: valor override <company> <concept|label> <line_item> "
                       '--from <date> --to <date> --reason "<text>"')
    company = _resolve_stored(ctx, rest[0])
    created = add_override(ctx.store, ctx.chart, company_id=company.company_id, key=rest[1],
                           line_item=rest[2], from_period=args.from_period,
                           to_period=args.to_period, reason=args.reason)
    _emit({**_override_row(created),
           "next": f"pending: only Josemi activates it, with `valor override approve {created.id}`"})


def approve_preview(ctx: Context, override_id: int) -> str:
    o = get_override(ctx.store, override_id)
    return (f"override {o.id}: {o.key} -> {o.line_item} for {o.from_period}..{o.to_period}\n"
            f"reason: {o.reason}")


def _override_row(o: Any) -> dict[str, Any]:
    row = dict(o.__dict__)
    row["from_period"], row["to_period"] = str(o.from_period), str(o.to_period)
    return row


def cmd_status(ctx: Context, args: argparse.Namespace) -> None:
    rows = []
    for c in ctx.store.companies():
        years = sorted({f.fiscal_year for f in ctx.store.facts(c.company_id)})
        rows.append({"company_id": c.company_id, "name": c.name, "ticker": c.ticker,
                     "currency": c.currency, "fiscal_years": years, "fetched_on": c.fetched_on})
    _emit({"companies": rows})


# ---- entry point -----------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="valor", description="value-analyst engine")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("find", help="resolve a ticker or name to SEC registrants")
    s.add_argument("query")
    s.set_defaults(func=cmd_find)
    s = sub.add_parser("fetch", help="fetch, normalise, check and store a company")
    s.add_argument("company")
    s.add_argument("--years", type=int, default=12)
    s.set_defaults(func=cmd_fetch)
    s = sub.add_parser("accounts", help="the stored chart of accounts, line items x years")
    s.add_argument("company")
    s.add_argument("--years", type=int, default=10)
    s.add_argument("--table", action="store_true")
    s.set_defaults(func=cmd_accounts)
    s = sub.add_parser("gaps", help="what is missing, disputed or unmapped")
    s.add_argument("company")
    s.set_defaults(func=cmd_gaps)
    s = sub.add_parser("override", help="store a pending override, or `override approve <id>`")
    s.add_argument("rest", nargs="+")
    s.add_argument("--from", dest="from_period")
    s.add_argument("--to", dest="to_period")
    s.add_argument("--reason")
    s.add_argument("--non-interactive", action="store_true")
    s.set_defaults(func=cmd_override)
    s = sub.add_parser("status", help="which companies and years are already fetched")
    s.set_defaults(func=cmd_status)
    return p


def main(argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        ctx = build_context(load_config(env))
        try:
            args.func(ctx, args)
        finally:
            ctx.store.close()
    except CliError as exc:
        _emit({"error": exc.code, "message": str(exc), **exc.extra})
        return exc.exit_code
    except OutOfScope as exc:
        _emit({"error": "out_of_scope", "message": str(exc)})
        return EXIT_OUT_OF_SCOPE
    except NoAnnualReports as exc:
        _emit({"error": "no_annual_reports", "message": str(exc)})
        return EXIT_ERROR
    except (ConfigError, OverrideError, UnsupportedQuery, FetchError) as exc:
        _emit({"error": type(exc).__name__, "message": str(exc)})
        return EXIT_ERROR
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Ejecutar las pruebas y el linter**

```bash
.venv/bin/python -m pytest tests/test_pipeline_cli.py -q
.venv/bin/ruff check .
```

Esperado: `13 passed` y `All checks passed!`.

- [ ] **Step 5: Commit**

```bash
git add src/valor/marks.py src/valor/pipeline.py src/valor/cli.py tests/test_pipeline_cli.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat: fetch pipeline and command line"
```

- [ ] **Step 6: Probar a mano que el binario funciona**

```bash
export VALOR_DATA_DIR="$(mktemp -d)" VALOR_OFFLINE=1
.venv/bin/python - <<'EOF'
import os, sys; sys.path.insert(0, 'tests')
from pathlib import Path
from factories import seed_acme
seed_acme(Path(os.environ['VALOR_DATA_DIR']) / 'cache')
EOF
.venv/bin/valor fetch ACME --years 5
.venv/bin/valor accounts ACME --years 3 --table
.venv/bin/valor gaps ACME | head -30
```

Esperado: `fetch` imprime un JSON con `fiscal_years` 2017–2021 y `documents: 3`; la tabla muestra `Revenue ... 120.0 ✓` en 2021. Es una comprobación visual: la cubren las pruebas, pero nadie debería dar por bueno un binario que no ha visto ejecutarse.

### Task 18: Datos reales congelados y pruebas doradas (Apple y Coca-Cola)

Hasta aquí todo se ha probado con empresas sintéticas. Esta tarea ata el motor a **cifras reales y publicadas**: Apple (split 4:1 de agosto de 2020, sin minoritarios, ejercicio de 52/53 semanas) y Coca-Cola (con minoritarios y reexpresiones). Los datos se capturan una vez con una persona que tenga el User-Agent de la SEC y se congelan recortados al mapeo y a los informes anuales (mucho menos que los varios MB del original); los informes en sí no se guardan, así que en estas pruebas la exploración de extensiones queda `source_unavailable`, y se dice.

**Las tablas esperadas se escribieron de memoria a partir de los 10-K y no se han podido ejecutar (la SEC rechazó la petición del planificador).** La primera ejecución puede revelar un hueco real en el mapeo; para eso están. Regla de oro al triagear un fallo: se corrige el mapeo o el motor, **nunca la tabla esperada para que cuadre con la salida del motor**; una cifra de la tabla solo se cambia releyéndola en el propio 10-K (estado de resultados, balance o flujo de caja) y anotando en el commit de qué página.

**Files:**
- Create: `src/valor/fixtures.py`, `tools/capture_golden.py`, `tests/golden/AAPL/`, `tests/golden/KO/` (generados por la herramienta)
- Test: `tests/test_fixtures.py`, `tests/golden_support.py` (apoyo), `tests/test_golden_machinery.py`, `tests/test_golden_real.py`

**Interfaces:**
- Consumes: `valor.cli.main` (Task 17), `load_us_gaap` (Task 9), `SecClient`, `URL_*` (Task 10).
- Produces: `trim_companyfacts(body, mapping, *, min_end_year)`, `trim_submissions(body, *, min_filed_year)`, `trim_tickers(body, cik)`, `seed_golden(cache_dir, *, cik, tickers, submissions, facts, fetched_on)`; `python tools/capture_golden.py <TICKER>` escribe `tests/golden/<TICKER>/cache/`; `golden_support.fetch_and_read(capsys, tmp_path, cache, ticker) -> (report, accounts, lines)` y `assert_table(lines, expected, *, millions=True)`.

- [ ] **Step 1: Escribir las pruebas del recorte y del arnés, que fallan**

Fichero `tests/test_fixtures.py`:

```python
import json

from valor.chart import load_us_gaap
from valor.fixtures import trim_companyfacts, trim_submissions, trim_tickers

from factories import ACME_CIK, ACME_FILINGS, acme_rows, facts_payload, submissions_payload

_, MAPPING = load_us_gaap()


def test_trim_companyfacts_keeps_mapped_concepts_and_recent_rows_only():
    rows = acme_rows() + [
        dict(concept="SomethingUnmapped", unit="USD", start="2020-10-01", end="2021-09-30",
             val=1, accn="x", fy=2021, filed="2021-11-01")]
    body = facts_payload(ACME_CIK, "Acme Corp", rows)
    trimmed = json.loads(trim_companyfacts(body, MAPPING, min_end_year=2020))
    concepts = trimmed["facts"]["us-gaap"]
    assert "Revenues" in concepts and "SomethingUnmapped" not in concepts
    ends = {r["end"][:4] for r in concepts["Revenues"]["units"]["USD"]}
    assert ends == {"2020", "2021"}
    assert trimmed["entityName"] == "Acme Corp"


def test_trim_companyfacts_drops_quarterly_rows():
    rows = acme_rows() + [
        dict(concept="Revenues", unit="USD", start="2021-04-01", end="2021-06-30", val=1,
             accn="q", fy=2021, fp="Q3", form="10-Q", filed="2021-08-01")]
    trimmed = json.loads(trim_companyfacts(facts_payload(ACME_CIK, "Acme Corp", rows), MAPPING,
                                           min_end_year=2019))
    forms = {r["form"] for r in trimmed["facts"]["us-gaap"]["Revenues"]["units"]["USD"]}
    assert forms == {"10-K"}


def test_trim_submissions_keeps_annual_filings_from_the_cutoff_and_drops_archive_pages():
    filings = ACME_FILINGS + [
        {"accessionNumber": "q", "filingDate": "2021-08-01", "reportDate": "2021-06-30",
         "form": "10-Q", "primaryDocument": "q.htm"}]
    body = submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", filings)
    data = json.loads(trim_submissions(body, min_filed_year=2020))
    recent = data["filings"]["recent"]
    assert recent["form"] == ["10-K", "10-K"] and recent["filingDate"] == ["2020-11-01", "2021-11-01"]
    assert data["filings"]["files"] == [] and data["sic"] == "3571"


def test_trim_tickers_keeps_every_class_of_one_company():
    body = json.dumps({"0": {"cik_str": 111, "ticker": "GOOGL", "title": "Alphabet"},
                       "1": {"cik_str": 111, "ticker": "GOOG", "title": "Alphabet"},
                       "2": {"cik_str": 2, "ticker": "X", "title": "Other"}}).encode()
    kept = json.loads(trim_tickers(body, 111))
    assert sorted(v["ticker"] for v in kept.values()) == ["GOOG", "GOOGL"]
```

Fichero `tests/golden_support.py`:

```python
"""Run `valor fetch` + `valor accounts` offline on a frozen cache and compare with a table."""

from __future__ import annotations

import json
import os
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from valor.cli import main

GOLDEN = Path(__file__).parent / "golden"
M = Decimal(10**6)


def golden_cache(ticker: str) -> Path:
    cache = GOLDEN / ticker / "cache"
    if not cache.is_dir():
        message = (f"no frozen fixture for {ticker}: run `python tools/capture_golden.py {ticker}` "
                   "with VALOR_SEC_USER_AGENT set")
        if os.environ.get("VALOR_REQUIRE_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return cache


def run_offline(capsys, data_dir: Path, *argv: str) -> dict:
    code = main(list(argv), env={"VALOR_DATA_DIR": str(data_dir), "VALOR_OFFLINE": "1"})
    out = json.loads(capsys.readouterr().out)
    assert code == 0, out
    return out


def fetch_and_read(capsys, tmp_path: Path, cache: Path, ticker: str):
    shutil.copytree(cache, tmp_path / "cache")
    report = run_offline(capsys, tmp_path, "fetch", ticker, "--years", "12")
    accounts = run_offline(capsys, tmp_path, "accounts", ticker, "--years", "12")
    lines = {line["line_item"]: line["values"] for line in accounts["lines"]}
    return report, accounts, lines


def assert_table(lines, expected: dict[str, dict[int, str]], *, millions: bool = True) -> None:
    """expected: line_item -> fiscal year -> exact value (millions, or raw for per-share lines)."""
    for line, by_year in expected.items():
        for year, want in by_year.items():
            cell = lines[line][str(year)]
            assert cell["status"] == "official", (line, year, cell)
            got = Decimal(cell["value"])
            assert got == (Decimal(want) * M if millions else Decimal(want)), (line, year, got)
```

Fichero `tests/test_golden_machinery.py`:

```python
"""The golden harness itself, proven on a synthetic company (so it is exercised everywhere)."""

from golden_support import assert_table, fetch_and_read

from valor.chart import load_us_gaap
from valor.fixtures import seed_golden, trim_companyfacts, trim_submissions, trim_tickers

from factories import ACME_CIK, ACME_FILINGS, acme_rows, facts_payload, submissions_payload, tickers_payload

_, MAPPING = load_us_gaap()


def test_trimmed_fixture_round_trips_through_the_whole_offline_pipeline(capsys, tmp_path):
    cache = tmp_path / "frozen"
    seed_golden(
        cache, cik=ACME_CIK,
        tickers=trim_tickers(tickers_payload([(ACME_CIK, "ACME", "Acme Corp"), (7, "ZZ", "Z")]),
                             ACME_CIK),
        submissions=trim_submissions(
            submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS),
            min_filed_year=2019),
        facts=trim_companyfacts(facts_payload(ACME_CIK, "Acme Corp", acme_rows()), MAPPING,
                                min_end_year=2019),
        fetched_on="2026-10-21")
    report, accounts, lines = fetch_and_read(capsys, tmp_path / "run", cache, "ACME")
    # no filing documents in a golden cache: said, never silent
    assert report["extension_scan"] and all(
        v.startswith("source_unavailable") for v in report["extension_scan"].values())
    assert_table(lines, {"revenue": {2019: "100", 2020: "110", 2021: "120"},
                         "total_assets": {2021: "560"}, "cfo": {2020: "33"}})
```

- [ ] **Step 2: Ejecutarlas y ver que fallan**

```bash
.venv/bin/python -m pytest tests/test_fixtures.py tests/test_golden_machinery.py -q
```

Esperado: `ModuleNotFoundError: No module named 'valor.fixtures'`.

- [ ] **Step 3: Escribir el recorte de datos y la herramienta de captura**

Fichero `src/valor/fixtures.py`:

```python
"""Frozen real-data fixtures: trim SEC payloads to what the engine reads, then seed a cache.

Used by ``tools/capture_golden.py`` (live network, once, by a person with a SEC User-Agent) and
by the golden tests (offline, forever after).
"""

from __future__ import annotations

import json
from pathlib import Path

from valor.chart import Mapping
from valor.http import seed_cache
from valor.sec.client import ANNUAL_FORMS, URL_FACTS, URL_SUBMISSIONS, URL_TICKERS, pad_cik


def mapped_concepts(mapping: Mapping) -> set[tuple[str, str]]:
    """(taxonomy, local name) of every concept the mapping reads."""
    out = set()
    for candidates in mapping.candidates.values():
        for c in candidates:
            taxonomy, name = c.concept.split(":", 1)
            out.add((taxonomy, name))
    return out


def trim_companyfacts(body: bytes, mapping: Mapping, *, min_end_year: int) -> bytes:
    """Keep mapped concepts, annual-form rows only (the engine reads nothing else), and rows whose
    period ends in ``min_end_year`` or later."""
    data = json.loads(body)
    keep = mapped_concepts(mapping)
    facts: dict[str, dict] = {}
    for taxonomy, concepts in data.get("facts", {}).items():
        for name, spec in concepts.items():
            if (taxonomy, name) not in keep:
                continue
            units = {}
            for unit, rows in spec.get("units", {}).items():
                rows = [r for r in rows if int(r["end"][:4]) >= min_end_year
                        and r["form"].removesuffix("/A") in ANNUAL_FORMS]
                if rows:
                    units[unit] = rows
            if units:
                facts.setdefault(taxonomy, {})[name] = {**spec, "units": units}
    return json.dumps({"cik": data["cik"], "entityName": data["entityName"], "facts": facts},
                      separators=(",", ":")).encode()


def trim_submissions(body: bytes, *, min_filed_year: int) -> bytes:
    """Keep the identity block and the annual filings filed in ``min_filed_year`` or later.

    The archive pages (``filings.files``) are dropped: the golden window is recent.
    """
    data = json.loads(body)
    recent = data["filings"]["recent"]
    rows = [i for i, form in enumerate(recent["form"])
            if form in ANNUAL_FORMS and int(recent["filingDate"][i][:4]) >= min_filed_year]
    cols = {k: [v[i] for i in rows] for k, v in recent.items() if isinstance(v, list)}
    keep = {k: data[k] for k in ("cik", "name", "tickers", "sic", "sicDescription") if k in data}
    return json.dumps({**keep, "filings": {"recent": cols, "files": []}},
                      separators=(",", ":")).encode()


def trim_tickers(body: bytes, cik: int) -> bytes:
    data = json.loads(body)
    kept = {k: v for k, v in data.items() if int(v["cik_str"]) == int(cik)}
    return json.dumps(kept, separators=(",", ":")).encode()


def seed_golden(cache_dir: Path, *, cik: int, tickers: bytes, submissions: bytes,
                facts: bytes, fetched_on: str) -> None:
    seed_cache(cache_dir, URL_TICKERS, tickers, fetched_on)
    seed_cache(cache_dir, URL_SUBMISSIONS.format(cik=pad_cik(cik)), submissions, fetched_on)
    seed_cache(cache_dir, URL_FACTS.format(cik=pad_cik(cik)), facts, fetched_on)
```

Fichero `tools/capture_golden.py`:

```python
"""Capture a frozen real-data fixture for the golden tests. Needs the network and a SEC User-Agent.

    VALOR_SEC_USER_AGENT="Your Name you@example.com" python tools/capture_golden.py AAPL

Writes tests/golden/<TICKER>/cache/ (trimmed ticker index, submissions and company facts) and
tests/golden/<TICKER>/CAPTURED.txt (date and size). The filings themselves are not stored: the
golden tests run without them, so the extension scan reports ``source_unavailable`` there.
"""

from __future__ import annotations

import sys
import tempfile
from datetime import date
from pathlib import Path

from valor.chart import load_us_gaap
from valor.config import load_config, require_user_agent
from valor.fixtures import seed_golden, trim_companyfacts, trim_submissions, trim_tickers
from valor.http import CachedFetcher
from valor.sec.client import URL_SUBMISSIONS, URL_TICKERS, SecClient

MIN_YEAR = date.today().year - 9


def main(ticker: str) -> int:
    user_agent = require_user_agent(load_config())
    # A throwaway cache directory, so a stale entry can never leak into a fixture.
    with tempfile.TemporaryDirectory() as tmp:
        fetcher = CachedFetcher(Path(tmp), user_agent=user_agent)
        client = SecClient(fetcher)
        exact = [c for c in client.candidates(ticker) if ticker.upper() in c.tickers]
        if len(exact) != 1:
            print(f"{ticker!r} is not one exact SEC ticker", file=sys.stderr)
            return 1
        company = exact[0]
        tickers_body = fetcher.get(URL_TICKERS).body
        subs_body = fetcher.get(URL_SUBMISSIONS.format(cik=company.cik)).body
        facts_body, fetched_on = client.companyfacts(company.cik)

    _, mapping = load_us_gaap()
    out = Path("tests/golden") / ticker.upper() / "cache"
    seed_golden(
        out, cik=int(company.cik), tickers=trim_tickers(tickers_body, int(company.cik)),
        submissions=trim_submissions(subs_body, min_filed_year=MIN_YEAR),
        facts=trim_companyfacts(facts_body, mapping, min_end_year=MIN_YEAR),
        fetched_on=fetched_on.isoformat())
    size = sum(p.stat().st_size for p in out.iterdir())
    (out.parent / "CAPTURED.txt").write_text(
        f"{company.name} (CIK {company.cik}) captured {fetched_on.isoformat()}, {size} bytes\n")
    print(f"captured {company.name}: {size} bytes in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
```

- [ ] **Step 4: Ejecutar las pruebas del recorte y del arnés**

```bash
.venv/bin/python -m pytest tests/test_fixtures.py tests/test_golden_machinery.py -q
.venv/bin/ruff check .
```

Esperado: `5 passed` y `All checks passed!`. El arnés ya queda probado de punta a punta sobre Acme recortado, así que si las pruebas reales fallan después, el arnés no es el sospechoso.

- [ ] **Step 5: Capturar los datos reales (requiere el User-Agent de Josemi)**

```bash
test -n "$VALOR_SEC_USER_AGENT" && echo "user agent set"   # no imprimir su valor
.venv/bin/python tools/capture_golden.py AAPL
.venv/bin/python tools/capture_golden.py KO
du -sh tests/golden/*
cat tests/golden/*/CAPTURED.txt
```

Esperado: dos líneas «captured …» y cada carpeta por debajo de 1 MB. Si alguna pasa de 3 MB, el recorte no está haciendo su trabajo (revisar `trim_companyfacts`); no commitear. Si la SEC responde 403, el User-Agent no tiene el formato «Nombre correo@dominio»: pedírselo a Josemi, no inventarlo.

- [ ] **Step 6: Verificar las tablas esperadas contra los informes**

Abrir en sec.gov el 10-K de Apple del año fiscal 2023 (cifras de 2023, 2022 y 2021) y el del 2021 (2021, 2020 y 2019), y el de Coca-Cola del 2023 (2023–2021) y el del 2021 (2021–2019). Comparar **una por una** las cifras de `APPLE`, `APPLE_EPS` y `COCA_COLA` de `tests/test_golden_real.py` (millones de dólares; la capex de Apple va en negativo). Anotar en el mensaje de commit cualquier cifra corregida y de qué página sale. No consultar la salida del motor para esto.

- [ ] **Step 7: Escribir las pruebas doradas reales**

Fichero `tests/test_golden_real.py`:

```python
"""Golden tests on real, frozen SEC data (captured once with tools/capture_golden.py).

The expected tables were written from each company's published 10-K statements, never from the
engine's output. If a test fails, the first suspect is the mapping or the engine; change a number
here only after re-reading it in the filing itself.
"""

from decimal import Decimal

from golden_support import assert_table, fetch_and_read, golden_cache

# USD millions, fiscal years ended late September. Source: Apple Inc. Form 10-K, FY2021 and FY2023.
APPLE = {
    "revenue": {2023: "383285", 2022: "394328", 2021: "365817", 2020: "274515", 2019: "260174"},
    "cost_of_sales": {2023: "214137", 2022: "223546", 2021: "212981", 2020: "169559", 2019: "161782"},
    "net_profit": {2023: "96995", 2022: "99803", 2021: "94680", 2020: "57411", 2019: "55256"},
    "total_assets": {2023: "352583", 2022: "352755", 2021: "351002", 2020: "323888", 2019: "338516"},
    "total_liabilities": {2023: "290437", 2022: "302083", 2021: "287912", 2020: "258549",
                          2019: "248028"},
    "equity_attrib": {2023: "62146", 2022: "50672", 2021: "63090", 2020: "65339", 2019: "90488"},
    "cfo": {2023: "110543", 2022: "122151", 2021: "104038", 2020: "80674", 2019: "69391"},
    "capex_ppe": {2023: "-10959", 2022: "-10708", 2021: "-11085", 2020: "-7309", 2019: "-10495"},
}
# Split-adjusted (4-for-1, August 2020): FY2019 is restated in the FY2020 10-K.
APPLE_EPS = {2023: "6.13", 2022: "6.11", 2021: "5.61", 2020: "3.28", 2019: "2.97"}

# USD millions, calendar years. Source: The Coca-Cola Company Form 10-K, FY2021 and FY2023.
COCA_COLA = {
    "revenue": {2023: "45754", 2022: "43004", 2021: "38655", 2020: "33014", 2019: "37266"},
    "net_profit_attrib": {2023: "10714", 2022: "9542", 2021: "9771", 2020: "7747", 2019: "8920"},
    "total_assets": {2023: "97703", 2022: "92763", 2021: "94354", 2020: "87296", 2019: "86381"},
}


def no_fact_is_inconsistent(lines, years):
    bad = [(line, y) for line, by_year in lines.items() for y, cell in by_year.items()
           if int(y) in years and cell["status"] in ("official_inconsistent", "conflict")]
    assert bad == []


def test_apple_five_years_match_the_filings(capsys, tmp_path):
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    assert_table(lines, APPLE)
    assert_table(lines, {"eps_diluted": APPLE_EPS}, millions=False)
    no_fact_is_inconsistent(lines, set(range(2019, 2024)))
    assert report["currency"] == "USD"


def test_apple_four_for_one_split_is_found_and_nothing_is_wrongly_flagged_restated(
        capsys, tmp_path):
    from valor.cli import build_context
    from valor.config import load_config

    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    ctx = build_context(load_config({"VALOR_DATA_DIR": str(tmp_path), "VALOR_OFFLINE": "1"}))
    try:
        facts = ctx.store.facts("sec:0000320193")
    finally:
        ctx.store.close()
    eps = {f.fiscal_year: f for f in facts if f.line_item == "eps_diluted"}
    assert eps[2019].value == Decimal("2.97")
    assert "restated" not in {str(x) for x in eps[2019].flags}


def test_coca_cola_matches_the_filings_and_checks_the_minorities_identity(capsys, tmp_path):
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    assert_table(lines, COCA_COLA)
    no_fact_is_inconsistent(lines, set(range(2019, 2024)))
```

- [ ] **Step 8: Ejecutarlas exigiendo que existan los datos**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest tests/test_golden_real.py -v
```

Esperado: `3 passed`. Sin `VALOR_REQUIRE_GOLDEN=1` una prueba sin datos se salta con aviso; con la variable, un dato ausente es un fallo (una puerta que se salta en silencio no vigila nada). Si falla alguna cifra, seguir la regla de oro de la introducción de esta tarea.

- [ ] **Step 9: Commit**

```bash
git add src/valor/fixtures.py tools/capture_golden.py tests/golden tests/test_fixtures.py tests/golden_support.py tests/test_golden_machinery.py tests/test_golden_real.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test: frozen real SEC data for Apple and Coca-Cola, with golden tables"
```

### Task 19: Aceptación de la fase y mutaciones

Cierre. Comprueba la fase entera de una vez y deja constancia de que las pruebas matan cosas, que es lo único que demuestra que vigilan algo (una puerta que nunca ha visto fallar no vale).

**Files:**
- Create: `README.md`

**Interfaces:**
- Consumes: las tareas 1 a 18.
- Produces: el repositorio en estado «Plan 1 cerrado»: suite completa en verde con los datos reales exigidos, cuatro mutaciones vistas fallar, README de uso con lo que queda para el Plan 2.

- [ ] **Step 1: Suite completa, exigiendo los datos reales y sin avisos**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q
.venv/bin/ruff check .
git status --short
```

Esperado: todo en verde, ningún `skipped`, linter limpio y árbol de trabajo limpio.

- [ ] **Step 2: Ver fallar cuatro mutaciones**

Para cada fila: aplicar el cambio, ejecutar `pytest -q`, comprobar que **falla**, y revertir con `git checkout <fichero>`. Si alguna pasa, la prueba que debía vigilarla no sirve: arreglarla antes de cerrar.

| Fichero | Cambio | Debe fallar |
|---|---|---|
| `src/valor/select.py` | `latest, original = ordered[-1], ordered[0]` -> `ordered[0], ordered[-1]` | `test_normalise.py` (reexpresión) |
| `src/valor/integrity.py` | `if abs(total) <= tolerance:` -> `if True:` | `test_integrity.py` |
| `src/valor/periods.py` | `end = max(f.end for f in flows)` -> `end = min(...)` | `test_normalise.py` (años fiscales) |
| `src/valor/model.py` | `if self.status in NULL_STATUSES and self.value is not None:` -> `if False:` | `test_model_numbers.py` |

Comprobado por el planificador sobre el prototipo el 2026-10-21: las cuatro fallan.

- [ ] **Step 3: Escribir el README**

Fichero `README.md`:

```markdown
# value-analyst

Deterministic engine behind a value-investing analysis agent. Phase 1, plan 1: SEC companies
(US GAAP). Every figure comes from an official filing with its provenance; a gap is `missing`
with a reason, never an estimate. The engine gives no price target and no verdict.

## Setup

    python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
    export VALOR_SEC_USER_AGENT="Your Name you@example.com"   # SEC requires a contact; never commit it

Local data (cache, SQLite, filings) lives in `~/.local/share/valor` (`VALOR_DATA_DIR` to change).

## Use

    valor find AAPL
    valor fetch AAPL --years 12
    valor accounts AAPL --years 10 --table
    valor gaps AAPL
    valor override AAPL <concept> <line_item> --from 2019-01-01 --to 2021-12-31 --reason "..."   # pending
    valor override approve <id>                                                                   # a person
    valor status

JSON on stdout. Exit codes: 0 ok, 1 error, 2 ambiguous company, 3 out of scope.
Marks: ✓ official, ✓! official but its statement fails an accounting identity, J judgement, — no value.

## Tests

    .venv/bin/python -m pytest -q
    VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q    # golden tests on frozen real data must run

Tests never use the network. Frozen real data: `python tools/capture_golden.py AAPL`.

## Next (plan 2)

Metrics, quotes and FX, Graham criteria, `compare` and `report-tables`; the quote sources are
chosen in `docs/decisions/0001-quote-sources.md`.

## Decisions and plans

`docs/decisions/` (spike results), `docs/superpowers/specs/` (design), `docs/superpowers/plans/`.
```

- [ ] **Step 4: Commit**

```bash
git add README.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "docs: README and phase 1 plan 1 acceptance"
```
