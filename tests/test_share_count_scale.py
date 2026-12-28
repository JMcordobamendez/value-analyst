"""``valor share-count --scale``: a report that prints its shares in thousands or millions is typed as it
prints them, and the scale multiplies them. The engine never guesses the scale: it says which one would agree
with the accounts."""

import pytest
from pdf_support import Page, make_pdf
from test_share_count_cli import record, run
from test_share_count_cli import world as world  # the fixture of the command
from test_sharecount import GOOD, LEI

from valor import store as store_module
from valor.sharecount import share_counts_for
from valor.store import Company, Store

ISSUED = "Ordinary Shares issued"
HELD = "Treasury shares held"


def page(issued, held, total="210,215,055"):
    return Page(title="Share capital", years=(2026, 2025),
                note="Number of shares at the end of the year, in the unit the table states.",
                rows=((ISSUED, issued, "147,174"), (HELD, held, "1,566"),
                      ("Shares of every class", total, total)))


def quotes(issued, held):
    return [f"{ISSUED} {issued}", f"{HELD} {held}"]


THOUSANDS = page("141,332", "3,691")
MILLIONS = page("141.3", "3.7")
THREE_GROUPS = page("3,021,543", "3,691")  # the figures of a bank, in thousands


def scaled(env, tmp_path, shown, issued, held, typed, scale=None, **changes):
    pdf = make_pdf(tmp_path / "scaled.pdf", [shown])
    ordinary, treasury = typed
    argv = ["share-count", "ACM", "--pdf", str(pdf), "--page", "1", "--ordinary", ordinary, "--treasury",
            treasury, "--as-of", changes.get("as_of", GOOD["as_of"]), "--reason", "r"]
    for quote in quotes(issued, held):
        argv += ["--quote", quote]
    if scale is not None:
        argv += ["--scale", scale]
    return run(env, *argv)


@pytest.mark.parametrize(("shown", "issued", "held", "typed", "scale", "units"), [
    (THOUSANDS, "141,332", "3,691", ("141332", "3691"), "thousands", (141_332_000, 3_691_000)),
    (MILLIONS, "141.3", "3.7", ("141.3", "3.7"), "millions", (141_300_000, 3_700_000)),
], ids=["thousands", "millions_with_decimals"])
def test_the_figure_is_typed_as_printed_and_the_scale_multiplies_it(world, tmp_path, shown, issued, held,
                                                                    typed, scale, units):
    env, _ = world
    code, out = scaled(env, tmp_path, shown, issued, held, typed, scale)
    assert code == 0, out
    assert (out["ordinary"], out["treasury"]) == units and out["outstanding"] == units[0] - units[1]
    assert out["scale"] == scale and out["printed"] == {"ordinary": typed[0], "treasury": typed[1]}
    shares = run(env, "metrics", "ACM")[1]["market"]["shares"]
    assert shares["value"] == str(units[0] - units[1])


def test_without_a_scale_nothing_changes(world):
    env, pdf = world
    code, out = record(env, pdf)
    assert code == 0 and "scale" not in out and "printed" not in out and out["ordinary"] == 141_331_634


def test_units_said_out_loud_is_the_same_as_nothing(world):
    env, pdf = world
    g = GOOD
    code, out = run(env, "share-count", "ACM", "--pdf", str(pdf), "--page", "1", "--ordinary",
                    str(g["ordinary"]), "--treasury", str(g["treasury"]), "--as-of", g["as_of"], "--reason",
                    "r", "--quote", g["quotes"][0], "--quote", g["quotes"][1], "--scale", "units")
    assert code == 0 and "scale" not in out


@pytest.mark.parametrize("scale", ["billions", "miles"])
def test_the_scales_are_three(world, tmp_path, scale):
    env, _ = world
    out = scaled(env, tmp_path, THOUSANDS, "141,332", "3,691", ("141332", "3691"), scale)[1]
    assert out["error"] == "usage" and "units, thousands, millions" in out["message"]


@pytest.mark.parametrize(("typed", "scale"), [
    (("141.3", "3.7"), None),  # no scale: a whole number of shares
    (("141.0", "3.0"), None),  # nor with nothing after the point
    (("141,332", "3691"), "thousands"),  # the separators are the quotation's business
    (("141.3332001", "3.7"), "millions"),  # not a whole number of shares
    (("-141", "3"), "millions"),
])
def test_what_is_not_a_number_of_shares_is_refused(world, tmp_path, typed, scale):
    env, _ = world
    assert scaled(env, tmp_path, MILLIONS, "141.3", "3.7", typed, scale)[1]["error"] == "usage"


def test_a_figure_the_quotation_does_not_print_is_refused_under_a_scale(world, tmp_path):
    env, _ = world
    out = scaled(env, tmp_path, MILLIONS, "141.3", "3.7", ("141.4", "3.7"), "millions")[1]
    assert out["error"] == "share_count_number_not_quoted"


def test_the_figure_typed_in_units_is_told_how_the_page_prints_it(world, tmp_path):
    env, _ = world  # what a session did with ING: the whole count, on a page in thousands
    out = scaled(env, tmp_path, THREE_GROUPS, "3,021,543", "3,691", ("3021543000", "3691000"))[1]
    assert out["error"] == "share_count_number_not_quoted"
    assert "3021543" in out["message"] and "--scale thousands" in out["message"]


