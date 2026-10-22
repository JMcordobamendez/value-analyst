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
(a closed terminal), which end the run with a non-zero code. A run that selects no mutation at all
(an unknown ``--task``, an empty file, a misnamed table) is NO_MUTATIONS and exits with 1.

usage: python tools/mutate.py [--task N] [--root DIR] [--file mutations.toml] [--timeout SECONDS]
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TIMEOUT = 600  # seconds per run of a selection of tests


class Interrupted(SystemExit):
    """Raised by the signal handler so that the ``finally`` that restores the source runs."""


def run_tests(root: Path, tests: list[str], timeout: float = DEFAULT_TIMEOUT
              ) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
        cwd=root, capture_output=True, text=True, timeout=timeout,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})


def baseline(root: Path, entries: list[dict], timeout: float = DEFAULT_TIMEOUT) -> list[str]:
    """The selections of tests that fail on the unmutated tree (each distinct selection runs once)."""
    failing = []
    for tests in dict.fromkeys(tuple(entry["tests"]) for entry in entries):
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
    try:
        path.write_bytes(original.replace(old, entry["new"].encode()))
        done = run_tests(root, entry["tests"], timeout)
    except subprocess.TimeoutExpired:
        return "TIMEOUT "
    finally:
        # a second signal must not interrupt the restore
        previous = signal.pthread_sigmask(signal.SIG_BLOCK, SIGNALS)
        try:
            path.write_bytes(original)
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)
    if done.returncode == 1:
        return "KILLED  "
    if done.returncode == 0:
        return "SURVIVED"
    return f"BROKEN   pytest exited with {done.returncode}"


SIGNALS = {signal.SIGINT, signal.SIGTERM, signal.SIGHUP}


def _interrupt(signum: int, frame: object) -> None:
    raise Interrupted(128 + signum)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", type=int)
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--file", type=Path)
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT,
                    help="seconds a selection of tests may run before it counts as a TIMEOUT")
    args = ap.parse_args(argv)
    for sig in SIGNALS:
        signal.signal(sig, _interrupt)
    spec = args.file or args.root / "tools" / "mutations.toml"
    entries = tomllib.loads(spec.read_text()).get("mutation", [])
    chosen = [entry for entry in entries if args.task is None or entry["task"] == args.task]
    if not chosen:
        print("NO_MUTATIONS no mutation selected: an unknown --task, an empty file or a misnamed table")
        return 1
    failing = baseline(args.root, chosen, args.timeout)
    for tests in failing:
        print(f"BASELINE_FAILED the tests fail without any mutation: {tests}")
    if failing:
        return 1
    bad = 0
    for entry in chosen:
        verdict = seed(args.root, entry, args.timeout)
        bad += not verdict.startswith(("KILLED", "TIMEOUT"))
        print(f"{verdict} task {entry['task']}: {entry['note']}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
