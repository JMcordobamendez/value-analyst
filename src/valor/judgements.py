"""The judgements of a note and the evidence behind each (spec, "Qualitative research": source tiers
and the evidence rule for judgements). Rule 7 of ``check-note``.

A judgement the note states (a moat source present, the moat, the Lynch category, a Fisher point, an
assessment of the management, the owner type, a Stoic virtue, a promise set against its result, the
voice of customers or employees, a captive finance arm) carries a marker with its sources::

    [juicio: foso.intangibles=presente; fuentes: 0000320193-23-000106, web-1a2b3c4d5e6f]
    «a quoted passage» [cita: web-1a2b3c4d5e6f, <where>] [juicio: fisher.p03=si; fuentes: web-1a2b3c4d5e6f]
    [juicio: voz.clientes=mixta; fuentes: web-aaaaaaaaaaaa, web-bbbbbbbbbbbb; muestra=120]

The sources are the documents and snapshots of the run: a stored filing is tier A, a snapshot has the
tier it was registered with. What is checked here is what the tiers allow, never what the sources say
(that is the interrogation's): a judgement that needs evidence needs an A source, or two independent B/C
sources (two hosts, each with its date) one of them C; otherwise it carries «evidencia débil», and one
that rests on the company's word alone (B) carries «según la empresa». A D source (reviews, forums)
supports or contradicts but never stands alone, except in a pattern of the voice of customers or
employees, which states its sample (``muestra=N``) and draws on two sites at least; a D source quoted
anywhere else is opinion stated as fact. A promise names where it was made (the company's word: any
tier) and is set against its result, an engine figure of the same paragraph; the Lynch category is
justified from the data, likewise. A source older than three years carries «fuente antigua». A Fisher point
answered ``si`` or ``no`` quotes a passage with its ``[cita: …]`` in its own paragraph (an engine figure is
not a passage); with none it is ``no_lo_se`` (spec).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from valor.analysis import LYNCH_CATEGORIES
from valor.citations import QUOTED
from valor.kinds import SPECS

MARKER = re.compile(r"\[juicio:([^\]\n]*)\]")
STRAY_MARKER = re.compile(r"\[\s*juicio\b[^\]\n]*(?:\]|$)", re.M | re.I)
ANCHOR_OPEN = re.compile(r"<!--valor:[^>]*-->")
CITED = re.compile(r"\[cita:\s*([^,\]\n]+)")
PARAGRAPH_BREAK = re.compile(r"(?:\r\n|\r(?!\n)|\n)[ \t]*(?:\r\n|\r(?!\n)|\n)")

PRESENCE = ("presente", "ausente", "no_lo_se")
ASSESSMENT = ("favorable", "desfavorable", "mixta", "no_lo_se")
UNKNOWN = "no_lo_se"
MOAT_SOURCES = ("intangibles", "costes_de_cambio", "efecto_red", "ventaja_en_costes", "escala_eficiente")
FISHER_POINTS = ("p01", "p02", "p03", "p04", "p05", "p06", "p07", "p08", "p09", "p10", "p11", "p12", "p13",
                 "p14", "p15")  # Fisher's fifteen points, in his order
# A property company's note marks its own judgements (spec of real estate, F1): those of each business its
# kind names, compulsory there and refused in any other note.
BUSINESS_KEYS = {kind: spec.judgement_keys for kind, spec in SPECS.items() if spec.judgement_keys}
VIRTUES = ("sabiduria", "justicia", "valor", "templanza")
MANAGEMENT = ("historial", "dichos_y_hechos", "vision", "alineamiento", "capital")

# Every key a marker may use, with its values. The skill's template and research guide name the same
# keys (tests/test_skill_contract.py).
KEYS: dict[str, tuple[str, ...]] = {
    **{f"foso.{s}": PRESENCE for s in MOAT_SOURCES},
    "foso": ("ninguno", "estrecho", "amplio", UNKNOWN),
    "foso.confianza": ("alta", "media", "baja"),
    "lynch": (*LYNCH_CATEGORIES, UNKNOWN),
    **{f"fisher.{p}": ("si", "no", UNKNOWN) for p in FISHER_POINTS},
    **{f"direccion.{m}": ASSESSMENT for m in MANAGEMENT},
    **{key: ASSESSMENT for keys in BUSINESS_KEYS.values() for key in keys},
    "partes.valoracion": ASSESSMENT,
    # a bank's two judgements have words of their own
    "banca.provisiones": ("prudentes", "justas", "insuficientes", UNKNOWN),
    "banca.depositos": ("estables", "mixtos", "volatiles", UNKNOWN),
    "seguros.reservas": ("prudentes", "justas", "insuficientes", UNKNOWN),  # its own scale
    "propiedad": ("fundador", "familiar", "estado", "financiero", "dispersa", UNKNOWN),
    **{f"virtud.{v}": ASSESSMENT for v in VIRTUES},
    "promesa": ("cumplida", "incumplida", "parcial", "pendiente"),
    "voz.clientes": ASSESSMENT,
    "voz.empleados": ASSESSMENT,
    # a limitation of the engine's figures: a material captive finance arm distorts leverage and EV
    "limite.financiera_cautiva": ("material", "no_material", UNKNOWN),
}
# The values that state something and so need evidence (spec: "a moat source rated present, a
# management assessment, or a Fisher point answered"); the rest say «no» or «no lo sé».
NO_EVIDENCE = {UNKNOWN, "ausente", "ninguno", "alta", "media", "baja", "pendiente"}
FROM_DATA = ("lynch", "promesa")  # justified from the engine's figures: an anchor in the paragraph
VOICE = ("voz.clientes", "voz.empleados")
# A note whose run has parts marks these two too (spec of the sum of the parts, F); the second, any note may.
PARTS_KEYS = ("partes.valoracion", "limite.financiera_cautiva")
LENDER_VALUE = {"none": "no_material", "unknown": UNKNOWN}  # what each answer about lenders (A) lets it say
WEAK, COMPANY, OLD = "evidencia débil", "según la empresa", "fuente antigua"
QUALIFIERS = (WEAK, COMPANY, OLD)
MIN_SAMPLE = 30  # reviews: a pattern read in fewer is an anecdote
MIN_VOICE_SITES = 2


@dataclass(frozen=True)
class Problem:
    code: str
    at: int  # the offset in the note
    token: str
    message: str


@dataclass(frozen=True)
class Marker:
    start: int
    end: int
    key: str
    value: str
    sources: tuple[str, ...]
    qualifiers: tuple[str, ...]
    sample: int | None


SECOND_LEVEL = ("co", "com", "org", "net", "gov", "ac", "edu")  # co.uk, com.au, ac.jp...


def _host(url: str | None) -> str:
    """The registrable domain of the address, the unit of independence: www.reuters.com and
    uk.reuters.com are one source, and so are ir.acme.com and blog.acme.com (no public-suffix list: the
    last two labels, three when the second-to-last is a common second-level label before a country code)."""
    try:
        host = (urlsplit(url or "").hostname or "").lower()
    except ValueError:  # an address that does not parse has no host
        host = ""
    labels = host.split(".")
    keep = 3 if len(labels) >= 3 and labels[-2] in SECOND_LEVEL and len(labels[-1]) == 2 else 2
    return ".".join(labels[-keep:])


def _parts_of(run: dict[str, Any]) -> list[dict[str, Any]]:
    return (run.get("judgements") or {}).get("group_parts") or []


def _all_stated(run: dict[str, Any]) -> bool:
    """Whether every part with a value of its own has the one the company declares."""
    methods = {e.get("method") for e in _parts_of(run) if not e.get("own") and e.get("method") != "book"}
    return methods == {"stated"}


def keys_of(run: dict[str, Any]) -> tuple[str, ...]:
    """The judgements of the businesses the run says the company has, and of its parts; none for a general
    one with no parts, or for a run written before it said the kind."""
    kind = run.get("kind") or {}
    found = tuple(key for business, keys in BUSINESS_KEYS.items()
                  if business in (kind.get("kind"), kind.get("also")) for key in keys)
    return found + (PARTS_KEYS if _parts_of(run) else ())


def tiers_of(run: dict[str, Any]) -> dict[str, tuple[str, str, bool | None]]:
    """``id -> (tier, host, stale)`` for every source of the run: a stored filing is tier A, unless its
    text is not stored (then it is no source)."""
    out: dict[str, tuple[str, str, bool | None]] = {
        d["id"]: ("A", _host(d.get("url")), False) for d in run.get("documents", [])
        if not ("text_sha256" in d and d["text_sha256"] is None)}  # a text nobody can read backs nothing
    for s in run.get("snapshots", []):
        out[s["id"]] = (str(s.get("tier")), _host(s.get("url")), s.get("stale"))
    return out


def parse(body: str, start: int, end: int) -> Marker | str:
    """The marker, or what is wrong with it."""
    head, *parts = [p.strip() for p in body.split(";")]
    key, eq, value = head.partition("=")
    if not eq:
        return "the marker starts with <key>=<value> (foso.intangibles=presente)"
    sources: tuple[str, ...] = ()
    qualifiers: list[str] = []
    sample = None
    for part in parts:
        if part.startswith("fuentes:"):
            sources = tuple(s.strip() for s in part[len("fuentes:"):].split(",") if s.strip())
        elif part.startswith("muestra="):
            digits = part[len("muestra="):].strip()
            if not digits.isascii() or not digits.isdecimal():
                return f"muestra= takes a whole number of reviews, not {digits!r}"
            sample = int(digits)
        elif part in QUALIFIERS:
            qualifiers.append(part)
        else:
            return (f"{part!r} is not a part of a marker: fuentes: <ids>, muestra=<N>, or one of "
                    + ", ".join(QUALIFIERS))
    return Marker(start, end, key.strip(), value.strip(), sources, tuple(qualifiers), sample)


def paragraph_bounds(text: str, at: int) -> tuple[int, int]:
    """The paragraph of ``text`` that holds ``at``: from the break before it to the break after it."""
    before = [m.end() for m in PARAGRAPH_BREAK.finditer(text, 0, at)]
    after = PARAGRAPH_BREAK.search(text, at)
    return (before[-1] if before else 0), (after.start() if after else len(text))


def _strong(tiers: list[tuple[str, str]]) -> bool:
    """An A source, or two B/C sources from two hosts, one of them C."""
    if any(t == "A" for t, _ in tiers):
        return True
    hosts = {h for t, h in tiers if t in ("B", "C")}
    return len(hosts) >= 2 and any(t == "C" for t, _ in tiers)


def _wrong_kind(key: str) -> str:
    """Why a judgement of another kind is refused; the sentence of a property company is the one it had."""
    owner = next(spec for spec in SPECS.values() if key in spec.judgement_keys)
    if owner.block == "real_estate":
        return (f"{key} is a judgement of a property company: the run does not say this company has that "
                "business")
    return f"{key} is a judgement of the kind {owner.id}: the run does not say this company is one"


def check(text: str, run: dict[str, Any], visible,
          passages: Sequence[int] = ()) -> tuple[list[Marker], list[Problem]]:
    """Every marker of the note that the reader sees (``visible(offset)``), and the problems of each;
    and every quotation of a D source that is not in a paragraph of the voice of customers or
    employees (opinion stated as fact). ``passages`` are the offsets of the ``[dato: ...]`` markers
    whose passage is verified: they support a Fisher point as a quotation with its citation does."""
    known = tiers_of(run)
    theirs = keys_of(run)
    of_a_business = {key for keys in BUSINESS_KEYS.values() for key in keys}
    parts = _parts_of(run)
    lender = parts[0].get("lender") if parts else None
    markers: list[Marker] = []
    problems: list[Problem] = []
    for m in MARKER.finditer(text):
        if not visible(m.start()):
            continue
        found = parse(m[1], m.start(), m.end())
        if isinstance(found, str):
            problems.append(Problem("judgement_malformed", m.start(), m[0][:80], found))
            continue
        markers.append(found)
        if found.key in of_a_business and found.key not in theirs:
            problems.append(Problem("judgement_wrong_kind", found.start, m[0][:80], _wrong_kind(found.key)))
        if found.key == "partes.valoracion" and found.key not in theirs:
            problems.append(Problem("judgement_wrong_kind", found.start, m[0][:80],
                                    f"{found.key} has nothing to judge: the run has no parts"))
        problems += _problems(found, m[0], text, known)
        if (found.key == "partes.valoracion" and found.value == "favorable" and _all_stated(run)
                and COMPANY not in found.qualifiers):
            problems.append(Problem("judgement_company_only", found.start, m[0][:80],
                                    "every value of the parts is declared by the company: the judgement "
                                    f"carries «{COMPANY}»"))
        if (found.key == "limite.financiera_cautiva" and lender in LENDER_VALUE
                and found.value != LENDER_VALUE[lender]):
            problems.append(Problem("judgement_lender_disagrees", found.start, m[0][:80],
                                    f"`valor group-part` was told «lender {lender}»: the note says "
                                    f"{LENDER_VALUE[lender]}, or the answer is recorded again"))
        if found.key.startswith("fisher.") and found.value in KEYS.get(found.key, ()) \
                and found.value != UNKNOWN:
            start, end = paragraph_bounds(text, found.start)  # spec: no cited passage, no «sí»/«no»
            quoted = any(visible(q.start("cita")) for q in QUOTED.finditer(text, start, end)) \
                or any(start <= at < end for at in passages)
            shared = any(o.start() != m.start() and visible(o.start())
                         and o[1].strip().startswith("fisher.") for o in MARKER.finditer(text, start, end))
            if shared:  # one passage per point: a paragraph holds one Fisher marker
                problems.append(Problem("fisher_uncited", found.start, m[0][:80],
                                        "a paragraph holds one Fisher point: give each point its own "
                                        "paragraph, with the passage it quotes and its [cita: ...] or "
                                        "[dato: ...; «...»]"))
            elif not quoted:
                problems.append(Problem("fisher_uncited", found.start, m[0][:80],
                                        "a Fisher point answered si or no quotes a passage in its "
                                        "paragraph, with its [cita: ...] or as [dato: ...; «...»] (an "
                                        "engine figure is not a passage); otherwise it is no_lo_se"))
    for m in STRAY_MARKER.finditer(text):
        if visible(m.start()) and not MARKER.match(text, m.start()):
            problems.append(Problem("judgement_malformed", m.start(), m[0][:80],
                                    "a judgement is [juicio: <key>=<value>; fuentes: <ids>] on one line"))
    voices = [paragraph_bounds(text, mk.start) for mk in markers if mk.key in VOICE]
    for m in CITED.finditer(text):
        ident = m[1].strip()
        if visible(m.start()) and known.get(ident, ("",))[0] == "D" and not any(
                a <= m.start() < b for a, b in voices):
            problems.append(Problem("opinion_as_fact", m.start(), m[0][:80],
                                    f"{ident} is a review or a forum (tier D): it is opinion, quoted only in "
                                    "a pattern of the voice of customers or employees ([juicio: voz.…])"))
    return markers, problems


def _problems(mk: Marker, token: str, text: str, known: dict[str, tuple[str, str, bool | None]]
              ) -> list[Problem]:
    def problem(code: str, message: str) -> Problem:
        return Problem(code, mk.start, token[:80], message)

    if mk.key not in KEYS:
        return [problem("judgement_unknown", f"{mk.key!r} is not a judgement of the template "
                                             "(see valor.judgements.KEYS)")]
    if mk.value not in KEYS[mk.key]:
        return [problem("judgement_unknown", f"{mk.key} takes one of {', '.join(KEYS[mk.key])}, "
                                             f"not {mk.value!r}")]
    out = [problem("judgement_unknown_source", f"{s!r} is neither a document nor a snapshot of this run")
           for s in mk.sources if s not in known]
    if out:
        return out
    cited = [known[s] for s in mk.sources]
    if mk.key in FROM_DATA and mk.value not in NO_EVIDENCE:
        start, end = paragraph_bounds(text, mk.start)
        if not ANCHOR_OPEN.search(text, start, end):
            code = "promise_without_result" if mk.key == "promesa" else "lynch_without_figures"
            out.append(problem(code, "set it against the engine's figures: a {{valor:...}} reference in "
                                     "the same paragraph"))
    if mk.key in VOICE:
        sites = {h for t, h, _ in cited if t == "D"}
        if mk.sample is None or mk.sample < MIN_SAMPLE:
            out.append(problem("voice_sample", f"a pattern of reviews states its sample (muestra=N), "
                                               f"{MIN_SAMPLE} reviews at least"))
        if len(sites) < MIN_VOICE_SITES:
            out.append(problem("voice_one_site", f"a pattern of reviews is read on {MIN_VOICE_SITES} sites "
                                                 "at least, not one"))
    elif mk.key == "promesa":  # what was promised is the company's word (B is its source); the result,
        if mk.value not in NO_EVIDENCE and not cited:  # the engine's figure in the paragraph
            out.append(problem("judgement_without_source", "a promise names where it was made"))
        elif cited and all(t == "D" for t, _, _ in cited):
            out.append(problem("judgement_d_alone", "reviews and forums (D) never stand alone: a promise "
                                                    "names where the company made it"))
    elif mk.value not in NO_EVIDENCE and mk.key != "lynch":
        out += _evidence(mk, cited, problem)
    if any(stale for _, _, stale in cited) and OLD not in mk.qualifiers:
        out.append(problem("judgement_stale_source", f"a source older than three years carries «{OLD}»"))
    return out


def _evidence(mk: Marker, cited: list[tuple[str, str, bool | None]], problem) -> list[Problem]:
    """The evidence rule for a judgement that states something. A web source without a date is weak: it
    counts toward neither half of the rule (spec: every web source shows its date)."""
    if not cited:
        return [problem("judgement_without_source", "a judgement that states something names its "
                                                    "sources (fuentes: <ids>)")]
    standing = [(t, h) for t, h, _ in cited if t != "D"]
    dated = [(t, h) for t, h, stale in cited if t != "D" and stale is not None]
    if not standing:
        return [problem("judgement_d_alone", "reviews and forums (D) never stand alone behind a "
                                             "judgement: they support or contradict an A, B or C source")]
    if all(t == "B" for t, _ in standing):
        return [] if COMPANY in mk.qualifiers else [problem(
            "judgement_company_only", f"it rests on the company's word alone (B): it carries «{COMPANY}»")]
    if not _strong(dated) and WEAK not in mk.qualifiers:
        return [problem("judgement_weak", f"an A source, or two independent dated B/C sources one of them C, "
                                          f"or «{WEAK}»")]
    return []
