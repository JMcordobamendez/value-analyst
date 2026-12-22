"""The judgements of a property company (spec of real estate, section F): the keys a note marks by kind, what
the run file lists, the mandatory questions about the kind and the printed measures, the pages they quote and
what a question that does not hold asks to be removed."""

import json
from pathlib import Path

import pytest
from interrogation_support import backed, question, record
from pdf_support import make_pdf
from test_interrogation_answers import cita, codes, one
from test_interrogation_cli import NOTE, interrogate, prepared
from test_printed import PAGES
from test_report_real_estate import INSUR_LEI, MIXED_KIND, done, insur_store, record_totals, report_run

from valor.interrogation import (
    MANDATORY_KINDS,
    MAX_QUESTIONS,
    check_answers,
    check_finals,
    check_structure,
    final_outcome,
    interrogation_tables,
    mandatory_items,
    turn_of,
)
from valor.judgements import BUSINESS_KEYS, KEYS, check, keys_of
from valor.runfile import RunFileError, build_run, judgements_of, load_run, sha256_file

OWNER_KEYS = ("inmuebles.valoracion", "inmuebles.deuda", "inmuebles.reparto")
DEVELOPER_KEYS = ("promotora.ciclo", "promotora.suelo", "promotora.caja")
OWNER_RUN = {"kind": {"kind": "property_owner", "also": None}}
MIXED_RUN = {"kind": {"kind": "developer", "also": "property_owner"}}
GENERAL_RUN = {"kind": {"kind": "general", "also": None}}


# ---- the judgement keys of each kind (F1) --------------------------------------------------------


def test_the_keys_of_each_business_are_assessments():
    assert BUSINESS_KEYS == {"property_owner": OWNER_KEYS, "developer": DEVELOPER_KEYS}
    for key in (*OWNER_KEYS, *DEVELOPER_KEYS):
        assert KEYS[key] == ("favorable", "desfavorable", "mixta", "no_lo_se"), key


@pytest.mark.parametrize("run, wanted", [
    ({}, ()), (GENERAL_RUN, ()), (OWNER_RUN, OWNER_KEYS), (MIXED_RUN, (*OWNER_KEYS, *DEVELOPER_KEYS)),
    ({"kind": {"kind": "property_owner", "also": "developer"}}, (*OWNER_KEYS, *DEVELOPER_KEYS)),
])
def test_the_run_says_which_keys_its_note_takes(run, wanted):
    assert keys_of(run) == wanted


@pytest.mark.parametrize("run, key, refused", [
    ({}, "inmuebles.deuda", True), (GENERAL_RUN, "promotora.ciclo", True),
    (OWNER_RUN, "inmuebles.deuda", False), (OWNER_RUN, "promotora.ciclo", True),
    (MIXED_RUN, "inmuebles.deuda", False), (MIXED_RUN, "promotora.ciclo", False),
])
def test_a_key_of_a_business_the_company_does_not_have_is_refused(run, key, refused):
    _, problems = check(f"Sin evidencia. [juicio: {key}=no_lo_se]", run, lambda at: True)
    assert [p.code for p in problems] == (["judgement_wrong_kind"] if refused else [])


# ---- the run file --------------------------------------------------------------------------------


def built(**extra):
    return build_run(company="X", ticker=None, company_id="x", as_of="2026-12-22", params={}, order=[],
                     tables={}, references={}, documents=[], snapshots=[], engine="e", **extra)


def test_the_run_of_a_general_company_carries_nothing_of_the_kinds():
    run = built()
    assert "kind" not in run and "removed_measures" not in run
    assert "company_kind" not in run["judgements"] and "printed_measures" not in run["judgements"]
    assert judgements_of(run)["company_kind"] == [] and judgements_of(run)["printed_measures"] == []


