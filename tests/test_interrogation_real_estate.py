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
    assert BUSINESS_KEYS == {"property_owner": OWNER_KEYS, "developer": DEVELOPER_KEYS,
                             "bank": ("banca.provisiones", "banca.depositos"),
                             "insurer": ("seguros.reservas",)}  # its own scale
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
    (gone,) = run["removed_measures"]  # its whole entry: an answer already judged may stand on its page
    assert (gone["id"], gone["group"], gone["value"]) == (first, "debt", "255305000")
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


def judged(*groups, kind=None, removed=()):
    """A run with one record per group of ``groups`` (ids from 5 up) and, with ``kind`` (kind, also), the
    judgement of the kind."""
    records = [{"id": 5 + i, "group": group} for i, group in enumerate(groups)]
    judgement = [{"id": 1, "kind": kind[0], "also": kind[1]}] if kind else []
    return {"judgements": {"printed_measures": records, "company_kind": judgement},
            **({"removed_measures": [{"id": i, "group": g} for i, g in removed]} if removed else {})}


MIXED = ("developer", "property_owner")


def test_the_groups_are_asked_once_each_whatever_they_hold():
    assert MANDATORY_KINDS["company_kind"] == "company_kind"
    assert MANDATORY_KINDS["printed_measures"] == "printed_measures"
    run = judged("value", "debt", "debt", "result", kind=MIXED)
    assert mandatory_items(run) == [("company_kind", 1), ("printed_measures", 1), ("printed_measures", 2),
                                    ("printed_measures", 3)]
    assert mandatory_items(judged("value")) == [("printed_measures", 3)]
    assert mandatory_items({"judgements": {}}) == []
    # the turn is the group's: removing a record or a group moves no other
    assert [turn_of("printed_measures", g) for g in (1, 2, 3)] == [0, 1, 2]
    assert turn_of("company_kind", 1) == 2


def printed_question(group=1, qid="p1", rounds=None, asked=(5,), **kw):
    mandatory = {"kind": "printed_measures", "id": group, "asked": list(asked),
                 "listed": [f"id {i}: una medida" for i in asked]}
    return question(qid, ["ABC"[turn_of("printed_measures", group)]], mandatory=mandatory, rounds=rounds,
                    **kw)


def kind_question(kind=MIXED, qid="k", rounds=None, **kw):
    mandatory = {"kind": "company_kind", "id": 1, "asked": {"kind": kind[0], "also": kind[1]}}
    return question(qid, ["C"], mandatory=mandatory, rounds=rounds, **kw)


def structure(questions, run):
    return [p.code for p in check_structure(record(questions=questions), run, None)
            if p.code.startswith(("mandatory", "too_many", "printed", "company"))]


def test_each_group_and_the_kind_need_their_question_outside_the_cap():
    run = judged("debt", "result", "value", kind=MIXED)
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]
    every = [printed_question(1, "p1", asked=[5]), printed_question(2, "p2", asked=[6]),
             printed_question(3, "p3", asked=[7]), kind_question()]
    assert structure([*ten, *every], run) == []
    assert structure([*ten, *every[1:]], run) == ["mandatory_missing"]
    assert structure([*ten, *every[:3]], run) == ["mandatory_missing"]


def test_a_group_may_have_two_questions_that_ask_of_different_records():
    run = judged("debt", "debt")
    assert structure([printed_question(asked=[5]), printed_question(qid="p2", asked=[6])], run) == []
    assert structure([printed_question(asked=[5, 6]), printed_question(qid="p2", asked=[6])], run) == [
        "mandatory_duplicate"]
    assert structure([printed_question(asked=[5])], run) == ["printed_measure_not_asked"]
    kinds = [kind_question(), kind_question(("property_owner", None), "k2")]
    assert structure(kinds, judged(kind=("property_owner", None))) == []
    twice = [kind_question(), kind_question(qid="k2")]
    assert structure(twice, judged(kind=MIXED)) == ["mandatory_duplicate"]
    assert structure(kinds[:1], judged(kind=("property_owner", "developer"))) == ["company_kind_not_asked"]


