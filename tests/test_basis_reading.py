"""``valor basis-reading``: the skill's reading of ASC 606 in a stored filing, checked against its text,
listed in the run and said in the tables (Plan 4)."""

import hashlib
import json

import pytest
from run_support import APPLE, build_world, report_tables
from test_compare_golden import run_cli

from valor.cli import main
from valor.report import ASC606_NOTE, ASC606_WITH_READING
from valor.store import Document, Store

ADOPTION = "0000320193-19-000119"
POLICY = """Item 8. Financial Statements and Supplementary Data
Note 1 - Summary of Significant Accounting Policies
Revenue Recognition
The Company adopted the new revenue standard at the beginning of its first quarter of 2019
using the modified retrospective transition method, and the prior periods were not restated.
Under the full retrospective method the comparative periods would have been restated in full.
For the Topic 606 revenue standard, the full retrospective method restates all comparative periods presented.
The Company did not elect the modified retrospective transition method for the new revenue standard.
The lease standard was adopted using the modified retrospective approach with a cumulative adjustment.
There was no material weakness in the internal control over the revenue standard process.
The adoption of the new revenue standard did not have a material effect on net sales.
Note 2 - Revenue
Net sales disaggregated by significant products and services were as follows.
"""
QUOTE = ("adopted the new revenue standard at the beginning of its first quarter of 2019 using the modified "
         "retrospective transition method, and the prior periods were not restated")


def env(root):
    return {"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1", "VALOR_SEC_USER_AGENT": "Test t@example.com"}


@pytest.fixture
def world(tmp_path):
    """Apple from the frozen cache, with its FY2019 10-K stored as text (the golden cache keeps only
    the figures of the filings, so the policy note is written here)."""
    root = tmp_path / "world"
    build_world(root)
    text = root / "documents" / "policy.txt"
    text.write_text(POLICY, encoding="utf-8")
    store = Store(root / "valor.sqlite")
    store.upsert_document(Document(
        url="https://www.sec.gov/Archives/edgar/data/320193/000032019319000119/a10-k2019.htm",
        company_id=APPLE, kind="sec_filing", raw_path=str(text), text_path=str(text),
        sha256=hashlib.sha256(text.read_bytes()).hexdigest(), fetched_on="2026-10-21",
        accession=ADOPTION, filed="2019-10-31"))
    store.close()
    return root


def record(root, capsys, *extra, method="modified_retrospective", quote=QUOTE, section="Note 1"):
    capsys.readouterr()
    code = main(["basis-reading", "AAPL", "asc606", "--first-year", "2019", "--method", method,
                 "--document", ADOPTION, "--section", section, "--quote", quote,
                 "--reason", "Read in the policy note of the adoption year", *extra], env=env(root))
    return code, json.loads(capsys.readouterr().out)


def test_a_reading_whose_quotation_is_in_the_filing_is_recorded_and_listed(world, capsys):
    code, out = record(world, capsys)
    assert code == 0 and out["id"] == 1 and out["method"] == "modified_retrospective"
    assert "basis-reading remove 1" in out["next"]
    gaps = run_cli(world, "gaps", "AAPL")
    assert [(r["id"], r["event"], r["removed_at"]) for r in gaps["basis_readings"]] == [(1, "asc606", None)]


def test_the_run_lists_the_reading_and_the_tables_say_what_was_read(world, capsys):
    record(world, capsys)
    path = world / "notes" / "r.json"
    report_tables(world, "--run", str(path))
    run = json.loads(path.read_text(encoding="utf-8"))
    (reading,) = run["judgements"]["basis_readings"]
    assert (reading["document"], reading["first_fiscal_year"], reading["quote"]) == (ADOPTION, 2019, QUOTE)
    line = ("ASC 606 (ingresos de contratos con clientes) adoptada en FY2019 por el método retrospectivo "
            f"modificado ({ADOPTION}, Note 1): los años anteriores no se reexpresaron")
    tables = run["tables"]
    assert line in tables["accounts_is"]
    assert any(line in block for name, block in tables.items() if name.startswith("metrics_growth"))
    assert ASC606_WITH_READING in tables["accounts_is"]  # the warning stays beside it
    assert "ASC 606" not in run["tables"]["summary_figures"]  # its five years (2021-2025) do not cross 2019