def test_the_run_keeps_the_kind_its_judgement_and_the_records():
    run = built(kind={"kind": "property_owner", "also": None}, removed_measures=[{"id": 2, "group": "debt"}],
                judgements={"company_kind": [{"id": 1}], "printed_measures": [{"id": 3, "group": "debt"}]})
    assert run["kind"]["kind"] == "property_owner" and run["removed_measures"] == [{"id": 2, "group": "debt"}]
    assert run["judgements"]["company_kind"] == [{"id": 1}]
    assert run["judgements"]["printed_measures"] == [{"id": 3, "group": "debt"}]


@pytest.mark.parametrize("damaged", ["property_owner", [], {"also": None}, {"kind": 1}])
def test_a_damaged_kind_is_an_error_of_the_run_file(tmp_path, damaged):
    path = tmp_path / "run.json"
    path.write_text(json.dumps({**built(), "kind": damaged}), encoding="utf-8")
    with pytest.raises(RunFileError, match="kind"):
        load_run(path)


@pytest.fixture(scope="module")
def mixed(tmp_path_factory):
    root = tmp_path_factory.mktemp("judged")
    insur_store(root, *MIXED_KIND)
    record_totals(root)
    return root


def test_report_tables_lists_the_kind_the_records_and_their_pdf(mixed):
    run = report_run(mixed)
    assert "kind" in run and run["judgements"].get("company_kind")
    assert run["kind"]["kind"] == "developer" and run["kind"]["also"] == "property_owner"
    (kind,) = run["judgements"]["company_kind"]
    assert (kind["id"], kind["kind"], kind["also"], kind["reason"]) == (
        1, "developer", "property_owner", "it builds too")
    assert kind["at"] and kind["evidence"]["owned"]
    records = run["judgements"]["printed_measures"]
    assert [(r["measure"], r["fiscal_year"], r["group"]) for r in records] == [
        ("total_debt", 2024, "debt"), ("total_debt", 2025, "debt")]
    assert records[0]["label_es"] == "Deuda financiera total"
    assert records[0]["scope"] == "financial debt without lease liabilities"
    assert Path(records[0]["pdf_path"]).is_file()
    # a figure of the run traces to a source of the table
    assert records[0]["pdf_sha256"] in [d["id"] for d in run["documents"]]
    assert "removed_measures" not in run
    assert mandatory_items(run) == [("company_kind", 1), ("printed_measures", 1)]


def test_report_tables_names_the_records_that_were_removed(tmp_path):
    insur_store(tmp_path, *MIXED_KIND)
    record_totals(tmp_path)
    first = report_run(tmp_path)["judgements"]["printed_measures"][0]["id"]
    done(tmp_path, "printed-measure", INSUR_LEI, "remove", str(first))
    run = report_run(tmp_path)
    assert run["removed_measures"] == [{"id": first, "group": "debt"}]
    assert first not in [r["id"] for r in run["judgements"]["printed_measures"]]


def test_a_general_company_lists_only_the_total_debt_it_can_quote(tmp_path):
    insur_store(tmp_path, "--kind", "general", "--kind-reason", "control")
    record_totals(tmp_path, years=(2025,))
    pdf = make_pdf(tmp_path / "cost.pdf", PAGES)
    done(tmp_path, "printed-measure", INSUR_LEI, "--measure", "average_debt_cost", "--fiscal-year", "2025",
         "--value", "2.69", "--pdf", str(pdf), "--page", "4", "--quote", "Average cost of the debt 2.69%",
         "--reason", "r", "--definition", "The average cost is interest over mean debt",
         "--definition-page", "5")
    run = report_run(tmp_path)
    assert [r["measure"] for r in run["judgements"]["printed_measures"]] == ["total_debt"]
    assert "kind" in run and run["judgements"].get("company_kind")
    (kind,) = run["judgements"]["company_kind"]  # an ordinary company by hand is a judgement too
    assert kind["kind"] == "general" and run["kind"]["kind"] == "general"


# ---- the mandatory questions (F2) ----------------------------------------------------------------


