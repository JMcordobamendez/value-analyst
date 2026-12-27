"""The mark of a figure read in a picture, and that no earlier run changes for it (spec §7)."""

from __future__ import annotations

import re
from decimal import Decimal

import pytest

from valor.delivery import _MARK
from valor.marks import CELL_MARK, LEGEND, LEGEND_ES, LEGEND_ES_V1, LEGEND_ES_V2, mark_of, split_mark
from valor.model import Flag, Status
from valor.pdfcheck import LEGEND_LINE
from valor.pdfreport import legend_html
from valor.printrefs import MARK


def test_a_figure_read_in_a_picture_carries_its_letter_after_the_judgement():
    flags = {Flag.JUDGEMENT, Flag.IMAGE}
    assert mark_of(Decimal(1), Status.PDF_CHECKED_PARTIAL, flags) == "P½JI"
    assert split_mark("P½JI") == ["P½", "J", "I"]


@pytest.mark.parametrize("mark", ["P½JI", "QP½JI"])
def test_every_reader_of_marks_takes_the_new_letter(mark):
    assert CELL_MARK.fullmatch(mark) and re.fullmatch(MARK, mark)


def test_a_figure_and_its_mark_are_one_amount_for_the_notes_checker():
    assert re.fullmatch(_MARK, "PJI")


def test_the_new_mark_is_explained_where_it_can_appear_and_nowhere_else():
    assert "imagen" in LEGEND_ES["I"] == LEGEND_ES_V2["I"] and "picture" in LEGEND["I"]
    assert list(LEGEND_ES_V1) == [k for k in LEGEND_ES if k != "I"]
    # the fixed legend of a version-1 run, and the line check-pdf looks for, keep every byte
    assert "imagen del informe" not in legend_html() + LEGEND_LINE
