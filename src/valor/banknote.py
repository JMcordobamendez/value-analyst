"""Rule 8 of ``check-note`` for a bank: what its note may not say (spec of banks, H).

Rule 8 is one rule, «what the note of a financial company may not say», with one module for each kind
(``banknote``, and the insurers' ``insurernote``). Each answers ``problems(text, visible, ...)`` with the
``judgements.Problem`` of the note and codes of its own; ``check-note`` picks the module by the kind of the
run, so no module here asks what kind the company is.

It is a net, not a judge: it reads the references a note uses, and lets through what it cannot tell.

- ``figure_without_basis``: a figure that means nothing without the definition or the basis the bank gives it
  on, with no quotation of its own in the paragraph. «Its own» is the passage its record was read in: the
  same document, the page and the words.
- ``price_without_rote``: a price to tangible book with no return on tangible equity in its section.
- ``break_crossed``: two years of one concept on the two sides of a change of standard (``breaks``) or of a
  merger or a sale a person recorded. A merger cuts what is summed, grown or averaged, and neither a figure
  per share nor a ratio at a date.
- ``basis_mixed``: one concept on two bases: our CET1 ratio beside the bank's, records with another
  perimeter, base, rules or average, or a sentence with two figures that names the parent and the group.
- ``period_mixed``: a quarter or the year to date beside a year.

The last three compare within a paragraph, a list and the line that opens it being one, and are not raised
where the paragraph says that the figures are not comparable. The fourth of the spec, a figure ruled out by
rule, is read where an anchor is (``notecheck.check_anchor``).

What escapes: a comparison between two paragraphs or with a figure in words, a typed figure or a quotation
(except parent against group, with two figures or a «peor que el grupo»); a parent's figure that no record and
no word says is the parent's; a «not comparable» said of something else in the same paragraph (but «between
banks» is seen); a quarter or an interim balance across a merger. The run file does not say which report a
computed figure comes from: it goes by its year.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Sequence
from decimal import Decimal
from typing import Any

from valor.breaks import PER_SHARE_LINES, PERIMETER, events_for, on_new_basis, report_years
from valor.calc import mixed
from valor.citations import ELLIPSIS, PAGE, QUOTED, split_cita
from valor.documents import normalise_for_match
from valor.judgements import PARAGRAPH_BREAK, Problem, paragraph_bounds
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
PRICES = ("market.price_book", "latest.market.price_book")  # of a bank: on tangible book
ROTE = "metric.bank_rote"
RETURNS = (ROTE, "printed.rote_printed")
PREFIXES = ("metric.bank_", "metric.", "printed.", "line.")
# an interim figure -> the months it is of; twelve months are a year
INTERIM = (("latest.quarter.", "quarter"), ("latest.ytd.", "year_to_date"), ("latest.ltm.", "year"))
SIDES = (".current", ".prior")
# the other names of a concept: what the bank prints of it, and what is another way to show it
CONCEPTS = {"cet1_ratio_printed": "cet1_ratio", "cet1_headroom_amount": "cet1_headroom",
            "coverage_printed": "coverage", "efficiency_printed": "efficiency",
            "efficiency_without_charges": "efficiency", "rote_printed": "rote"}
# a ratio the table of breaks does not name moves with the lines it is built on
BUILT_ON = {"net_interest_on_assets": ("net_interest_income",),
            "losses_over_margin": ("gross_income", "operating_costs", "loan_impairment"),
            "rote": ("owners_profit_after_coupon", "owners_profit", "tangible_equity"),
            "return_on_assets": ("net_profit",), "asset_leverage": ("tangible_equity",),
            "uncovered_bad_loans": ("bad_loans", "credit_provisions", "tangible_equity"),
            "tbv_growth_with_dividends": ("tbv_per_share",)}
# what a merger or a sale does not cut: per share, a ratio at a date, and what is paid of one year's profit
UNCUT_BY_PERIMETER = PER_SHARE_LINES | {
    "tbv_growth_with_dividends", "payout", "cet1_ratio", "cet1_headroom", "cet1_requirement", "rwa_density",
    "lcr", "nsfr", "bad_loan_ratio", "coverage", "loans_to_deposits", "asset_leverage", "uncovered_bad_loans",
    "bond_gap"}
INSURER_INSIDE = Decimal("0.03")  # of the total assets: over it, a bank has an insurer inside (banks design)
# the records behind a computed figure that carries the bank's basis
BEHIND = {"cet1_ratio": ("cet1_capital", "risk_weighted_assets"), "lcr": ("lcr",),
          "bad_loan_ratio": ("bad_loans", "bad_loan_base"),
          "efficiency": ("operating_costs", "regulatory_charges")}
BASES = ("perimeter", "base", "rules", "average")  # the qualifiers that make two figures another thing
NOT_COMPARABLE = re.compile(
    r"\bno\s+(?:(?:son|es|resultan?|sería[n]?)\s+(?:directamente\s+|del\s+todo\s+)?comparables?"
    r"|(?:se\s+)?(?:pueden?|deben?|cabe)\s+compar\w+|se\s+compara\w*)"
    r"|\bdejan?\s+de\s+ser\s+comparables?", re.IGNORECASE)
# «not comparable between banks» says nothing of two years of one bank
OF_OTHERS = re.compile(r"\s+(?:entre\s+|con\s+(?:l[oa]s\s+de\s+)?)(?:otr[oa]s\s+)?"
                       r"(?:bancos|entidades|empresas|competidores)", re.IGNORECASE)
PARENT = re.compile(r"\b(?:la\s+matriz|sociedad\s+(?:matriz|dominante)|a\s+título\s+individual|"
                    r"(?:cuentas|perímetro|base|balance)\s+individual(?:es)?)\b", re.IGNORECASE)
GROUP = re.compile(r"\b(?:grupo|consolidad[oa]s?)\b", re.IGNORECASE)
# «peor que el grupo»: the two are compared in words, and one figure is enough
COMPARED = re.compile(r"\b(?:más|menos|mayor|menor|mejor|peor|superior|inferior)\b[^.]*?\b(?:que|al?)\s+"
                      r"(?:(?:el|la)\s+(?:del?\s+)?)?(?:grupo|matriz|consolidad[oa])", re.IGNORECASE)
# what one gives to the other is a part of it, not a comparison
PART_OF = re.compile(r"\b(?:aporta\w*|contribu\w+|representa\w*|supone\w*)\b", re.IGNORECASE)
TYPED = re.compile(r"\d+(?:[.,]\d+)*\s*(?:%|millones|puntos)")
SENTENCE_END = re.compile(r"[.!?]\s+(?=[«¿¡<A-ZÁÉÍÓÚÑ])")
LIST_ITEM = re.compile(r"[ \t]*(?:[-*+]|\d+[.)])[ \t]")
SECTION = re.compile(r"(?m)^## ")


def _concept(name: str) -> str:
    return CONCEPTS.get(name, name)


def _concept_of(ref: str) -> str:
    for prefix, _ in INTERIM:
        if ref.startswith(prefix):
            name = ref[len(prefix):]
            return _concept(next((name[:-len(side)] for side in SIDES if name.endswith(side)), name))
    return _concept(next((ref[len(p):] for p in PREFIXES if ref.startswith(p)), ref))


def _period_of(m: re.Match[str]) -> str | None:
    """The months a flow is of; None for what is no flow of a known period."""
    for prefix, period in INTERIM:
        if m[1].startswith(prefix):
            return None if m[1].endswith(".change") else period
    return "year" if m[2] else None


def _own(run: dict[str, Any]) -> list[dict[str, Any]]:
    """The records of the company itself."""
    return [r for r in run.get("judgements", {}).get("printed_measures", []) if "company" not in r]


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
    records = _own(run)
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


def _insurer_inside(run: dict[str, Any], records: Sequence[dict[str, Any]]) -> bool:
    """The insurance liabilities of the last year recorded pass 3 % of its total assets; with no total
    assets, what is recorded counts."""
    found = sorted((r for r in records if r["measure"] == "insurance_liabilities"),
                   key=lambda r: r["fiscal_year"])
    if not found or found[-1].get("effect") == "absent":
        return False
    assets = run.get("references", {}).get("line.total_assets", {}).get("values", {})
    total = (assets.get(str(found[-1]["fiscal_year"])) or {}).get("value")
    value = found[-1].get("value")
    return total is None or value is None or Decimal(value) > INSURER_INSIDE * Decimal(total)


class _Company:
    """What the run says of the company that two figures are compared against."""

    def __init__(self, run: dict[str, Any]):
        self.records = _own(run)
        references = run.get("references", {}).values()
        latest = max((int(y) for entry in references for y in entry["values"] if y.isdigit()), default=0)
        # what the engine says of the company; a run without it is read from its records
        conditions = set(run["conditions"]) if "conditions" in run else set()
        if "conditions" not in run and _insurer_inside(run, self.records):
            conditions |= {"insurer_inside"}  # not ``add``: that word opens a finding code in the contract
        self.changes = events_for(BANK, latest, conditions)
        self.mergers = [r["first_fiscal_year"] for r in run.get("judgements", {}).get("basis_readings", [])
                        if r.get("event") == PERIMETER]
        # the PDF a record was read in -> the year of that report, as ``breaks`` reads it
        read: dict[str, dict[str, list[str]]] = {}
        for r in self.records:
            read.setdefault(str(r["fiscal_year"]), {"reports": []})["reports"].append(r["pdf_sha256"])
        self.begun = report_years({"pdf": {"years": read}})

    def of(self, measures: Sequence[str], year: int) -> list[dict[str, Any]]:
        return [r for r in self.records if r["measure"] in measures and r["fiscal_year"] == year]

    def qualifiers(self, m: re.Match[str]) -> dict[str, str]:
        out = {"perimeter": "group"}
        if m[2]:
            concept = _concept_of(m[1])
            measures = (m[1][len("printed."):],) if m[1].startswith("printed.") else BEHIND.get(concept, ())
            for record in self.of(measures, int(m[2])):
                given = record.get("qualifiers") or {}
                out.update({key: given[key] for key in BASES if key in given})
        return out

    def crossed(self, concept: str, found: list[re.Match[str]]) -> int | None:
        """The first year on the new basis, when the years of ``found`` are on two."""
        names = {concept, *BUILT_ON.get(concept, ())}
        for change in self.changes:
            if not names & set(map(_concept, change["lines"])):
                continue
            sides = []
            for m in found:
                year, begun = int(m[2]), None
                if m[1].startswith("printed."):
                    records = self.of((m[1][len("printed."):],), year)
                    begun = self.begun.get(records[0]["pdf_sha256"]) if records else None
                # of a report nobody knows the run says only the year, and the figure goes by it
                new = (year >= change["first_fiscal_year"] if begun is None
                       else on_new_basis(change["standard"], year, begun))
                sides.append((change["id"], year, new, str(year)))
            if reason := mixed(sides):
                return int(reason.rpartition(":")[2])
        years = [int(m[2]) for m in found]
        if concept not in UNCUT_BY_PERIMETER:
            return next((first for first in sorted(self.mergers) if min(years) < first <= max(years)), None)
        return None


def _blocks(text: str) -> list[tuple[int, int]]:
    """The stretches two figures are compared in: a paragraph, and a list with the line that opens it."""
    breaks = list(PARAGRAPH_BREAK.finditer(text))
    out: list[tuple[int, int]] = []
    in_list = False
    for start, end in zip([0, *(b.end() for b in breaks)], [*(b.start() for b in breaks), len(text)],
                          strict=True):
        item = bool(LIST_ITEM.match(text, start))
        continued = in_list and text.startswith("  ", start)
        if out and (continued or (item and (in_list or text[:out[-1][1]].rstrip().endswith(":")))):
            out[-1] = (out[-1][0], end)
        else:
            out.append((start, end))
        in_list = item or continued
    return out


def parent_beside_group(said: str, start: int, held: Sequence[re.Match[str]]
                        ) -> Iterator[tuple[int, list[re.Match[str]], int, bool]]:
    """The sentences of ``said`` (a block, as read) that name the parent and the group: where each starts in
    the block, its anchored figures, how many figures it holds, and whether it compares the two in words."""
    prose = list(said)
    for m in [*held, *MARKER.finditer(said)]:
        a = m.start() - start if m.re is ANCHOR else m.start()
        prose[a:a + len(m[0])] = " " * len(m[0])
    cuts = [0, *(m.end() for m in SENTENCE_END.finditer("".join(prose))), len(said)]
    for a, b in zip(cuts, cuts[1:], strict=False):
        sentence = "".join(prose[a:b])
        if not (PARENT.search(sentence) and GROUP.search(sentence)) or PART_OF.search(sentence):
            continue
        inside = [m for m in held if a <= m.start() - start < b]
        quoted = sum(1 for m in MARKER.finditer(said) if a <= m.start() < b)
        figures = len(inside) + quoted + len(TYPED.findall(sentence))
        yield a, inside, figures, bool(COMPARED.search(sentence))


def says_not_comparable(said: str) -> bool:
    return any(not OF_OTHERS.match(said, m.end()) for m in NOT_COMPARABLE.finditer(said))


def _parent_and_group(said: str, start: int, held: Sequence[re.Match[str]]) -> re.Match[str] | None:
    """The first figure of a sentence of ``said`` with two figures of the parent and the group."""
    for _, inside, figures, compared in parent_beside_group(said, start, held):
        if inside and (figures >= 2 or compared):
            return inside[0]
    return None


def _compared(company: _Company, said: str, start: int, held: Sequence[re.Match[str]]) -> list[Problem]:
    """What a block compares that cannot be compared: one problem of each sort for a concept."""
    if says_not_comparable(said):
        return []
    concepts: dict[str, list[re.Match[str]]] = {}
    for m in held:
        concepts.setdefault(_concept_of(m[1]), []).append(m)
    out = []

    def add(code: str, m: re.Match[str], message: str) -> None:
        out.append(Problem(code, m.start(), m[1], message + ": say they are not comparable, or do not put "
                           "them together"))

    for concept, found in concepts.items():
        yearly = sorted((m for m in found if m[2]), key=lambda m: (int(m[2]), m.start()))
        first = company.crossed(concept, yearly) if len(yearly) > 1 else None
        if first is not None:
            add("break_crossed", yearly[-1], f"{concept} changes basis in {first}: {yearly[0][2]} and "
                                             f"{yearly[-1][2]} are not compared")
            continue
        printed = {m[1] == "printed.cet1_ratio_printed" for m in found if _period_of(m) == "year"}
        if concept == "cet1_ratio" and len(printed) > 1:
            add("basis_mixed", found[-1], "our CET1 ratio and the one the bank prints are not one figure")
            continue
        given = [company.qualifiers(m) for m in found]
        if other := sorted({k for k in BASES if len({q[k] for q in given if k in q}) > 1}):
            add("basis_mixed", found[-1], f"{concept} is on two bases ({', '.join(other)})")
            continue
        if len({period for m in found if (period := _period_of(m))}) > 1:
            add("period_mixed", found[-1], f"{concept} of part of a year is beside that of a year")
    if not any(p.code == "basis_mixed" for p in out) and (m := _parent_and_group(said, start, held)):
        add("basis_mixed", m, "the figures of the parent and those of the group are not one")
    return out


def _within_one(spans: Sequence[tuple[int, int]], held: Sequence[re.Match[str]]
                ) -> list[tuple[int, int, list[re.Match[str]]]]:
    return [(a, b, inside) for a, b in spans if (inside := [m for m in held if a <= m.start() < b])]


def problems(text: str, visible: Callable[[int], bool], run: dict[str, Any],
             passages: Sequence[int] = ()) -> list[Problem]:
    """``visible(offset)``: whether the reader sees that character of the note. ``passages``: the offsets of
    the verified ``[dato: ...]`` markers."""
    anchors = [m for m in ANCHOR.finditer(text) if visible(m.start(3))]
    paragraphs: dict[tuple[int, int], list[re.Match[str]]] = {}
    for m in anchors:
        paragraphs.setdefault(paragraph_bounds(text, m.start()), []).append(m)
    out: list[Problem] = []
    for (start, end), held in paragraphs.items():
        out += _without_basis(text, run, held, _citations(text, start, end, visible, passages))
    heads = [0, *(m.start() for m in SECTION.finditer(text) if visible(m.start())), len(text)]
    for _, _, held in _within_one(list(zip(heads, heads[1:], strict=False)), anchors):
        prices = [m for m in held if m[1] in PRICES]
        if prices and not any(m[1] in RETURNS and _has_value(run, m) for m in held):
            out.append(Problem("price_without_rote", prices[0].start(), prices[0][1],
                               f"a price to tangible book is read beside the return on it: use {ROTE} in the "
                               "same section"))
    company = _Company(run)
    for start, end, held in _within_one(_blocks(text), anchors):
        # as read: what the reader does not see says nothing, but the marks of the anchors stay in place
        said = "".join(c if visible(start + i) or c == "\n" else " " for i, c in enumerate(text[start:end]))
        out += _compared(company, said, start, held)
    return sorted(out, key=lambda p: p.at)
