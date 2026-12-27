"""The skill relies only on what the engine has: every command, option, JSON field and code the files of
the skill name is in ``contract.toml``, and every entry of the contract is in the real command line, in
the real answers on the frozen data of Apple and in the codes the source defines (Task 13)."""

from __future__ import annotations

import ast
import contextlib
import hashlib
import io
import json
import re
import shutil
import sys
import tomllib
from pathlib import Path

import pytest
from delivery_support import FILING, complete
from run_support import APPLE, NOW
from test_basis_reading import ADOPTION, POLICY, QUOTE
from test_citation_cli import PAGE

import valor.quote as market
from valor.cli import build_parser, main
from valor.http import seed_cache
from valor.store import Document, Store

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugin"
SKILL = PLUGIN / "skills" / "value-analyst"
CONTRACT = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))
CODE_SPAN = re.compile(r"`([^`]+)`|^ {4,}(valor [^\n]+)$", re.M)  # inline code, or an indented code line
COPY = r'(?:--copy (?:"[^"]*"|[^\s"]\S*) )?'  # the global option: `valor --copy <audit copy> <command>`
COMMAND = re.compile(rf"(?:^|\s)valor {COPY}([a-z][a-z-]*)")
HEADING = re.compile(r"^#{1,6} ", re.M)
OPTION = re.compile(r"(?<![\w-])(--[a-z][a-z-]*)")
SOURCE = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "valor").rglob("*.py"))


def skill_files() -> list[Path]:
    return sorted(p for p in PLUGIN.rglob("*") if p.is_file() and p.suffix in (".md", ".json")
                  and p.name not in ("plugin.json",))


def parsers() -> dict[str, set[str]]:
    sub = next(a for a in build_parser()._actions if a.__class__.__name__ == "_SubParsersAction")
    return {name: {o for action in parser._actions for o in action.option_strings}
            for name, parser in sub.choices.items()}


def spans(text: str):
    """``(offset, span)`` for each code span of a file, in order."""
    return [(m.start(), (m[1] or m[2]).strip()) for m in CODE_SPAN.finditer(text)]


def events() -> list[tuple[str, str | None, str, str]]:
    """``(file, owner, kind, text)`` for each code span of the skill, in order. The owner of a span is the
    command named last (a span ``valor <command> ...`` or the bare name of a command) since the last heading:
    the fields and codes written after it are that command's. ``kind`` is ``command`` (a span that runs one),
    ``option`` (a flag with its value, if any) or ``word`` (a field, a code, a status, a one-word field)."""
    found = []
    for path in skill_files():
        text = path.read_text(encoding="utf-8")
        owner, section = None, -1
        for at, span in spans(text):
            if len(HEADING.findall(text, 0, at)) != section:
                owner, section = None, len(HEADING.findall(text, 0, at))
            if run := re.match(rf"valor {COPY}([a-z][a-z-]*)", span):
                owner = run[1]
                found.append((path.name, owner, "command", span))
            elif span in CONTRACT["commands"]:
                owner = span
            elif span.startswith("--"):
                found.append((path.name, owner, "option", span))
            elif FIELD.fullmatch(span) and not span.endswith(FILE_SUFFIXES):
                found.append((path.name, owner, "word", span.replace("[]", "")))
    return found


def mentions() -> list[tuple[str, str, set[str]]]:
    """``(file, command, options)`` for each code span of the skill that runs a ``valor`` command."""
    found = []
    for path in skill_files():
        for span in (a or b for a, b in CODE_SPAN.findall(path.read_text(encoding="utf-8"))):
            for m in COMMAND.finditer(span):
                rest = span[m.end():]
                nxt = COMMAND.search(rest)
                found.append((path.name, m[1], set(OPTION.findall(rest[:nxt.start()] if nxt else rest))))
    return found


def test_the_skill_names_commands_and_every_command_of_the_contract_exists():
    assert len(mentions()) > 20
    real = parsers()
    for name in CONTRACT["commands"]:
        assert name in real, name


def test_valor_copy_x_command_is_read_like_valor_command():
    """The auditor files write ``valor --copy "<folder>" snapshot ...``: the global option and its value are
    skipped, so the command after them, its options and the fields that follow are checked as ever."""
    seen = [(w, c, o) for w, c, o in mentions() if w.startswith("value-auditor-") and c == "snapshot"]
    assert len([1 for _, _, o in seen if {"--run", "--tier"} <= o]) == 3
    wrong = 'valor --copy "<your folder>" snapshot <url> --nope'
    assert [(m[1], set(OPTION.findall(wrong[m.end():]))) for m in COMMAND.finditer(wrong)] == [
        ("snapshot", {"--nope"})]
    assert not {"--nope"} <= parsers()["snapshot"]
    assert re.match(rf"valor {COPY}([a-z][a-z-]*)", wrong)[1] == "snapshot"  # owner of what follows
    assert COMMAND.search("valor --copy /tmp/a b status")[1] != "status"  # a bare path is one word only
    assert COMMAND.search("valor --copy /tmp/a status")[1] == "status"


