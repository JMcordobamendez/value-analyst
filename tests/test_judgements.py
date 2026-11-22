"""Rule 7: a judgement of the note names its sources, and their tiers allow what it states (spec,
"Qualitative research": source tiers and the evidence rule). Each seeded failure is seen to reject."""

import pytest

from valor.judgements import KEYS, MIN_SAMPLE, check, parse
from valor.notecheck import check_note

FILING = "0000320193-23-000106"
RUN = {
    "documents": [{"id": FILING, "url": "https://www.sec.gov/Archives/aapl-20230930.htm"}],
    "snapshots": [
        {"id": "web-b00000000001", "tier": "B", "url": "https://investor.example.com/call", "stale": False},
        {"id": "web-b00000000002", "tier": "B", "url": "https://www.example.com/deck", "stale": False},
        {"id": "web-c00000000001", "tier": "C", "url": "https://press.example.org/a", "stale": False},
        {"id": "web-c00000000002", "tier": "C", "url": "https://press.example.org/b", "stale": False},
        {"id": "web-c00000000003", "tier": "C", "url": "https://trade.example.net/c", "stale": False},
        {"id": "web-c0000000old0", "tier": "C", "url": "https://old.example.net/c", "stale": True},
        {"id": "web-c00000000nod", "tier": "C", "url": "https://undated.example.io/c", "stale": None},
        {"id": "web-d00000000001", "tier": "D", "url": "https://reviews.example.com/x", "stale": False},
        {"id": "web-d00000000002", "tier": "D", "url": "https://forum.example.org/y", "stale": False},
    ]}
ANCHOR = "<!--valor:line.revenue@2023-->383.285,0 M USD ✓<!--/valor-->"


def codes(text, run=RUN):
    return [p.code for p in check(text, run, lambda at: True)[1]]


@pytest.mark.parametrize("marker", [
    f"[juicio: foso.intangibles=presente; fuentes: {FILING}]",  # an A source
    "[juicio: foso.intangibles=presente; fuentes: web-b00000000001, web-c00000000003]",  # B and C, two hosts
    "[juicio: foso.intangibles=presente; fuentes: web-c00000000001, web-c00000000003]",
    "[juicio: foso.intangibles=presente; fuentes: web-b00000000001; según la empresa]",
    "[juicio: foso.intangibles=presente; fuentes: web-c00000000001; evidencia débil]",
    "[juicio: foso.intangibles=presente; fuentes: web-c00000000001, web-d00000000001; evidencia débil]",
    "[juicio: foso.efecto_red=ausente]",  # «no» needs no source
    "[juicio: fisher.p07=no_lo_se]",
    "[juicio: foso.confianza=media]",
    "[juicio: promesa=pendiente; fuentes: web-b00000000001]",
    "[juicio: foso.intangibles=presente; fuentes: web-c0000000old0, " + FILING + "; fuente antigua]",
    "[juicio: foso.intangibles=presente; fuentes: web-c00000000001, web-c00000000nod; evidencia débil]",
    f"[juicio: limite.financiera_cautiva=material; fuentes: {FILING}]",  # the segment note of the 10-K
    f"[juicio: limite.financiera_cautiva=no_material; fuentes: {FILING}]",
    "[juicio: limite.financiera_cautiva=no_lo_se]",
])
def test_a_judgement_its_sources_allow_passes(marker):
    assert codes(f"Texto. {marker}\n") == []


@pytest.mark.parametrize("marker, code", [
    ("[juicio: limite.financiera_cautiva=material; fuentes: web-b00000000001]", "judgement_company_only"),
    ("[juicio: limite.financiera_cautiva=material]", "judgement_without_source"),
    ("[juicio: limite.financiera_cautiva=grande]", "judgement_unknown"),
    # spec: «a moat rated present on a single B source»
    ("[juicio: foso.intangibles=presente; fuentes: web-b00000000001]", "judgement_company_only"),
    ("[juicio: foso.intangibles=presente; fuentes: web-b00000000001, web-b00000000002]",
     "judgement_company_only"),
    ("[juicio: foso.intangibles=presente; fuentes: web-c00000000001]", "judgement_weak"),
    # the same host twice is one source
    ("[juicio: foso.intangibles=presente; fuentes: web-c00000000001, web-c00000000002]", "judgement_weak"),
    # spec: «a D-tier review pattern … standing alone behind a moat»
    ("[juicio: foso.costes_de_cambio=presente; fuentes: web-d00000000001, web-d00000000002]",
     "judgement_d_alone"),
    ("[juicio: foso.costes_de_cambio=presente; fuentes: web-d00000000001; evidencia débil]",
     "judgement_d_alone"),
    ("[juicio: direccion.capital=favorable]", "judgement_without_source"),
    ("[juicio: foso.marca=presente; fuentes: " + FILING + "]", "judgement_unknown"),
    ("[juicio: foso=enorme; fuentes: " + FILING + "]", "judgement_unknown"),
    ("[juicio: fisher.p16=si; fuentes: " + FILING + "]", "judgement_unknown"),
    ("[juicio: foso.intangibles presente]", "judgement_malformed"),
    ("[juicio: foso.intangibles=presente; fuentes: " + FILING + "; seguro]", "judgement_malformed"),
    ("[juicio: foso.intangibles=presente; fuentes: web-c0000000old0, " + FILING + "]",
     "judgement_stale_source"),
    # a web source without a date does not count: one dated C and one undated C are weak
    ("[juicio: foso.intangibles=presente; fuentes: web-c00000000001, web-c00000000nod]", "judgement_weak"),
])
def test_a_judgement_its_sources_do_not_allow_is_a_finding(marker, code):
    assert codes(f"Texto. {marker}\n") == [code]