@pytest.mark.parametrize("item", [
    {"kind": "printed_measures", "id": 4, "asked": [5], "listed": ["x"]},
    {"kind": "printed_measures", "id": 0, "asked": [5], "listed": ["x"]},
    {"kind": "company_kind", "id": 2, "asked": {"kind": "general", "also": None}},
])
def test_a_group_or_a_kind_with_another_number_is_no_judgement(item):
    rounds = [backed("no_lo_se", None)]
    bad = question("p", ["A"], mandatory=item, rounds=rounds, withdrawn="Lo que se quita.")
    assert structure([bad], {"judgements": {}}) == ["mandatory_unknown"]


@pytest.mark.parametrize("kind", ["printed_measures", "company_kind"])
def test_a_question_of_a_group_or_of_the_kind_says_what_was_asked(kind):
    bare = question("p", ["A"], mandatory={"kind": kind, "id": 1})
    assert "mandatory_unasked" in structure([bare], {"judgements": {}})


def no(falls=None, outcome="sostenida"):
    extra = {} if falls is None else {"falls": falls}
    return backed(outcome, "no_respaldada", reason="La página no dice eso.", **extra)


def of_group(*rounds, asked=(5, 6)):
    return record(questions=[printed_question(1, rounds=list(rounds), asked=asked)])


def test_a_verdict_against_a_group_names_the_records_that_fall(aapl_world, tmp_path):
    run = aapl_world.run | judged("debt", "debt")
    assert codes(of_group(no([5]), backed()), run, tmp_path) == []
    assert codes(of_group(no(), backed()), run, tmp_path) == ["falls_missing"]
    assert codes(of_group(no([]), backed()), run, tmp_path) == []  # badly answered, no measure fails
    assert codes(of_group(backed(falls=[5])), run, tmp_path) == ["falls_not_allowed"]
    other = record(questions=[question("o", ["A"], mandatory={"kind": "override", "id": 1},
                                       rounds=[no([5]), backed()])])
    assert codes(other, run, tmp_path) == ["falls_not_allowed"]


@pytest.mark.parametrize("falls", ["5", ["5"], [True], {"id": 5}])
def test_the_fallen_are_a_list_of_ids(aapl_world, tmp_path, falls):
    assert codes(of_group(no(falls), backed()), aapl_world.run | judged("debt"), tmp_path) == ["record_shape"]


def test_a_fallen_id_is_one_that_was_asked(aapl_world, tmp_path):
    run = aapl_world.run | judged("debt", "debt", "debt", removed=[(9, "debt")])
    assert codes(of_group(no([5, 9]), backed(), asked=[5, 9]), run, tmp_path) == []
    for wrong in (6, 9, 40):  # of the group but not asked; removed before the panel; no record at all
        problems = check_answers(of_group(no([wrong]), backed(), asked=[5]), run, tmp_path)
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
    assert [p.code for p in check_finals(stands, run)[1]] == []  # nothing it asked is there: no object
    assert [p.code for p in check_finals(record(questions=[kind_question()]), run)[1]] == []


# ---- what a question that does not hold asks to be removed ---------------------------------------


def holding(aapl_world, tmp_path, capsys, questions, judgements, **run_extra):
    """The interrogation of a note that already says what it withdraws, over a run with ``judgements``."""
    text = NOTE.replace("no la sé.", "no la sé. La línea que daba el juicio.")
    note, run = prepared(aapl_world, tmp_path, capsys, questions=questions, note_text=text)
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
    asked = [printed_question(rounds=[no([5]), no([5])], asked=[5, 6], withdrawn=WITHDRAWN)]
    again = holding(aapl_world, tmp_path, capsys, asked, debts(5, 6))
    code, found, out = again(debts(5, 6))
    assert code == 1 and found == ["printed_measure_not_removed"]
    message = out["problems"][0]["message"]
    assert "`valor printed-measure <company> remove 5`" in message
    assert "`report-tables --run`" in message and "`valor fetch`" not in message
    code, found, _ = again(debts(6), removed_measures=[{"id": 5, "group": "debt"}])
    assert (code, found) == (0, [])


def test_a_record_that_fell_in_a_first_round_must_be_removed_too(aapl_world, tmp_path, capsys):
    asked = [printed_question(rounds=[no([6]), backed("corregida", change="Se quita la cifra.")],
                              asked=[5, 6])]
    again = holding(aapl_world, tmp_path, capsys, asked, debts(5, 6))
    assert "printed_measure_not_removed" in again(debts(5, 6))[1]
    assert "printed_measure_not_removed" not in again(
        debts(5), removed_measures=[{"id": 6, "group": "debt"}])[1]