def test_every_command_and_option_the_skill_names_exists():
    """The options are the parser's own (``build_parser``), not a list kept by hand, and a flag written
    alone after a command (``--semantic`` when ...) is that command's."""
    real = parsers()
    for where, command, options in mentions():
        assert command in CONTRACT["commands"], (where, command)
        assert options <= real[command], (where, command, options - real[command])
    alone = [(w, o, t) for w, o, k, t in events() if k == "option" and o is not None]
    assert len(alone) > 1
    for where, owner, text in alone:
        assert set(OPTION.findall(text)) <= real[owner], (where, owner, text)


def test_the_global_option_of_the_contract_is_the_real_one_and_its_code_is_defined():
    """``valor --copy <audit copy> <command>``: the option is on the main parser (before the command), not
    on a command, and its refusal is a code of cli.py. The auditor files teach this form and no other."""
    entry = CONTRACT["global"]["copy"]
    top = {o for a in build_parser()._actions for o in a.option_strings}
    assert entry["option"] in top
    assert f'CliError("{entry["option_error"]}"' in module_text("cli.py")
    for name in ("sonnet", "opus", "fable"):
        assert f'valor {entry["option"]} "<your folder>"' in (PLUGIN / "agents" / f"value-auditor-{name}.md"
                                                                ).read_text(encoding="utf-8"), name


def source_of(modules: list[str]) -> str:
    """The text of cli.py and of the modules a contract entry names as the ones that define its codes."""
    return "\n".join((ROOT / "src" / "valor" / m).read_text(encoding="utf-8") for m in ["cli.py", *modules])


def test_every_code_the_contract_names_is_defined_by_the_modules_it_names():
    """A code is checked against the modules of its own command, so a code that moved to another
    command, or that a command never gives, is seen (adding one later is one word in a list)."""
    groups = [(f"commands.{name}", e["errors"], e.get("modules", []))
              for name, e in CONTRACT["commands"].items()]
    groups += [(f"findings.{name}", g["codes"], g["modules"]) for name, g in CONTRACT["findings"].items()]
    assert len(groups) > 25
    for where, codes, modules in groups:
        text = source_of(modules)
        missing = sorted(c for c in codes if f'"{c}"' not in text)
        assert not missing, (where, missing)
    assert all(g["modules"] and g["codes"] for g in CONTRACT["findings"].values())


FINDING = re.compile(
    r"(?:\bFinding\(\s*\d+\s*,\s*|\bProblem\(\s*|\bproblem\(\s*|\bPdfFinding\(\s*|\bRefError\(\s*"
    r"|\.add\(\s*|\bRenderIssue\([^\"\n)]*?)\"([a-z][a-z0-9_]*)\"")
RAISED = re.compile(r"\b(?:ReadingError|SnapshotError|AuditCopyError|PagesError|RecordError|PdfCheckError|"
                    r"PdfError|AnalysisError|VerbatimError|CliError|TextError|PdfFetchError|CandidateError|"
                    r"PdfImportError|PrintedError|LabelError|KindError|ImageError)\(\s*\"([a-z][a-z0-9_]*)\"")
# Codes given in a form the patterns above do not read (a table of rules, a tuple): a regex per group.
OTHER_FORMS = {
    "check-note": [("notecheck.py", r'"([a-z_]+_not_allowed)"'), ("citations.py", r'"(citation_[a-z_]+)"')],
    "check-delivery": [("pdfpages.py", r'"(review_[a-z_]+)"')],
    # The codes a candidate is quarantined with (``check_failed``), where each is written literally: the order
    # the failures of a figure are named by (a tuple, read item by item), the unmapped label, what a failing
    # check gives (a scale or a currency that jumps), the sums and the signs, and the importer's page.
    "pdf-import": [
        ("pdf/assemble.py", r'"([a-z_]+)"(?=(?:,\s*"[a-z_]+")*\)\n# the statement of each line derive)'),
        ("pdf/assemble.py", r'\brefuse\(\s*"([a-z_]+)"'),
        ("pdf/assemble.py", r'\.fail\(\s*"([a-z_]+)"'),
        ("pdf/assemble.py", r'\.failed = \("([a-z_]+)"'),
        ("pdf/checks.py", r'return (?:False|True), \("([a-z_]+)", \{'),
        ("pdf/identities.py", r'"([a-z_]+)"(?=(?:,\s*"[a-z_]+")*\) if w in whys)'),
        ("pdf/importer.py", r'= \("([a-z_]+)", wrong\['),
        # what ``refuse(exc.code, ...)`` gives for a reading: a candidate that is no one (assemble, and the
        # shape of ``candidates._shape``) and two overrides that disagree about a label (``labels.lookup``)
        ("pdf/assemble.py", r'\bCandidateError\(\s*"([a-z_]+)"'),
        ("pdf/candidates.py", r'return CandidateError\(\s*"([a-z_]+)"'),
        ("pdf/labels.py", r'raise LabelError\(\s*"(label_override_[a-z_]+)"'),
    ],
}


