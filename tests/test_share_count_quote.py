"""``valor share-count`` seeks its quotations in the text ``printed-measure`` seeks them in (the text the
document stores, ``fix/one-text``), and the treasury shares may have their own scale."""

import pytest
from pdf_support import make_pdf, unicode_font
from reportlab.pdfgen import canvas
from test_share_count_cli import run
from test_share_count_cli import world as world  # the fixture of the command
from test_share_count_scale import HELD, ISSUED, THOUSANDS, page, with_cover
from test_sharecount import GOOD

ORDINARY = ["The ordinary shares issued and fully paid", "at the end of the year were 141,331,634"]
TREASURY = ["of which the company held in treasury", "at that date a total of 3,691,345 shares."]
OTHER = ["Loans and advances to customers 640,000", "Deposits from customers 650,000",
         "Debt securities in issue 120,000", "Total equity 50,000"]


@pytest.fixture(scope="module")
def columns(tmp_path_factory):
    """Two columns drawn one after the other, their lines at the same heights."""
    path = tmp_path_factory.mktemp("two") / "columns.pdf"
    drawn = canvas.Canvas(str(path))
    font = unicode_font()
    for x, lines in ((40, ORDINARY + TREASURY), (330, OTHER)):
        drawn.setFont(font, 8)
        for n, line in enumerate(lines):
            drawn.drawString(x, 780 - 14 * n, line)
    drawn.showPage()
    drawn.save()
    return path


def count(env, pdf, quotes, ordinary, treasury, *more):
    argv = ["share-count", "ACM", "--pdf", str(pdf), "--page", "1", "--ordinary", ordinary, "--treasury",
            treasury, "--as-of", GOOD["as_of"], "--reason", "r", *more]
    for quote in quotes:
        argv += ["--quote", quote]
    return run(env, *argv)


def test_a_quotation_that_wraps_in_one_column_is_on_the_page(world, columns):
    env, _ = world
    code, out = count(env, columns, [" ".join(ORDINARY), " ".join(TREASURY)], "141331634", "3691345")
    assert code == 0, out
    assert out["outstanding"] == 137_640_289


def test_a_figure_of_a_wrapped_quotation_still_has_to_be_in_it(world, columns):
    env, _ = world
    out = count(env, columns, [" ".join(ORDINARY), " ".join(TREASURY)], "141331000", "3691345")[1]
    assert out["error"] == "share_count_number_not_quoted"


def test_a_wrapped_quotation_that_cuts_a_figure_reads_nothing_of_it(world, columns):
    env, _ = world
    cut = "of which the company held in treasury at that date a total of 3"
    out = count(env, columns, [" ".join(ORDINARY), cut], "141331634", "3")[1]
    assert out["error"] == "share_count_quote_not_on_page"


def test_what_only_the_rows_read_side_by_side_join_is_not_a_quotation(world, columns):
    env, _ = world
    across = f"{ORDINARY[0]} {OTHER[0]}"
    out = count(env, columns, [across, " ".join(TREASURY)], "141331634", "3691345")[1]
    assert out["error"] == "share_count_quote_not_on_page"


# 141.3 millions of shares, 3,691,345 in units
MIXED = page("141.3", "3,691,345")
MIXED_QUOTES = [f"{ISSUED} 141.3", f"{HELD} 3,691,345"]


def test_the_treasury_shares_may_have_their_own_scale(world, tmp_path):
    env, _ = world
    pdf = make_pdf(tmp_path / "mixed.pdf", [MIXED])
    code, out = count(env, pdf, MIXED_QUOTES, "141.3", "3691345", "--scale", "millions", "--treasury-scale",
                      "units")
    assert code == 0, out
    assert (out["ordinary"], out["treasury"]) == (141_300_000, 3_691_345)
    assert (out["scale"], out["treasury_scale"]) == ("millions", "units")
    assert out["printed"] == {"ordinary": "141.3", "treasury": "3691345"}


def test_only_the_treasury_shares_scaled(world, tmp_path):
    env, _ = world
    pdf = make_pdf(tmp_path / "held.pdf", [page("141,331,634", "3,691")])
    quotes = [f"{ISSUED} 141,331,634", f"{HELD} 3,691"]
    code, out = count(env, pdf, quotes, "141331634", "3691", "--treasury-scale", "thousands")
    assert code == 0, out
    assert out["treasury"] == 3_691_000 and (out["scale"], out["treasury_scale"]) == ("units", "thousands")