def judged(*groups, kind=False, removed=()):
    """A run with one record per group of ``groups`` (ids from 5 up) and, with ``kind``, the judgement of
    the kind."""
    records = [{"id": 5 + i, "group": group} for i, group in enumerate(groups)]
    return {"judgements": {"printed_measures": records, "company_kind": [{"id": 1}] if kind else []},
            **({"removed_measures": [{"id": i, "group": g} for i, g in removed]} if removed else {})}


def test_the_groups_are_asked_once_each_whatever_they_hold():
    assert MANDATORY_KINDS["company_kind"] == "company_kind"
    assert MANDATORY_KINDS["printed_measures"] == "printed_measures"
    run = judged("value", "debt", "debt", "result", kind=True)
    assert mandatory_items(run) == [("company_kind", 1), ("printed_measures", 1), ("printed_measures", 2),
                                    ("printed_measures", 3)]
    assert mandatory_items(judged("value")) == [("printed_measures", 3)]
    assert mandatory_items({"judgements": {}}) == []
    # the turn is the group's: removing a record or a group moves no other
    assert [turn_of("printed_measures", g) for g in (1, 2, 3)] == [0, 1, 2]
    assert turn_of("company_kind", 1) == 2


def printed_question(group=1, qid="p1", rounds=None, asker=None, **kw):
    asker = asker or "ABC"[turn_of("printed_measures", group)]
    return question(qid, [asker], mandatory={"kind": "printed_measures", "id": group}, rounds=rounds, **kw)


def test_each_group_and_the_kind_need_their_question_outside_the_cap():
    run = judged("debt", "result", "value", kind=True)
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]
    asked = [printed_question(g, f"p{g}") for g in (1, 2, 3)]
    asked.append(question("k", ["C"], mandatory={"kind": "company_kind", "id": 1}))
    assert [p.code for p in check_structure(record(questions=[*ten, *asked]), run, None)
            if p.code.startswith(("mandatory", "too_many"))] == []
    short = record(questions=[*ten, *asked[1:]])
    assert "mandatory_missing" in [p.code for p in check_structure(short, run, None)]


def no(falls=None, outcome="sostenida"):
    extra = {} if falls is None else {"falls": falls}
    return backed(outcome, "no_respaldada", reason="La página no dice eso.", **extra)


def of_group(*rounds):
    return record(questions=[printed_question(1, rounds=list(rounds))])


def test_a_verdict_against_a_group_names_the_records_that_fall(aapl_world, tmp_path):
    run = aapl_world.run | judged("debt", "debt")
    assert codes(of_group(no([5]), backed()), run, tmp_path) == []
    assert codes(of_group(no(), backed()), run, tmp_path) == ["falls_missing"]
    assert codes(of_group(no([]), backed()), run, tmp_path) == ["falls_missing"]
    assert codes(of_group(backed(falls=[5])), run, tmp_path) == ["falls_not_allowed"]
    other = record(questions=[question("o", ["A"], mandatory={"kind": "override", "id": 1},
                                       rounds=[no([5]), backed()])])
    assert codes(other, run, tmp_path) == ["falls_not_allowed"]


@pytest.mark.parametrize("falls", ["5", ["5"], [True], {"id": 5}])
def test_the_fallen_are_a_list_of_ids(aapl_world, tmp_path, falls):
    assert codes(of_group(no(falls), backed()), aapl_world.run | judged("debt"), tmp_path) == ["record_shape"]


def test_a_fallen_id_is_a_record_of_the_group_in_force_or_removed(aapl_world, tmp_path):
    run = aapl_world.run | judged("debt", "value", removed=[(9, "debt")])
    assert codes(of_group(no([5, 9]), backed()), run, tmp_path) == []
    for wrong in (6, 40):  # of another group; of no record at all
        problems = check_answers(of_group(no([wrong]), backed()), run, tmp_path)
        assert [p.code for p in problems] == ["fallen_measure_unknown"], wrong
        assert str(wrong) in problems[0].message


