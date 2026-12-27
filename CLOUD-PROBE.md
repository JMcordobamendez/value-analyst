# Cloud probe: can this machine run the test suite?

Yes. The whole suite passes, with no failure, in 13.0 minutes over 4 parts (2026-12-27).

## Machine

- 4 processors (Intel Xeon at 2.10 GHz), 15 GiB of memory, no swap, 60 GB of disk free.
- Ubuntu 24.04.5, Python 3.13.18 (3.11 and 3.12 are installed too). Tests run as root.
- About 1.0 GB of memory in use 45 s into the run (one sample, not a peak).

## Commit

`3b397c5dfecb0325b0d7760db1a851cf9401f875` (`origin/feat/ffo`), no code changed.

## Installed

Only Python packages, in 14 s. No apt-get was needed: `import weasyprint, pymupdf` worked at
once (weasyprint 70.0, pymupdf 2.3); the image already has the system libraries.

    python3.13 -m venv /tmp/venv
    /tmp/venv/bin/pip install -e '.[dev,mcp]'
    /tmp/venv/bin/python -c "import weasyprint, pymupdf"

## Run

From the root of the repo, the 262 test files dealt round-robin by size, all parts at once:

    for i in 0 1 2 3; do
      files=$(ls -S tests/test_*.py | awk -v i=$i '(NR-1)%4==i')
      nohup /tmp/venv/bin/python -m pytest -q -ra -p no:cacheprovider \
        --basetemp=/tmp/pytest-part-$i $files > /tmp/part-$i.log 2>&1 &
    done; wait

| Part | Files | Minutes | Passed | Failed | Skipped |
|---|---|---|---|---|---|
| 0 | 66 | 13.0 | 3000 | 0 | 123 |
| 1 | 66 | 6.8 | 3586 | 0 | 39 |
| 2 | 65 | 9.2 | 2815 | 0 | 1 |
| 3 | 65 | 6.9 | 3531 | 0 | 9 |
| **Whole** | **262** | **13.0** (wall clock) | **12932** | **0** | **172** |

The parts add up to 35.8 minutes, so a perfectly even split would take about 9 minutes:
part 0 alone sets the time. Which files make it slow was not measured.

## Skips (172)

- 161: a PDF extract that is deliberately not in git (decision 0011): 140 in
  `test_pdf_check0_real.py`, 21 in `test_pdf_import_golden.py`.
- 9: the case does not apply to that company, in `test_esef_golden.py` (3 "only Pluxee tags the
  sale of a stake with this concept", 3 "Unilever only", 2 "this company files no 20-F",
  1 "no line of this company was empty for its concept name").
- 2: running as root, which reads any file (`test_cli_read_only.py`, `test_mcp_stdio.py`).

## Failures

None, so nothing was run a second time.
