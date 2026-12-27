import hashlib
import io
import json
import os
import re
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pymupdf
import pytest
from image_support import BALANCE, YIELDS, Sheet, image_pdf, picture
from PIL import Image, ImageChops, ImageOps, ImageStat
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from valor.cli import main
from valor.imagetable import ImageError, cut, page_pictures


def pdf(tmp_path, *sheets, name="r.pdf"):
    return image_pdf(tmp_path / name, sheets)


def refused(code, *args):
    with pytest.raises(ImageError) as found:
        cut(*args)
    assert found.value.code == code


def test_a_picture_of_a_table_is_cut_as_the_page_shows_it(tmp_path):
    report = pdf(tmp_path, Sheet(lines=["Results"], table=BALANCE))
    listed = page_pictures(report, 1)
    assert [(p.number, p.refused) for p in listed] == [(1, None)] and 0.05 < listed[0].share < 0.6
    found = cut(report, 1, 1)
    drawn = Image.open(io.BytesIO(found.png))
    box = listed[0].box
    assert drawn.width == pytest.approx(2 * listed[0].width, abs=4)
    assert drawn.width / drawn.height == pytest.approx((box[2] - box[0]) / (box[3] - box[1]), rel=0.01)
    assert len(drawn.convert("L").getcolors(256)) > 1  # not a blank sheet
    again = cut(report, 1, 1)
    assert (again.pixels_sha256, again.page_text_sha256) == (found.pixels_sha256, found.page_text_sha256)


def test_a_turned_page_is_cut_the_way_it_is_seen(tmp_path):
    report = pdf(tmp_path, Sheet(table=BALANCE, rotate=90))
    box = page_pictures(report, 1)[0].box
    assert box[3] - box[1] > box[2] - box[0]  # seen on its side
    assert Image.open(io.BytesIO(cut(report, 1, 1).png)).convert("L").getextrema()[0] < 128


@pytest.mark.parametrize("hidden", [False, True])
def test_a_table_with_text_over_it_is_not_a_picture_to_read(tmp_path, hidden):
    report = pdf(tmp_path, Sheet(table=BALANCE, over="986", hidden=hidden))
    assert page_pictures(report, 1)[0].refused == "image_has_text"
    refused("image_has_text", report, 1, 1)


def test_a_picture_of_the_size_of_a_logo_is_refused(tmp_path):
    report = pdf(tmp_path, Sheet(table=YIELDS, width=90))
    assert page_pictures(report, 1)[0].share < 0.05
    refused("image_size_out_of_range", report, 1, 1)


def test_a_picture_that_is_the_whole_page_is_refused(tmp_path):
    tall = replace(BALANCE, rows=BALANCE.rows * 9)  # a scanned page: most of the sheet
    report = pdf(tmp_path, Sheet(table=tall, width=560, at=(18, 40)))
    assert page_pictures(report, 1)[0].share > 0.6
    refused("image_size_out_of_range", report, 1, 1)


def test_a_picture_that_is_not_there(tmp_path):
    refused("image_not_found", pdf(tmp_path, Sheet(table=BALANCE)), 1, 2)


def test_the_command_lists_then_writes_only_the_picture(tmp_path, capsys):
    report = pdf(tmp_path, Sheet(lines=["Results"], table=BALANCE))
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    assert main(["image-table", str(report), "--page", "1"], env=env) == 0
    listed = json.loads(capsys.readouterr().out)
    assert listed["pictures"][0]["number"] == 1
    argv = ["image-table", str(report), "--page", "1", "--image", "1", "--out", str(tmp_path / "out")]
    assert main(argv, env=env) == 0
    said = json.loads(capsys.readouterr().out)
    folder = Path(said["folder"])
    assert [p.name for p in folder.iterdir()] == ["table.png"] and folder.parent == tmp_path / "out"
    assert hashlib.sha256((folder / "table.png").read_bytes()).hexdigest() == said["png_sha256"]
    assert main(argv, env=env) == 0  # another reader, another folder
    assert json.loads(capsys.readouterr().out)["folder"] != str(folder)
    assert main(["image-table", str(report), "--page", "1", "--image", "1"], env=env) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "usage"


def drawn(width=1100, height=300, table=BALANCE):
    data = io.BytesIO()
    picture(table, width).crop((0, 0, width, height)).save(data, "PNG")
    return data.getvalue()


