"""A property company analysed up to an accepted delivery, and what happens to its interrogation when the
figures or the kind change afterwards (spec of real estate, F): a question holds what was asked, anything
else needs a question of its own."""

import hashlib
import json
import shutil
from pathlib import Path

import pytest
from delivery_support import ANCHOR, asked, judgements, note_text
from interrogation_support import backed, record, write_record
from pdf_support import make_pdf
from test_printed import page
from test_report_real_estate import INSUR_LEI, MIXED_KIND, done, insur_store, run

from valor.auditreturn import append_return, audit_return
from valor.evidence import VerbatimError
from valor.interrogation import audited_path, record_path
from valor.judgements import keys_of
from valor.pdfpages import REVIEW_FORMAT, review_path
from valor.report import table_base

FIGURES = {2023: "261,000", 2024: "255,305", 2025: "235,110"}
ABOUT = "Se dedica a la promoción y al alquiler."
UNKNOWN_KIND = "No sé a qué se dedica de verdad."
DROPPED = "La deuda que no sé."


def mandatory_questions(items, **kw):
    """Questions for the record from the returns collected beside the note: ``items`` is ``(auditor,
    mandatory)``."""
    out = []
    for n, (auditor, item) in enumerate(items, start=1):
        q = asked(f"m{n}", **kw)
        q["askers"], q["mandatory"] = [auditor], item
        out.append(q)
    return out