def test_a_modified_adoption_marks_the_average_whose_opening_balance_is_on_the_old_basis(world, capsys):
    before = run_cli(world, "metrics", "AAPL")["series"]["returns"]["roe"]["2019"]
    record(world, capsys)
    after = run_cli(world, "metrics", "AAPL")["series"]["returns"]["roe"]["2019"]
    assert "M" not in before["mark"] and after["mark"].endswith("M") and after["value"] == before["value"]
    assert "basis_break:asc606@2019" in after["notes"]
    later = run_cli(world, "metrics", "AAPL")["series"]["returns"]["roe"]["2020"]
    assert "M" not in later["mark"]  # 2019 and 2020 are both on the new basis


def test_a_full_adoption_adds_no_event_and_says_the_comparatives_were_restated(world, capsys):
    record(world, capsys, method="full_retrospective",
           quote="For the Topic 606 revenue standard, the full retrospective method restates all comparative "
                 "periods presented")
    roe = run_cli(world, "metrics", "AAPL")["series"]["returns"]["roe"]["2019"]
    assert "M" not in roe["mark"]
    path = world / "notes" / "f.json"
    report_tables(world, "--run", str(path))
    table = json.loads(path.read_text(encoding="utf-8"))["tables"]["accounts_is"]
    assert "por el método retrospectivo completo" in table and ASC606_WITH_READING in table


@pytest.mark.parametrize("quote, section, code", [
    (QUOTE.replace("were not restated", "were restated"), "Note 1",
     "citation_quote_not_found"),
    (QUOTE, "Note 2", "citation_quote_elsewhere"),
])
def test_a_quotation_that_is_not_where_the_reading_says_is_refused_and_nothing_is_stored(
        world, capsys, quote, section, code):
    status, out = record(world, capsys, quote=quote, section=section)
    assert status == 1 and out["error"] == code
    assert run_cli(world, "gaps", "AAPL")["basis_readings"] == []


def test_a_reading_needs_a_stored_filing_a_known_method_and_a_possible_year(world, capsys):
    capsys.readouterr()
    base = ["basis-reading", "AAPL", "asc606", "--section", "Note 1", "--quote", QUOTE, "--reason", "r"]
    modified = ["--method", "modified_retrospective"]
    cases = [(["--first-year", "2019", *modified, "--document", "0000000000-00-000000"],
              "reading_unknown_document"),
             (["--first-year", "2019", "--method", "guessed", "--document", ADOPTION], "usage"),
             (["--first-year", "2021", *modified, "--document", ADOPTION], "usage"),
             (["--method", "modified_retrospective", "--document", ADOPTION], "usage")]
    for extra, code in cases:
        assert main([*base, *extra], env=env(world)) == 1
        assert json.loads(capsys.readouterr().out)["error"] == code, extra
    assert main(["basis-reading", "AAPL", "ifrs16", "--first-year", "2019", "--method", "not_material",
                 "--document", ADOPTION, "--section", "Note 1", "--quote", QUOTE, "--reason", "r"],
                env=env(world)) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "usage"


def test_one_reading_in_force_per_event_and_a_removed_one_frees_it(world, capsys):
    record(world, capsys)
    code, out = record(world, capsys)
    assert code == 1 and out["error"] == "reading_exists"
    capsys.readouterr()
    assert main(["basis-reading", "remove", "1"], env=env(world)) == 0
    assert json.loads(capsys.readouterr().out)["removed_at"]
    assert main(["basis-reading", "remove", "1"], env=env(world)) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "reading_not_found"
    code, out = record(world, capsys)
    assert code == 0 and out["id"] == 2
    path = world / "notes" / "two.json"
    report_tables(world, "--run", str(path))
    listed = json.loads(path.read_text(encoding="utf-8"))["judgements"]["basis_readings"]
    assert [r["id"] for r in listed] == [2]


def test_the_quotation_names_the_method_it_backs(world, capsys):
    """A quotation that is in the filing but says another method does not back the reading (the fixture's
    note says all three, which a real one would not: what the passage means in context is the
    interrogation's to attack)."""
    code, out = record(world, capsys, method="not_material")  # QUOTE says «modified retrospective»
    assert code == 1 and out["error"] == "reading_quote_method"
    assert run_cli(world, "gaps", "AAPL")["basis_readings"] == []


