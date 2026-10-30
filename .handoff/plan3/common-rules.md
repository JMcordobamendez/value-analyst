# Common rules for every Plan 3 subagent (value-analyst)

- Repo: /home/josemi/Software/Repos/value-analyst. Work ONLY in the worktree named in your dispatch. Never touch main, other worktrees, or push anything.
- Never read ~/.config/valor/config.toml, the Obsidian vault, or anything under /mnt/c. Never run find, grep or ls outside the repo, your worktree or your temp root (no `find /`). Tests never read the real config. Never print e-mail addresses or API keys.
- Never dispatch subagents.
- Gate (run from the worktree; use your own temp root under /home/josemi/.cache/va-pt/<name> — NOT /tmp, which is a small tmpfs that already filled once):
  - `mkdir -p /home/josemi/.cache/va-pt/<name>`
  - `PYTEST_DEBUG_TEMPROOT=/home/josemi/.cache/va-pt/<name> VALOR_REQUIRE_GOLDEN=1 /home/josemi/Software/Repos/value-analyst/.venv/bin/pytest -q -p no:cacheprovider`
  - `/home/josemi/Software/Repos/value-analyst/.venv/bin/ruff check -q .` (or `ruff` on PATH)
  - `PYTHONPATH=$PWD/src PYTHONDONTWRITEBYTECODE=1 PYTEST_DEBUG_TEMPROOT=/home/josemi/.cache/va-pt/<name> /home/josemi/Software/Repos/value-analyst/.venv/bin/python tools/mutate.py --task p3-N` — every row KILLED. The venv is an editable install of the MAIN repo's src, so PYTHONPATH=<worktree>/src is mandatory for mutate and any ad-hoc script.
  - `/home/josemi/Software/Repos/value-analyst/.venv/bin/python /home/josemi/Software/Repos/value-analyst/.superpowers/sdd/tools/anchors.py HEAD` from the worktree — 0 bad rows (every tools/mutations.toml row's `old` found exactly once). If your change breaks an older row's anchor, re-anchor it keeping its intent.
  - mutate rewrites sources while it runs: check `git status` is clean afterwards.
  - Delete your temp root when done.
- Commits: `git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com commit`, English message, body ends with:
  Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_018sEc4ryqriprzoMZEF8pvu
  (trailers never in the subject).
- Reports/reviews: write the full text to the file named in your dispatch, in Spanish (Spain); return only a short status.
- Power may cut at any moment (2026-10-28). Commit as soon as each finding is fixed and its tests are green: small commits, never hours of uncommitted work. Write your report file progressively, appending after each commit, so a cut loses little.
