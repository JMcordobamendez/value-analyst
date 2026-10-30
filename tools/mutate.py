"""Seed a bug, run the tests that must see it, and say whether they did.

A test suite that passes proves little until it has been seen to fail. Each entry of
``tools/mutations.toml`` replaces one exact text of one file with a wrong one, runs the listed
tests and restores the file. KILLED: the tests failed (pytest exit code 1). SURVIVED: they
passed, so they do not guard that line. TIMEOUT: the tests did not end within ``--timeout`` seconds
(an infinite loop is not a silent pass: it counts as detected, but it is printed apart).
BROKEN: the old text is not there exactly once, or the
tests could not run (import error, no tests): neither counts as a kill. The tests run without
``-x`` and without writing bytecode, so a same-size change within one second is never served from
a stale ``.pyc``. ``tests`` lists whole files: a kill is "some test of the file failed". Before
seeding anything the tool runs every distinct selection of tests once on the unmutated tree: a
failure there proves nothing about a mutant, so it is reported as BASELINE_FAILED and the run
stops with exit code 1 before any KILLED is counted. Plan 1's
56-row mutation table was run by hand and stays as it is; this file is new infrastructure.

The source is always put back byte for byte: on any exception and on SIGINT, SIGTERM and SIGHUP
(a closed terminal). The handler of those signals only notes which one came and ends the running
pytest; it raises nothing, so no signal can cut the restore short. The restore runs in ``finally``
once the child has exited, and the run then ends with ``128 + signal``. A run that selects no mutation at all
(an unknown ``--task``, an empty file, a misnamed table) is NO_MUTATIONS and exits with 1.

A KILLED line says how the tests failed, read from pytest's junit report: ``(assertion)``, or
``(error: KeyError)`` when the mutant only made the code raise (still a kill, but read those rows
first: the test may not check what the mutant changed). The run ends with a count of each kind.

usage: python tools/mutate.py [--task N|LABEL] [--root DIR] [--file mutations.toml] [--timeout SECONDS]
"""

from __future__ import annotations

import argparse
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

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TIMEOUT = 600  # seconds per run of a selection of tests
EXCEPTION_NAME = re.compile(r"(?P<name>[A-Za-z_][\w.]*)(?::|$)")
SET_UP_ERROR = re.compile(r'failed on (?:setup|teardown) with "(?P<inner>.*)"', re.DOTALL)
KILLED_AS = re.compile(r"KILLED  \((?P<kind>assertion|error|unknown)")


SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
_stop: dict = {"signal": None, "child": None}  # the first signal that came; the pytest running now


def _interrupt(signum: int, frame: object) -> None:
    """Note the signal and end the running pytest. Nothing is raised here."""
    if _stop["signal"] is None:
        _stop["signal"] = signum
    child = _stop["child"]
    if child is not None and child.poll() is None:
        child.terminate()


def failure_kind(report_xml: str) -> str:
    """Why the tests failed, from pytest's ``--junitxml`` report. ``assertion``: some test failed on
    an ``assert`` of the test, on ``pytest.fail`` or on a ``pytest.raises`` that saw nothing (the test
    said the behaviour was wrong; pytest rewrites the asserts of test files, so their message shows
    the compared values, and an assertion failure with no such line is an ``AssertionError`` raised in
    the code under test, which is an error below). ``error: KeyError, TypeError``: every failure was
    an exception the mutant raised somewhere else, a kill that proves little (the mutant broke the
    code and no test checked what it did). Any assertion wins
    over an unreadable failure. ``unknown``: no readable report, no
    failure in it, or a failure with no message (a collection error)."""
    try:
        cases = ET.fromstring(report_xml).iter()
    except ET.ParseError:
        return "unknown"
    names: list[str] = []
    unreadable = False
    for element in cases:
        if element.tag not in ("failure", "error"):
            continue
        message = (element.get("message") or "").strip()
        inner = SET_UP_ERROR.fullmatch(message)
        message = inner["inner"] if inner else message
        if message.startswith(("assert ", "Failed:", "AssertionError: assert ")) or (
                message.startswith("AssertionError") and "\nassert " in message):
            return "assertion"
        name = EXCEPTION_NAME.match(message)
        if not name:
            unreadable = True
            continue
        names.append(name["name"].rsplit(".", 1)[-1])
    if unreadable or not names:
        return "unknown"
    return "error: " + ", ".join(dict.fromkeys(names))


def run_tests(root: Path, tests: list[str], timeout: float = DEFAULT_TIMEOUT,
              report: Path | None = None) -> subprocess.CompletedProcess:
    extra = [f"--junitxml={report}"] if report else []
    child = subprocess.Popen(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *extra, *tests],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    _stop["child"] = child
    try:
        if _stop["signal"] is not None:  # it came before the child was known to the handler
            child.terminate()
        try:
            out, err = child.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            child.kill()
            child.communicate()
            raise
        return subprocess.CompletedProcess(child.args, child.returncode, out, err)
    finally:
        _stop["child"] = None
        if child.poll() is None:
            child.kill()
            child.wait()


def baseline(root: Path, entries: list[dict], timeout: float = DEFAULT_TIMEOUT) -> list[str]:
    """The selections of tests that fail on the unmutated tree (each distinct selection runs once)."""
    failing = []
    for tests in dict.fromkeys(tuple(entry["tests"]) for entry in entries):
        if _stop["signal"] is not None:
            break
        try:
            red = run_tests(root, list(tests), timeout).returncode != 0
        except subprocess.TimeoutExpired:
            red = True
        if red:
            failing.append(" ".join(tests))
    return failing


def seed(root: Path, entry: dict, timeout: float = DEFAULT_TIMEOUT) -> str:
    path = root / entry["file"]
    original = path.read_bytes()
    old = entry["old"].encode()
    found = original.count(old)
    if found != 1:
        return f"BROKEN   old text found {found} times in {entry['file']}"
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", help="a task number or label")
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--file", type=Path)
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT,
                    help="seconds a selection of tests may run before it counts as a TIMEOUT")
    args = ap.parse_args(argv)
    # off the main thread signal.signal raises ValueError: run without handlers there
    handlers = {}
    if threading.current_thread() is threading.main_thread():
        handlers = {sig: signal.signal(sig, _interrupt) for sig in SIGNALS}
    _stop["signal"] = None
    try:
        return _run(args)
    finally:
        for sig, previous in handlers.items():
            signal.signal(sig, previous)


def _run(args: argparse.Namespace) -> int:
    spec = args.file or args.root / "tools" / "mutations.toml"
    entries = tomllib.loads(spec.read_text()).get("mutation", [])
    chosen = [entry for entry in entries if args.task is None or str(entry["task"]) == args.task]
    if not chosen:
        print("NO_MUTATIONS no mutation selected: an unknown --task, an empty file or a misnamed table")
        return 1
    failing = baseline(args.root, chosen, args.timeout)
    if _stop["signal"] is not None:
        return 128 + _stop["signal"]
    for tests in failing:
        print(f"BASELINE_FAILED the tests fail without any mutation: {tests}")
    if failing:
        return 1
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


if __name__ == "__main__":
    raise SystemExit(main())