def test_a_reading_of_no_material_effect_keeps_the_generic_warning_beside_it(world, capsys):
    quote = "The adoption of the new revenue standard did not have a material effect on net sales"
    code, _ = record(world, capsys, method="not_material", quote=quote)
    assert code == 0
    path = world / "notes" / "n.json"
    report_tables(world, "--run", str(path))
    table = json.loads(path.read_text(encoding="utf-8"))["tables"]["accounts_is"]
    assert "su efecto no fue material" in table and ASC606_WITH_READING in table


def test_a_quotation_must_name_the_standard_it_is_about(world, capsys):
    lease = ("The lease standard was adopted using the modified retrospective approach with a cumulative "
             "adjustment")
    code, out = record(world, capsys, quote=lease)
    assert code == 1 and out["error"] == "reading_quote_standard"
    bare = "using the modified retrospective transition method, and the prior periods were not restated"
    code, out = record(world, capsys, quote=bare)
    assert code == 1 and out["error"] == "reading_quote_standard"
    assert run_cli(world, "gaps", "AAPL")["basis_readings"] == []


def test_a_negation_before_the_method_refuses_the_reading(world, capsys):
    code, out = record(world, capsys, quote="The Company did not elect the modified retrospective transition "
                                            "method for the new revenue standard")
    assert code == 1 and out["error"] == "reading_quote_method"
    assert run_cli(world, "gaps", "AAPL")["basis_readings"] == []


@pytest.mark.parametrize("method, text, expected", [
    ("not_material", "did not have a material effect on net sales", True),
    ("not_material", "the effect was not a material one on net sales", False),
    ("not_material", "not a material effect on revenue", True),
    ("not_material", "was not materially affected by the standard", True),
    ("not_material", "the impact is immaterial", True),
    ("not_material", "no material weakness was found in the revenue process", False),
    ("modified_retrospective", "using the full retrospective method", False),
    ("full_retrospective", "using the modified retrospective method", False),
    ("modified_retrospective", "using the retrospective method", False),
    ("modified_retrospective", "using the modified   retrospective method", True),
    ("full_retrospective", "we did not use the full retrospective method", False),
    ("full_retrospective", "if we had used the full retrospective method", False),
    ("modified_retrospective", "it was not adopted early; we used the modified retrospective method", True),
])
def test_the_words_of_the_quotation_must_say_the_method_and_not_deny_it(method, text, expected):
    from valor.readings import names_method
    assert names_method(text, method) is expected


def test_the_cited_filing_must_be_of_the_adoption_year_or_the_next(world, capsys):
    for year in (2017, 2018):  # filed 2019-10-31: too late for an adoption in 2017, in time for 2018
        capsys.readouterr()
        code = main(["basis-reading", "AAPL", "asc606", "--first-year", str(year), "--method",
                     "modified_retrospective", "--document", ADOPTION, "--section", "Note 1",
                     "--quote", QUOTE, "--reason", "r"], env=env(world))
        out = json.loads(capsys.readouterr().out)
        assert (code, out.get("error")) == ((1, "reading_filing_year") if year == 2017 else (0, None))


def test_a_filing_of_the_year_before_the_adoption_does_not_back_it(world, capsys):
    early = world / "documents" / "early.txt"
    early.write_text(POLICY, encoding="utf-8")
    store = Store(world / "valor.sqlite")
    store.upsert_document(Document(
        url="https://www.sec.gov/Archives/edgar/data/320193/000032019318000145/a10-k2018.htm",
        company_id=APPLE, kind="sec_filing", raw_path=str(early), text_path=str(early),
        sha256=hashlib.sha256(early.read_bytes()).hexdigest(), fetched_on="2026-10-21",
        accession="0000320193-18-000145", filed="2018-11-05"))
    store.upsert_document(Document(
        url="https://www.sec.gov/Archives/edgar/data/320193/000032019317000070/a10-k2017.htm",
        company_id=APPLE, kind="sec_filing", raw_path=str(early), text_path=str(early),
        sha256=hashlib.sha256(early.read_bytes()).hexdigest(), fetched_on="2026-10-21",
        accession="0000320193-17-000070", filed="2017-11-03"))
    store.close()

    def attempt(year, accession):
        capsys.readouterr()
        code = main(["basis-reading", "AAPL", "asc606", "--first-year", str(year), "--method",
                     "modified_retrospective", "--document", accession, "--section", "Note 1",
                     "--quote", QUOTE, "--reason", "r"], env=env(world))
        return code, json.loads(capsys.readouterr().out).get("error")

    assert attempt(2019, "0000320193-18-000145") == (1, "reading_filing_year")  # a year too early
    assert attempt(2018, "0000320193-17-000070") == (1, "reading_filing_year")  # filed before the year
    assert attempt(2017, "0000320193-18-000145") == (0, None)  # the lowest year an adoption can fall in


