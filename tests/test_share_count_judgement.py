"""The official share count as a judgement: listed by the run, asked by the interrogation, removed when the
interrogation does not support it."""

import json

from test_interrogation_cli import NOTE, _unsupported, interrogate, prepared

from valor.interrogation import MANDATORY_KINDS, REMOVE_COMMAND, SHOWN_KIND, turn_of
from valor.runfile import JUDGEMENT_KINDS, judgements_of


def test_an_old_run_without_share_counts_reads_an_empty_list():
    assert "share_counts" in JUDGEMENT_KINDS
    assert judgements_of({"judgements": {"overrides": [], "restatements": [], "basis_readings": []}})[
        "share_counts"] == []


def test_the_share_count_is_a_mandatory_kind_dealt_first_to_the_third_auditor():
    assert MANDATORY_KINDS["share_count"] == "share_counts"
    assert SHOWN_KIND["share_count"] == "número de acciones"
    assert [turn_of(kind, 1) for kind in ("override", "basis_reading", "share_count")] == [0, 1, 2]
    assert REMOVE_COMMAND == {"override": "valor override remove",
                              "basis_reading": "valor basis-reading remove",
                              "share_count": "valor share-count remove",
                              "own_cash": "valor own-cash <company> remove",
                              "company_kind": "valor fetch <company> --kind auto",
                              "printed_measures": "valor printed-measure <company> remove",
                              "group_parts": "valor group-part <company> remove"}


def test_every_map_of_the_kinds_has_the_same_keys():
    from valor.interrogation import NOT_REMOVED, TURN_OFFSET

    kinds = set(MANDATORY_KINDS)
    assert kinds == set(TURN_OFFSET) == set(SHOWN_KIND) == set(REMOVE_COMMAND) == set(NOT_REMOVED)


def test_the_guides_and_the_auditor_schema_name_every_kind_and_every_removal_code():
    from pathlib import Path

    from valor.interrogation import NOT_REMOVED

    plugin = Path(__file__).parent.parent / "plugin"
    guide = " ".join((plugin / "skills/value-analyst/references/interrogation.md").read_text(
        encoding="utf-8").split())
    for kind, code in NOT_REMOVED.items():
        ident = "" if kind == "company_kind" else " <id>"  # the kind is removed by answering it again
        assert f'"{kind}"' in guide and f"`{code}`" in guide and f"`{REMOVE_COMMAND[kind]}{ident}`" in guide
    schema = "|".join(MANDATORY_KINDS)
    for name in ("fable", "opus", "sonnet"):
        agent = (plugin / f"agents/value-auditor-{name}.md").read_text(encoding="utf-8")
        assert f'"kind": "{schema}"' in agent, name


def test_the_removal_message_asks_for_a_fetch_only_where_a_fetch_changes_the_figures(
        aapl_world, tmp_path, capsys):
    notes = {}
    for kind, key in (("basis_reading", "basis_readings"), ("share_count", "share_counts"),
                      ("own_cash", "own_cash")):
        note, run = prepared(aapl_world, tmp_path / kind, capsys, questions=[_unsupported(kind)],
                             note_text=NOTE.replace("no la sé.", "no la sé. La línea que daba el juicio."))
        note.write_text(note.read_text(encoding="utf-8").replace(
            "Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida."), encoding="utf-8")
        saved = json.loads(run.read_text(encoding="utf-8"))
        saved["judgements"][key] = [{"id": 1}]
        run.write_text(json.dumps(saved), encoding="utf-8")
        notes[kind] = interrogate(note, run, capsys)[1]["problems"][0]["message"]
    assert "`valor fetch`" in notes["basis_reading"]
    assert "`valor fetch`" not in notes["share_count"]
    assert "`report-tables --run`" in notes["share_count"]
    assert "`valor fetch`" not in notes["own_cash"]


def test_the_unknown_kind_messages_name_every_kind_there_is():
    from valor.auditreturn import return_problems

    bad = {"thesis": "x", "questions": [{"type": "dato", "anchor": "a b", "text": "t", "sources": [],
                                         "mandatory": {"kind": "concept", "id": 1}}]}
    (problem,) = [p for p in return_problems(bad, "a b") if p.code == "mandatory_unknown"]
    assert all(f'"{kind}"' in problem.message for kind in MANDATORY_KINDS)


def test_a_skill_that_says_a_share_count_needs_no_fetch_says_it_where_the_removal_is_asked():
    from pathlib import Path

    skill = " ".join((Path(__file__).parent.parent / "plugin/skills/value-analyst/SKILL.md").read_text(
        encoding="utf-8").split())
    assert "`valor share-count remove <id>` needs no `valor fetch`" in skill
    assert "after an override or a reading, `valor fetch <TICKER>` again" in skill


def test_a_share_count_the_interrogation_did_not_support_must_be_removed_first(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys, questions=[_unsupported("share_count")],
                         note_text=NOTE.replace("no la sé.", "no la sé. La línea que daba el juicio."))
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida."), encoding="utf-8")
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["share_counts"] = [{"id": 1}]
    run.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["share_count_not_removed"]
    assert "`valor share-count remove 1`" in out["problems"][0]["message"]
    saved["judgements"]["share_counts"] = []
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0
