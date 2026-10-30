### Task 1: `tools/mutate.py` dice por qué mata

La revisión final del Plan 2 (m7) midió que `tools/mutate.py` cuenta como `KILLED` cualquier salida 1 de `pytest`, sin mirar el tipo de fallo: sobre una muestra de 30 filas, 29 murieron por una aserción y una por una excepción (`IndexError` en `growth.py`). La excepción era legítima, pero una fila que solo muere por `KeyError` o `TypeError` demuestra que el mutante rompe el código, no que la prueba compruebe lo que debía. Esta tarea hace visible la diferencia sin cambiar el veredicto.

Decisiones fuera de la spec:

1. **El tipo de fallo se lee del informe `--junitxml`, no del resumen corto de `pytest`.** Se probó el resumen (`-rfE`): `pytest` recorta el mensaje al ancho del terminal (80 columnas sin tty, así que con identificadores de test largos el mensaje desaparece) y los identificadores parametrizados llevan espacios y ` - `. El XML trae el mensaje completo en `message=` y no depende de ninguna de las dos cosas. `assertion` si algún test falló por un `assert`, un `pytest.fail` o un `pytest.raises` que no vio nada (el test dijo que el comportamiento estaba mal); `error: KeyError, TypeError` si todos los fallos fueron excepciones que el mutante lanzó en otro sitio; `unknown` si no hay informe o no se puede leer.
2. **Una matanza por error sigue siendo `KILLED` y no hace fallar la ejecución.** Muchas filas legítimas (un mutante que quita una guarda) mueren por excepción, y convertirlas en fallo obligaría a reescribir filas que protegen código real. Lo que cambia es que se ve: cada línea lleva el tipo y la ejecución termina con un recuento. Quien revisa las filas de una tarea mira primero las que dicen `error:`.

**Files:**
- Modify: `tools/mutate.py`, `tests/test_mutate.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: nada de otras tareas.
- Produces: `failure_kind(report_xml: str) -> str` en `tools/mutate.py`; `run_tests(root, tests, timeout, report=None)`; el veredicto de una fila muerta pasa de `KILLED  ` a `KILLED  (assertion)`, `KILLED  (error: KeyError)` o `KILLED  (unknown)`; una línea final `KILLS by assertion A, by error E, unknown U` cuando hubo alguna matanza. Las tareas siguientes citan el tipo en sus pasos de mutaciones.

- [ ] **Step 1: Escribir las pruebas, que fallan**

En `tests/test_mutate.py`, añade al final:

```python
def junit(*cases: str) -> str:
    """A pytest --junitxml report whose failing cases carry these tags."""
    body = "".join(f'<testcase classname="t" name="c{n}">{case}</testcase>'
                   for n, case in enumerate(cases))
    return f'<?xml version="1.0"?><testsuites><testsuite name="pytest">{body}</testsuite></testsuites>'


def failure(message: str, tag: str = "failure") -> str:
    from xml.sax.saxutils import quoteattr
    return f"<{tag} message={quoteattr(message)}>detail</{tag}>"


@pytest.mark.parametrize("cases, kind", [
    ([failure("assert 1 == 2")], "assertion"),
    ([failure("AssertionError: custom message\nassert 1 == 2")], "assertion"),
    ([failure("Failed: DID NOT RAISE ValueError")], "assertion"),
    ([failure("Failed: explicit")], "assertion"),
    ([failure("KeyError: 'x'")], "error: KeyError"),
    ([failure("tests.helpers.NotMeaningful: denominator<=0:ev")], "error: NotMeaningful"),
    ([failure("TypeError: y", "error")], "error: TypeError"),
    ([failure("failed on setup with \"KeyError: 'fx'\"", "error")], "error: KeyError"),
    ([failure("KeyError: 'x'"), failure("TypeError: y", "error"), failure("KeyError: z")],
     "error: KeyError, TypeError"),
    ([failure("KeyError: 'x'"), failure("assert 1 == 2")], "assertion"),
    ([failure("collection failure", "error")], "unknown"),
    ([failure("KeyError: 'x'"), failure("", "failure")], "unknown"),
    (["<skipped/>"], "unknown"),
    ([], "unknown"),
])
def test_the_failure_kind_is_read_from_the_junit_report(cases, kind):
    assert load_mutate().failure_kind(junit(*cases)) == kind


@pytest.mark.parametrize("text", ["", "not xml at all", "<testsuites>"])
def test_a_missing_or_unreadable_report_is_unknown(text):
    assert load_mutate().failure_kind(text) == "unknown"