def module_text(name: str) -> str:
    return (ROOT / "src" / "valor" / name).read_text(encoding="utf-8")


def test_the_contract_lists_every_finding_code_the_modules_define():
    """The other way round: a code a module defines for the findings of a command and the contract does not
    list is a code the skill would be refused for naming. (A code that is a variable stays by hand.)"""
    for name, group in CONTRACT["findings"].items():
        defined = {c for m in group["modules"] for c in FINDING.findall(module_text(m))}
        defined |= {c for m, pattern in OTHER_FORMS.get(name, [])
                    for c in re.findall(pattern, module_text(m))}
        assert defined, name
        missing = sorted(defined - set(group["codes"]))
        assert not missing, (name, missing)


def called(tree: ast.Module, start: ast.FunctionDef) -> list[ast.FunctionDef]:
    """The functions of cli.py a command runs, itself included: what it calls, and what that calls."""
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    seen, todo = {}, [start]
    while todo:
        fn = todo.pop()
        if fn.name in seen:
            continue
        seen[fn.name] = fn
        todo += [functions[c.func.id] for c in ast.walk(fn)
                 if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id in functions]
    return list(seen.values())


def test_the_contract_lists_every_error_code_of_the_commands_it_describes():
    """The errors of a command are the ``CliError`` codes of its function and of what it calls in cli.py,
    the errors its modules raise, and the codes the program gives to a class of exception."""
    tree = ast.parse(module_text("cli.py"))
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    assert len(CONTRACT["commands"]) > 20
    for name, entry in CONTRACT["commands"].items():
        fn = functions["cmd_" + name.replace("-", "_")]
        source = module_text("cli.py")
        defined = {c for f in called(tree, fn) for c in RAISED.findall(ast.get_source_segment(source, f))}
        defined |= {c for m in entry.get("modules", []) for c in RAISED.findall(module_text(m))}
        missing = sorted(defined - set(entry["errors"]))
        assert not missing, (name, missing)


def test_the_contract_of_fetch_names_the_refusals_of_the_kind_of_company():
    fetch = CONTRACT["commands"]["fetch"]
    assert {"kind_refused", "kind_not_ready"} <= set(fetch["errors"])
    assert "realestate.py" in fetch["modules"] and "kind" in fetch["optional_reads"]


def test_the_contract_lists_the_codes_the_program_gives_to_the_exceptions_a_command_raises():
    """The other half of the error codes: a class of exception has the code ``ERROR_CODES`` gives it
    (``UnsupportedQuery`` is ``unsupported_query``), whoever raises it, so the contract lists it for
    every command whose modules raise that class."""
    from valor.cli import ERROR_CODES
    by_name = {cls.__name__: code for cls, code in ERROR_CODES.items()}
    checked = 0
    for name, entry in CONTRACT["commands"].items():
        for module in entry.get("modules", []):
            for raised in re.findall(r"\braise ([A-Z][A-Za-z]*)\(", module_text(module)):
                if raised in by_name:
                    checked += 1
                    assert by_name[raised] in entry["errors"], (name, module, raised, by_name[raised])
    assert checked > 3
    assert "unsupported_query" in CONTRACT["commands"]["find"]["errors"]
    assert "unsupported_query" in CONTRACT["commands"]["fetch"]["errors"]


def path_in(answer: object, dotted: str) -> bool:
    for key in dotted.split("."):
        if isinstance(answer, list):
            if not answer:
                return False
            answer = answer[0]
        if not isinstance(answer, dict) or key not in answer:
            return False
        answer = answer[key]
    return True


def ask(data: Path | None, *argv: str) -> tuple[int, dict]:
    out = io.StringIO()
    env = {"VALOR_OFFLINE": "1", **({"VALOR_DATA_DIR": str(data)} if data else {})}
    with pytest.MonkeyPatch.context() as patch, contextlib.redirect_stdout(out):
        patch.setattr(market, "now", lambda: NOW)
        code = main(list(argv), env=env)
    text = out.getvalue()
    return code, (json.loads(text) if text.lstrip().startswith("{") else {})


