"""The skill relies only on what the engine has: every command, option, JSON field and code the files of
the skill name is in ``contract.toml``, and every entry of the contract is in the real command line, in
the real answers on the frozen data of Apple and in the codes the source defines (Task 13)."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
import shutil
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
COMMAND = re.compile(r"(?:^|\s)valor ([a-z][a-z-]*)")
OPTION = re.compile(r"(?<![\w-])(--[a-z][a-z-]*)")
SOURCE = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "valor").rglob("*.py"))


def skill_files() -> list[Path]:
    return sorted(p for p in PLUGIN.rglob("*") if p.is_file() and p.suffix in (".md", ".json")
                  and p.name not in ("plugin.json",))


def parsers() -> dict[str, set[str]]:
    sub = next(a for a in build_parser()._actions if a.__class__.__name__ == "_SubParsersAction")
    return {name: {o for action in parser._actions for o in action.option_strings}
            for name, parser in sub.choices.items()}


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
    for name, entry in CONTRACT["commands"].items():
        assert name in real, name
        assert set(entry["options"]) <= real[name], (name, set(entry["options"]) - real[name])


def test_every_command_and_option_the_skill_names_exists():
    for where, command, options in mentions():
        assert command in CONTRACT["commands"], (where, command)
        assert options <= set(CONTRACT["commands"][command]["options"]), (where, command, options)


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
    broken = root / "broken.md"  # an answer with findings, for the fields of a finding (its own run)
    shutil.copy(done.run, root / "broken.json")
    broken.write_text("{{valor-table:summary_figures}}\n\nUn número sin fuente: 12.345.\n", encoding="utf-8")
    assert ask(None, "render-note", str(broken), str(root / "broken.json"))[0] == 0
    code, got["check-note (failed)"] = ask(None, "check-note", str(broken), str(root / "broken.json"))
    assert code == 1
    code, got["check-delivery (failed)"] = ask(None, "check-delivery", str(broken), str(root / "broken.json"))
    assert code == 1  # the findings of a note that is not deliverable, by code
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
    untested = {"accounts", "fx"}  # a table for people, and the ECB (network): read in the source instead
    for name, entry in CONTRACT["commands"].items():
        if name in untested:
            assert all(f'"{field.split(".")[0]}"' in SOURCE for field in entry["reads"]), name
            continue
        seen = [answers[n] for n in answers if n.split(" ")[0] == name]  # a success, and a failure if any
        missing = [f for f in entry["reads"] if not any(path_in(a, f) for a in seen)]
        assert not missing, (name, missing)
        assert all(f'"{field}"' in SOURCE for field in entry.get("optional_reads", [])), name


FIELD = re.compile(r"[a-z][a-z0-9_]*(?:(?:\.|\[\]\.)[a-z0-9_]+)*(?:\[\])?")
FILE_SUFFIXES = (".md", ".json", ".toml", ".png", ".txt", ".sqlite", ".pdf")


def known_words() -> set[str]:
    """Every field, code and word of the engine the skill may name: the contract's and the engine's."""
    from valor.analysis import LYNCH_CATEGORIES
    from valor.interrogation import OUTCOMES, TYPES, VERDICTS
    from valor.judgements import KEYS
    from valor.readings import METHODS
    from valor.report import RUN_ORDER

    words: set[str] = set()
    for entry in CONTRACT["commands"].values():
        for field in [*entry["reads"], *entry.get("optional_reads", [])]:
            parts = field.split(".")
            words |= {".".join(parts[:i]) for i in range(1, len(parts) + 1)} | {parts[-1]}
        words |= set(entry["errors"])
    words |= {c for group in CONTRACT["findings"].values() for c in group["codes"]}
    words |= {w for group in CONTRACT["vocabulary"].values() for w in group}
    words |= set(CONTRACT["commands"])  # a command named alone, as «`snapshot` refuses»
    words |= set(KEYS) | {v for values in KEYS.values() for v in values}
    words |= set(LYNCH_CATEGORIES) | set(OUTCOMES) | set(VERDICTS) | set(TYPES) | set(METHODS)
    return words | set(RUN_ORDER)


def named_words() -> list[tuple[str, str]]:
    """``(file, word)`` for each field or code the files of the skill name in code: a word with a ``_``,
    a ``.`` or a ``[]`` (a plain word is prose), file names aside."""
    found = []
    for path in skill_files():
        for span in CODE_SPAN.findall(path.read_text(encoding="utf-8")):
            word = span[0].strip()
            if FIELD.fullmatch(word) and not word.endswith(FILE_SUFFIXES):
                found.append((path.name, word.replace("[]", "")))
    return found


def test_every_field_and_code_the_skill_names_is_in_the_contract_or_the_engine():
    known = known_words()
    named = named_words()
    assert len(named) > 15  # SKILL.md alone names a score of them; the guides of Tasks 14 and 15 add more
    unknown = sorted({(where, word) for where, word in named if word not in known})
    assert not unknown, unknown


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
