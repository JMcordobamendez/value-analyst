"""Seed a bug, run the tests that must see it, and say whether they did.

A test suite that passes proves little until it has been seen to fail. Each entry of
``tools/mutations.toml`` replaces one exact text of one file with a wrong one, runs the listed
tests and restores the file. KILLED: the tests failed (pytest exit code 1). SURVIVED: they
passed, so they do not guard that line. BROKEN: the old text is not there exactly once, or the
tests could not run (import error, no tests): neither counts as a kill. The tests run without
``-x`` and without writing bytecode, so a same-size change within one second is never served from
a stale ``.pyc``. ``tests`` lists whole files: a kill is "some test of the file failed". Before
seeding anything the tool runs every distinct selection of tests once on the unmutated tree: a
failure there proves nothing about a mutant, so it is reported as BASELINE_FAILED and the run
stops with exit code 1 before any KILLED is counted. Plan 1's
56-row mutation table was run by hand and stays as it is; this file is new infrastructure.

usage: python tools/mutate.py [--task N] [--root DIR] [--file mutations.toml]
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_tests(root: Path, tests: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
        cwd=root, capture_output=True, text=True,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})


def baseline(root: Path, entries: list[dict]) -> list[str]:
    """The selections of tests that fail on the unmutated tree (each distinct selection runs once)."""
    failing = []
    for tests in dict.fromkeys(tuple(entry["tests"]) for entry in entries):
        if run_tests(root, list(tests)).returncode != 0:
            failing.append(" ".join(tests))
    return failing


def seed(root: Path, entry: dict) -> str:
    path = root / entry["file"]
    original = path.read_text()
    found = original.count(entry["old"])
    if found != 1:
        return f"BROKEN   old text found {found} times in {entry['file']}"
    try:
        path.write_text(original.replace(entry["old"], entry["new"]))
        done = run_tests(root, entry["tests"])
    finally:
        path.write_text(original)
    if done.returncode == 1:
        return "KILLED  "
    if done.returncode == 0:
        return "SURVIVED"
    return f"BROKEN   pytest exited with {done.returncode}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", type=int)
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--file", type=Path)
    args = ap.parse_args(argv)
    spec = args.file or args.root / "tools" / "mutations.toml"
    entries = tomllib.loads(spec.read_text()).get("mutation", [])
    chosen = [entry for entry in entries if args.task is None or entry["task"] == args.task]
    failing = baseline(args.root, chosen)
    for tests in failing:
        print(f"BASELINE_FAILED the tests fail without any mutation: {tests}")
    if failing:
        return 1
    bad = 0
    for entry in chosen:
        verdict = seed(args.root, entry)
        bad += not verdict.startswith("KILLED")
        print(f"{verdict} task {entry['task']}: {entry['note']}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