def ask_with_stdin(data: bytes, *argv: str) -> tuple[int, dict]:
    """``ask`` for a command that reads its standard input (``audit-return``)."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data), encoding="utf-8"))
        return ask(None, *argv)


@pytest.fixture(scope="module")
def answers(aapl_world, tmp_path_factory) -> dict[str, dict]:
    """Every command of the contract, run on a copy of the frozen Apple world, offline."""
    root = tmp_path_factory.mktemp("contract")
    data = root / "data"
    shutil.copytree(aapl_world.data_dir, data)
    got: dict[str, dict] = {}
    for name, argv in {
        "find": ("find", "AAPL"), "gaps": ("gaps", "AAPL"), "metrics": ("metrics", "AAPL"),
        "status": ("status",),
        "latest": ("latest", "AAPL"), "graham": ("graham", "AAPL"), "compare": ("compare", "AAPL", "NOPE"),
        "override": ("override", "AAPL", "us-gaap:NoSuchConcept", "revenue", "--from", "2019-09-28",
                     "--to", "2023-09-30", "--reason", "contract"),
        "quote": ("quote", "AAPL", "--price", "250", "--date", "2026-10-20", "--currency", "USD",
                  "--source", "Google Finance"),
        "report-tables": ("report-tables", "AAPL", "--run", str(root / "r.json")),
        "fetch": ("fetch", "AAPL", "--years", "12"),
    }.items():
        code, got[name] = ask(data, *argv)
        assert code == 0, (name, got[name])
    # an ESEF company with its 20-F (Plan 5), invented and frozen offline: the fields of its answers
    from esef_support import LEI, SEC_CIK, sec_20f_rows, seed_esef_world, seed_gleif

    from factories import facts_payload, seed_sec, seed_tickers

    seed_esef_world(data / "cache")
    seed_gleif(data / "cache")
    seed_tickers(data / "cache", [(SEC_CIK, "EJM", "Ejemplo Industrial SA")])
    seed_sec(data / "cache", cik=SEC_CIK, name="Ejemplo Industrial SA", ticker="EJM", sic="2300",
             facts=facts_payload(SEC_CIK, "Ejemplo Industrial SA", sec_20f_rows()), filings=[])
    for name, argv in {"find (esef)": ("find", LEI),
                       "fetch (esef)": ("fetch", LEI, "--sec", "EJM", "--ticker", "EJM"),
                       "gaps (esef)": ("gaps", LEI)}.items():
        code, got[name] = ask(data, *argv)
        assert code == 0, (name, got[name])
    text = data / "documents" / "policy.txt"
    text.write_text(POLICY, encoding="utf-8")
    store = Store(data / "valor.sqlite")
    store.upsert_document(Document(url="https://www.sec.gov/x.htm", company_id=APPLE, kind="sec_filing",
                                   raw_path=str(text), text_path=str(text),
                                   sha256=hashlib.sha256(text.read_bytes()).hexdigest(),
                                   fetched_on="2026-10-21", accession=ADOPTION, filed="2019-10-31"))
    store.close()
    code, got["basis-reading"] = ask(data, "basis-reading", "AAPL", "asc606", "--first-year", "2019",
                                     "--method", "modified_retrospective", "--document", ADOPTION,
                                     "--section", "Note 1", "--quote", QUOTE, "--reason", "contract")
    assert code == 0, got["basis-reading"]
    seed_cache(data / "cache", "https://example.com/r", PAGE.encode(), "2026-10-22")
    code, got["snapshot"] = ask(data, "snapshot", "https://example.com/r", "--run", str(root / "r.json"),
                                "--tier", "C", "--published", "2026-01-15")
    assert code == 0, got["snapshot"]
    code, got["name-source"] = ask(data, "name-source", str(root / "r.json"), got["snapshot"]["id"],
                                   "Prensa, resultados")
    assert code == 0, got["name-source"]

    class Quiet:
        def readouterr(self):
            return None

    done = complete(aapl_world, root / "delivered", Quiet())
    note, run, pdf = str(done.note), str(done.run), str(done.pdf)
    for name, argv in {"render-note": ("render-note", note, run), "check-note": ("check-note", note, run),
                       "check-pdf": ("check-pdf", pdf, run), "check-delivery": ("check-delivery", note, run),
                       "pdf-pages": ("pdf-pages", pdf, "--out", str(root / "pages")),
                       "audit-copy": ("audit-copy", note, run, "--out", str(root / "audit"))}.items():
        code, got[name] = ask(None, *argv)
        assert code == 0, (name, got[name])
    # the auditor saves its words, the analyst collects them, the engine builds the brief of a judge
    from delivery_support import ANCHOR
    from interrogation_support import backed, question, record

    code, got["audit-copy (with store)"] = ask(None, "audit-copy", note, run, "--out", str(root / "auditor"),
                                               "--store", str(data / "valor.sqlite"))
    assert code == 0, got["audit-copy (with store)"]
    mine = json.dumps({"thesis": "Una tesis contraria, de dos frases. Sin cifras.", "questions": [
        {"type": "juicio", "anchor": ANCHOR, "text": "¿Qué prueba esa frase?", "sources": []}]},
        ensure_ascii=False).encode()
    code, got["audit-return"] = ask_with_stdin(mine, "audit-return", "--copy", str(root / "auditor"))
    assert code == 0, got["audit-return"]
    code, got["audit-return (failed)"] = ask_with_stdin(
        mine.replace(ANCHOR.encode(), b"una frase que la nota no tiene"), "audit-return", "--copy",
        str(root / "auditor"))
    assert code == 1
    more = json.dumps({"questions": [{"type": "cita", "anchor": ANCHOR, "text": "¿Quién lo dijo?",
                                      "sources": []}]}, ensure_ascii=False).encode()
    code, got["audit-return (append)"] = ask_with_stdin(more, "audit-return", "--copy", str(root / "auditor"),
                                                        "--append")
    assert code == 0, got["audit-return (append)"]
    code, _ = ask(None, "audit-copy", note, run, "--out", str(root / "fresh"), "--store",
                  str(data / "valor.sqlite"))
    assert code == 0
    code, got["audit-return (append failed)"] = ask_with_stdin(
        more, "audit-return", "--copy", str(root / "fresh"), "--append")
    assert code == 1 and got["audit-return (append failed)"]["error"] == "audit_return_no_earlier"
    (root / "collect").mkdir()
    code, got["audit-collect"] = ask(None, "audit-collect", str(root / "auditor" / "returned.json"),
                                     "--auditor", "A", "--note", str(root / "collect" / "n.md"))
    assert code == 0, got["audit-collect"]
    (root / "brief").mkdir()
    pending = backed("sostenida", None)
    (root / "brief" / "n.interrogation.json").write_text(json.dumps(
        record("x", [question("q1", ["A"], rounds=[pending])])), encoding="utf-8")
    code, got["judge-brief"] = ask(None, "judge-brief", str(root / "brief" / "n.md"), "--question", "q1",
                                   "--round", "1", "--copy", str(root / "audit"))
    assert code == 0, got["judge-brief"]
    code, got["judge-brief (failed)"] = ask(None, "judge-brief", str(root / "brief" / "n.md"), "--question",
                                            "q1", "--round", "1", "--copy", str(root / "auditor"))
    assert code == 1
    broken = root / "broken.md"  # an answer with findings, for the fields of a finding (its own run)
    shutil.copy(done.run, root / "broken.json")
    broken.write_text("{{valor-table:summary_figures}}\n\nUn número sin fuente: 12.345.\n", encoding="utf-8")
    assert ask(None, "render-note", str(broken), str(root / "broken.json"))[0] == 0
    code, got["check-note (failed)"] = ask(None, "check-note", str(broken), str(root / "broken.json"))
    assert code == 1
    code, got["check-delivery (failed)"] = ask(None, "check-delivery", str(broken), str(root / "broken.json"))
    assert code == 1  # the findings of a note that is not deliverable, by code
    shutil.copy(done.pdf, root / "copy.pdf")  # a PDF checked against a run whose check-note failed
    code, got["check-pdf (failed)"] = ask(None, "check-pdf", str(root / "copy.pdf"),
                                          str(root / "broken.json"))
    assert code == 1
    unknown = root / "unknown.md"  # a refusal of render-note, for the fields of its issues
    unknown.write_text("Las ventas fueron {{valor:line.no_such_line:2023}}.\n", encoding="utf-8")
    code, got["render-note (failed)"] = ask(None, "render-note", str(unknown), str(root / "broken.json"))
    assert code == 1
    refused = root / "refused"  # a refusal of interrogation, for the fields of its problems
    shutil.copytree(done.note.parent, refused)
    from valor.interrogation import record_path

    saved = record_path(refused / done.note.name)
    rec = json.loads(saved.read_text(encoding="utf-8"))
    rec["questions"][0]["anchor"] = "una frase que la nota no tiene"
    saved.write_text(json.dumps(rec), encoding="utf-8")
    code, got["interrogation (failed)"] = ask(None, "interrogation", str(refused / done.note.name),
                                              str(refused / done.run.name))
    assert code == 1
    again = root / "again"
    shutil.copytree(done.note.parent, again)
    files = (str(again / done.note.name), str(again / done.run.name))
    for name in ("interrogation", "render-pdf"):  # again, on a copy: section 11 written once more
        argv = (name, *files)
        code, got[name] = ask(None, *argv)
        assert code == 0, (name, got[name])
    return got


def test_every_json_field_the_skill_reads_is_in_the_real_output(answers):
    # a table for people, the ECB (network), and the PDF commands, which need a PDF: test_skill_pdf runs them
    # on a made-up report (``pdf-fetch`` needs a server: test_pdf_cli_pages runs it): the source instead;
    # ``share-count`` needs a PDF page and a count that cross-checks: test_share_count_cli runs it;
    # ``own-cash`` needs a PDF and a company with client funds: test_own_cash_cli runs it;
    # ``printed-measure`` needs a PDF page and a property company: test_printed_cli runs it
    # ``group-part`` needs a PDF page: test_parts_record runs it
    # ``image-table`` and ``image-return`` need a PDF with a picture: test_image_table and
    # test_image_return run them
    untested = {"accounts", "fx", "pdf-fetch", "pdf-locate", "pdf-text", "pdf-rasterise", "pdf-import",
                "pdf-recheck",
                "share-count", "own-cash", "printed-measure", "group-part", "image-table", "image-return",
                "pdf-mark", "register-print"}  # the last two need a document: test_bank_cli runs them
    for name, entry in CONTRACT["commands"].items():
        if name in untested:
            assert all(f'"{field.split(".")[0]}"' in SOURCE for field in entry["reads"]), name
            continue
        seen = [answers[n] for n in answers if n.split(" ")[0] == name]  # a success, and a failure if any
        missing = [f for f in entry["reads"] if not any(path_in(a, f) for a in seen)]
        assert not missing, (name, missing)
        # a dotted field is looked for by its last name (``findings.cause``: the key ``"cause"``)
        assert all(f'"{field.split(".")[-1]}"' in SOURCE for field in entry.get("optional_reads", [])), name


FIELD = re.compile(r"[a-z][a-z0-9_]*(?:(?:\.|\[\]\.)[a-z0-9_]+)*(?:\[\])?")
FILE_SUFFIXES = (".md", ".json", ".toml", ".png", ".txt", ".sqlite", ".pdf")


def with_prefixes(fields) -> set[str]:
    words: set[str] = set()
    for field in fields:
        parts = field.split(".")
        words |= {".".join(parts[:i]) for i in range(1, len(parts) + 1)} | {parts[-1]}
    return words


def words_of(command: str) -> set[str]:
    """Every field, error code and finding code of one command of the contract."""
    entry = CONTRACT["commands"][command]
    codes = CONTRACT["findings"].get(entry.get("findings", command), {}).get("codes", [])
    fields = with_prefixes([*entry["reads"], *entry.get("optional_reads", [])])
    return fields | set(entry["errors"]) | set(codes)


def test_pdf_recheck_gives_the_codes_of_pdf_import_and_no_pdf_code_is_a_word_of_every_command():
    """The answer of ``pdf-recheck`` is that of ``pdf-import`` (references/pdf.md section 7): the contract
    says so, and a quarantine code is then a word of both commands, never of the vocabulary that every
    command shares (where a code named after another command would pass unseen)."""
    codes = set(CONTRACT["findings"]["pdf-import"]["codes"])
    assert CONTRACT["commands"]["pdf-recheck"]["findings"] == "pdf-import"
    assert codes <= words_of("pdf-recheck") and codes <= words_of("pdf-import")
    assert not codes & words_of("accounts")
    assert not codes & set(CONTRACT["vocabulary"]["pdf"])  # the old workaround is gone


def engine_words() -> set[str]:
    """Words that belong to no one command: the files the skill writes and reads, the engine's own
    vocabulary (judgement keys and values, outcomes, Lynch categories, quote statuses) and the prose words."""
    from valor.analysis import LYNCH_CATEGORIES
    from valor.interrogation import OUTCOMES, TYPES, VERDICTS
    from valor.judgements import KEYS
    from valor.readings import METHODS
    from valor.report import RUN_ORDER

    words = {w for group in CONTRACT["vocabulary"].values() for w in with_prefixes(group)}
    words |= set(KEYS) | {v for values in KEYS.values() for v in values}
    words |= set(LYNCH_CATEGORIES) | set(OUTCOMES) | set(VERDICTS) | set(TYPES) | set(METHODS)
    return words | set(RUN_ORDER) | set(market.STATUSES)


def test_every_field_and_code_the_skill_names_is_the_one_of_the_command_it_follows():
    """Per command: a field or a code written after ``valor <command>`` (until the next command or heading)
    is one that command reads or gives, or a word of the engine that belongs to none (the record, the run,
    a judgement key, a status). A real name in the wrong place (``findings[]`` after render-note) fails."""
    named = [(w, o, t) for w, o, k, t in events() if k == "word"]
    assert len(named) > 60  # SKILL.md names a hundred; the guides of Tasks 14 and 15 add more
    shared = engine_words()
    wrong = sorted({(where, owner or "", word) for where, owner, word in named
                    if word not in shared and word not in (words_of(owner) if owner else set())})
    assert not wrong, wrong


def test_the_values_the_skill_gives_are_the_engine_s_own():
    """Enumerations, bounds, exit codes and statuses are read from the parser and the constants of the
    engine, never kept by hand."""
    from valor import cli, parts
    from valor.metrics.windows import WINDOW_MIN
    from valor.readings import METHODS
    from valor.snapshots import TIERS

    text = "\n".join(s for f in skill_files() for _, s in spans(f.read_text(encoding="utf-8")))
    prose = "\n".join(f.read_text(encoding="utf-8") for f in skill_files())
    sub = next(a for a in build_parser()._actions if a.__class__.__name__ == "_SubParsersAction")
    sign = next(a for a in sub.choices["override"]._actions if "--sign" in a.option_strings)
    held, lines = set(parts.HELD), [set(found) for found in parts.LINES.values()]
    wanted = {"--method": set(METHODS) | set(parts.METHODS), "--tier": set(TIERS),
              "--sign": {str(c) for c in sign.choices}, "--held": held, "--line": set().union(*lines)}
    # one list of values for each command, or for each way of holding
    whole = {"--method": [set(METHODS), set(parts.METHODS)], "--line": lines}
    seen = {key: re.findall(rf"{key} ([^\s\]]+)", text) for key in wanted}
    for key, values in wanted.items():
        assert seen[key], key
        for given in seen[key]:
            named = set(given.split("|"))
            assert named <= values, (key, given)
            if "|" in given:  # a list of the values is the whole list
                assert named in whole.get(key, [values]), (key, given)
    years = [int(n) for n in re.findall(r"--years (\d+)", text)]
    assert years and all(1 <= n <= cli.MAX_YEARS for n in years)
    assert [int(n) for n in re.findall(r"at least (\d+) years", prose)] == [WINDOW_MIN]
    expected = {"ambiguous": cli.EXIT_AMBIGUOUS, "out_of_scope": cli.EXIT_OUT_OF_SCOPE}
    said = re.findall(r"`([a-z_]+)` \(exit code (\d)\)", prose)
    assert {code for code, _ in said} >= set(expected)
    for code, number in said:
        assert int(number) == expected.get(code, cli.EXIT_ERROR), (code, number)
    assert [int(n) for n in re.findall(r"exit code (\d) whatever it finds", prose)] == [cli.EXIT_OK]


def test_the_words_of_the_engine_in_the_vocabulary_are_in_its_source():
    """The values of the engine's fields the skill names (a reason, a scan result) are in the source."""
    missing = [w for w in CONTRACT["vocabulary"]["engine"] if w not in SOURCE]
    assert len(CONTRACT["vocabulary"]["engine"]) > 4 and not missing, missing