def test_a_group_withdrawn_without_naming_what_falls_falls_whole_and_only_it(aapl_world, tmp_path, capsys):
    asked = [printed_question(rounds=[backed("no_lo_se", None)], asked=[5, 6], withdrawn=WITHDRAWN),
             printed_question(3, "p3", asked=[7])]
    values = [{"id": 7, "group": "value"}]

    def with_value(*ids):
        return {"printed_measures": [*debts(*ids)["printed_measures"], *values]}

    again = holding(aapl_world, tmp_path, capsys, asked, with_value(5, 6))
    assert again(with_value(5, 6))[1] == ["printed_measure_not_removed"] * 2
    assert again(with_value(6), removed_measures=[{"id": 5, "group": "debt"}])[1] == [
        "printed_measure_not_removed"]
    gone = [{"id": i, "group": "debt"} for i in (5, 6)]
    assert again(with_value(), removed_measures=gone)[:2] == (0, [])


def test_a_verdict_that_names_no_record_removes_none(aapl_world, tmp_path, capsys):
    asked = [printed_question(rounds=[no([]), no([])], asked=[5, 6], withdrawn=WITHDRAWN)]
    again = holding(aapl_world, tmp_path, capsys, asked, debts(5, 6))
    assert again(debts(5, 6))[:2] == (0, [])


@pytest.mark.parametrize("withdrawn", [None, "absent"])
def test_a_claim_that_ends_unknown_and_says_nothing_withdrawn_is_named(aapl_world, tmp_path, capsys,
                                                                       withdrawn):
    q = printed_question(rounds=[backed("no_lo_se", None)], asked=[5])
    if withdrawn == "absent":
        del q["withdrawn"]
    again = holding(aapl_world, tmp_path, capsys, [q], debts(5))
    code, found, out = again(debts(), removed_measures=[{"id": 5, "group": "debt"}])
    assert (code, found) == (1, ["withdrawn_missing"]), out


def test_the_guide_and_the_judge_say_what_to_do_with_falls_and_with_a_removed_page():
    plugin = Path(__file__).parents[1] / "plugin"
    guide = " ".join((plugin / "skills/value-analyst/references/interrogation.md").read_text("utf-8").split())
    assert "write `falls` only as the judge returned it" in guide
    assert "if it left it out, dispatch another judge" in guide
    assert "`[]` if it named none" not in guide
    assert "change that evidence and give the answer to a new judge" in guide
    judge = " ".join((plugin / "agents/value-judge.md").read_text("utf-8").split())
    assert "or because the evidence in the brief disproves it" in judge
    assert "never a measure only because the answer does not cite it" in judge


def kind_run(kind):
    return {"company_kind": [{"id": 1, "kind": kind[0], "also": kind[1]}]}


def test_a_kind_that_is_not_supported_must_be_answered_anew(aapl_world, tmp_path, capsys):
    asked = [kind_question(rounds=[no(), no()], withdrawn=WITHDRAWN)]
    again = holding(aapl_world, tmp_path, capsys, asked, kind_run(MIXED))
    code, found, out = again(kind_run(MIXED))
    assert (code, found) == (1, ["company_kind_not_removed"])
    message = out["problems"][0]["message"]
    assert "`valor fetch <company> --kind auto`" in message and "`report-tables --run`" in message
    assert "(a PDF-only company: `valor pdf-import` again with `--kind auto`)" in message
    assert "--follow-up" in message
    assert again(kind_run(("property_owner", None)))[1] == ["company_kind_not_asked"]
    assert again({"company_kind": []})[:2] == (0, [])


def test_section_11_names_the_kind_and_the_group():
    rec = record(questions=[printed_question(2, "p2"), kind_question()])
    finals = {q["id"]: final_outcome(q) for q in rec["questions"]}
    text = "\n".join(interrogation_tables(rec, finals, {}).values())
    assert "(obligatoria: cifras del informe, resultado)" in text
    assert "(obligatoria: tipo de empresa)" in text


