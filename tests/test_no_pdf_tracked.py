"""No PDF is ever committed (decision 0011: the sites' terms keep the frozen extracts on this machine).

Final review, C3: the repo ignores a PDF by any case of its extension, anywhere, and the temporary
``.part`` files of tools/fetch_pdfs.py; and git tracks no file named or shaped like a PDF.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _git(*args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=False)


@pytest.fixture(scope="module")
def tracked() -> list[str]:
    if shutil.which("git") is None or _git("rev-parse", "--is-inside-work-tree").returncode != 0:
        pytest.skip("not in a git checkout")
    return [p for p in _git("ls-files", "-z").stdout.decode("utf-8", "surrogateescape").split("\0") if p]


def test_git_tracks_no_file_named_or_shaped_like_a_pdf(tracked):
    named = [p for p in tracked if p.lower().endswith(".pdf")]
    shaped = []
    for path in tracked:
        try:
            with open(ROOT / path, "rb") as handle:
                if handle.read(5) == b"%PDF-":
                    shaped.append(path)
        except OSError:  # a file deleted in the worktree and not yet staged
            continue
    assert named == [] and shaped == []


@pytest.mark.parametrize("path", ["report.pdf", "docs/Annual.PDF", "tests/golden/pdf/X/2024-annual.Pdf",
                                  "tests/golden/pdf/X/.2024-annual.pdf.0f3c.part", "spikes/a.part"])
def test_a_pdf_by_any_case_anywhere_and_a_part_file_are_ignored(tracked, path):
    assert _git("check-ignore", "-q", "--no-index", path).returncode == 0, path