def test_the_words_of_the_fcf_group_of_the_vocabulary_are_in_the_source():
    """The note of a year whose debt holds the leases and the pair of the contrast the skill names are
    values the engine writes (Plan 9)."""
    missing = [w for w in CONTRACT["vocabulary"]["fcf"] if w not in SOURCE]
    assert len(CONTRACT["vocabulary"]["fcf"]) >= 2 and not missing, missing


def test_the_judgement_markers_the_skill_writes_use_keys_and_values_of_the_engine():
    from valor.judgements import KEYS

    text = "\n".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split("\n"))
    markers = re.findall(r"\[juicio:\s*([a-z0-9_.]+)=([a-z_0-9<>|]+)", text.replace("\n   ", " "))
    assert len(markers) >= 2
    for key, value in markers:
        assert key in KEYS, key
        assert value.startswith("<") or set(value.split("|")) <= set(KEYS[key]), (key, value)


def test_the_skill_says_what_to_do_with_every_status_of_a_quote():
    """Each status the engine's decision can have is named in the skill (the guide may name only some)."""
    prose = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert [s for s in market.STATUSES if f"`{s}`" not in prose] == []
    decided = set(re.findall(r'Decision\(\s*"([a-z_]+)"', (ROOT / "src" / "valor" / "quote.py").read_text()))
    assert decided <= set(market.STATUSES) and {"disagree", "single_source", "unavailable"} <= decided


