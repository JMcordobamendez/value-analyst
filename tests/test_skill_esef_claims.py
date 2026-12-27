# ruff: noqa: F811
"""What the skill tells Claude about an ESEF company is true of the command line (Plan 5, Task 19): each
claim is run on the invented ESEF world, and the sentence that makes it is pinned in the skill."""

from pathlib import Path

from esef_support import ISIN, LEI, SEC_CIK
from test_esef_cli import URL_FILINGS, env, refuse, run, seed_20f, seed_cache  # noqa: F401  (the fixtures)

SKILL = " ".join((Path(__file__).parent.parent / "plugin" / "skills" / "value-analyst" / "SKILL.md")
                 .read_text(encoding="utf-8").split())


def identity(capsys, env, tmp_path, ref):
    code, out = run(capsys, env, "report-tables", ref, "--run", str(tmp_path / "run.json"))
    assert code == 0
    return out["tables"]["identity"]


def test_after_sec_the_ticker_is_ambiguous_and_the_lei_is_the_name_to_use(capsys, env, tmp_path):
    seed_20f(tmp_path)
    assert run(capsys, env, "fetch", LEI, "--ticker", "EJM", "--sec", "EJM")[0] == 0
    code, err = run(capsys, env, "accounts", "EJM", "--years", "3")
    assert code == 2 and err["error"] == "ambiguous"
    assert {c["company_id"] for c in err["candidates"]} == {f"lei:{LEI}", f"sec:{SEC_CIK:010d}"}
    assert run(capsys, env, "accounts", LEI, "--years", "3")[0] == 0
    assert run(capsys, env, "gaps", f"sec:{SEC_CIK:010d}")[0] == 0  # the reading commands take sec:<CIK>
    code, err = run(capsys, env, "fetch", f"sec:{SEC_CIK:010d}")  # fetch does not
    assert code == 1 and err["error"] == "not_found"
    assert ("After a fetch with `--sec`, the ticker belongs to two stored companies, the ESEF one and its "
            "20-F, when the `--ticker` given to the ESEF company is the SEC ticker: every command after "
            "the fetch") in SKILL
    assert "answers `ambiguous` (exit code 2) when it is given that ticker." in SKILL
    assert "Do not ask Josemi, the answer is known: give the LEI of the ESEF company" in SKILL
    assert "give the LEI of the ESEF company, which carries both sources" in SKILL
    assert ("`sec:<CIK>` is no reference for fetch: only the commands that read what is stored take it"
            in SKILL)


def test_primary_without_sec_is_usage_and_the_skill_says_so(capsys, env):
    code, err = run(capsys, env, "fetch", LEI, "--primary", "sec")
    assert code == 1 and err["error"] == "usage"
    assert "`--primary sec`, which goes only with `--sec`, else the error `usage`" in SKILL


def test_a_refusal_stops_the_run_and_the_skill_says_not_to_ask_again(capsys, env, refuse):  # noqa: F811
    refuse.append("api.gleif.org")
    code, err = run(capsys, env, "find", LEI)
    assert code == 1 and err["error"] == "fetch" and "HTTP 429" in err["message"]
    assert ("A source that refuses the request (HTTP 403 or 429: filings.xbrl.org, GLEIF or the SEC) stops "
            "the run (the generic fetch error of the engine): do not ask again") in SKILL


def test_only_the_cik_crosses_to_the_esef_company_and_a_missing_identifier_is_a_dash(capsys, env, tmp_path):
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--ticker", "EJM")
    alone = identity(capsys, env, tmp_path, LEI)
    assert "| ISIN | — |" in alone and "| CIK | — |" in alone
    run(capsys, env, "fetch", LEI, "--sec", "EJM")
    linked = identity(capsys, env, tmp_path, LEI)
    assert f"| CIK | {SEC_CIK:010d} |" in linked and "| ISIN | — |" in linked and f"| LEI | {LEI} |" in linked
    assert "| Fuente principal | ESEF/UKSEF (filings.xbrl.org) |" in linked
    assert "por qué" not in linked and "default" not in linked  # the table never says why
    assert "shows a bare «—» for an identifier the company lacks" in SKILL
    assert ("a linked ESEF company shows the CIK of its 20-F (only the CIK crosses, never an LEI or an ISIN)"
            in SKILL)
    assert "not why that source is the main one" in SKILL


