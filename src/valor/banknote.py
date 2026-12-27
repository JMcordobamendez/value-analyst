"""Rule 8 of ``check-note`` for a bank: what its note may not say (spec of banks, H).

Rule 8 is one rule, «what the note of a financial company may not say», with one module for each kind
(``banknote``, and the insurers' ``insurernote``). Each answers ``problems(text, visible, ...)`` with the
``judgements.Problem`` of the note and codes of its own; ``check-note`` picks the module by the kind of the
run, so no module here asks what kind the company is.

A bank's note is read by the references a paragraph uses, never by its words, so the labels and sentences of
the engine pass as they are:

- ``figure_without_basis``: a figure that means nothing without the definition or the basis the bank gives it
  on, with no quotation of its own in the paragraph. «Its own» is the passage its record was read in: the
  same document, the page and the words.
- ``price_without_rote``: a price to tangible book with no return on tangible equity beside it.
- ``break_crossed``: two years of one concept (computed here or printed by the bank) on the two sides of a
  break.

The fourth of the spec, a figure ruled out by rule, is read where an anchor is (``notecheck.check_anchor``).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import Any

from valor.breaks import PER_SHARE_LINES, PERIMETER, events_for
from valor.citations import ELLIPSIS, PAGE, QUOTED, split_cita
from valor.documents import normalise_for_match
from valor.judgements import Problem, paragraph_bounds
from valor.kinds import BANK
from valor.notes import ANCHOR
from valor.passages import MARKER

# each figure that needs its basis -> the records whose passage gives it (``judgements.printed_measures``)
_EFFICIENCY = ("operating_costs", "regulatory_charges", "efficiency_printed")
BASIS: dict[str, tuple[str, ...]] = {
    "metric.bank_efficiency": _EFFICIENCY,
    "metric.bank_efficiency_without_charges": _EFFICIENCY,
    "metric.bank_bad_loan_ratio": ("bad_loans", "bad_loan_base", "bad_loan_ratio"),
    "metric.bank_cet1_ratio": ("cet1_capital", "risk_weighted_assets", "cet1_ratio_printed"),
    "metric.bank_lcr": ("lcr",),
    **{f"printed.{m}": (m,) for m in ("efficiency_printed", "rote_printed", "bad_loan_ratio",
                                      "cet1_ratio_printed", "lcr")}}
PRICE_TO_BOOK = "market.price_book"  # of a bank: on tangible book
ROTE = "metric.bank_rote"
PREFIXES = ("metric.bank_", "metric.", "printed.", "line.")
# the other names of a concept: what the bank prints of it, and what is another way to show it
CONCEPTS = {"cet1_ratio_printed": "cet1_ratio", "cet1_headroom_amount": "cet1_headroom",
            "coverage_printed": "coverage", "efficiency_printed": "efficiency",
            "efficiency_without_charges": "efficiency", "rote_printed": "rote"}
# a ratio the table of breaks does not name moves with the lines it is built on
BUILT_ON = {"net_interest_on_assets": ("net_interest_income",),
            "losses_over_margin": ("gross_income", "operating_costs", "loan_impairment")}
# what a merger or a sale does not cut: per share, also the growth of the book value per share
UNCUT_BY_PERIMETER = PER_SHARE_LINES | {"tbv_growth_with_dividends"}


def _concept(name: str) -> str:
    return CONCEPTS.get(name, name)


def _concept_of(ref: str) -> str:
    return _concept(next((ref[len(p):] for p in PREFIXES if ref.startswith(p)), ref))


def _moved_by(lines: Sequence[str]) -> Callable[[str], bool]:
    """Which concepts a change of ``lines`` moves."""
    moved = frozenset(map(_concept, lines))
    return lambda concept: bool(moved & {concept, *BUILT_ON.get(concept, ())})


def _cuts(run: dict[str, Any]) -> list[tuple[int, Callable[[str], bool]]]:
    """(first year on the new basis, which concepts it cuts) of each break of the company."""
    references = run.get("references", {}).values()
    latest = max((int(y) for entry in references for y in entry["values"] if y.isdigit()), default=0)
    out: list[tuple[int, Callable[[str], bool]]] = [
        (e["first_fiscal_year"], _moved_by(e["lines"]))
        for e in events_for(BANK, latest)]
    out += [(r["first_fiscal_year"], lambda concept: concept not in UNCUT_BY_PERIMETER)
            for r in run.get("judgements", {}).get("basis_readings", []) if r.get("event") == PERIMETER]
    return sorted(out, key=lambda cut: cut[0])


def _within(quote: str, passage: str) -> bool:
    """The quotation is of that passage: its pieces are in it, or it holds the whole of it."""
    pieces = [p for p in map(normalise_for_match, ELLIPSIS.split(quote)) if p]
    held = normalise_for_match(passage)
    return bool(pieces) and (all(p in held for p in pieces) or any(held in p for p in pieces))


def _is_of(record: dict[str, Any], run: dict[str, Any], cited: tuple[str, str, str]) -> bool:
    """The citation ``(document, locator, quotation)`` is of the passage ``record`` was read in."""
    document, locator, quote = cited
    sha = record.get("pdf_sha256")
    same = {sha, *(d["id"] for d in run.get("documents", []) if d.get("url") == f"pdf:{sha}")}
    pages = PAGE.fullmatch(locator)
    if document not in same or not pages:
        return False
    first, last = int(pages[1]), int(pages[2] or pages[1])
    # a quotation is checked on the pages of the figures: which of them holds it is not kept
    passages = [(part["page"], text)
                for part in record.get("printed", []) for text in record.get("quotes", [])]
    if record.get("definition"):
        passages.append((record["definition_page"], record["definition"]))
    return any(first <= page <= last and _within(quote, text) for page, text in passages)


def _citations(text: str, start: int, end: int, visible: Callable[[int], bool],
               passages: Sequence[int]) -> list[tuple[str, str, str]]:
    """``(document, locator, quotation)`` of the paragraph: each quotation with its ``[cita: ...]`` and each
    verified ``[dato: ...]``."""
    found = [(*split_cita(m["cita"][len("[cita:"):-1]), m["quote"][1:-1])
             for m in QUOTED.finditer(text, start, end) if visible(m.start("cita"))]
    for at in passages:
        if start <= at < end and (marker := MARKER.match(text, at)):
            found.append((*split_cita(marker["source"]), marker["passage"]))
    return found


def _without_basis(text: str, run: dict[str, Any], held: Sequence[re.Match[str]],
                   cited: Sequence[tuple[str, str, str]]) -> list[Problem]:
    records = [r for r in run.get("judgements", {}).get("printed_measures", []) if "company" not in r]
    out = []
    for m in held:
        ref = m[1]
        if ref not in BASIS:
            continue
        years = {int(other[2]) for other in held if other[1] == ref and other[2]}
        own = [r for r in records if r["measure"] in BASIS[ref] and r["fiscal_year"] in years]
        if not any(_is_of(record, run, one) for record in own for one in cited):
            out.append(Problem(
                "figure_without_basis", m.start(), ref,
                f"{ref} is said with the definition or the basis the bank gives it: quote in the same "
                "paragraph the passage that figure was recorded from, with its [cita: ...] or [dato: ...]"))
    return out


def _has_value(run: dict[str, Any], anchor: re.Match[str]) -> bool:
    values = run.get("references", {}).get(anchor[1], {}).get("values", {})
    return (values.get(anchor[2] or "current") or {}).get("value") is not None


def _crossed(held: Sequence[re.Match[str]], cuts: list[tuple[int, Callable[[str], bool]]]) -> list[Problem]:
    seen: dict[str, list[tuple[int, int, str]]] = {}
    for m in held:
        if m[2]:
            seen.setdefault(_concept_of(m[1]), []).append((int(m[2]), m.start(), m[1]))
    out = []
    for concept, found in seen.items():
        first_year, latest = min(found)[0], max(found)
        for first, cut in cuts:
            if cut(concept) and first_year < first <= latest[0]:
                out.append(Problem("break_crossed", latest[1], latest[2],
                                   f"{concept} changes basis in {first}: {first_year} and {latest[0]} are "
                                   "not compared"))
                break
    return out


def problems(text: str, visible: Callable[[int], bool], run: dict[str, Any],
             passages: Sequence[int] = ()) -> list[Problem]:
    """``visible(offset)``: whether the reader sees that character of the note. ``passages``: the offsets of
    the verified ``[dato: ...]`` markers."""
    paragraphs: dict[tuple[int, int], list[re.Match[str]]] = {}
    for m in ANCHOR.finditer(text):
        if visible(m.start(3)):
            paragraphs.setdefault(paragraph_bounds(text, m.start()), []).append(m)
    cuts = _cuts(run)
    out: list[Problem] = []
    for (start, end), held in paragraphs.items():
        out += _without_basis(text, run, held, _citations(text, start, end, visible, passages))
        prices = [m for m in held if m[1] == PRICE_TO_BOOK]
        if prices and not any(m[1] == ROTE and _has_value(run, m) for m in held):
            out.append(Problem("price_without_rote", prices[0].start(), PRICE_TO_BOOK,
                               f"a price to tangible book is read beside the return on it: use {ROTE} in the "
                               "same paragraph"))
        out += _crossed(held, cuts)
    return out