def test_the_plugin_and_its_marketplace_name_the_skill():
    market_file = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    (entry,) = market_file["plugins"]
    assert entry["name"] == manifest["name"] == "value-analyst" and entry["source"] == "./plugin"
    head = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    assert "name: value-analyst" in head and "description:" in head
    assert "Sin precio objetivo ni veredicto: la decisión es tuya" in (SKILL / "SKILL.md").read_text(
        encoding="utf-8")
    assert FILING  # the frozen filing the delivered note cites


def test_the_skill_says_how_an_esef_company_is_fetched_again():
    """By its LEI or the ``--ticker`` it was first given (Plan 5): the engine keeps what it was given."""
    prose = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    assert "never by a ticker" not in prose
    assert ("fetch it again by its LEI or by the `--ticker` it was first given: the ticker, the ISIN and "
            "the link to the 20-F are kept") in prose
    assert prose.count("(an ESEF filer: its LEI or that ticker)") == 2


def test_each_brief_hash_of_the_record_template_names_the_brief_of_its_own_round():
    path = ROOT / "plugin/skills/value-analyst/templates/interrogation.example.json"
    for q in json.loads(path.read_text(encoding="utf-8"))["questions"]:
        for n, r in enumerate(q["rounds"], start=1):
            if r.get("brief_sha256"):
                assert q["id"] in r["brief_sha256"] and f"-{n}.md" in r["brief_sha256"]


