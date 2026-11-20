# 0012 — The read-only MCP server

Date: 2026-11-20 (Plan 7, Task 5). Collects the decisions of Tasks 1 to 5.

## What it is

`valor-mcp --root <folder>` (`valor.mcpserver:main`) serves the read operations of the engine over stdio.
`--root` is required; the store comes from the normal configuration (`VALOR_DATA_DIR` or the config file),
as in the command line. A startup error (an empty root, one that does not exist, is not a folder, cannot be read and
listed or overlaps the data folder, or a bad configuration) goes to stderr as one line with exit code 1: stdout belongs
to the protocol. A missing `--root` is argparse's usage error, exit code 2. It needs the `mcp` extra. Phase 2 starts it from Hermes; this plan does not deploy it.

## Surface

Eleven tools, with underscores in their names: `status`, `find`, `accounts`, `gaps`, `metrics`, `latest`,
`graham`, `compare`, `report_tables`, `render_note` and `check_note`. `latest` is not in the spec but is a
read. Left out: `check-pdf`, `render-pdf`, `pdf-pages`, `interrogation` and `check-delivery`.

## Decisions

1. The server calls `cli.main` through `cli.run_read_only`, not the calculation functions: one JSON, one set
   of errors.
2. Two read-only layers: the `READ_ONLY_COMMANDS` list (checked before and inside `main`) and
   `Store(path, read_only=True)` (`mode=ro`, `query_only`, no create, no migrate).
3. Annotations: the store readers are `read_only_hint=True`; `report_tables`, `render_note` and `check_note`
   write files inside the root and say so.
4. A tool name has an underscore, not a hyphen.
5. Paths are relative to the root; outside it, absolute, `..` or a link out is `path_outside_root`. A note
   ends in `.md`, a run file in `.json`.
6. An argument that starts with `-` is `usage`; abbreviated or glued forbidden options are refused too.
7. `find` is offline: it answers from the cache only.

## Rulings taken while building it

- A sqlite error at open becomes `StoreError`; one in the middle of a command answers `database`.
- No SQL text and no raw database path from the client.
- The `.check.json` and lock sidecars are checked on the resolved path.
- A root that equals, holds or lies inside the data folder is refused (`usage`), since the tools write under
  the root.
- A path with a lone surrogate is `usage`, not an exception.
- The root itself, or a path that is not a regular file, is `path_outside_root`.
- An editable install never points at a worktree. A test that starts a process puts the `src` of the tree
  under test on `PYTHONPATH`, because pytest's `pythonpath` does not reach a child.
- `main` refuses at startup an empty `--root` and a root it cannot read and list: otherwise the server would
  look healthy while every file tool failed on each call.

## Left for phase 2

The deployment on the Pi, a user of its own with read access to the store, and the root as the only folder
it can write.
