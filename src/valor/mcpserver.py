"""The read-only MCP server (spec, «Interfaces»): the read operations of the engine for an agent that cannot
run code (Hermes, phase 2), on companies already fetched from the command line.

Each tool runs the ``valor`` command of the same name through ``cli.run_read_only``: offline, on a read-only
store, and answering with the JSON the command would have printed (``structured_content``, and the same text
in ``content``). The write operations (``fetch``, ``override``, ``pdf-import`` and the other judgements) are
not here. Paths of notes and run files are relative to the server's root (``confined``).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp_types import CallToolResult, TextContent, ToolAnnotations

from valor import cli
from valor.config import ConfigError, load_config
from valor.runfile import check_path
from valor.snapshots import lock_path

NAME = "valor"
INSTRUCTIONS = ("Read-only access to the valor engine: companies already fetched with the valor command "
                "line. "
                "Nothing here fetches, overrides or imports. Each tool answers with the JSON of the valor "
                "command of the same name; an error has an `error` code. Note and run paths are relative to "
                "the server's root folder.")
READ_TOOLS = ("status", "find", "accounts", "gaps", "metrics", "latest", "graham", "compare", "report_tables")
FILE_TOOLS = ("report_tables", "render_note", "check_note")  # they write a run file, a note or its check
READS = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True,
                        open_world_hint=False)
WRITES_FILES = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True,
                               open_world_hint=False)
SUFFIX = {"note": ".md", "run_file": ".json"}


class Refused(ValueError):
    """An argument the server refuses before running anything; ``code`` is the JSON ``error``."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _value(text: str, what: str) -> str:
    """A value passed on to the command line: never empty, never an option (``-h`` would print the help)."""
    if not text or text.startswith("-") or "\x00" in text:
        raise Refused("usage", f"{what} must not be empty, contain a NUL or begin with '-': {text!r}")
    return text


def confined(root: Path, given: str, kind: str) -> str:
    """A path the agent gave, relative to the root: resolved (links included), inside the root and with the
    suffix of its kind. The command gets the resolved absolute path."""
    _value(given, kind)  # on the raw text: resolved, ``-x`` would no longer begin with '-'
    if Path(given).is_absolute():
        raise Refused("path_outside_root", f"{kind} is a path relative to the server's root, not {given!r}")
    try:
        os.fsencode(given)
    except UnicodeEncodeError:  # a lone surrogate: no file name, and ``resolve`` would raise
        raise Refused("usage", f"{kind} is not a valid file name: {given!r}") from None
    target = (root / given).resolve()
    if target == root or not target.is_relative_to(root):
        raise Refused("path_outside_root", f"{kind} {given!r} is not a file inside the server's root")
    if target.suffix != SUFFIX[kind]:
        raise Refused("usage", f"{kind} must end in {SUFFIX[kind]}: {given!r}")
    if target.exists() and not target.is_file():
        raise Refused("path_outside_root", f"{kind} {given!r} is not a regular file")
    if kind == "run_file":  # what the commands write beside the run follows a link (the check, the lock)
        for derived in (check_path(target), lock_path(target)):
            if derived.is_symlink() or not derived.resolve().is_relative_to(root):
                raise Refused("path_outside_root", f"{derived.name}, written beside {given!r}, leads outside "
                                                   "the server's root")
    return str(target)


def _number(value: int, what: str) -> str:
    return _value(str(value), what)


def _result(answer: cli.Answer) -> CallToolResult:
    text = json.dumps(answer.payload, ensure_ascii=False)
    return CallToolResult(content=[TextContent(type="text", text=text)], structured_content=answer.payload,
                          is_error=answer.exit_code != cli.EXIT_OK)