def test_a_promise_is_set_against_its_result_in_the_same_paragraph():
    # spec: «a management promise quoted without the later result it is set against»
    marker = "[juicio: promesa=cumplida; fuentes: web-b00000000001]"
    assert codes(f"Prometió crecer. {marker}\n") == ["promise_without_result"]
    assert codes(f"Prometió crecer. {marker}\n\nLas ventas fueron {ANCHOR}.\n") == ["promise_without_result"]
    assert codes(f"Prometió crecer y las ventas fueron {ANCHOR}. {marker}\n") == []
    assert codes(f"Prometió crecer y las ventas fueron {ANCHOR}. [juicio: promesa=cumplida]\n") == [
        "judgement_without_source"]


def test_the_lynch_category_is_justified_from_the_figures():
    assert codes("Es una estable. [juicio: lynch=stalwart]\n") == ["lynch_without_figures"]
    assert codes(f"Con ventas de {ANCHOR}, es una estable. [juicio: lynch=stalwart]\n") == []
    assert codes("[juicio: lynch=no_lo_se]\n") == []


def test_a_pattern_of_reviews_states_its_sample_and_reads_two_sites():
    two = "fuentes: web-d00000000001, web-d00000000002"
    assert codes(f"[juicio: voz.clientes=mixta; {two}; muestra={MIN_SAMPLE}]\n") == []
    assert codes(f"[juicio: voz.clientes=mixta; {two}]\n") == ["voice_sample"]
    assert codes(f"[juicio: voz.clientes=mixta; {two}; muestra={MIN_SAMPLE - 1}]\n") == ["voice_sample"]
    assert codes("[juicio: voz.empleados=favorable; fuentes: web-d00000000001; muestra=200]\n") == [
        "voice_one_site"]


def test_a_review_quoted_outside_a_pattern_of_the_voice_is_opinion_stated_as_fact():
    # spec: «a D-tier review pattern stated as fact»
    quote = "«el servicio es el mejor del mercado sin ninguna duda» [cita: web-d00000000001]"
    assert codes(f"El servicio es el mejor. {quote}\n") == ["opinion_as_fact"]
    voice = "[juicio: voz.clientes=favorable; fuentes: web-d00000000001, web-d00000000002; muestra=80]"
    assert codes(f"Los clientes lo elogian. {quote} {voice}\n") == []
    assert codes(f"Los clientes lo elogian. {voice}\n\nEs el mejor. {quote}\n") == ["opinion_as_fact"]


def test_a_marker_in_a_comment_is_not_read():
    assert check("<!-- [juicio: foso=enorme] -->\n", RUN, lambda at: at > 30) == ([], [])


def test_the_marker_is_parsed_into_its_parts():
    found = parse(" voz.clientes=mixta; fuentes: a, b ; muestra=40; evidencia débil", 0, 10)
    assert (found.key, found.value, found.sources, found.sample, found.qualifiers) == (
        "voz.clientes", "mixta", ("a", "b"), 40, ("evidencia débil",))


def test_every_key_has_values_and_fisher_has_fifteen_points():
    assert all(KEYS.values())
    assert sorted(k for k in KEYS if k.startswith("fisher.")) == [f"fisher.p{n:02d}" for n in range(1, 16)]
    assert len([k for k in KEYS if k.startswith("foso.") and k != "foso.confianza"]) == 5