class Case:
    def __init__(self, root: Path):
        self.root, self.folder = root, root / "analysis"
        self.run = self.folder / "insur.json"
        self.note = self.folder / "Grupo Insur (ISUR) 2026-12-22.md"
        self.copies, self.rewritten = 0, False

    def cli(self, *argv):
        return done(self.root, *argv)

    def add_debt(self, year: int) -> int:
        pages = [page(f"Debt in thousands of the year {y}", ("Total financial debt at the close", f))
                 for y, f in FIGURES.items()]
        pdf = self.root / "annual.pdf"
        if not pdf.exists():
            make_pdf(pdf, pages)
        return self.cli("printed-measure", INSUR_LEI, "--measure", "total_debt", "--fiscal-year", str(year),
                        "--value", FIGURES[year].replace(",", ""), "--scale", "thousands", "--pdf", str(pdf),
                        "--page", str(year - 2022), "--quote",
                        f"Total financial debt at the close {FIGURES[year]}", "--reason", "note 18")["id"]

    def saved(self) -> dict:
        return json.loads(self.run.read_text(encoding="utf-8"))

    def build(self, *, unknown=(), about=True, section_11=False):
        """``report-tables``, the note written for the run as it is now, ``render-note`` and
        ``check-note``."""
        self.folder.mkdir(exist_ok=True)
        self.cli("report-tables", INSUR_LEI, "--run", str(self.run))
        saved = self.saved()
        saved["judgements"]["restatements"] = []  # the frozen cache: nothing to cite
        self.run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
        self.write(saved, unknown=unknown, about=about, section_11=section_11)
        self.cli("render-note", str(self.note), str(self.run))
        self.cli("check-note", str(self.note), str(self.run))

    def write(self, saved, *, unknown=(), about=True, section_11=False):
        text = note_text(saved["order"])
        marks = "".join(f"\n\nSin evidencia bastante. [juicio: {key}=no_lo_se]" for key in keys_of(saved))
        text = text.replace(judgements(), judgements() + marks)
        tables = "".join(f"{{{{valor-table:{base}}}}}\n\n" for base in ("metrics_real_estate", "ffo",
                                                                        "printed_measures")
                         if base in {table_base(name) for name in saved["order"]})
        text = text.replace("Las métricas, del motor.", tables + "Las métricas, del motor.")
        if about:
            text = text.replace("Datos de la SEC.", f"Datos de la SEC. {ABOUT}")
        text = text.replace("no la sé.", " ".join(["no la sé.", *unknown]), 1)
        if section_11:
            text = text.replace("## 11. Interrogatorio\n",
                                "## 11. Interrogatorio\n\n{{valor-table:interrogation}}\n", 1)
        if self.rewritten:
            text = text.replace(*REWRITTEN)
        self.note.write_text(text, encoding="utf-8")

    def panel(self, auditor: str, items: list[dict], *, follow_up=False, anchor=ANCHOR) -> list[dict]:
        """An auditor's turn: its copy, its return and the collection of it; the ``mandatory`` of each
        question as the engine wrote it."""
        self.copies += 1
        copy = self.root / f"copy-{self.copies}"
        more = ["--follow-up"] if follow_up else []
        self.cli("audit-copy", str(self.note), str(self.run), "--out", str(copy), "--store",
                 str(self.root / "valor.sqlite"), *more)
        questions = []
        for item in items:
            q = asked("x")
            questions.append({"type": q["type"], "anchor": anchor, "text": q["text"], "sources": [],
                              "mandatory": {"kind": item["kind"], "id": item["id"]}})
        if not follow_up and auditor == "A":
            q = asked("q1")
            questions.append({"type": q["type"], "anchor": q["anchor"], "text": q["text"], "sources": []})
        thesis = record()["auditors"]["ABC".index(auditor)]["thesis"]
        audit_return(copy, json.dumps({"thesis": thesis, "questions": questions}).encode("utf-8"))
        self.cli("audit-collect", str(copy / "returned.json"), "--auditor", auditor, "--note", str(self.note))
        return [q["mandatory"] for q in self.returned(auditor) if q.get("mandatory")]

    def returned(self, auditor: str) -> list[dict]:
        path = self.folder / "evidence" / f"auditor-{auditor}.json"
        return json.loads(path.read_text(encoding="utf-8"))["questions"]

    def write_record(self, questions):
        returns = {a: json.loads((self.folder / "evidence" / f"auditor-{a}.json").read_text("utf-8"))
                   for a in "ABC"}
        audited = audited_path(self.note).read_text(encoding="utf-8")
        write_record(self.note, record(audited, questions), returns)

    def questions(self) -> list[dict]:
        return json.loads(record_path(self.note).read_text(encoding="utf-8"))["questions"]

    def interrogate(self):
        code, out = run(self.root, "interrogation", str(self.note), str(self.run))
        assert code == 0 or "problems" in out, out
        return [] if code == 0 else [p["code"] for p in out["problems"]]

    def deliver(self, **kw):
        """From a record that is accepted to ``check-delivery``."""
        assert self.interrogate() == []
        self.write(self.saved(), section_11=True, **kw)
        self.cli("render-note", str(self.note), str(self.run))
        self.cli("check-note", str(self.note), str(self.run))
        self.cli("render-pdf", str(self.note), str(self.run))
        pdf = self.note.with_suffix(".pdf")
        self.cli("check-pdf", str(pdf), str(self.run))
        found = pdf.with_name(pdf.stem + ".pdfcheck.json").read_text(encoding="utf-8")
        review_path(pdf).write_text(json.dumps({
            "format": REVIEW_FORMAT, "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
            "contact_sheet_seen": True, "ok": True,
            "pages": [{"page": n, "seen": True, "defects": []}
                      for n in range(1, json.loads(found)["pages"] + 1)]}), encoding="utf-8")
        code, out = run(self.root, "check-delivery", str(self.note), str(self.run))
        return [] if code == 0 else [f.get("cause", f["code"]) for f in out["findings"]]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """A mixed company with two totals of its debt and an auditor's question for that group and its kind,
    all respaldada: delivered."""
    root = tmp_path_factory.mktemp("delivered")
    insur_store(root, *MIXED_KIND, "--ticker", "ISUR")
    case = Case(root)
    assert [case.add_debt(2024), case.add_debt(2025)] == [1, 2]
    case.build()
    audited_path(case.note).write_text(case.note.read_text(encoding="utf-8"), encoding="utf-8")
    group = case.panel("A", [{"kind": "printed_measures", "id": 1}])
    case.panel("B", [])
    kind = case.panel("C", [{"kind": "company_kind", "id": 1}], anchor=ABOUT)
    questions = mandatory_questions([("A", group[0]), ("C", kind[0])])
    questions[1]["anchor"] = ABOUT
    case.write_record([asked("q1"), *questions])
    return case