def test_a_kill_by_an_assertion_is_labelled_and_counted(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    done = run(root)
    assert done.returncode == 0
    assert "KILLED  (assertion) task 1: plus" in done.stdout
    assert "KILLS by assertion 1, by error 0, unknown 0" in done.stdout


def test_a_kill_by_an_exception_is_still_a_kill_but_says_which_error(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new='{}["k"]', note="raises"))
    done = run(root)
    assert done.returncode == 0  # detected: the run does not fail, the line tells the reviewer
    assert "KILLED  (error: KeyError) task 1: raises" in done.stdout
    assert "KILLS by assertion 0, by error 1, unknown 0" in done.stdout


def test_the_kind_survives_a_long_test_name_and_a_parametrized_id_with_spaces(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x + 1", new="x + 2", note="plus"))
    (root / "test_m.py").write_text(
        "import pytest\nfrom m import f\n\n\n@pytest.mark.parametrize('case', ['one - two three'])\n"
        "def test_" + "a_very_long_name_" * 8 + "(case):\n    assert f(1) == 2\n")
    done = run(root)
    assert "KILLED  (assertion) task 1: plus" in done.stdout


def test_a_run_with_no_kill_prints_no_kill_summary(tmp_path):
    root = project(tmp_path, ENTRY.format(task=1, old="x * 2", new="x * 3", note="times"))
    done = run(root)
    assert done.returncode == 1 and "KILLS" not in done.stdout
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_mutate.py -k "failure_kind or junit or labelled or which_error or long_test or no_kill or unreadable"
```

Esperado: `20 failed, 1 passed`: `AttributeError: module 'mutate_under_test' has no attribute 'failure_kind'` en diecisiete; en otras tres faltan las líneas `KILLED  (assertion)` y `KILLED  (error: KeyError)` (sale `KILLED ` a secas).

- [ ] **Step 3: Implementar**

En `tools/mutate.py`, sustituye:

```python
usage: python tools/mutate.py [--task N|LABEL] [--root DIR] [--file mutations.toml] [--timeout SECONDS]
"""
```

por:

```python
A KILLED line says how the tests failed, read from pytest's junit report: ``(assertion)``, or
``(error: KeyError)`` when the mutant only made the code raise (still a kill, but read those rows
first: the test may not check what the mutant changed). The run ends with a count of each kind.

usage: python tools/mutate.py [--task N|LABEL] [--root DIR] [--file mutations.toml] [--timeout SECONDS]
"""
```

En `tools/mutate.py`, sustituye:

```python
import os
import signal
import subprocess
import sys
import threading
import tomllib
from pathlib import Path
```

por:

```python
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path
```

En `tools/mutate.py`, sustituye:

```python
DEFAULT_TIMEOUT = 600  # seconds per run of a selection of tests

```

por:

```python
DEFAULT_TIMEOUT = 600  # seconds per run of a selection of tests
EXCEPTION_NAME = re.compile(r"(?P<name>[A-Za-z_][\w.]*)(?::|$)")
SET_UP_ERROR = re.compile(r'failed on (?:setup|teardown) with "(?P<inner>.*)"', re.DOTALL)
KILLED_AS = re.compile(r"KILLED  \((?P<kind>assertion|error|unknown)")

```

En `tools/mutate.py`, sustituye:

```python
def run_tests(root: Path, tests: list[str], timeout: float = DEFAULT_TIMEOUT
              ) -> subprocess.CompletedProcess:
    child = subprocess.Popen(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
```

por:

```python
def failure_kind(report_xml: str) -> str:
    """Why the tests failed, from pytest's ``--junitxml`` report. ``assertion``: some test failed on
    an ``assert``, on ``pytest.fail`` or on a ``pytest.raises`` that saw nothing (the test said the
    behaviour was wrong; an ``assert`` of the code under test that the mutant trips counts the same,
    and so does a guard that raises ``AssertionError`` on purpose). ``error: KeyError, TypeError``:
    every failure was an exception the mutant raised somewhere else, a kill that proves little (the
    mutant broke the code and no test checked what it did). ``unknown``: no readable report, no
    failure in it, or a failure with no message (a collection error)."""
    try:
        cases = ET.fromstring(report_xml).iter()
    except ET.ParseError:
        return "unknown"
    names: list[str] = []
    for element in cases:
        if element.tag not in ("failure", "error"):
            continue
        message = (element.get("message") or "").strip()
        inner = SET_UP_ERROR.fullmatch(message)
        message = inner["inner"] if inner else message
        if message.startswith(("assert ", "AssertionError", "Failed:")):
            return "assertion"
        name = EXCEPTION_NAME.match(message)
        if not name:
            return "unknown"
        names.append(name["name"].rsplit(".", 1)[-1])
    if not names:
        return "unknown"
    return "error: " + ", ".join(dict.fromkeys(names))


def run_tests(root: Path, tests: list[str], timeout: float = DEFAULT_TIMEOUT,
              report: Path | None = None) -> subprocess.CompletedProcess:
    extra = [f"--junitxml={report}"] if report else []
    child = subprocess.Popen(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *extra, *tests],
```

En `tools/mutate.py`, sustituye:

```python
    try:
        path.write_bytes(original.replace(old, entry["new"].encode()))
        done = run_tests(root, entry["tests"], timeout)
    except subprocess.TimeoutExpired:
        return "TIMEOUT "
    finally:
        path.write_bytes(original)
    if _stop["signal"] is not None:
        return "INTERRUPTED"
    if done.returncode == 1:
        return "KILLED  "
    if done.returncode == 0:
        return "SURVIVED"
    return f"BROKEN   pytest exited with {done.returncode}"
```

por:

```python
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "report.xml"
        try:
            path.write_bytes(original.replace(old, entry["new"].encode()))
            done = run_tests(root, entry["tests"], timeout, report)
        except subprocess.TimeoutExpired:
            return "TIMEOUT "
        finally:
            path.write_bytes(original)
        if _stop["signal"] is not None:
            return "INTERRUPTED"
        if done.returncode == 1:
            text = report.read_text(encoding="utf-8", errors="replace") if report.is_file() else ""
            return f"KILLED  ({failure_kind(text)})"
        if done.returncode == 0:
            return "SURVIVED"
        return f"BROKEN   pytest exited with {done.returncode}"
```

En `tools/mutate.py`, sustituye:

```python
    bad = 0
    for entry in chosen:
        if _stop["signal"] is not None:
            break
        verdict = seed(args.root, entry, args.timeout)
        if verdict == "INTERRUPTED":
            break
        bad += not verdict.startswith(("KILLED", "TIMEOUT"))
        print(f"{verdict} task {entry['task']}: {entry['note']}")
    if _stop["signal"] is not None:
        return 128 + _stop["signal"]
    return 1 if bad else 0
```

por:

```python
    bad = 0
    kinds = {"assertion": 0, "error": 0, "unknown": 0}
    for entry in chosen:
        if _stop["signal"] is not None:
            break
        verdict = seed(args.root, entry, args.timeout)
        if verdict == "INTERRUPTED":
            break
        bad += not verdict.startswith(("KILLED", "TIMEOUT"))
        if killed := KILLED_AS.match(verdict):
            kinds[killed["kind"]] += 1
        print(f"{verdict} task {entry['task']}: {entry['note']}")
    if _stop["signal"] is not None:
        return 128 + _stop["signal"]
    if sum(kinds.values()):  # a kill by an exception is seen at a glance, not buried in the lines
        print(f"KILLS by assertion {kinds['assertion']}, by error {kinds['error']}, "
              f"unknown {kinds['unknown']}")
    return 1 if bad else 0
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_mutate.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan (las 31 de antes más las nuevas) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = 'if message.startswith(("assert ", "AssertionError", "Failed:")):'
new = 'if message.startswith(("assert ", "AssertionError")):'
tests = ["tests/test_mutate.py"]
note = "a pytest.raises that saw nothing is read as an error, not as an assertion"

[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = 'return "error: " + ", ".join(dict.fromkeys(names))'
new = 'return "error: " + names[0]'
tests = ["tests/test_mutate.py"]
note = "only the first exception is named"

[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = 'return f"KILLED  ({failure_kind(text)})"'
new = 'return "KILLED  (assertion)"'
tests = ["tests/test_mutate.py"]
note = "every kill is called an assertion"

[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = "kinds[killed[\"kind\"]] += 1"
new = 'kinds["assertion"] += 1'
tests = ["tests/test_mutate.py"]
note = "the summary counts every kill as an assertion"

[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = 'names.append(name["name"].rsplit(".", 1)[-1])'
new = 'names.append(name["name"])'
tests = ["tests/test_mutate.py"]
note = "an exception is named with its module path"

[[mutation]]
task = "p3-1"
file = "tools/mutate.py"
old = "        message = inner[\"inner\"] if inner else message\n"
new = ""
tests = ["tests/test_mutate.py"]
note = "an error in a fixture is read as its wrapper text, not as the exception"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-1
```

Esperado: seis líneas `KILLED  (assertion) task p3-1: ...`, ninguna `SURVIVED` ni `BROKEN`, y la línea `KILLS by assertion 6, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add tools/mutate.py tools/mutations.toml tests/test_mutate.py
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(mutate): say how a mutant was killed, by assertion or by error"
```

Esperado: ningún `failed` y `ruff` sin salida.