def test_check_note_reports_rule_7_and_the_digits_of_the_ids_are_not_figures():
    run = {**RUN, "tables": {}, "order": [], "references": {}}
    good = check_note(f"Texto [juicio: foso.intangibles=presente; fuentes: {FILING}].\n", run)
    assert good.ok and good.counts["judgements"] == 1 and good.counts["uncited"] == 0
    bad = check_note("Texto [juicio: foso.intangibles=presente; fuentes: web-b00000000001].\n", run)
    assert [(f.rule, f.code, f.line) for f in bad.findings] == [(7, "judgement_company_only", 1)]
    broken = check_note("Texto [juicio: foso.intangibles presente 2023].\n", run)
    assert [(f.rule, f.code) for f in broken.findings] == [(7, "judgement_malformed")]


def _run_with(*urls):
    return {"documents": [], "snapshots": [
        {"id": f"web-{n}", "tier": t, "url": u, "stale": False} for n, (t, u) in enumerate(urls)]}


@pytest.mark.parametrize("urls", [
    [("C", "https://www.reuters.com/a"), ("C", "https://uk.reuters.com/b")],
    [("C", "https://www.reuters.com/a"), ("C", "https://reuters.com/b")],
    [("C", "https://news.bbc.co.uk/a"), ("C", "https://www.bbc.co.uk/b")],
    [("B", "https://ir.acme.com/a"), ("C", "https://blog.acme.com/b")],
    [("B", "https://a.acme.com.au/a"), ("C", "https://b.acme.com.au/b")],
])
def test_pages_of_one_registrable_domain_are_one_source(urls):
    run = _run_with(*urls)
    text = "[juicio: foso.intangibles=presente; fuentes: web-0, web-1]\n"
    assert [p.code for p in check(text, run, lambda at: True)[1]] == ["judgement_weak"]


def test_different_registrable_domains_are_independent_even_under_a_shared_suffix():
    run = _run_with(("C", "https://news.bbc.co.uk/a"), ("B", "https://www.acme.co.uk/b"))
    text = "[juicio: foso.intangibles=presente; fuentes: web-0, web-1]\n"
    assert check(text, run, lambda at: True)[1] == []


@pytest.mark.parametrize("marker", [
    "[Juicio: foso.intangibles=presente]", "[JUICIO: foso.intangibles=presente]",
    "[ juicio: foso.intangibles=presente]", "[juicio foo]",
    "[juicio: foso.intangibles=presente;\nfuentes: x]",
])
def test_a_marker_spelled_otherwise_or_broken_is_malformed_not_skipped(marker):
    assert codes(f"Texto {marker}\n") == ["judgement_malformed"]
    run = {**RUN, "tables": {}, "order": [], "references": {}}
    assert not check_note(f"Texto {marker}\n", run).ok


def test_a_promise_backed_only_by_reviews_is_a_finding():
    marker = "[juicio: promesa=cumplida; fuentes: web-d00000000001]"
    assert codes(f"Prometió y las ventas fueron {ANCHOR}. {marker}\n") == ["judgement_d_alone"]


def test_a_sample_written_in_other_digits_is_malformed():
    two = "fuentes: web-d00000000001, web-d00000000002"
    assert codes(f"[juicio: voz.clientes=mixta; {two}; muestra=３０]\n") == ["judgement_malformed"]


def test_a_document_with_no_stored_text_is_not_a_source_of_a_judgement():
    sha = "a" * 64
    run = {**RUN, "documents": [*RUN["documents"], {
        "id": sha, "kind": "pdf_report", "url": f"pdf:{sha}", "text_path": None, "text_sha256": None}]}
    marker = f"[juicio: foso.intangibles=presente; fuentes: {sha}, {FILING}]"
    assert codes(f"Texto. {marker}\n", run) == ["judgement_unknown_source"]
    assert codes(f"Texto. [juicio: foso.intangibles=presente; fuentes: {FILING}]\n", run) != [
        "judgement_unknown_source"]


def test_a_document_whose_address_does_not_parse_has_no_host_and_does_not_crash():
    from valor.judgements import tiers_of

    run = {"documents": [{"id": "A1", "kind": "pdf_report", "url": "http://[abc/x.pdf"}], "snapshots": []}
    assert tiers_of(run) == {"A1": ("A", "", False)}


FISHER_SI = f"[juicio: fisher.p02=si; fuentes: {FILING}]"
FISHER_QUOTE = f"«Fiscal 2027 will be a transition year» [cita: {FILING}, 3.1.1]"


def test_a_fisher_point_answered_without_a_cited_passage_is_a_finding():
    # spec l. 91-92: «A Fisher point with no cited passage defaults to "no lo sé"»
    assert codes(f"Lanza productos. {FISHER_SI}\n") == ["fisher_uncited"]
    assert codes(f"Lanza productos. {FISHER_SI.replace('=si', '=no')}\n") == ["fisher_uncited"]


