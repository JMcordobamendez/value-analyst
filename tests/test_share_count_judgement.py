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
    assert SHOWN_KIND["share_count"] == "recuento de acciones"
    assert [turn_of(kind, 1) for kind in ("override", "basis_reading", "share_count")] == [0, 1, 2]
    assert REMOVE_COMMAND == {"override": "valor override remove",
                              "basis_reading": "valor basis-reading remove",
                              "share_count": "valor share-count remove"}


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