def test_a_group_emptied_by_what_fell_keeps_its_question_and_counts_against_no_cap():
    run = judged(removed=[(5, "debt")])
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]
    fallen = printed_question(rounds=[no([5]), backed("corregida", change="Se quita la cifra.")])
    rec = record(questions=[*ten, fallen])
    assert [p.code for p in check_structure(rec, run, None) if p.code == "too_many_questions"] == []
    assert [p.code for p in check_finals(rec, run)[1]] == []
    stands = record(questions=[printed_question()])  # nothing fell: why is the group gone?
    assert [p.code for p in check_finals(stands, run)[1]] == ["mandatory_question_stale"]


# ---- what a question that does not hold asks to be removed ---------------------------------------


def holding(aapl_world, tmp_path, capsys, questions, judgements, *, identity="", **run_extra):
    """The interrogation of a note that already says what it withdraws, over a run with ``judgements``."""
    text = NOTE.replace("no la sé.", "no la sé. La línea que daba el juicio.")
    note, run = prepared(aapl_world, tmp_path, capsys, questions=questions, note_text=text + identity)
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida."), encoding="utf-8")
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"] |= judgements
    saved |= run_extra
    run.write_text(json.dumps(saved), encoding="utf-8")

    def again(judgements, **run_extra):
        saved["judgements"] |= judgements
        saved.update(run_extra)
        run.write_text(json.dumps(saved), encoding="utf-8")
        code, out = interrogate(note, run, capsys)
        return code, [p["code"] for p in out.get("problems", [])], out

    return again


def debts(*ids):
    return {"printed_measures": [{"id": i, "group": "debt"} for i in ids]}


WITHDRAWN = "La línea que daba el juicio."


def test_a_fallen_record_must_be_removed_and_only_it(aapl_world, tmp_path, capsys):
    asked = [printed_question(rounds=[no([5]), no([5])], withdrawn=WITHDRAWN)]
    again = holding(aapl_world, tmp_path, capsys, asked, debts(5, 6))
    code, found, out = again(debts(5, 6))
    assert code == 1 and found == ["printed_measure_not_removed"]
    message = out["problems"][0]["message"]
    assert "`valor printed-measure <company> remove 5`" in message
    assert "`report-tables --run`" in message and "`valor fetch`" not in message
    code, found, _ = again(debts(6), removed_measures=[{"id": 5, "group": "debt"}])
    assert (code, found) == (0, [])


def test_a_record_that_fell_in_a_first_round_must_be_removed_too(aapl_world, tmp_path, capsys):
    asked = [printed_question(rounds=[no([6]), backed("corregida", change="Se quita la cifra.")])]
    again = holding(aapl_world, tmp_path, capsys, asked, debts(5, 6))
    assert "printed_measure_not_removed" in again(debts(5, 6))[1]
    assert "printed_measure_not_removed" not in again(
        debts(5), removed_measures=[{"id": 6, "group": "debt"}])[1]


def test_a_group_withdrawn_without_naming_what_falls_falls_whole(aapl_world, tmp_path, capsys):
    asked = [printed_question(rounds=[backed("no_lo_se", None)], withdrawn=WITHDRAWN)]
    again = holding(aapl_world, tmp_path, capsys, asked, debts(5, 6))
    assert again(debts(5, 6))[1] == ["printed_measure_not_removed"] * 2
    assert again(debts(6), removed_measures=[{"id": 5, "group": "debt"}])[1] == [
        "printed_measure_not_removed"]
    gone = [{"id": i, "group": "debt"} for i in (5, 6)]
    assert again(debts(), removed_measures=gone)[:2] == (0, [])


IDENTITY = "\n| Campo | Valor |\n|---|---|\n| Tipo de empresa | {said} J (respondido a mano: por algo) |\n"


def kind_run(kind, also=None):
    return {"company_kind": [{"id": 1, "kind": kind, "also": also}]}


def kind_of_run(kind, also=None):
    return {"kind": {"kind": kind, "also": also}}