def test_the_reason_a_candidate_has_no_report_is_the_engine_s_own_string(capsys, env, tmp_path):
    other = "529900OTRAENTIDAD094"
    seed_cache(tmp_path / "data" / "cache", URL_FILINGS.format(lei=other), b'{"data": []}', "2026-10-31")
    code, out = run(capsys, env, "find", other)
    reason = out["candidates"][0]["reason"]
    assert reason == "source_unavailable:not_indexed"
    assert f"`candidates[].reason` is `{reason}` (the error code of fetching it is `not_indexed`)" in SKILL
    code, err = run(capsys, env, "fetch", other)
    assert err["error"] == "not_indexed"


def test_an_isin_with_a_bad_check_digit_is_unsupported_and_the_message_says_why(capsys, env):
    bad = ISIN[:-1] + str((int(ISIN[-1]) + 1) % 10)
    for argv in (("find", bad), ("fetch", bad)):
        code, err = run(capsys, env, *argv)
        assert code == 1 and err["error"] == "unsupported_query"
        assert "not a valid ISIN" in err["message"] and "check digit" in err["message"]
    assert "An ISIN that does not pass its check digit is not looked up (`unsupported_query`)" in SKILL


def test_a_register_that_was_not_asked_is_to_be_said_whatever_else_was_found(capsys, env, tmp_path):
    seed_20f(tmp_path)
    code, out = run(capsys, env, "find", "EJM")
    assert code == 0 and out["total"] == 1 and out["esef_search"].startswith("source_unavailable:")
    assert ("if the answer has `esef_search` or `gleif`, tell Josemi that register was not asked, whatever "
            "else it found") in SKILL


def test_fx_is_asked_for_every_currency_not_for_a_literal_one():
    assert "`valor fx <CCY>...`" in SKILL and "valor fx USD" not in SKILL


def test_a_ticker_other_than_the_sec_one_names_the_20f_alone_and_the_texts_say_so(capsys, env, tmp_path):
    root = Path(__file__).parent.parent
    seed_20f(tmp_path)
    assert run(capsys, env, "fetch", LEI, "--ticker", "EJMX", "--sec", "EJM")[0] == 0
    code, out = run(capsys, env, "accounts", "EJM", "--years", "3")  # no warning: the 20-F company alone
    assert code == 0 and out["company_id"] == f"sec:{SEC_CIK:010d}"
    assert run(capsys, env, "accounts", LEI, "--years", "3")[1]["company_id"] == f"lei:{LEI}"
    assert ("the SEC ticker names the 20-F company alone and answers without a warning" in SKILL)
    for name in ("docs/engine.md", "docs/decisions/0010-esef-ifrs.md"):
        text = " ".join((root / name).read_text(encoding="utf-8").split())
        assert "the SEC ticker names the 20-F company alone" in text, name
        assert "`--ticker` of an ESEF company is the SEC ticker" in text or \
            "`--ticker` of the ESEF company is the SEC ticker" in text, name


def test_the_skill_sends_the_gaps_of_a_sec_primary_to_the_20f(capsys, env, tmp_path):
    seed_20f(tmp_path)
    run(capsys, env, "fetch", LEI, "--sec", "EJM", "--primary", "sec")
    assert run(capsys, env, "gaps", LEI)[1]["primary_gaps"] == f"sec:{SEC_CIK:010d}"
    assert ("If the primary source in `cross_check.primary` is the SEC one, the analysis reads the 20-F: "
            "`primary_gaps` of that answer names its company (`sec:<CIK>`), and the gaps and the "
            "overrides are resolved there") in SKILL
    assert "`--sec` fetches the 20-F again and keeps the primary source unless `--primary` is given" in SKILL


def test_the_engine_guide_does_not_claim_ifrs_candidates_for_all_four_empty_lines():
    readme = " ".join((Path(__file__).parent.parent / "docs/engine.md").read_text(encoding="utf-8").split())
    assert "plan 5 gave them IFRS ones" not in readme
    assert "`other_finance_costs` has none in either standard" in readme
    assert "`client_funds_obligations` is an extension in both" in readme