def pasted(tmp_path, *places, name="p.pdf", stream=None, **how):
    """An A4 page with the picture placed at each rectangle."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    for place in places:
        page.insert_image(pymupdf.Rect(*place), stream=stream or drawn(), keep_proportion=False, **how)
    doc.save(tmp_path / name)
    return tmp_path / name


def seen(report, box, like):
    """What a viewer draws of the page inside ``box``, at the size of ``like``."""
    with pymupdf.open(report) as doc:
        zoom = like.width / (box[2] - box[0])
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=pymupdf.Rect(box))
    return Image.open(io.BytesIO(pix.tobytes("png"))).convert("L").resize(like.size)


def distance(a, b):
    return ImageStat.Stat(ImageChops.difference(a, b)).mean[0]


def test_each_picture_of_a_page_has_its_own_number(tmp_path):
    report = pasted(tmp_path, (45, 80, 545, 216), (45, 500, 545, 636))
    assert [(p.number, p.refused) for p in page_pictures(report, 1)] == [(1, None), (2, None)]
    assert cut(report, 1, 2).picture.box[1] == pytest.approx(500, abs=1)


def test_the_same_picture_twice_is_two_pictures_of_the_same_pixels(tmp_path):
    report = pasted(tmp_path, (45, 80, 545, 216), (45.11, 500.07, 545.11, 636.07))
    first, second = cut(report, 1, 1), cut(report, 1, 2)
    assert first.pixels_sha256 == second.pixels_sha256
    assert cut(report, 1, 1).png == first.png


@pytest.mark.parametrize("places", [
    ((45, 100, 545, 180), (45, 180, 545, 260)),  # one above the other
    ((45, 100, 545, 180), (45, 181.5, 545, 260)),  # a header and a body apart
    ((45, 100, 545, 180), (47.5, 180.5, 545, 260)),  # of another width
    ((45, 100, 545, 180), (45, 183.5, 545, 260)),
    ((45, 100, 400, 180), (200, 181, 545, 260)),  # more than half of a side in common
    ((45, 100, 545, 120), (45, 121, 545, 260)),  # a heading too thin to be anything alone
    ((45, 100, 545, 300), (60, 303, 400, 318)),  # a small one under most of a side of the other
    ((45, 100, 295, 300), (298, 100, 545, 300)),  # side by side
    ((45, 100, 545, 180), (45, 178, 545, 260)),  # lapped
])
def test_a_strip_of_a_picture_is_not_read_alone(tmp_path, places):
    report = pasted(tmp_path, *places)
    assert {p.refused for p in page_pictures(report, 1)} == {"image_in_pieces"}
    refused("image_in_pieces", report, 1, 1)


@pytest.mark.parametrize("places", [
    ((45, 100, 545, 300), (548, 150, 556, 158)),  # an icon of 8 pt beside it
    ((45, 100, 545, 300), (43, 250, 44, 251)),  # a loose pixel
    ((45, 100, 545, 300), (200, 303, 260, 311)),  # an icon under it
])
def test_a_small_picture_beside_a_table_makes_no_piece_of_it(tmp_path, places):
    assert page_pictures(pasted(tmp_path, *places), 1)[0].refused is None


@pytest.mark.parametrize("above", [(45, 80, 195, 99), (400, 78, 545, 98)])
def test_what_is_stuck_above_is_a_piece_however_narrow(tmp_path, above):
    report = pasted(tmp_path, (45, 100, 545, 300), above)
    assert page_pictures(report, 1)[0].refused == "image_in_pieces"


def covered(tmp_path, draw, *, before=False):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    if before:
        draw(page)
    page.insert_image(pymupdf.Rect(45, 300, 545, 436), stream=drawn(), keep_proportion=False)
    if not before:
        draw(page)
    doc.save(tmp_path / "c.pdf")
    return tmp_path / "c.pdf"


def box(colour, rect=(400, 340, 480, 360), **how):
    return lambda page: page.draw_rect(pymupdf.Rect(*rect), color=None, fill=colour, **how)


@pytest.mark.parametrize("draw", [box((1, 1, 1)), box((0, 0, 0)), box((1, 1, 1), (20, 420, 100, 470)),
                                  box((1, 1, 1), fill_opacity=0.9)])
def test_a_fill_drawn_over_a_picture_refuses_it(tmp_path, draw):
    report = covered(tmp_path, draw)
    assert page_pictures(report, 1)[0].refused == "image_covered"
    refused("image_covered", report, 1, 1)


@pytest.mark.parametrize("draw, before", [
    (box((1, 1, 1), (0, 0, 595, 842)), True),  # the paper, painted first
    (box((1, 1, 0), fill_opacity=0.2), False),  # a tint one reads through
    (box((1, 1, 1), (45, 440, 545, 460)), False),  # beside it
    (lambda page: page.draw_rect(pymupdf.Rect(44, 299, 546, 437), color=(0, 0, 0)), False),  # a frame
])
def test_what_does_not_hide_the_picture_leaves_it(tmp_path, draw, before):
    assert page_pictures(covered(tmp_path, draw, before=before), 1)[0].refused is None


@pytest.mark.parametrize("point, size, refused_as", [
    ((20, 370), 14, "image_has_text"),  # a line that starts outside and runs in
    ((300, 304), 30, "image_has_text"),  # large letters from above
    ((300, 297), 10, None),  # a caption that only touches it
])
def test_text_that_shows_from_outside_is_text_of_the_picture(tmp_path, point, size, refused_as):
    write = lambda page: page.insert_text(point, "986 of the minorities", fontsize=size)  # noqa: E731
    assert page_pictures(covered(tmp_path, write), 1)[0].refused == refused_as


def test_a_patch_on_a_picture_is_a_piece_of_what_is_seen(tmp_path):
    report = pasted(tmp_path, (45, 100, 545, 300), (200, 150, 260, 170))
    assert page_pictures(report, 1)[0].refused == "image_in_pieces"


@pytest.mark.parametrize("places", [
    ((45, 100, 545, 200), (45, 205, 545, 305)),  # further than a few points
    ((45, 100, 345, 200), (250, 202, 545, 300)),  # close, a third of a side in common
    ((45, 100, 545, 250), (45, 100, 545, 250)),  # one picture drawn twice in place
    ((45, 100, 295, 210), (297, 212, 545, 320)),  # corner to corner: no side in common
    ((100, 100, 500, 300), (0, 0, 595, 842)),  # on a background
])
def test_pictures_that_are_not_pieces(tmp_path, places):
    assert page_pictures(pasted(tmp_path, *places), 1)[0].refused is None


@pytest.mark.parametrize("place", [(-20, 300, 480, 436), (45, 780, 545, 916), (120, 300, 620, 436)])
def test_a_picture_that_goes_out_of_the_page_is_refused(tmp_path, place):
    report = pasted(tmp_path, place)
    assert page_pictures(report, 1)[0].refused == "image_off_page"
    refused("image_off_page", report, 1, 1)


@pytest.mark.parametrize("place, size", [
    ((45, 100, 545, 500), (2200, 1760)),  # drawn tall: the width needs more
    ((45, 100, 545, 200), (3000, 600)),  # drawn flat: the height needs more
    ((45, 100, 545, 160), (4000, 480)),  # and never past the longest side
])
def test_a_picture_stretched_unevenly_is_enlarged_by_the_side_that_needs_more(tmp_path, place, size):
    found = cut(pasted(tmp_path, place), 1, 1)
    drawn_size = Image.open(io.BytesIO(found.png)).size
    assert drawn_size == pytest.approx(size, abs=2)


def test_text_of_a_layer_that_is_off_is_text(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    off = doc.add_ocg("hidden", on=False)
    page.insert_image(pymupdf.Rect(45, 300, 545, 436), stream=drawn(), keep_proportion=False)
    page.insert_text((100, 350), "986", oc=off)
    doc.save(tmp_path / "l.pdf")
    assert page_pictures(tmp_path / "l.pdf", 1)[0].refused == "image_has_text"


@pytest.mark.parametrize("share, refused_as", [
    (0.03, "image_size_out_of_range"), (0.07, None), (0.58, None), (0.62, "image_size_out_of_range"),
])
def test_the_share_of_the_page_a_table_covers(tmp_path, share, refused_as):
    height = share * 595 * 842 / 500
    report = pasted(tmp_path, (45, 100, 545, 100 + height))
    assert page_pictures(report, 1)[0].refused == refused_as


def test_the_picture_cut_is_the_one_asked(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    tables = (drawn(table=BALANCE), drawn(table=YIELDS))
    places = (pymupdf.Rect(45, 80, 545, 216), pymupdf.Rect(45, 500, 545, 636))
    for place, data in zip(places, tables, strict=True):
        page.insert_image(place, stream=data, keep_proportion=False)
    doc.save(tmp_path / "two.pdf")
    found = [cut(tmp_path / "two.pdf", 1, n) for n in (1, 2)]
    for one, place in zip(found, places, strict=True):
        shown = Image.open(io.BytesIO(one.png)).convert("L")
        assert one.picture.box == pytest.approx(tuple(place), abs=0.1)
        assert distance(shown, seen(tmp_path / "two.pdf", tuple(place), shown)) < 3
    assert found[0].pixels_sha256 != found[1].pixels_sha256
    assert found[0].picture_sha256 != found[1].picture_sha256


def test_the_original_picture_is_known_wherever_and_however_it_is_placed(tmp_path):
    one = cut(pasted(tmp_path, (45, 300, 545, 436), name="a.pdf"), 1, 1)
    other = cut(pasted(tmp_path, (80, 100, 480, 209), name="b.pdf"), 1, 1)
    assert one.pixels_sha256 != other.pixels_sha256 and one.picture_sha256 == other.picture_sha256
    with pymupdf.open(tmp_path / "a.pdf") as doc:
        doc.save(tmp_path / "again.pdf", garbage=4, deflate=True, clean=True)
    assert cut(tmp_path / "again.pdf", 1, 1).picture_sha256 == one.picture_sha256


def test_two_pictures_that_differ_in_their_mask_alone_are_two(tmp_path):
    c = canvas.Canvas(str(tmp_path / "m.pdf"), pagesize=A4)
    for y, wide in ((500, 100), (200, 180)):
        ink = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
        ink.paste((0, 0, 0, 255), (10, 40, wide, 60))
        data = io.BytesIO()
        ink.save(data, "PNG")
        data.seek(0)
        c.drawImage(ImageReader(data), 45, y, 400, 200, mask="auto")
    c.showPage()
    c.save()
    assert cut(tmp_path / "m.pdf", 1, 1).picture_sha256 != cut(tmp_path / "m.pdf", 1, 2).picture_sha256
def test_a_turned_picture_is_cut_as_the_page_shows_it(tmp_path):
    report = pasted(tmp_path, (100, 100, 236, 600), rotate=90)
    found = cut(report, 1, 1)
    shown = Image.open(io.BytesIO(found.png)).convert("L")
    assert shown.height > 3 * shown.width
    assert shown.height == pytest.approx(2 * 1100, abs=8)  # twice its own resolution, turned
    assert distance(shown, seen(report, found.picture.box, shown)) < 3


def test_a_mirrored_picture_is_cut_as_the_page_shows_it(tmp_path):
    c = canvas.Canvas(str(tmp_path / "m.pdf"), pagesize=A4)
    c.translate(545, 300)
    c.scale(-1, 1)
    c.drawImage(ImageReader(io.BytesIO(drawn())), 0, 0, width=500, height=136)
    c.showPage()
    c.save()
    found = cut(tmp_path / "m.pdf", 1, 1)
    shown = Image.open(io.BytesIO(found.png)).convert("L")
    stored = Image.open(io.BytesIO(drawn())).convert("L").resize(shown.size)
    assert distance(shown, ImageOps.mirror(stored)) < distance(shown, stored) / 2


def test_a_masked_picture_is_cut_on_the_paper_of_the_page(tmp_path):
    ink = Image.open(io.BytesIO(drawn())).convert("L")
    masked = Image.new("RGBA", ink.size, (0, 0, 0, 0))  # black, and clear where the paper shows
    masked.putalpha(ImageOps.invert(ink))
    data = io.BytesIO()
    masked.save(data, "PNG")
    report = pasted(tmp_path, (45, 300, 545, 436), stream=data.getvalue())
    assert [p.number for p in page_pictures(report, 1)] == [1]
    shown = Image.open(io.BytesIO(cut(report, 1, 1).png)).convert("L")
    assert ImageStat.Stat(shown).mean[0] > 200  # white paper, not the black under the mask


@pytest.mark.parametrize("kind", ["square", "freetext"])
def test_a_note_pinned_on_the_page_never_changes_what_the_readers_get(tmp_path, kind):
    report = pasted(tmp_path, (45, 300, 545, 436))
    with pymupdf.open(report) as doc:
        if kind == "square":
            note = doc[0].add_rect_annot(pymupdf.Rect(200, 330, 400, 390))
            note.set_colors(stroke=(0, 0, 0), fill=(0, 0, 0))
            note.update()
        else:
            doc[0].add_freetext_annot(pymupdf.Rect(200, 330, 400, 390), "936", fontsize=40)
        doc.save(tmp_path / "noted.pdf")
    if kind == "freetext":  # its words are words of the page
        refused("image_has_text", tmp_path / "noted.pdf", 1, 1)
    else:
        assert cut(tmp_path / "noted.pdf", 1, 1).pixels_sha256 == cut(report, 1, 1).pixels_sha256


def test_a_cropped_page_is_cut_where_the_picture_is_seen(tmp_path):
    report = pasted(tmp_path, (145, 300, 545, 436))
    with pymupdf.open(report) as doc:
        doc[0].set_cropbox(pymupdf.Rect(100, 100, 595, 742))
        doc.save(tmp_path / "c.pdf")
    found = cut(tmp_path / "c.pdf", 1, 1)
    assert found.picture.box == pytest.approx((45, 200, 445, 336), abs=1)
    assert cut(report, 1, 1).pixels_sha256 == found.pixels_sha256


def test_a_huge_picture_is_cut_no_larger_than_the_readers_need(tmp_path):
    report = pasted(tmp_path, (45, 300, 545, 436), stream=big())
    found = cut(report, 1, 1)
    assert max(Image.open(io.BytesIO(found.png)).size) <= 4001


def big():
    data = io.BytesIO()
    Image.new("L", (6000, 1600), 255).save(data, "PNG")
    return data.getvalue()


def test_a_few_dots_stretched_over_the_page_are_no_table(tmp_path):
    data = io.BytesIO()
    Image.new("RGB", (400, 4), "navy").save(data, "PNG")  # a coloured band
    report = pasted(tmp_path, (45, 300, 545, 500), stream=data.getvalue())
    refused("image_size_out_of_range", report, 1, 1)


def command(tmp_path, capsys, *argv):
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code = main(["image-table", *map(str, argv)], env=env)
    return code, json.loads(capsys.readouterr().out)


def test_a_pdf_that_asks_for_a_password_is_refused(tmp_path, capsys):
    report = pasted(tmp_path, (45, 300, 545, 436))
    with pymupdf.open(report) as doc:
        doc.save(tmp_path / "locked.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="open",
                 owner_pw="owner")
        doc.save(tmp_path / "owned.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner")
    code, said = command(tmp_path, capsys, tmp_path / "locked.pdf", "--page", 1)
    assert (code, said["error"]) == (1, "pdf_unreadable") and "password" in said["message"]
    # restrictions of an owner alone do not close the file
    assert command(tmp_path, capsys, tmp_path / "owned.pdf", "--page", 1)[0] == 0


@pytest.mark.parametrize("content", [b"", b"not a PDF at all", b"%PDF-1.7\nbroken", drawn(), None])
def test_a_damaged_file_is_refused_and_leaves_nothing(tmp_path, capsys, content):
    if content is None:  # cut off in the middle
        whole = pasted(tmp_path, (45, 300, 545, 436)).read_bytes()
        content = whole[: len(whole) // 3]
    report = tmp_path / "bad.pdf"
    report.write_bytes(content)
    out = tmp_path / "reader"
    code, said = command(tmp_path, capsys, report, "--page", 1, "--image", 1, "--out", out)
    assert code == 1 and said["error"] in {"pdf_unreadable", "page_out_of_range", "image_not_found"}
    assert "not a PDF" in said["message"] or not content.startswith(b"\x89PNG")
    assert not out.exists()


def test_nothing_is_written_but_the_picture_in_the_folder_asked(tmp_path, capsys, monkeypatch):
    report = pasted(tmp_path, (45, 300, 545, 436))
    monkeypatch.chdir(tmp_path)
    before = set(tmp_path.rglob("*"))
    code, said = command(tmp_path, capsys, report, "--page", 1, "--image", 1, "--out", "deep/reader")
    assert code == 0
    name = Path(said["folder"]).name
    assert re.fullmatch(r"read-[0-9a-f]{16}", name)  # nothing of the company or of the figure
    assert {p.relative_to(tmp_path).as_posix() for p in set(tmp_path.rglob("*")) - before} == {
        "deep", "deep/reader", f"deep/reader/{name}", f"deep/reader/{name}/table.png",
        "data", "data/images", "data/images/cuts", f"data/images/cuts/{name}.json"}


@pytest.mark.parametrize("target", ["there", "nowhere"])
def test_a_link_given_as_the_place_is_refused(tmp_path, capsys, target):
    report = pasted(tmp_path, (45, 300, 545, 436))
    (tmp_path / "there").mkdir()
    (tmp_path / "out").symlink_to(tmp_path / target)
    code, said = command(tmp_path, capsys, report, "--page", 1, "--image", 1, "--out", tmp_path / "out")
    assert (code, said["error"]) == (1, "image_folder_unusable")
    assert not list((tmp_path / "there").iterdir()) and not (tmp_path / "nowhere").exists()


@pytest.mark.parametrize("out", ["a-file", "a-file/below", "dangling"])
def test_a_place_that_cannot_be_a_folder_is_refused(tmp_path, capsys, out):
    report = pasted(tmp_path, (45, 300, 545, 436))
    (tmp_path / "a-file").write_text("mine")
    (tmp_path / "dangling").symlink_to(tmp_path / "nowhere")
    code, said = command(tmp_path, capsys, report, "--page", 1, "--image", 1, "--out", tmp_path / out)
    assert (code, said["error"]) == (1, "image_folder_unusable")
    assert (tmp_path / "a-file").read_text() == "mine" and not (tmp_path / "nowhere").exists()


@pytest.mark.parametrize("damage", [lambda whole: whole[: len(whole) * 7 // 10],
                                    lambda whole: whole.replace(b" Do", b" Dx")], ids=["cut-off", "broken"])
def test_the_complaints_of_the_library_never_break_the_answer(tmp_path, damage):
    report = tmp_path / "bad.pdf"
    report.write_bytes(damage(pasted(tmp_path, (45, 300, 545, 436)).read_bytes()))
    env = os.environ | {"PYTHONPATH": str(Path(__file__).parents[1] / "src")}
    said = subprocess.run([sys.executable, "-c", "from valor.cli import main; raise SystemExit(main())",
                           "image-table", str(report), "--page", "1", "--image", "1", "--out",
                           str(tmp_path / "out")], capture_output=True, text=True, env=env)
    assert said.returncode == 1 and json.loads(said.stdout)["error"] in {"image_not_found", "pdf_unreadable"}
    assert not (tmp_path / "out").exists()


def stroke(width, start=(400, 350), end=(480, 350), **how):
    return lambda page: page.draw_line(start, end, color=(1, 1, 1), width=width, **how)


@pytest.mark.parametrize("draw", [
    stroke(20),
    stroke(3),
    stroke(20, (20, 370), (100, 370)),  # one that runs in from outside
    lambda page: page.draw_rect(pymupdf.Rect(400, 340, 480, 360), color=(1, 1, 1), width=12),
])
def test_a_wide_stroke_drawn_over_a_picture_refuses_it(tmp_path, draw):
    assert page_pictures(covered(tmp_path, draw), 1)[0].refused == "image_covered"


@pytest.mark.parametrize("draw, before", [
    (stroke(1), False),  # a rule
    (stroke(1.5), False),
    (stroke(20, stroke_opacity=0.2), False),  # a wide highlight one reads through
    (stroke(20), True),  # under the picture
    (stroke(6, (400, 441), (480, 441)), False),  # beside it
    (lambda page: page.draw_rect(pymupdf.Rect(40, 295, 550, 441), color=(0, 0, 0), width=6), False),
])
def test_a_stroke_that_hides_nothing_leaves_the_picture(tmp_path, draw, before):
    assert page_pictures(covered(tmp_path, draw, before=before), 1)[0].refused is None