@pytest.fixture
def case(built, tmp_path):
    shutil.copytree(built.root, tmp_path / "root")
    found = Case(tmp_path / "root")
    found.copies = built.copies
    return found


def follow_up(case, auditor, item, rounds=None, anchor=ANCHOR, **kw):
    """The guide's way for what nobody was asked: the auditor of the turn, a follow-up copy, its question
    added to the record."""
    found = case.panel(auditor, [item], follow_up=True, anchor=anchor)
    q = mandatory_questions([(auditor, found[-1])], rounds=rounds)[0]
    q["id"], q["anchor"] = f"f{case.copies}", anchor
    case.write_record([*case.questions(), q])
    return found[-1]


DEBT = {"kind": "printed_measures", "id": 1}
KIND = {"kind": "company_kind", "id": 1}


def test_the_engine_writes_what_was_asked(case):
    (group,) = [q["mandatory"] for q in case.returned("A") if q.get("mandatory")]
    assert group["asked"] == [1, 2]
    assert group["listed"] == [
        "id 1: Deuda financiera total, 255305000 EUR, ejercicio 2024, PDF p. 2",
        "id 2: Deuda financiera total, 235110000 EUR, ejercicio 2025, PDF p. 3"]
    (kind,) = [q["mandatory"] for q in case.returned("C")]
    assert kind["asked"] == {"kind": "developer", "also": "property_owner"}


def test_a_property_company_with_its_questions_is_delivered(case):
    assert case.deliver() == []


def test_a_figure_recorded_again_after_the_panel_needs_a_question_of_its_own(case):
    case.cli("printed-measure", INSUR_LEI, "remove", "2")
    assert case.add_debt(2025) == 3
    case.build()
    assert case.interrogate() == ["printed_measure_not_asked"]
    found = follow_up(case, "A", DEBT)
    assert found["asked"] == [3] and [q.get("mandatory", {}).get("asked") for q in case.returned("A")] == [
        [1, 2], None, [3]]
    assert case.deliver() == []


def test_a_new_figure_of_the_group_needs_a_question_of_its_own(case):
    assert case.add_debt(2023) == 3
    case.build()
    assert case.interrogate() == ["printed_measure_not_asked"]
    assert follow_up(case, "A", DEBT)["asked"] == [3]
    assert case.deliver() == []


def falls(*ids):
    no = backed("sostenida", "no_respaldada", reason="La página no dice eso.", falls=list(ids),
                evidence=[{"kind": "cita", "quote": "Total financial debt at the close 235,110",
                           "source": "printed-measure-2", "locator": ""}])
    fixed = backed("corregida", change="Se quita la cifra.",
                   evidence=[{"kind": "valor", "ref": "line.revenue", "year": "2023"}])
    return [no, fixed]


def withdraw_group(case, rounds):
    """The group question of the first panel ends as ``rounds``; its claim is rewritten in the note."""
    questions = case.questions()
    questions[1]["rounds"] = rounds
    questions[1]["anchor"] = "Sin pares en este ejemplo."
    returns = json.loads((case.folder / "evidence" / "auditor-A.json").read_text(encoding="utf-8"))
    returns["questions"][0]["anchor"] = "Sin pares en este ejemplo."
    (case.folder / "evidence" / "auditor-A.json").write_text(json.dumps(returns), encoding="utf-8")
    case.write_record(questions)


REWRITTEN = ("Sin pares en este ejemplo.", "Sin pares comparables aquí.")


def rewrite(case):
    """The claim the group question was about is said otherwise, from now on."""
    case.rewritten = True
    case.build()


def test_a_figure_that_fell_and_is_recorded_again_is_asked_again(case):
    withdraw_group(case, falls(2))
    rewrite(case)
    assert case.interrogate() == ["printed_measure_not_removed"]
    case.cli("printed-measure", INSUR_LEI, "remove", "2")
    assert case.add_debt(2025) == 3  # the same value under a new id
    case.build()
    assert case.interrogate() == ["printed_measure_not_asked"]
    follow_up(case, "A", DEBT)
    assert case.deliver() == []


