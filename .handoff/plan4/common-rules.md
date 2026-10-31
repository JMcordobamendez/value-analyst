# Common rules for every Plan 4 subagent (value-analyst, cloud session)

- Repo: /home/user/value-analyst. Work ONLY in the worktree named in your dispatch. Never touch other worktrees, never push, never dispatch subagents.
- Never read ~/.config/valor, any Obsidian vault, or Josemi's own Pluxee analysis. No network: tests/conftest.py blocks it; never make live SEC or Alpha Vantage calls. Never search outside the repo, your worktree or your temp root.
- The binding plan: docs/superpowers/plans/2026-10-30-value-analyst-plan4-skill.md, your Task N, applied as written (red tests first). If the code differs from the plan, adapt minimally and say so in your report. The plan's "Esperado" paths may name the planner's scratchpad: use your own.
- venv: /home/user/value-analyst/.venv is an editable install of the MAIN checkout: PYTHONPATH=<your worktree>/src is mandatory for pytest, mutate and any script.
- Gate (from your worktree, temp root /home/user/tmp-<name>):
  - `PYTHONPATH=$PWD/src PYTEST_DEBUG_TEMPROOT=/home/user/tmp-<name> VALOR_REQUIRE_GOLDEN=1 /home/user/value-analyst/.venv/bin/pytest -q -p no:cacheprovider` (full suite, ~6 min)
  - `/home/user/value-analyst/.venv/bin/ruff check -q --extend-exclude .handoff .`
  - `PYTHONPATH=$PWD/src PYTHONDONTWRITEBYTECODE=1 PYTEST_DEBUG_TEMPROOT=/home/user/tmp-<name> /home/user/value-analyst/.venv/bin/python -u tools/mutate.py --task p4-N` — every row KILLED
  - every tools/mutations.toml row's `old` found exactly once in its file (a short python check with tomllib)
  - `git status` clean afterwards (mutate rewrites sources while it runs). Delete your temp root when done.
- Never commit bytecode or anything under __pycache__; stage files by name (`git add -f` only for .handoff reports), never `git add -A -f`.
- Commits: `git -c user.name=JMcordobamendez -c user.email=79694677+JMcordobamendez@users.noreply.github.com commit`, English message, body ends with:
  Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_01HjGaP1gaZpESzq3BqvtJoM
  Small commits, one per step that leaves the tests green.
- Report: write it in Spanish (Spain) to the file named in your dispatch (append as you go, `git add -f`, commit). Return only a short status: DONE / DONE_WITH_CONCERNS / BLOCKED, head commit, gate figures exactly as seen.