def test_a_fisher_point_with_a_cited_passage_in_its_paragraph_passes():
    assert codes(f"Lanza productos, {FISHER_QUOTE}. {FISHER_SI}\n") == []
    assert codes(f"{FISHER_SI} Lanza productos, {FISHER_QUOTE}.\n") == []  # the quote may follow the marker


def test_a_fisher_point_that_is_no_lo_se_needs_no_cited_passage():
    assert codes("No lo sé. [juicio: fisher.p02=no_lo_se]\n") == []


def test_an_engine_anchor_alone_is_not_a_cited_passage():
    assert codes(f"Las ventas fueron {ANCHOR}. {FISHER_SI}\n") == ["fisher_uncited"]


def test_a_citation_in_another_paragraph_or_in_a_comment_does_not_count_for_a_fisher_point():
    assert codes(f"Dice {FISHER_QUOTE}.\n\nLanza productos. {FISHER_SI}\n") == ["fisher_uncited"]
    hidden = f"Lanza <!-- {FISHER_QUOTE} --> productos. {FISHER_SI}\n"
    start = hidden.index("<!--")
    end = hidden.index("-->")
    assert [p.code for p in check(hidden, RUN, lambda at: not start <= at <= end)[1]] == ["fisher_uncited"]


def test_only_a_fisher_key_needs_the_cited_passage():
    assert codes(f"Es amplio. [juicio: foso.intangibles=presente; fuentes: {FILING}]\n") == []


def test_a_fisher_point_with_an_unknown_source_is_still_a_finding():
    quote = "«a passage» [cita: web-zzzzzzzzzzzz]"
    assert codes(f"Dice {quote}. [juicio: fisher.p01=si; fuentes: web-zzzzzzzzzzzz]\n") == [
        "judgement_unknown_source"]


def _fisher(n, value="si"):
    return f"[juicio: fisher.p{n:02d}={value}; fuentes: {FILING}]"


@pytest.mark.parametrize("shape", [
    "Alfa. {a}\nBeta {q}. {b}\n",  # one paragraph
    "- Alfa. {a}\n- Beta {q}. {b}\n",  # list items
    "> Alfa. {a}\n> Beta {q}. {b}\n",  # blockquote lines
    "| Alfa | {a} |\n| Beta {q} | {b} |\n",  # a pipe table, one point per row
])
def test_two_fisher_points_in_one_paragraph_do_not_share_one_citation(shape):
    text = shape.format(a=_fisher(1), b=_fisher(2), q=FISHER_QUOTE)
    assert "fisher_uncited" in codes(text)


def test_a_fisher_point_alone_in_its_paragraph_with_its_own_citation_passes_beside_another():
    text = f"Alfa {FISHER_QUOTE}. {_fisher(1)}\n\nBeta {FISHER_QUOTE}. {_fisher(2)}\n"
    assert codes(text) == []


def test_a_bare_citation_or_the_text_the_engine_writes_is_not_a_quoted_passage():
    assert codes(f"Alfa [cita: {FILING}, 3.1]. {FISHER_SI}\n") == ["fisher_uncited"]
    footnote = "Cada fuente se cita [cita: <id>, <lugar>].\nAlfa. " + FISHER_SI + "\n"
    assert codes(footnote) == ["fisher_uncited"]


def test_a_lone_carriage_return_ends_the_paragraph():
    assert codes(f"Dice {FISHER_QUOTE}.\r\rLanza. {FISHER_SI}\n") == ["fisher_uncited"]


def test_a_citation_in_a_later_paragraph_does_not_count():
    assert codes(f"Lanza. {FISHER_SI}\n\nDice {FISHER_QUOTE}.\n") == ["fisher_uncited"]


def test_a_windows_line_end_is_one_break_not_a_paragraph():
    assert codes(f"Dice {FISHER_QUOTE}.\r\nLanza. {FISHER_SI}\r\n") == []
    assert codes(f"Dice {FISHER_QUOTE}.\r\n\r\nLanza. {FISHER_SI}\r\n") == ["fisher_uncited"]


def test_a_short_quotation_without_its_citation_is_not_a_passage():
    assert codes(f"Dice «muy bueno». {FISHER_SI}\n") == ["fisher_uncited"]


def test_two_points_in_one_paragraph_get_their_own_message():
    found = check(f"Alfa {FISHER_QUOTE}. {_fisher(1)} {_fisher(2)}\n", RUN, lambda at: True)[1]
    assert [p.code for p in found] == ["fisher_uncited", "fisher_uncited"]
    assert all("its own paragraph" in p.message and "quotes a passage" not in p.message for p in found)
    [lone] = check(f"Alfa. {_fisher(1)}\n", RUN, lambda at: True)[1]
    assert "quotes a passage" in lone.message