def test_removing_a_figure_an_answer_quoted_does_not_break_the_record(case):
    """The first round, already judged, quotes the page of the figure that fell and a figure of the run."""
    rounds = falls(2)
    rounds[0]["evidence"].append({"kind": "valor", "ref": "printed.total_debt", "year": "2025"})
    withdraw_group(case, rounds)
    case.cli("printed-measure", INSUR_LEI, "remove", "2")
    rewrite(case)
    assert case.deliver() == []


def test_a_figure_that_was_removed_cannot_support_a_claim_that_stays(case):
    rounds = falls(2)
    rounds[1]["evidence"] = rounds[0]["evidence"]  # the last answer, whose sentence stays
    withdraw_group(case, rounds)
    case.cli("printed-measure", INSUR_LEI, "remove", "2")
    rewrite(case)
    assert case.interrogate() == ["evidence_not_backed"]


def test_the_path_of_a_removed_figure_does_not_travel_to_an_auditor(case):
    case.cli("printed-measure", INSUR_LEI, "remove", "2")
    case.build()
    copy = case.root / "clean"
    case.cli("audit-copy", str(case.note), str(case.run), "--out", str(copy), "--store",
             str(case.root / "valor.sqlite"))
    saved = json.loads((copy / "insur.json").read_text(encoding="utf-8"))
    (gone,) = saved["removed_measures"]
    assert "pdf_path" not in gone and Path(gone["text_path"]).is_file()
    assert "annual.pdf" not in (copy / "insur.json").read_text(encoding="utf-8")


def rekind(case, *kind, about=False, unknown=(UNKNOWN_KIND,)):
    case.cli("fetch", INSUR_LEI, *kind, "--kind-reason", "changed my mind")
    case.build(about=about, unknown=unknown)


OWNER = ("--kind", "property_owner")


def test_a_kind_changed_after_a_question_that_held_is_asked_again(case):
    rekind(case, *OWNER)
    assert case.interrogate() == ["company_kind_not_asked"]
    assert follow_up(case, "C", KIND, anchor=ANCHOR)["asked"] == {"kind": "property_owner", "also": None}
    assert case.deliver(about=False, unknown=(UNKNOWN_KIND,)) == []


def not_supported(case):
    questions = case.questions()
    no = backed("sostenida", "no_respaldada", reason="No es eso.")
    kind = next(q for q in questions if (q.get("mandatory") or {}).get("kind") == "company_kind")
    kind["rounds"], kind["withdrawn"] = [no, no], UNKNOWN_KIND
    case.write_record(questions)
    text = case.note.read_text(encoding="utf-8").replace(f" {ABOUT}", "")
    case.note.write_text(text.replace("no la sé.", f"no la sé. {UNKNOWN_KIND}", 1), encoding="utf-8")


@pytest.mark.parametrize("kind", [OWNER, ("--kind", "property_owner", "--also", "developer")])
def test_a_kind_that_was_not_supported_is_refused_until_the_new_one_is_asked(case, kind):
    not_supported(case)
    assert case.interrogate() == ["company_kind_not_removed"]
    rekind(case, *kind)
    assert case.interrogate() == ["company_kind_not_asked"]
    follow_up(case, "C", KIND)
    assert case.deliver(about=False, unknown=(UNKNOWN_KIND,)) == []


def test_an_ordinary_company_by_hand_is_a_way_out_to_a_delivery(case):
    """The groups that are no longer read are not stale, and what fell in them is still known."""
    pdf = make_pdf(case.root / "value.pdf", [page("Change in value in thousands of the year 2025",
                                                  ("Change in value of the property", "14,322"))])
    case.cli("printed-measure", INSUR_LEI, "--measure", "fair_value_change", "--fiscal-year", "2025",
             "--value", "14322", "--scale", "thousands", "--effect", "raises", "--pdf", str(pdf), "--page",
             "1", "--quote", "Change in value of the property 14,322", "--reason", "r")
    case.build()
    assert case.interrogate() == ["mandatory_missing"]
    follow_up(case, "B", {"kind": "printed_measures", "id": 2})
    assert case.interrogate() == []
    not_supported(case)
    rekind(case, "--kind", "general")
    assert case.interrogate() == ["company_kind_not_asked"]
    follow_up(case, "C", KIND)
    assert case.deliver(about=False, unknown=(UNKNOWN_KIND,)) == []