def test_the_judge_reads_the_records_that_were_asked():
    from valor.verbatim import build_brief

    rec = record(questions=[printed_question(asked=[5, 6])])
    assert "## Measures asked\n\n- id 5: una medida\n- id 6: una medida" in build_brief(rec, "p1", 1, Path())
    assert "Measures asked" not in build_brief(record(), "q1", 1, Path())
    brief = build_brief(record(questions=[kind_question()]), "k", 1, Path())
    assert "## Kind asked\n\ndeveloper, also property_owner" in brief
    alone = record(questions=[kind_question(("property_owner", None))])
    assert "## Kind asked\n\nproperty_owner\n" in build_brief(alone, "k", 1, Path())


def test_a_second_question_of_a_group_is_of_the_same_auditor():
    second = printed_question(qid="p2", asked=[6])
    second["askers"] = ["B"]
    assert structure([printed_question(asked=[5]), second], judged("debt", "debt")) == ["mandatory_asker"]


# ---- what each auditor is told when the run says the kind, and in a follow-up ----------------------


def briefs():
    agents = Path(__file__).parents[1] / "plugin" / "agents"
    return [(agents / f"value-auditor-{m}.md").read_text(encoding="utf-8") for m in ("sonnet", "opus",
                                                                                     "fable")]


def part(text, title):
    start = text.index(f"**{title}.**")
    return text[start:text.index("\n\n**", start + 2)]


def test_the_theses_of_a_kind_are_in_the_three_files_and_conditional_on_it():
    found = {part(text, "When the run says the kind") for text in briefs()}
    assert len(found) == 1
    said = " ".join(found.pop().split())
    assert ("Only if the run file has `kind` and its `kind` is `bank`, `property_owner`, `developer` or "
            "`insurer`") in said
    assert "nothing in it applies" in said
    for letter, model in (("A", "sonnet"), ("B", "opus"), ("C", "fable")):
        assert f"{letter} (`value-auditor-{model}`)" in said
    for thesis in ("leverage and from a good moment for rates",
                   "appraisal lags the market", "this company has not grown", "top of the cycle",
                   "not buying land", "who pays the appraiser", "more shares than two years ago"):
        assert thesis in said, thesis


def test_the_three_auditors_are_told_what_a_follow_up_asks_of_them():
    found = {part(text, "A follow-up") for text in briefs()}
    assert len(found) == 1
    said = " ".join(found.pop().split())
    assert "`MANIFEST.json` has `follow_up`" in said and "only the mandatory question" in said
    assert "not what the note says" in said


# ---- a company whose kind the rule decides, and one with nothing of the kinds (M6) ---------------


def test_a_property_company_by_rule_carries_its_kind_and_no_judgement_of_it(tmp_path):
    insur_store(tmp_path, *MIXED_KIND)
    company_kind_by_rule(tmp_path)
    run = report_run(tmp_path)
    assert run.get("kind") == {"kind": "property_owner", "also": None, "candidate": None, "evidence": {},
                           "set_by_hand": None}
    assert "company_kind" not in run["judgements"]


def company_kind_by_rule(root):
    """The stored company as a fetch leaves one the rule decides."""
    from realestate_support import OWNER, of_kind

    from valor.store import Store

    store = Store(root / "valor.sqlite")
    (company,) = store.companies()
    store.upsert_company(of_kind(company, OWNER))
    store.close()


def test_an_ordinary_company_by_rule_carries_nothing_of_the_kinds(aapl_world):
    run = aapl_world.run
    assert "kind" not in run and "removed_measures" not in run
    assert set(run["judgements"]) == {"overrides", "restatements", "basis_readings", "share_counts",
                                      "own_cash"}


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


# ---- a share count that rested on diluted shares that fell -----------------------------------------


def count_question(ident=1, qid="c1", rounds=None, **kw):
    mandatory = {"kind": "share_count", "id": ident}
    return question(qid, ["ABC"[turn_of("share_count", ident)]], mandatory=mandatory, rounds=rounds, **kw)