@pytest.mark.parametrize(("shown", "issued", "held", "typed", "given", "right"), [
    (THOUSANDS, "141,332", "3,691", ("141332", "3691"), None, "thousands"),
    (MILLIONS, "141.3", "3.7", ("141", "4"), None, None),  # 141 is not printed whole
    (THOUSANDS, "141,332", "3,691", ("141332", "3691"), "millions", "thousands"),
], ids=["no_scale", "cut_figure", "a_scale_too_big"])
def test_the_engine_never_guesses_the_scale_and_says_which_would_agree(world, tmp_path, shown, issued, held,
                                                                       typed, given, right):
    env, _ = world
    code, out = scaled(env, tmp_path, shown, issued, held, typed, given)
    assert code != 0
    if right is None:
        assert out["error"] == "share_count_number_not_quoted"
    else:
        assert out["error"] == "share_count_cross_check" and f"--scale {right}" in out["message"]
    assert run(env, "metrics", "ACM")[1]["market"]["shares"]["reason"] == "cover_share_count_not_available"


def test_a_count_no_scale_would_save_is_told_nothing_of_scales(world, tmp_path):
    env, _ = world
    out = scaled(env, tmp_path, page("204,372", "3,691"), "204,372", "3,691", ("204372", "3691"),
                 "thousands")[1]
    assert out["error"] == "share_count_cross_check" and "--scale" not in out["message"]


def with_cover(env, shares, as_of=GOOD["as_of"], linked=False):
    """The count of the cover of a filing: on the company, or on the 20-F it is crossed with."""
    store = Store(f"{env['VALOR_DATA_DIR']}/valor.sqlite")
    company = store.company(LEI)
    cover = {"status": "ok", "shares": str(shares), "as_of": as_of}
    detail = dict(company.detail)
    if linked:
        store.upsert_company(Company(company_id="sec:0000000001", name="Acme 20-F", currency="EUR",
                                     detail={"source": "sec_xbrl", "cover_count": cover}))
        detail["sources"] = {"primary": "esef_xbrl", "cross_check": {"company_id": "sec:0000000001"}}
    else:
        detail["cover_count"] = cover
    store.upsert_company(Company(company_id=LEI, name=company.name, ticker=company.ticker,
                                 currency=company.currency, detail=detail))
    store.close()


# 141,332 - 3,691 thousands: each figure is rounded to half a thousand, so the two to one thousand
@pytest.mark.parametrize("linked", [False, True], ids=["own", "of_the_20f"])
@pytest.mark.parametrize(("cover", "ok"), [(137_641_000, True), (137_642_000, True), (137_640_000, True),
                                           (137_642_001, False), (137_639_999, False)])
def test_the_cover_count_of_the_same_date_agrees_within_the_rounding(world, tmp_path, linked, cover, ok):
    env, _ = world
    with_cover(env, cover, linked=linked)
    code, out = scaled(env, tmp_path, THOUSANDS, "141,332", "3,691", ("141332", "3691"), "thousands")
    assert (code == 0) is ok, out
    if not ok:
        assert out["error"] == "share_count_cover_mismatch" and str(cover) in out["message"]


def test_with_no_treasury_shares_only_one_figure_is_rounded(world, tmp_path):
    env, _ = world
    with_cover(env, 141_332_501)  # half a thousand and one more
    none_held = Page(title="Share capital", years=(2026, 2025), note="The shares, in thousands.",
                     rows=((ISSUED, "141,332", "147,174"),
                           ("The company holds 0 treasury shares of its own", None, None),
                           ("Shares of every class", "210,215,055", "210,215,055")))
    pdf = make_pdf(tmp_path / "none.pdf", [none_held])
    out = run(env, "share-count", "ACM", "--pdf", str(pdf), "--page", "1", "--ordinary", "141332",
              "--treasury", "0", "--scale", "thousands", "--as-of", GOOD["as_of"], "--reason", "r", "--quote",
              f"{ISSUED} 141,332", "--quote", "The company holds 0 treasury shares of its own")[1]
    assert out["error"] == "share_count_cover_mismatch", out


def test_a_cover_count_of_another_date_is_another_count(world, tmp_path):
    env, _ = world
    with_cover(env, 130_000_000, as_of="2026-10-31")
    assert scaled(env, tmp_path, THOUSANDS, "141,332", "3,691", ("141332", "3691"), "thousands")[0] == 0


def test_without_a_scale_the_cover_is_not_asked(world):
    env, pdf = world
    with_cover(env, 1)
    assert record(env, pdf)[0] == 0


def test_a_count_recorded_before_the_scale_survives_the_migration_in_units(tmp_path, monkeypatch):
    path = tmp_path / "v13.sqlite"
    before = store_module.MIGRATIONS.index(store_module.SCHEMA_SHARE_SCALE)
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:before])
    old = Store(path)
    old.upsert_company(Company(company_id=LEI, name="Acme N.V."))
    with old.transaction() as db:
        db.execute("INSERT INTO share_count (company_id, ordinary, treasury, as_of, pdf_sha256, pdf_path, "
                   "pdf_page, quotes, reason, reference, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (LEI, 100, 1, "2026-08-31", "a" * 64, "/x.pdf", 1, "[]", "r", "{}", "2026-09-01T00:00:00"))
    old.close()
    monkeypatch.undo()
    new = Store(path)
    [count] = share_counts_for(new, LEI)
    assert (count.ordinary, count.treasury, count.scale) == (100, 1, None) and "scale" not in count.as_entry()
    new.close()