def test_a_follow_up_copy_holds_the_audited_note_and_the_run_as_it_is(case):
    case.add_debt(2023)
    case.build()
    copy = case.root / "more"
    case.cli("audit-copy", str(case.note), str(case.run), "--out", str(copy), "--follow-up")
    assert (copy / case.note.name).read_bytes() == audited_path(case.note).read_bytes()
    saved = json.loads((copy / "insur.json").read_text(encoding="utf-8"))
    assert [r["id"] for r in saved["judgements"]["printed_measures"]] == [3, 1, 2]
    assert json.loads((copy / "MANIFEST.json").read_text(encoding="utf-8"))["follow_up"] is True
    audited_path(case.note).unlink()
    code, out = run(case.root, "audit-copy", str(case.note), str(case.run), "--out", str(case.root / "none"),
                    "--follow-up")
    assert code == 1 and out["error"] == "audit_copy_no_audited"


def test_a_follow_up_also_asks_a_judgement_with_no_question_yet(case):
    """An own cash or a share count recorded after the panel: asked once, by the same way."""
    assert case.panel("C", [{"kind": "share_count", "id": 1}], follow_up=True)[-1] == {"kind": "share_count",
                                                                                      "id": 1}
    assert len(case.returned("C")) == 2
    copy = case.root / f"copy-{case.copies}"
    code, out = run(case.root, "audit-collect", str(copy / "returned.json"), "--auditor", "C", "--note",
                    str(case.note))
    assert code == 1 and out["error"] == "audit_collect_follow_up", out


def returning(case, questions, *, follow_up=True):
    """A copy made now and what ``audit-return`` is given in it, the ``questions`` as they are."""
    case.copies += 1
    copy = case.root / f"copy-{case.copies}"
    case.cli("audit-copy", str(case.note), str(case.run), "--out", str(copy), "--store",
             str(case.root / "valor.sqlite"), *(["--follow-up"] if follow_up else []))
    data = json.dumps({"thesis": "Una. Dos.", "questions": questions}).encode("utf-8")
    return copy, data


def collect(case, copy, auditor):
    return run(case.root, "audit-collect", str(copy / "returned.json"), "--auditor", auditor, "--note",
               str(case.note))


def entry(mandatory=None, anchor=ANCHOR):
    q = asked("x")
    found = {"type": q["type"], "anchor": anchor, "text": q["text"], "sources": []}
    return found | ({"mandatory": mandatory} if mandatory else {})


def test_a_follow_up_return_holds_only_what_nobody_was_asked(case):
    copy, data = returning(case, [entry(DEBT)])  # nothing left to ask
    audit_return(copy, data)
    code, out = collect(case, copy, "A")
    assert code == 1 and out["error"] == "audit_collect_follow_up", out


def test_a_follow_up_refuses_any_other_question_while_the_auditor_is_still_there(case):
    copy, data = returning(case, [entry(DEBT), entry()])
    with pytest.raises(VerbatimError) as refused:
        audit_return(copy, data)
    assert [p["code"] for p in refused.value.extra["problems"]] == ["follow_up_only"]
    assert not (copy / "returned.json").exists()
    audit_return(copy, returning(case, [entry(DEBT)])[1])
    with pytest.raises(VerbatimError):
        append_return(copy, json.dumps({"questions": [entry()]}).encode("utf-8"))
    (copy / "returned.json").write_bytes(data)  # written by hand: collecting refuses it too
    code, out = collect(case, copy, "A")
    assert code == 1 and out["error"] == "audit_collect_follow_up", out


