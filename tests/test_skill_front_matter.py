"""The front matter of the skill and of each agent is YAML that a strict reader takes. PyYAML is no dependency of
the engine, so what is checked is what breaks an unquoted value: «: » and « #», or an indicator at its start."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent / "plugin"
FILES = sorted([*PLUGIN.rglob("SKILL.md"), *PLUGIN.glob("agents/*.md")])


def test_there_are_front_matters_to_read():
    assert len(FILES) >= 6


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.parent.name + "/" + p.name)
def test_the_front_matter_is_valid_yaml(path):
    head = path.read_text(encoding="utf-8").split("\n---\n", 1)[0].split("\n")
    assert head[0] == "---" and len(head) > 1
    for line in head[1:]:
        key, colon, value = line.partition(": ")
        assert colon and key.replace("-", "").isalpha() and value, line
        if value.startswith('"'):
            assert isinstance(json.loads(value), str), line  # a JSON string is a double-quoted YAML scalar
        else:
            assert ": " not in value and " #" not in value and not value.endswith(":"), line
            assert value[0] not in "[]{}&*!|>'%@`#-?,:", line