def test_a_reading_needs_a_section_and_a_reason_that_say_something(world, capsys):
    for flag in ("--section", "--reason"):
        capsys.readouterr()
        args = ["basis-reading", "AAPL", "asc606", "--first-year", "2019", "--method",
                "modified_retrospective", "--document", ADOPTION, "--section", "Note 1",
                "--quote", QUOTE, "--reason", "why"]
        args[args.index(flag) + 1] = "  "
        assert main(args, env=env(world)) == 1
        assert json.loads(capsys.readouterr().out)["error"] == "usage"


def test_a_web_page_is_not_a_filing_to_read_a_policy_in(world, tmp_path):
    from valor.citations import Source
    from valor.readings import ReadingError, add_reading
    page = tmp_path / "page.txt"
    page.write_text(POLICY, encoding="utf-8")
    web = Source("web-000000000001", "web", str(page), hashlib.sha256(page.read_bytes()).hexdigest())
    store = Store(world / "valor.sqlite")
    with pytest.raises(ReadingError) as caught:
        add_reading(store, {web.id: web}, company_id=APPLE, event="asc606", first_fiscal_year=2019,
                    method="modified_retrospective", document=web.id, section="Note 1", quote=QUOTE,
                    reason="r", filed="2019-10-31")
    assert caught.value.code == "reading_unknown_document"
    store.close()


def test_the_stored_quotation_has_its_spaces_normalised_and_a_removed_reading_is_listed(world, capsys):
    spaced = QUOTE.replace(" using ", "\n   using  ")
    code, out = record(world, capsys, quote=spaced)
    assert code == 0 and out["quote"] == QUOTE
    capsys.readouterr()
    assert main(["basis-reading", "remove", "1"], env=env(world)) == 0
    capsys.readouterr()
    rows = run_cli(world, "gaps", "AAPL")["basis_readings"]
    assert [(r["id"], r["removed_at"] is not None) for r in rows] == [(1, True)]


def test_the_events_of_a_reading_are_not_added_twice():
    from dataclasses import replace

    from valor.readings import BasisReading, with_readings
    reading = BasisReading(1, "c", "asc606", 2019, "modified_retrospective", "d", "s", "q", "r", "2026-01-01")
    company = _company()
    tagged = replace(company, detail={"basis_events": [{"id": "asc606", "first_fiscal_year": 2018}]})
    once = with_readings(tagged, [reading])
    assert [e["id"] for e in once.detail["basis_events"]] == ["asc606"]  # the tags' own event wins
    both = with_readings(company, [reading])
    assert [e["id"] for e in both.detail["basis_events"]] == ["asc842", "asc606"]


def _company():
    import tempfile
    from pathlib import Path

    root = Path(tempfile.mkdtemp())
    build_world(root)
    store = Store(root / "valor.sqlite")
    try:
        return store.company("AAPL")
    finally:
        store.close()


def test_the_reading_year_is_the_one_the_warning_waits_for():
    from valor.report import asc606_extra
    reading = {"first_fiscal_year": 2019, "method": "modified_retrospective", "document": "d", "section": "s"}
    assert len(asc606_extra([2018, 2019], reading)) == 2  # the generic warning and what was read
    assert asc606_extra([2018, 2019], reading)[0] == ASC606_WITH_READING != ASC606_NOTE
    assert asc606_extra([2019, 2020], reading) == []  # starts on the new basis
