"""The skill's guidance on client funds and the official share count: what the spec says, in general, with no
fact of any company (decision 16 of Plan 7)."""

import re
import shlex
from pathlib import Path

from valor.cli import build_parser

PLUGIN = Path(__file__).parents[1] / "plugin"
SKILL = PLUGIN / "skills" / "value-analyst"
REFERENCE = SKILL / "references" / "esef.md"
COMMAND = re.compile(r"`(valor [^`]+)`")


def _reference() -> str:
    return " ".join(REFERENCE.read_text(encoding="utf-8").split())  # a phrase may wrap over two lines


def test_the_skill_points_to_the_esef_reference_in_its_gaps_step():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    step = text[text.index("3. **Resolve the gaps.**"):text.index("4. **Classify")]
    assert "references/esef.md" in step


def test_the_reference_maps_client_funds_by_override_and_never_as_cash():
    text = _reference()
    for words in ("client_funds_assets", "client_funds_obligations", "valor override", "label", "definition",
                  "never cash", "never financial debt"):
        assert words in text, words


def test_the_reference_says_a_share_count_is_issued_minus_treasury_from_the_annual_report():
    text = _reference()
    for words in ("shares issued minus the treasury shares", "latest annual report", "weighted average",
                  "valor share-count", "no lo sé"):
        assert words in text, words


def test_the_reference_says_how_to_quote_a_count_and_when_it_stops_counting():
    text = _reference()
    for words in ("a sentence of the text", "a table row", "up to and including its figure",
                  "column of figures", "never force it with another number",
                  "neither in the future nor before the close of the last fiscal year",
                  "183 days", "stale", "supersedes", "records a new one"):
        assert words in text, words


def test_the_reference_says_the_auditors_check_the_cited_page_and_the_reason():
    text = _reference()
    for words in ("auditors", "this company's annual report", "issued minus treasury", "right page",
                  "--reason", "which table or note"):
        assert words in text, words


def test_every_valor_command_of_the_reference_parses_and_has_no_assignment_or_heredoc():
    commands = [c for c in COMMAND.findall(_reference()) if len(shlex.split(c)) > 2]
    assert len(commands) >= 2
    for command in commands:
        assert "<<" not in command and len(command) < 4000, command
        words = shlex.split(command)
        assert words[0] == "valor" and "=" not in words[0]
        build_parser().parse_args(words[1:])  # an unknown option or command exits here


def test_nothing_in_the_plugin_names_pluxee_or_a_trap_the_final_test_measures():
    banned = ("pluxee", "voting", "voto", "ingresos financieros")
    for path in PLUGIN.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace").lower()
            assert not [word for word in banned if word in text], path
