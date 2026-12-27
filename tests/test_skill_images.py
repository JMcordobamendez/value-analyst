"""The blind reader of a picture and what the skill says of it (spec, printed images §3 and §8)."""

from __future__ import annotations

import json
import re
import shlex
import tomllib

from test_skill_agents import SKILL, agent

from valor import cli, printed
from valor.imagecheck import parse_anchor
from valor.imagefolder import MODELS
from valor.imageread import parse_reading

BRIEF = "Copy. Do not add, correct or complete. If the table does not add up, copy it as it is."
HEADING = "## A figure printed as a picture"


def guide() -> str:
    return (SKILL / "references" / "printed-measures.md").read_text(encoding="utf-8")


def section() -> str:
    return guide().split(f"\n{HEADING}\n")[1].split("\n## ")[0]


def flat(text: str) -> str:
    return " ".join(text.split())


def test_the_reader_reads_one_picture_and_nothing_else():
    head, body = agent("value-image-reader")
    assert head["tools"] == "Read, Bash" and head["model"] == "sonnet"  # a shell to save its return only
    said = flat(body)
    assert BRIEF in said and "table.png" in body and "`?`" in body
    assert "`echo '<the object>' | valor image-return --copy <your folder> --model <your model>`" in said
    assert "It is the only command you run" in said
    assert "Any other refusal is the end" in said and "not JSON" in said
    # blind: nothing in the brief says which figure is wanted
    assert not re.search(r"(?i)yield|minorit|non.controlling|net initial|company|value-analyst", body)


def test_the_example_of_the_brief_has_the_shape_the_engine_takes():
    _, body = agent("value-image-reader")
    example = body.strip().splitlines()[-1]
    assert parse_reading(json.loads(example)).columns == ("...",)


def test_the_guide_dispatches_two_models_and_the_auditors_open_the_picture():
    said = flat(guide())
    assert "one with the model sonnet and one with opus" in said and "**No second try**" in said
    assert "you never run that command, write a return or edit one" in said
    assert "no company, no measure, no figure, no page" in said
    assert "A return that was read and refused counts as the try" in said
    assert "**A sum is one block**" in said and "The figure's column names the year itself" in said
    assert "The command takes no minus" in said and "-<row>" not in said
    assert "not the same figure the year before" in said and "`image_already_returned`" in said
    for name in ("value-auditor-sonnet", "value-auditor-opus", "value-auditor-fable", "value-judge"):
        assert "sources/printed-measure-<id>.png" in agent(name)[1], name


def test_the_guide_names_the_figures_a_picture_may_give():
    opened = {m.id for m in printed.catalogue().values() if m.image}
    first = flat(section()).split("1. ")[0]
    assert set(re.findall(r"`([a-z_]+)`", first)) & {m for m in printed.catalogue()} == opened


def test_the_two_readers_are_blind_to_each_other_and_to_the_expected_figure():
    said = flat(section())
    assert "a new temporary folder for each run" in said  # neither finds the other's beside its own
    assert "both in one message" in said
    assert "nothing of what the other answered and nothing of the figure you expect" in said
    assert "Never choose between two answers" in said


def test_what_cannot_be_checked_stays_a_gap():
    said = flat(section())
    assert "**What cannot be checked stays a gap**" in said
    assert "never a zero" in said and "«Lo que no sé»" in said
    assert "`--part`" in said  # two cells of a picture are not added
    assert "`image_column_is_change`" in said and "`image_readings_differ`" in said
    # a session that reads «Not printed» is sent to the pictures
    before = flat(guide().split("\n## Before recording\n")[1].split("\n## ")[0])
    assert "«A figure printed as a picture»" in before
    owner = flat((SKILL / "references" / "property-owner.md").read_text(encoding="utf-8"))
    assert "only as a picture" in owner


def test_every_command_option_and_code_the_section_names_exists():
    text = section()
    parser = cli.build_parser()
    commands = next(a for a in parser._actions if a.choices and "image-table" in a.choices).choices
    options = {o for name in ("printed-measure", "image-table", "image-return")
               for o in commands[name]._option_string_actions}
    assert set(re.findall(r"(?<![\w-])--[a-z][a-z-]*", text)) <= options
    assert set(re.findall(r"valor ([a-z][a-z-]+)", text)) <= set(commands)
    contract = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))["commands"]
    codes = {c for name in ("printed-measure", "image-table", "image-return")
             for c in contract[name]["errors"]}
    named = set(re.findall(r"`((?:image|figure)_[a-z_]+)", text))
    assert named - {"image_*"} <= codes | {"image_"}
    assert set(MODELS) == {"sonnet", "opus"}


def test_the_example_of_the_record_is_one_the_command_takes():
    block = next(b for b in re.split(r"\n\s*\n", section()) if "valor printed-measure" in b and "--cell" in b)
    argv = shlex.split(block.replace("\\\n", " "))[1:]
    args = cli.build_parser().parse_args(argv)
    assert args.readings and args.cell and args.sum_row and args.definition is None
    assert printed.catalogue()[args.measure].image
    row, column, line = parse_anchor(args.anchor)
    assert column in args.sum_row[0] and line == "cash" and row and column