def gone_count(*, basis="printed:diluted_shares", year=2025, measure="diluted_shares", fell=5, asked=(5,)):
    """A run where share count 1 and the value measure 5 are gone, and the record whose group question named
    ``fell``; the count's own question was sustained."""
    run = {"judgements": {},
           "removed_share_counts": [{"id": 1, "cross_check": {"basis": basis, "fiscal_year": year}}],
           "removed_measures": [{"id": 5, "group": "value", "measure": measure, "fiscal_year": 2025},
                                {"id": 6, "group": "value", "measure": "nav", "fiscal_year": 2025}]}
    group = printed_question(3, "p3", asked=asked,
                             rounds=[no([fell] if fell else []), backed("corregida", change="Se quita.")])
    return run, record(questions=[group, count_question()])


def stale(rec, run):
    return [p.code for p in check_finals(rec, run)[1]]


def test_a_gone_count_stands_when_the_diluted_shares_it_rested_on_fell():
    run, rec = gone_count()
    assert stale(rec, run) == []
    ten = [question(f"q{i}", ["ABC"[turn_of("share_count", 1)]]) for i in range(MAX_QUESTIONS)]
    full = record(questions=[*ten, *rec["questions"]])  # and it counts against no cap
    assert [p.code for p in check_structure(full, run, None) if p.code == "too_many_questions"] == []


@pytest.mark.parametrize("changes", [
    {"fell": None},  # the judge named no measure
    {"fell": 6, "asked": (5, 6)},  # another measure fell
    {"year": 2024},  # the count was checked against the shares of another year
    {"basis": "shares_basic"},  # the count did not rest on a recorded measure
    {"measure": "nav"},
], ids=["nothing fell", "another measure", "another year", "another basis", "not the diluted shares"])
def test_a_gone_count_is_stale_for_any_other_reason(changes):
    run, rec = gone_count(**changes)
    assert stale(rec, run) == ["mandatory_question_stale"]
    ten = [question(f"q{i}", ["ABC"[turn_of("share_count", 1)]]) for i in range(MAX_QUESTIONS)]
    full = record(questions=[*ten, *rec["questions"]])
    assert [p.code for p in check_structure(full, run, None)
            if p.code == "too_many_questions"] == ["too_many_questions"]


def test_a_count_or_a_measure_the_run_does_not_name_as_removed_stays_stale():
    run, rec = gone_count()
    assert stale(rec, {**run, "removed_share_counts": []}) == ["mandatory_question_stale"]
    assert stale(rec, {**run, "removed_measures": []}) == ["mandatory_question_stale"]
    assert stale(rec, {**run, "removed_share_counts": [
        {**run["removed_share_counts"][0], "id": 2}]}) == ["mandatory_question_stale"]


def test_the_record_closes_with_the_count_question_still_sustained(aapl_world, tmp_path, capsys):
    """The count and the measure removed, both recorded again (count 2, measure 8), a question for each."""
    old = {"id": 5, "group": "value", "measure": "diluted_shares", "fiscal_year": 2025}
    new = {**old, "id": 8}
    asked = [printed_question(3, "p3", asked=[5], rounds=[no([5]), backed("corregida", change="Se quita.")]),
             count_question(),
             printed_question(3, "p4", asked=[8]), count_question(2, "c2")]
    before = {"share_counts": [{"id": 1}], "printed_measures": [old]}
    again = holding(aapl_world, tmp_path, capsys, asked[:2], before)
    code, found, _ = again(before)
    assert code == 1 and found == ["printed_measure_not_removed"]
    removed = dict(removed_measures=[old], removed_share_counts=[
        {"id": 1, "cross_check": {"basis": "printed:diluted_shares", "fiscal_year": 2025}}])
    code, found, _ = again({"share_counts": [], "printed_measures": []}, **removed)
    assert (code, found) == (0, [])
    after = holding(aapl_world, tmp_path / "again", capsys, asked, before)
    code, found, _ = after({"share_counts": [{"id": 2}], "printed_measures": [new]}, **removed)
    assert (code, found) == (0, [])


def test_the_skill_says_in_which_order_a_count_and_its_diluted_shares_are_removed():
    root = Path(__file__).resolve().parent.parent / "plugin/skills/value-analyst/references"
    said = " ".join((root / "interrogation.md").read_text(encoding="utf-8").split())
    assert "`valor share-count remove <id>`, then `valor printed-measure <company> remove <id>`" in said
    assert "record the measure and then the count again, and ask a follow-up question for each" in said