def test_the_errors_of_share_count_are_the_codes_the_command_can_give():
    """What the module raises, what the text layer raises under it and what a stored company can give."""
    raised = set(re.findall(r'ShareCountError\(\s*"([a-z_]+)"', module_text("sharecount.py")))
    text_layer = {"pdf_unreadable", "page_out_of_range"}
    given = raised | text_layer | {"ambiguous", "not_fetched"}
    assert set(CONTRACT["commands"]["share-count"]["errors"]) == given


def test_the_errors_of_own_cash_are_the_codes_the_command_can_give():
    """What the module raises, what it translates from the share-count helpers and what a stored company
    can give."""
    from valor.owncash import TRANSLATED

    raised = set(re.findall(r'OwnCashError\(\s*"([a-z_]+)"', module_text("owncash.py")))
    given = raised | set(TRANSLATED.values()) | {"ambiguous", "not_fetched"}
    assert set(CONTRACT["commands"]["own-cash"]["errors"]) == given


def test_the_errors_of_printed_measure_are_the_codes_the_command_can_give():
    """What the module raises, what it translates from the helpers it shares and what a stored company can
    give."""
    from valor.printed import TRANSLATED

    raised = set(re.findall(r'PrintedMeasureError\(\s*"([a-z_]+)"', module_text("printed.py")))
    # a figure read in a picture: the codes of its gates (two chosen by a variable), of a reader's folder
    # that is no longer as the engine left it, and of a page or a PDF that cannot be read
    picture = {c for m in ("imagemeasure.py", "imagecheck.py", "imageread.py", "imagefolder.py")
               for c in re.findall(r'ImageError\(\s*"([a-z_]+)"', module_text(m))}
    picture |= {"image_cell_not_percent", "image_cell_not_amount", "page_out_of_range", "pdf_unreadable"}
    given = raised | picture | set(TRANSLATED.values()) | {"ambiguous", "not_fetched"}
    assert set(CONTRACT["commands"]["printed-measure"]["errors"]) == given


