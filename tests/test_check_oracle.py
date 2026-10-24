"""Round 3: the printer is the oracle of ``printed_numbers``, and a hostile note costs what its length
costs (m-2). Apart from ``test_check_printed`` because both are slow: a real PDF, and timings."""

import re
import time
from collections import Counter

import pytest
from test_notecheck import run

from valor.notecheck import check_note, printed_numbers
from valor.tokens import numeric_tokens

# ---- the printer is the oracle -------------------------------------------------------------------


CORPUS = [
    "Ventas 2000[](u 'x')2000 hoy.", "Ventas &blk14; y &#52; y 2000&emsp13;2000.", "Ver [7].\n\n[7]: u/2",
    "1. a\n1. b\n1. c", "5. a\n5. b", "3. a\n7. b", "- [1]: u\n\nVentas 2000[1]2000 hoy.",
    "Ver 2000<https://a.example/x1>2000 hoy.", "Ventas `<!-- 2000 -->` y `12 %` y **3**4.",
    "| A | 2023 |\n|---|---|\n| B | 4,5 |", "## 2. Foso\n\nEn 2023, 7 % y 2050\\,2050.",
    "> cita 99\n\n```\n12 34\n```\n\n    56 78", "Ventas 2000\\\n2000 y 1\\. 2.",
    "Ventas *45* % y _3_,5 y [x](https://a.example/9 \"t 8\").", "1. uno\n   1. dentro\n   2. dentro\n2. dos",
]


def pdf_numbers(note):
    """The numbers of the page, read back from a real PDF of ``note``: without the footer, the legend
    and the invisible markers, which are not the note's."""
    pymupdf = pytest.importorskip("pymupdf")
    from valor.pdfreport import render_pdf
    pdf = render_pdf(note, {"company": "Acme", "as_of": "2026-10-22"})
    counts = Counter()
    with pymupdf.open(stream=pdf) as document:
        for page in document:
            text = page.get_text()
            text = re.sub(r"Marcas\..*?⟦S:summary:end⟧", "", text, flags=re.S)
            text = re.sub(r"Acme\ndatos a 2026-10-22\npág\. \d+ de \d+\n$", "", text)
            counts.update(t.text.lstrip("-−+–—") for t in numeric_tokens(text))
    return dict(sorted(counts.items()))


def test_printed_numbers_are_the_numbers_of_the_real_pdf():
    note = "# Acme\n\n## Resumen\n\nHola.\n\n## Informe\n\n" + "\n\n<p>\n\n".join(CORPUS) + "\n"
    assert printed_numbers(note) == pdf_numbers(note)


@pytest.mark.parametrize("snippet", CORPUS)
def test_printed_numbers_of_each_snippet_are_those_of_the_real_pdf(snippet):
    note = "# Acme\n\n## Resumen\n\nHola.\n\n## Informe\n\n" + snippet + "\n"
    assert printed_numbers(note) == pdf_numbers(note)


# ---- m-2: what a hostile note costs is what its length costs -------------------------------------

BIG = {"backticks": 32000}  # a cheap part needs more of it before a quadratic path shows
LINEAR = {  # each a note of n hostile parts
    "backticks": lambda n: "`" * n + "\n",  # a run no code span closes
    "unclosed externals": lambda n: "[externa, no verificada: " * n + "\n",
    "closed externals": lambda n: " ".join(["Dato [externa, no verificada: https://x.org/a]"] * n) + "\n",
    "list items": lambda n: "".join(f"{i}. a\n" for i in range(1, n + 1)),
    "findings": lambda n: " ".join(f"{i % 997 + 3},5" for i in range(n)) + "\n",
    "comments": lambda n: "<!-- " * n + "\n",
    "links": lambda n: "[a](" * n + "\n",
}


def overhead(text, monkeypatch):
    """What ``check_note`` costs beyond the time spent inside the printer's own parser (both readings
    of ``printview``): the printer pays for that parser too, and its cost is not this module's."""
    import valor.pdfreport as pdfreport
    real, parsing = pdfreport._md, [0.0]

    def timed():
        md = real()
        parse = md.parse

        def timed_parse(source, env=None):
            started = time.perf_counter()
            try:
                return parse(source, env)
            finally:
                parsing[0] += time.perf_counter() - started
        md.parse = timed_parse
        return md
    monkeypatch.setattr(pdfreport, "_md", timed)
    started = time.perf_counter()
    check_note(text, run())
    return time.perf_counter() - started - parsing[0]


@pytest.mark.parametrize("case", sorted(LINEAR))
def test_a_hostile_note_eight_times_longer_costs_about_eight_times_more(case, monkeypatch):
    # linear: eight times; quadratic: 64 times. The best of a few runs, and a wide margin, because
    # the machine may be busy with other work
    n = BIG.get(case, 8000)
    small = min(overhead(LINEAR[case](n // 8), monkeypatch) for _ in range(3))
    big = min(overhead(LINEAR[case](n), monkeypatch) for _ in range(2))
    assert big < 32 * max(small, 0.01) + 0.5, (case, small, big)