def build_server(root: Path, env: Mapping[str, str] | None = None) -> MCPServer:
    base = Path(root).resolve(strict=True)
    if not base.is_dir():
        raise NotADirectoryError(f"the root {root} is not a folder")
    environ = dict(os.environ if env is None else env)
    data = load_config(environ).data_dir.resolve()
    if data.is_relative_to(base) or base.is_relative_to(data):  # also when they are the same folder
        # the tools write run files, notes and locks under the root: never in the folder of the store
        raise Refused("usage", f"the root {base} must be a folder apart from the data folder {data}, not it, "
                               "not inside it and not holding it")
    server = MCPServer(NAME, instructions=INSTRUCTIONS)

    def run(build: Callable[[], list[str]]) -> CallToolResult:
        try:
            argv = build()
        except Refused as exc:
            return _result(cli.Answer(cli.EXIT_ERROR, {"error": exc.code, "message": str(exc)}))
        return _result(cli.run_read_only(argv, environ))

    @server.tool(name="status", annotations=READS)
    def status() -> CallToolResult:
        """Which companies and fiscal years are already fetched."""
        return run(lambda: ["status"])

    @server.tool(name="find", annotations=READS)
    def find(query: str) -> CallToolResult:
        """Resolve a ticker, a name, an ISIN or an LEI from what is already cached (no network)."""
        return run(lambda: ["find", _value(query, "query")])

    @server.tool(name="accounts", annotations=READS)
    def accounts(company: str, years: int = 10) -> CallToolResult:
        """The stored chart of accounts of a fetched company, line items by fiscal year, with their marks."""
        return run(lambda: ["accounts", _value(company, "company"), "--years", _number(years, "years")])

    @server.tool(name="gaps", annotations=READS)
    def gaps(company: str) -> CallToolResult:
        """What is missing, disputed or unmapped for a fetched company, and the judgements in force."""
        return run(lambda: ["gaps", _value(company, "company")])

    @server.tool(name="metrics", annotations=READS)
    def metrics(company: str, years: int = 10, fcf_window: int | None = None, lynch: str | None = None,
                cost_of_capital: str | None = None) -> CallToolResult:
        """Every metric of the spec, year by year, from stored data and the latest stored quote."""
        def argv() -> list[str]:
            out = ["metrics", _value(company, "company"), "--years", _number(years, "years")]
            if fcf_window is not None:
                out += ["--fcf-window", _number(fcf_window, "fcf_window")]
            if lynch is not None:
                out += ["--lynch", _value(lynch, "lynch")]
            if cost_of_capital is not None:
                out += ["--cost-of-capital", _value(cost_of_capital, "cost_of_capital")]
            return out
        return run(argv)

    @server.tool(name="latest", annotations=READS)
    def latest(company: str) -> CallToolResult:
        """The latest quarter, year to date and last twelve months of a fetched company."""
        return run(lambda: ["latest", _value(company, "company")])

    @server.tool(name="graham", annotations=READS)
    def graham(company: str, min_revenue_eur: str | None = None) -> CallToolResult:
        """Graham's seven defensive criteria, from stored data."""
        def argv() -> list[str]:
            out = ["graham", _value(company, "company")]
            if min_revenue_eur is not None:
                out += ["--min-revenue-eur", _value(min_revenue_eur, "min_revenue_eur")]
            return out
        return run(argv)

    @server.tool(name="compare", annotations=READS)
    def compare(company: str, peers: list[str]) -> CallToolResult:
        """The company and its peers side by side, in euros; a peer not fetched is listed as not covered."""
        return run(lambda: ["compare", _value(company, "company"), *(_value(p, "peer") for p in peers)])

    @server.tool(name="report_tables", annotations=WRITES_FILES)
    def report_tables(company: str, peers: list[str] | None = None, years: int = 10,
                      fcf_window: int | None = None, lynch: str | None = None,
                      min_revenue_eur: str | None = None, run_file: str | None = None) -> CallToolResult:
        """Every table of the report as Markdown; with run_file (relative to the root), also the run file."""
        def argv() -> list[str]:
            out = ["report-tables", _value(company, "company"), "--years", _number(years, "years")]
            if peers is not None:
                out += ["--peers", *(_value(p, "peer") for p in peers)]
            if fcf_window is not None:
                out += ["--fcf-window", _number(fcf_window, "fcf_window")]
            if lynch is not None:
                out += ["--lynch", _value(lynch, "lynch")]
            if min_revenue_eur is not None:
                out += ["--min-revenue-eur", _value(min_revenue_eur, "min_revenue_eur")]
            if run_file is not None:
                out += ["--run", confined(base, run_file, "run_file")]
            return out
        return run(argv)

    @server.tool(name="render_note", annotations=WRITES_FILES)
    def render_note(note: str, run_file: str) -> CallToolResult:
        """Put the engine's figures and tables into a note (rewritten in place), from its run file."""
        return run(
            lambda: ["render-note", confined(base, note, "note"), confined(base, run_file, "run_file")])

    @server.tool(name="check_note", annotations=WRITES_FILES)
    def check_note(note: str, run_file: str) -> CallToolResult:
        """Check every number of a rendered note against its run file (writes <run>.check.json beside it)."""
        return run(lambda: ["check-note", confined(base, note, "note"), confined(base, run_file, "run_file")])

    return server


def main(argv: Sequence[str] | None = None) -> int:
    """``valor-mcp --root <folder>``: the server over stdio. Stdout is the protocol; errors go to stderr."""
    parser = argparse.ArgumentParser(prog="valor-mcp", description="the read-only MCP server of valor")
    parser.add_argument("--root", required=True,
                        help="the folder notes and run files live in; every path a tool takes is inside it")
    args = parser.parse_args(argv)
    if not args.root.strip():
        print("valor-mcp: the root cannot be used: --root is empty", file=sys.stderr)
        return 1
    try:
        load_config(os.environ)
    except ConfigError as exc:  # not the root's fault
        print(f"valor-mcp: cannot start: {exc}", file=sys.stderr)
        return 1
    try:
        server = build_server(Path(args.root))
    except (OSError, ValueError) as exc:  # Refused is a ValueError: a root that overlaps the data folder
        print(f"valor-mcp: the root cannot be used: {exc}", file=sys.stderr)
        return 1
    if not os.access(args.root, os.R_OK | os.X_OK):  # the file tools would fail on every call
        print(f"valor-mcp: the root cannot be used: {args.root} cannot be read and listed", file=sys.stderr)
        return 1
    server.run("stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