def test_the_skill_teaches_the_sum_of_the_parts():
    from valor import parts
    from valor.notecheck import PARTS_HEADING

    guide = (SKILL / "references" / "sum-of-parts.md").read_text(encoding="utf-8")
    main_text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    note = (SKILL / "templates" / "note.md").read_text(encoding="utf-8")
    assert "references/sum-of-parts.md" in main_text
    assert "### Las partes y lo que paga el precio" in note and "{{valor-table:sum_of_parts}}" in note
    assert PARTS_HEADING.search(note)
    research = (SKILL / "references" / "research.md").read_text(encoding="utf-8")
    assert "`partes.valoracion`" in research
    # both judgements have their slot inside the subsection of the parts, so they go away with it
    subsection = note.split("### Las partes y lo que paga el precio")[1].split("\n### ")[0]
    for key in ("partes.valoracion", "limite.financiera_cautiva"):
        assert f"[juicio: {key}=<<" in subsection, key
        assert note.count(f"[juicio: {key}=") == 1, key
    assert "[juicio: limite.financiera_cautiva=" in guide and "no hole" not in guide
    for command in ("valor group-part", "valor gaps", "valor report-tables"):
        assert command in guide, command
    for found in parts.LINES.values():  # where a stake or a property is in the balance sheet
        assert f"`--line {'|'.join(found)}`" in guide
    assert set().union(*parts.LINES.values()) <= set(CONTRACT["vocabulary"]["parts"])
    interrogation = (SKILL / "references" / "interrogation.md").read_text(encoding="utf-8")
    assert "`judgements.group_parts`" in interrogation
    removal = " ".join(interrogation.split())
    assert "`valor group-part <company> remove <id>`" in removal and "`group_part_not_removed`" in removal
    assert "consolidated subsidiary" in removal
    # the engine takes a total or a value of the share worked out in words: the skill forbids both
    writing = " ".join((SKILL / "references" / "writing.md").read_text(encoding="utf-8").split())
    assert "«la empresa valdría 1.800 millones»" in writing
    assert "«repartido entre las acciones salen unos doce euros»" in writing