def test_without_it_the_treasury_shares_take_the_scale(world, tmp_path):
    env, _ = world
    pdf = make_pdf(tmp_path / "both.pdf", [THOUSANDS])
    quotes = [f"{ISSUED} 141,332", f"{HELD} 3,691"]
    out = count(env, pdf, quotes, "141332", "3691", "--scale", "thousands")[1]
    assert out["treasury"] == 3_691_000 and "treasury_scale" not in out


@pytest.mark.parametrize(("cover", "ok"), [(137_608_655, True), (137_658_655, True), (137_658_656, False),
                                           (137_558_654, False)])
def test_against_the_cover_each_figure_is_rounded_in_its_own_scale(world, tmp_path, cover, ok):
    env, _ = world  # 141.3 millions is 50,000 either way; 3,691,345 shares are exact
    with_cover(env, cover)
    pdf = make_pdf(tmp_path / "mixed.pdf", [MIXED])
    code, out = count(env, pdf, MIXED_QUOTES, "141.3", "3691345", "--scale", "millions", "--treasury-scale",
                      "units")
    assert (code == 0) is ok, out


def test_the_refusal_names_the_scale_of_the_figure(world, tmp_path):
    env, _ = world
    pdf = make_pdf(tmp_path / "mixed.pdf", [MIXED])
    out = count(env, pdf, MIXED_QUOTES, "141300000", "3691345", "--treasury-scale", "units")[1]
    assert out["error"] == "share_count_number_not_quoted"
    pdf = make_pdf(tmp_path / "both.pdf", [THOUSANDS])
    out = count(env, pdf, [f"{ISSUED} 141,332", f"{HELD} 3,691"], "141332", "3691000", "--scale",
                "thousands", "--treasury-scale", "units")[1]
    assert "--treasury-scale thousands" in out["message"]


def test_the_accounts_say_which_two_scales_would_agree(world, tmp_path):
    env, _ = world
    pdf = make_pdf(tmp_path / "shares.pdf", [page("141,332", "3,691,345")])  # thousands, and units
    quotes = [f"{ISSUED} 141,332", f"{HELD} 3,691,345"]
    out = count(env, pdf, quotes, "141332", "3691345", "--scale", "millions", "--treasury-scale", "units")[1]
    assert out["error"] == "share_count_cross_check", out
    assert "--scale thousands --treasury-scale units" in out["message"]


def test_a_treasury_scale_forgotten_is_said(world, tmp_path):
    env, _ = world
    pdf = make_pdf(tmp_path / "mixed.pdf", [MIXED])
    out = count(env, pdf, MIXED_QUOTES, "141.3", "3691345", "--scale", "millions")[1]
    assert out["error"] == "usage" and "--treasury-scale" in out["message"]


def test_the_scales_of_the_treasury_are_three(world, columns):
    env, _ = world
    out = count(env, columns, ["x"], "1", "0", "--treasury-scale", "billions")[1]
    assert out["error"] == "usage" and "--treasury-scale" in out["message"]


def test_a_wrapped_quotation_that_cuts_a_figure_grouped_with_spaces_is_not_read(world, tmp_path):
    env, _ = world
    path = tmp_path / "spaced.pdf"
    drawn = canvas.Canvas(str(path))
    font = unicode_font()
    lines = ["The ordinary shares issued and fully paid", "at the end of the year were 141 331 634"]
    for x, column in ((40, lines + TREASURY), (330, OTHER)):
        drawn.setFont(font, 8)
        for n, line in enumerate(column):
            drawn.drawString(x, 780 - 14 * n, line)
    drawn.save()
    cut = "The ordinary shares issued and fully paid at the end of the year were 141"
    out = count(env, path, [cut, " ".join(TREASURY)], "141", "3", "--scale", "millions",
                "--treasury-scale", "units")[1]
    assert out["error"] == "share_count_number_not_quoted", out


def test_the_cover_is_asked_when_only_the_treasury_shares_are_scaled(world, tmp_path):
    env, _ = world
    with_cover(env, 137_000_000)
    pdf = make_pdf(tmp_path / "held.pdf", [page("141,331,634", "3,691")])
    quotes = [f"{ISSUED} 141,331,634", f"{HELD} 3,691"]
    out = count(env, pdf, quotes, "141331634", "3691", "--treasury-scale", "thousands")[1]
    assert out["error"] == "share_count_cover_mismatch", out