@pytest.mark.parametrize("follow_up_copy", [True, False])
def test_a_mandatory_question_is_collected_only_from_the_auditor_whose_turn_it_is(case, follow_up_copy):
    assert case.add_debt(2023) == 3
    case.build()
    if not follow_up_copy:
        audited_path(case.note).write_text(case.note.read_text(encoding="utf-8"), encoding="utf-8")
    copy, data = returning(case, [entry(DEBT)], follow_up=follow_up_copy)
    audit_return(copy, data)
    before = {p.name: p.read_bytes() for p in (case.folder / "evidence").glob("auditor-*.json")}
    code, out = collect(case, copy, "B")
    assert code == 1 and out["error"] == "audit_collect_turn" and "auditor A" in out["message"], out
    assert {p.name: p.read_bytes() for p in (case.folder / "evidence").glob("auditor-*.json")} == before
    assert collect(case, copy, "A")[0] == 0


def test_a_copy_that_is_not_a_follow_up_cannot_replace_the_panel_once_the_note_has_moved_on(case):
    rewrite(case)
    copy, data = returning(case, [entry()], follow_up=False)
    audit_return(copy, data)
    kept = (case.folder / "evidence" / "auditor-A.json").read_bytes()
    code, out = collect(case, copy, "A")
    assert code == 1 and out["error"] == "audit_collect_not_audited", out
    assert "a new panel takes the present note copied to the .audited.md first" in out["message"]
    assert (case.folder / "evidence" / "auditor-A.json").read_bytes() == kept


def test_what_an_auditor_says_it_was_asked_is_replaced_by_the_engine(case):
    copy, data = returning(case, [entry(DEBT | {"asked": [1, 2, 99], "listed": ["otra cosa"]})])
    audit_return(copy, data)
    (q,) = json.loads((copy / "returned.json").read_text(encoding="utf-8"))["questions"]
    assert q["mandatory"]["asked"] == [1, 2] and q["mandatory"]["listed"][0].startswith("id 1:")


def test_a_kind_already_asked_is_not_asked_again(case):
    copy, data = returning(case, [entry(KIND)])
    audit_return(copy, data)
    code, out = collect(case, copy, "C")
    assert code == 1 and out["error"] == "audit_collect_follow_up", out


def test_a_question_none_of_whose_figures_is_in_force_is_without_object(case):
    """Removed by the analyst for reasons of its own, and not recorded again."""
    for ident in ("1", "2"):
        case.cli("printed-measure", INSUR_LEI, "remove", ident)
    case.build()
    assert case.deliver() == []


def test_a_group_with_a_figure_removed_and_the_rest_not_read_by_the_new_kind_is_without_object(case):
    pdf = make_pdf(case.root / "value.pdf", [page("Change in value in thousands of the year",
                                                  ("Change in value of the property", "14,322"))])
    for year in ("2024", "2025"):
        case.cli("printed-measure", INSUR_LEI, "--measure", "fair_value_change", "--fiscal-year", year,
                 "--value", "14322", "--scale", "thousands", "--effect", "raises", "--pdf", str(pdf),
                 "--page", "1", "--quote", "Change in value of the property 14,322", "--reason", "r")
    case.build()
    assert follow_up(case, "B", {"kind": "printed_measures", "id": 2})["asked"] == [3, 4]
    case.cli("printed-measure", INSUR_LEI, "remove", "3")
    not_supported(case)
    rekind(case, "--kind", "general")
    follow_up(case, "C", KIND)
    assert case.deliver(about=False, unknown=(UNKNOWN_KIND,)) == []


def test_a_round_that_ends_unknown_may_quote_what_was_removed(case):
    gone = backed("no_lo_se", None, evidence=[{"kind": "cita", "source": "printed-measure-2", "locator": "",
                                               "quote": "Total financial debt at the close 235,110"}])
    withdraw_group(case, [gone])
    questions = case.questions()
    questions[1]["withdrawn"] = DROPPED
    case.write_record(questions)
    for ident in ("1", "2"):
        case.cli("printed-measure", INSUR_LEI, "remove", ident)
    case.rewritten = True
    case.build(unknown=(DROPPED,))
    assert case.interrogate() == []


def test_a_hand_written_follow_up_that_does_not_say_what_it_asked_is_refused(case):
    """One mandatory question alone, without the engine's ``asked``: nothing else would refuse it."""
    copy, data = returning(case, [entry(DEBT)])
    (copy / "returned.json").write_bytes(data)
    code, out = collect(case, copy, "A")
    assert code == 1 and out["error"] == "audit_collect_follow_up", out