def test_a_kind_that_is_not_supported_must_be_answered_anew(aapl_world, tmp_path, capsys):
    """``--kind auto`` may leave a candidate that has to be answered: another answer removes it too."""
    asked = [question("k", ["C"], mandatory={"kind": "company_kind", "id": 1}, rounds=[no(), no()],
                      withdrawn=WITHDRAWN)]
    mixed_said = IDENTITY.format(said="promotora y patrimonialista")
    again = holding(aapl_world, tmp_path, capsys, asked, kind_run("developer", "property_owner"),
                    identity=mixed_said)
    code, found, out = again(kind_run("developer", "property_owner"),
                             **kind_of_run("developer", "property_owner"))
    assert (code, found) == (1, ["company_kind_not_removed"])
    message = out["problems"][0]["message"]
    assert "`valor fetch <company> --kind auto`" in message and "`report-tables --run`" in message
    # another kind, and one that is a part of the words of the old one, are another answer
    assert again(kind_run("property_owner"), **kind_of_run("property_owner"))[:2] == (0, [])
    assert again({"company_kind": []})[:2] == (0, [])


def test_a_kind_the_audited_note_does_not_show_cannot_be_told_apart(aapl_world, tmp_path, capsys):
    asked = [question("k", ["C"], mandatory={"kind": "company_kind", "id": 1}, rounds=[no(), no()],
                      withdrawn=WITHDRAWN)]
    again = holding(aapl_world, tmp_path, capsys, asked, kind_run("property_owner"))
    assert again(kind_run("property_owner"), **kind_of_run("property_owner"))[1] == [
        "company_kind_not_removed"]


def test_section_11_names_the_kind_and_the_group():
    rec = record(questions=[printed_question(2, "p2"),
                            question("k", ["C"], mandatory={"kind": "company_kind", "id": 1})])
    finals = {q["id"]: final_outcome(q) for q in rec["questions"]}
    text = "\n".join(interrogation_tables(rec, finals).values())
    assert "(obligatoria: cifras del informe, resultado)" in text
    assert "(obligatoria: tipo de empresa 1)" in text


# ---- the pages of a record, as sources an answer quotes ------------------------------------------


def paged_run(world_run, tmp_path, *, copied):
    """A record whose parts are on pages 1 and 2 of ``PAGES`` and whose definition is on page 5."""
    from valor.interrogation import page_source_text

    pdf = make_pdf(tmp_path / "annual.pdf", PAGES)
    entry = {"id": 3, "group": "debt", "pdf_path": str(pdf), "pdf_sha256": sha256_file(pdf),
             "printed": [{"figure": "42462", "page": 1, "scale": "thousands"},
                         {"figure": "800", "page": 2, "scale": "millions"}],
             "later": None, "definition_page": 5}
    if copied:
        text = tmp_path / "printed-measure-3.txt"
        text.write_text(page_source_text(pdf, entry), encoding="utf-8")
        entry = {k: v for k, v in entry.items() if k != "pdf_path"} | {
            "text_path": str(text), "text_sha256": sha256_file(text)}
    return world_run | {"judgements": {"printed_measures": [entry]}}


@pytest.mark.parametrize("copied", [False, True])
def test_an_answer_quotes_any_page_a_record_cites_and_no_other(aapl_world, tmp_path, copied):
    run = paged_run(aapl_world.run, tmp_path, copied=copied)
    for words in ("Loans falling due in the first year 42,462",
                  "Bonds falling due in the second year 500",
                  "The average cost is interest over mean debt"):
        assert codes(one(backed(evidence=[cita(words, source="printed-measure-3")])), run, tmp_path) == []
    other = cita("Average cost of the debt 2.69%", source="printed-measure-3")  # page 4, not cited
    (problem,) = check_answers(one(backed(evidence=[other])), run, tmp_path)
    assert problem.code == "evidence_not_backed"


def test_the_later_event_and_its_figure_are_pages_of_a_record():
    from valor.interrogation import cited_pages

    entry = {"printed": [{"page": 95}, {"page": 91}, {"page": 95}],
             "later": {"page": 91, "quote_page": 93}, "definition_page": None}
    assert cited_pages(entry) == [91, 93, 95]
    assert cited_pages({"pdf_page": 7}) == [7]
