"""A register's tagged page printed by page blocks, and only the page of the company and close asked."""

from __future__ import annotations

import base64
import socket
from dataclasses import replace
from datetime import date

import httpx
import pymupdf
import pytest
from weasyprint.urls import URLFetcher

from valor.pdf import register
from valor.pdf.fetch import PdfFetchError

LEI = "TESTLEI0000000000001"
OTHER_LEI = "TESTLEI0000000000002"
NAME, TAX_ID = "Banco Inventado, S.A.", "A-00000000"
CLOSE = date(2025, 12, 31)
ADDRESS = "https://www.cnmv.es/doc?e=1"
BLOCK = ('<div class="pageView" style="width:{w}pt;height:{h}pt;position:relative">'
         '<p style="margin:0">block {n}</p></div>')


@pytest.fixture(autouse=True)
def sockets(monkeypatch):
    """No test of this file reaches a network. An attempt is refused and also fails the test, because the
    module turns a refused connection into an error of its own that a test may be expecting."""
    tried: list[object] = []

    def refuse(*args, **kwargs):
        tried.append(args)
        raise OSError("a test opens no socket")

    for holder, name in ((socket.socket, "connect"), (socket.socket, "connect_ex"),
                         (socket, "create_connection"), (socket, "getaddrinfo")):
        monkeypatch.setattr(holder, name, refuse)
    yield tried
    assert not tried, "a test tried to open a real socket"


def test_the_guard_refuses_a_socket_and_remembers_it(sockets):
    with pytest.raises(register.RegisterError):
        register.read_page(ADDRESS, None)  # no transport: the guard is all that stands
    assert sockets
    sockets.clear()


def xhtml(*blocks, outside="", hidden="hidden facts"):
    return ('<?xml version="1.0" encoding="UTF-8"?><html xmlns="http://www.w3.org/1999/xhtml" '
            'xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" xmlns:xbrli="http://www.xbrl.org/2003/instance">'
            "<head><title>Cuentas anuales</title><style>p { font-size: 10pt }</style></head><body>"
            f'<div style="display:none"><ix:header>{hidden}</ix:header></div>'
            f'{"".join(blocks)}{outside}</body></html>').encode()


def context(lei, *instants):
    return "".join(
        f'<xbrli:context id="c{n}"><xbrli:entity><xbrli:identifier '
        f'scheme="http://standards.iso.org/iso/17442">{lei}</xbrli:identifier></xbrli:entity>'
        f"<xbrli:period><xbrli:instant>{day}</xbrli:instant></xbrli:period></xbrli:context>"
        for n, day in enumerate(instants))


def duration(lei, start, end):
    return context(lei, end).replace(f"<xbrli:instant>{end}</xbrli:instant>",
                                     f"<xbrli:startDate>{start}</xbrli:startDate>"
                                     f"<xbrli:endDate>{end}</xbrli:endDate>").replace('id="c', 'id="d')


def said(*lines, **given):
    """A page of one block that prints ``lines``, each in its own element."""
    body = "".join(f"<div>{line}</div>" for line in lines)
    return xhtml(f'<div class="pageView" style="width:595pt;height:842pt">{body}</div>', **given)


PRINTED = (f"{NAME} NIF {TAX_ID}", "Balance a 31 de diciembre de 2025")


def asked(tmp_path, raw, **given):
    path = tmp_path / "page.xhtml"
    path.write_bytes(raw)
    want = {"lei": LEI, "name": NAME, "tax_id": TAX_ID, "close": CLOSE, **given}
    return register.print_page(ADDRESS, str(path), offline=True, **want)


def refused(tmp_path, raw, **given):
    with pytest.raises(register.RegisterError) as caught:
        asked(tmp_path, raw, **given)
    return caught.value.code, str(caught.value)


# ---- printing ------------------------------------------------------------------------------------


def test_one_page_for_each_block_at_the_size_of_the_block():
    raw = xhtml(BLOCK.format(w=842, h=595, n=1), BLOCK.format(w=595, h=842, n=2))
    style, blocks = register.page_blocks(raw)
    out = register.print_blocks(style, blocks, chunk=1)
    with pymupdf.open(stream=out, filetype="pdf") as doc:
        assert [(round(p.rect.width), round(p.rect.height)) for p in doc] == [(842, 595), (595, 842)]
        assert [p.get_text().split() for p in doc] == [["block", "1"], ["block", "2"]]
        assert register.MARK in doc.metadata["keywords"]


def test_nothing_is_fetched_while_printing(monkeypatch):
    style, [block] = register.page_blocks(xhtml(BLOCK.format(w=842, h=595, n=1)))
    block = replace(block, html=block.html.replace("block 1", '<img src="https://example.org/x.png">ok'),
                    text="ok", images=0)  # past the reading, which refuses it: the printing fetches nothing
    asked_for: list[str] = []
    monkeypatch.setattr(URLFetcher, "fetch", lambda self, url, headers=None: asked_for.append(url))
    out = register.print_blocks(style, [block])
    with pymupdf.open(stream=out, filetype="pdf") as doc:
        assert not doc[0].get_images()
    assert asked_for == []


def test_a_block_that_would_print_as_two_pages_is_refused():
    block = BLOCK.format(w=612, h=792, n=1).replace("block 1", 'a</p><p style="break-before:page">b')
    with pytest.raises(register.RegisterError) as caught:
        register.print_blocks(*register.page_blocks(xhtml(block)))
    assert caught.value.code == "register_page_count"


@pytest.mark.parametrize(("raw", "code"), [
    (b"%PDF-1.7", "register_not_a_page"),
    (xhtml(), "register_no_blocks"),
    (xhtml(BLOCK.format(w=1, h=1, n=1), outside="<p>a note outside</p>"), "register_text_outside_blocks"),
    (xhtml('<div class="pageView">no size</div>'), "register_no_blocks")])
def test_a_page_it_cannot_print_whole_is_refused(raw, code):
    with pytest.raises(register.RegisterError) as caught:
        register.page_blocks(raw)
    assert caught.value.code == code


# ---- only the company and the close asked --------------------------------------------------------


def test_the_page_of_the_company_and_close_is_printed_and_keeps_its_address(tmp_path):
    out = asked(tmp_path, said(*PRINTED))
    assert (out.url, out.pages) == (ADDRESS, 1)
    with pymupdf.open(stream=out.pdf, filetype="pdf") as doc:
        assert doc.page_count == 1


@pytest.mark.parametrize("raw", [
    said(NAME, f"LEI {LEI}", "Balances al 31/12/2025 y 31/12/2024"),
    said("BANCO INVENTADO S.A. · NIF A00000000", "Balance a 31.12.2025"),
    said(*PRINTED[:1], "Balance consolidado a 31 de diciembre de", "2025"),
    said("<span>Banco Inven</span><span>tado, S.A.</span> A-00000000",
         "Balance sheet as at December 31, 2025"),
    said("Informe", hidden=context(LEI, "2025-12-31")),
    said(*PRINTED[:1], "Cuentas de pérdidas y ganancias correspondientes a los ejercicios anuales",
         "terminados el 31 de diciembre de 2025 y 2024", "31/12/2025", "31/12/2024"),
], ids=["lei-printed", "name-and-tax", "date-on-two-lines", "name-in-spans", "tagged-only",
        "statement-on-two-lines"])
def test_the_company_and_the_close_as_a_page_may_say_them(tmp_path, raw):
    assert asked(tmp_path, raw).pages == 1


@pytest.mark.parametrize("raw", [
    said(NAME, "31 de diciembre de 2025"),
    said(f"Otro Banco, S.A. NIF {TAX_ID}", "31 de diciembre de 2025"),
    said(f"{NAME} NIF A-11111111", "31 de diciembre de 2025"),
    said("Informe", "31 de diciembre de 2025", hidden=context(OTHER_LEI, "2025-12-31")),
    said(*PRINTED, hidden=context(OTHER_LEI, "2025-12-31")),
], ids=["name-alone", "tax-alone", "another-tax", "another-lei-tagged", "tagged-lei-contradicts"])
def test_the_page_of_another_company_is_refused(tmp_path, monkeypatch, raw):
    monkeypatch.setattr(register, "print_blocks", lambda *a, **k: pytest.fail("printed before the check"))
    code, message = refused(tmp_path, raw)
    assert code == "register_wrong_company", message
    assert LEI in message


def test_the_reason_says_what_was_found(tmp_path):
    raw = said("Otro Banco, S.A. NIF A-11111111", "31 de diciembre de 2025",
               hidden=context(OTHER_LEI, "2025-12-31"))
    _, message = refused(tmp_path, raw)
    assert OTHER_LEI in message and "A-11111111" in message and "Cuentas anuales" in message


HEAD = f"{NAME} NIF {TAX_ID}"
BOTH_YEARS = (HEAD, "Balances al 31 de diciembre de 2025 y 2024",
              "Balance a 31 de diciembre de 2024", "31/12/2025", "31/12/2024")


def test_the_comparative_of_a_report_is_not_its_close(tmp_path):
    code, message = refused(tmp_path, said(*BOTH_YEARS), close=date(2024, 12, 31))
    assert code == "register_wrong_close" and "2025-12-31" in message, message
    assert asked(tmp_path, said(*BOTH_YEARS)).pages == 1


@pytest.mark.parametrize("periods", [
    context(LEI, "2025-12-31", "2024-12-31"),
    duration(LEI, "2025-01-01", "2025-12-31") + duration(LEI, "2024-01-01", "2024-12-31"),
    duration(LEI, "2025-01-01", "2025-12-31") + context(LEI, "2024-12-31", "2026-02-20"),
], ids=["instants", "durations", "a-later-instant-beside-the-periods"])
def test_the_tagged_periods_say_the_close(tmp_path, periods):
    raw = said("Balance a 31 de diciembre de 2024", hidden=periods)  # the tags win over a heading
    assert asked(tmp_path, raw).pages == 1
    code, message = refused(tmp_path, raw, close=date(2024, 12, 31))
    assert code == "register_wrong_close" and "2025-12-31" in message, message


@pytest.mark.parametrize("lines", [
    ("31 de diciembre de 2025", "31/12/2024"),
    ("Saldo a 31 de diciembre de 2025",),
    ("Balance consolidado", "Importe 31.122.025"),
    ("Balance aprobado el 31 de diciembre de 2025",),
    ("Balance consolidado", "una", "dos", "tres", "a 31 de diciembre de 2025"),
    ("Balance a 131/12/2025",),
    ("El balance creció " + "mucho " * 40 + "hasta llegar a 31 de diciembre de 2025",),
], ids=["dates-alone", "no-statement", "a-figure", "not-a-closing-date", "far-below", "not-a-date",
        "a-paragraph"])
def test_a_page_whose_own_close_cannot_be_told_is_refused(tmp_path, lines):
    code, message = refused(tmp_path, said(HEAD, *lines))
    assert code == "register_close_unknown" and "cannot be told" in message, message


@pytest.mark.parametrize("heading", [
    "Estado de situación financiera consolidado a 31 de diciembre de 2025",
    "Estados consolidados de flujos de efectivo del ejercicio terminado el 31 de diciembre de 2025",
    "Estado consolidado de cambios en el patrimonio a 31/12/2025",
    "Estado de ingresos y gastos reconocidos del ejercicio finalizado el 31 de diciembre de 2025",
    "Cuentas anuales del ejercicio cerrado el 31 de diciembre de 2025",
    "Consolidated income statement for the year ended 31 December 2025",
    "Statement of changes in equity as of 31 December 2025",
])
def test_the_headings_of_the_statements(tmp_path, heading):
    assert asked(tmp_path, said(HEAD, heading)).pages == 1


def test_the_signing_date_does_not_move_the_close(tmp_path):
    raw = said(*PRINTED, "Las cuentas anuales fueron formuladas el 25 de febrero de 2026")
    assert asked(tmp_path, raw).pages == 1


# ---- the company that files ----------------------------------------------------------------------


def parent(*cover, title="Cuentas anuales"):
    """A report of another company that names ours, with our tax number and LEI, far from its heading."""
    inside = ["Nota"] * 12 + [f"Sociedades dependientes: {NAME} NIF {TAX_ID} LEI {LEI}"]
    lines = (*cover, "Balances al 31 de diciembre de 2025", *inside)
    return said(*lines).replace(b"<title>Cuentas anuales</title>", f"<title>{title}</title>".encode())


@pytest.mark.parametrize("given", [{}, {"lei": None}, {"tax_id": None}])
def test_a_parent_report_that_names_the_company_is_refused(tmp_path, given):
    code, message = refused(tmp_path, parent("Otra Matriz, S.A."), **given)
    assert code == "register_wrong_company" and "heading" in message, message


def test_the_name_in_the_title_is_the_company_that_files(tmp_path):
    assert asked(tmp_path, parent("Informe", title=f"{NAME} 2025")).pages == 1


@pytest.mark.parametrize("given", [
    {"lei": None, "name": NAME, "tax_id": None},
    {"lei": None, "name": None, "tax_id": TAX_ID},
    {"lei": "", "name": "", "tax_id": ""}])
def test_a_company_that_cannot_be_recognised_is_not_accepted(tmp_path, given):
    assert refused(tmp_path, said(*PRINTED), **given)[0] == "register_wrong_company"


def test_an_address_with_credentials_is_refused_before_anything_is_read(tmp_path):
    with pytest.raises(register.RegisterError) as caught:
        register.print_page("https://u:p@www.cnmv.es/x", str(tmp_path / "absent"), lei=LEI, close=CLOSE)
    assert caught.value.code == "register_address"


# ---- the download --------------------------------------------------------------------------------


def test_the_page_is_read_from_a_file_or_downloaded(tmp_path):
    path = tmp_path / "page.xhtml"
    path.write_bytes(b"<x/>")
    assert register.read_page(ADDRESS, str(path), offline=True) == b"<x/>"
    served = httpx.MockTransport(lambda request: httpx.Response(200, content=b"<y/>"))
    assert register.read_page(ADDRESS, None, transport=served) == b"<y/>"
    with pytest.raises(register.RegisterError) as caught:  # served: were the guard gone, no site is reached
        register.read_page(ADDRESS, None, offline=True, transport=served)
    assert caught.value.code == "register_offline"


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_of_the_site_is_final_and_asked_once(status):
    requests: list[httpx.Request] = []

    def answer(request):
        requests.append(request)
        return httpx.Response(status)

    with pytest.raises(PdfFetchError) as caught:
        register.read_page(ADDRESS, None, transport=httpx.MockTransport(answer))
    assert caught.value.final and len(requests) == 1
    agent = requests[0].headers["user-agent"]
    assert "@" not in agent and "valor" in agent


def test_the_download_is_cut_at_the_cap_of_a_page(monkeypatch):
    monkeypatch.setattr(register, "MAX_PAGE_BYTES", 3)
    served = httpx.MockTransport(lambda request: httpx.Response(200, content=b"<y/>"))
    with pytest.raises(PdfFetchError) as caught:
        register.read_page(ADDRESS, None, transport=served)
    assert caught.value.code == "pdf_too_large"


def test_the_pdf_is_stored_under_its_hash(tmp_path):
    path = register.store_pdf(b"%PDF-x", tmp_path / "pdf")
    assert path.read_bytes() == b"%PDF-x" and path.name.endswith(".pdf") and len(path.stem) == 64
    assert list(path.parent.iterdir()) == [path]


# ---- the cases of the review -----------------------------------------------------------------------------


@pytest.mark.parametrize("lines", [
    ("Informe financiero semestral", "Balance a 31 de diciembre de 2024",
     "Cuentas de pérdidas y ganancias del periodo terminado el 30 de junio de 2025"),
    ("Estados financieros intermedios resumidos", "Balance a 31 de diciembre de 2024"),
    ("Balance de situación", "30/06/2025 31/12/2024", "Balance a 31 de diciembre de 2024"),
    ("Balance", "30/06/2025", "31/12/2024", "Balance a 31 de diciembre de 2024"),
], ids=["half-year", "interim", "date-columns", "date-column-lines"])
def test_a_half_year_report_is_not_the_report_of_the_year_before(tmp_path, lines):
    code, message = refused(tmp_path, said(HEAD, *lines), close=date(2024, 12, 31))
    assert code in ("register_close_unknown", "register_wrong_close"), message


@pytest.mark.parametrize("line", [
    "Las cuentas anuales recogen deuda con vencimiento a 31/12/2025",
    "Los estados financieros incluyen bonos que vencen al 31 de diciembre de 2025",
    "La entidad espera, según explica con detalle en esta memoria y en su balance al 31/12/2025",
], ids=["maturity", "falls-due", "far-into-the-line"])
def test_a_maturity_named_in_a_report_is_not_its_close(tmp_path, line):
    raw = said(HEAD, "Balance a 31 de diciembre de 2024", line)
    assert asked(tmp_path, raw, close=date(2024, 12, 31)).pages == 1


def test_one_context_of_ours_does_not_make_the_tags_ours(tmp_path):
    hidden = context(OTHER_LEI, "2025-12-31", "2024-12-31") + duration(LEI, "2025-01-01", "2025-12-31")
    assert refused(tmp_path, said(*PRINTED, hidden=hidden))[0] == "register_wrong_company"


@pytest.mark.parametrize("cover", [
    (f"Nuevo {NAME}",),
    (NAME.replace(", S.A.", " Seguros, S.A."),),
    ("Inventado Leasing, S.A.U.", f"Entidad dependiente de {NAME}"),
    ("Inventado Leasing, S.A.U.", NAME),
    ("Cuentas anuales de la filial de", NAME),
    (f"Sociedad del grupo {NAME}",),
], ids=["nuevo", "longer-name", "subsidiary", "subsidiary-then-ours", "filial-on-two-lines", "of-the-group"])
def test_a_company_that_only_holds_our_name_does_not_pass(tmp_path, cover):
    raw = said(*cover, "Balances al 31 de diciembre de 2025", f"NIF {TAX_ID} LEI {LEI}")
    assert refused(tmp_path, raw)[0] == "register_wrong_company"


@pytest.mark.parametrize("cover", [
    (NAME,), (f"Cuentas anuales consolidadas de {NAME}",), (f"{NAME} y sociedades dependientes",),
    (f"Informe de auditoría de cuentas anuales del ejercicio 2025 de {NAME}",), ("BANCO INVENTADO, S. A.",),
    ("Banco Inventado,", "S.A."), (f"{NAME} 2025",),
], ids=["alone", "accounts-of", "and-subsidiaries", "audit-of-the-year", "spaced", "two-lines", "year"])
def test_the_covers_of_the_company_that_files(tmp_path, cover):
    raw = said(*cover, "Balances al 31 de diciembre de 2025", f"NIF {TAX_ID}")
    assert asked(tmp_path, raw).pages == 1


@pytest.mark.parametrize("style", [
    ".gone { display: none }", "#x { visibility: hidden }", "div.gone p, p.gone { display:none !important }",
    "@media all { .gone { display: none } }"])
def test_text_hidden_by_the_stylesheet_refuses_the_page(tmp_path, style):
    hidden = '<p class="gone" id="x">Balance a 31 de diciembre de 2025</p>'
    raw = said(HEAD, hidden, "Balance a 31 de diciembre de 2024").replace(
        b"p { font-size: 10pt }", style.encode())
    assert refused(tmp_path, raw, close=date(2024, 12, 31))[0] == "register_hidden"


@pytest.mark.parametrize(("cover", "perimeter"), [
    ((f"Cuentas anuales consolidadas de {NAME} a 31 de diciembre de 2025",), "group"),
    ((NAME, "y sociedades dependientes"), None),
    ((f"Cuentas anuales individuales de {NAME} a 31 de diciembre de 2025",), "solo"),
    ((NAME, "Balance individual a 31 de diciembre de 2025"), "solo"),
    ((NAME,), None),
    ((NAME, "Cuentas individuales y consolidadas"), None),
], ids=["consolidated", "subsidiaries", "individual", "individual-balance", "unsaid", "both"])
def test_the_result_says_the_perimeter_it_can_tell(tmp_path, cover, perimeter):
    raw = said(*cover, "Balances al 31 de diciembre de 2025", f"NIF {TAX_ID}")
    assert asked(tmp_path, raw).perimeter == perimeter


# ---- a page it cannot print as it is -----------------------------------------------------------------------


def test_a_page_nested_too_deep_is_refused_cleanly():
    deep = "<span>" * 1500 + "a" + "</span>" * 1500
    with pytest.raises(register.RegisterError) as caught:
        register.page_blocks(said(deep))
    assert caught.value.code == "register_too_deep"


@pytest.mark.parametrize("outside", [
    "loose text", "<!-- c -->loose", '<div style="display:none">x</div>loose'])
def test_loose_text_in_the_body_is_refused(outside):
    with pytest.raises(register.RegisterError) as caught:
        register.page_blocks(xhtml(BLOCK.format(w=1, h=1, n=1), outside=outside))
    assert caught.value.code == "register_text_outside_blocks"
    before = xhtml(BLOCK.format(w=1, h=1, n=1)).replace(b"<body>", b"<body>loose")
    with pytest.raises(register.RegisterError):
        register.page_blocks(before)


@pytest.mark.parametrize("style", ["p { margin: 0 } /* open", "p { margin: 0", "p::after { content: \"",
                                   "@media all { p {"])
def test_an_open_style_does_not_change_the_size_of_the_pages(style):
    raw = xhtml(BLOCK.format(w=842, h=595, n=1)).replace(b"p { font-size: 10pt }", style.encode())
    out = register.print_blocks(*register.page_blocks(raw))
    with pymupdf.open(stream=out, filetype="pdf") as doc:
        assert [(round(p.rect.width), round(p.rect.height)) for p in doc] == [(842, 595)]


def test_a_page_that_prints_at_another_size_is_refused():
    raw = xhtml(BLOCK.format(w=842, h=595, n=1)).replace(
        b"p { font-size: 10pt }", b"@page valor-p0 { size: 100pt 100pt !important }")
    with pytest.raises(register.RegisterError) as caught:
        register.print_blocks(*register.page_blocks(raw))
    assert caught.value.code == "register_page_size"


def test_the_address_recorded_is_the_one_that_served_the_page(tmp_path):
    raw = said(*PRINTED)

    def answer(request):
        if request.url.path == "/doc":
            return httpx.Response(302, headers={"location": "/real"})
        return httpx.Response(200, content=raw)

    out = register.print_page(ADDRESS, None, lei=LEI, name=NAME, tax_id=TAX_ID, close=CLOSE,
                              transport=httpx.MockTransport(answer))
    assert out.url == "https://www.cnmv.es/real"


def test_the_register_is_not_followed_to_another_host():
    served = httpx.MockTransport(
        lambda request: httpx.Response(302, headers={"location": "https://other.example/x"}))
    with pytest.raises(PdfFetchError):
        register.read_page(ADDRESS, None, transport=served)


@pytest.mark.parametrize("cover", ["Banco Inventado Leasing", "Banco Inventado Seguros, S.A."])
def test_a_name_that_goes_on_is_another_company(tmp_path, cover):
    raw = said(cover, "Balances al 31 de diciembre de 2025", f"NIF {TAX_ID}")
    assert refused(tmp_path, raw, name="Banco Inventado")[0] == "register_wrong_company"


# ---- the second review: what it does not understand is refused ----------------------------------------

PNG = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGP8z8DAwMDAxMDAwM"
       "AAAA0dAQPdfmeaAAAAAElFTkSuQmCC")
OUTSIDE = "https://elsewhere.example/a.png"
ONE = '<div class="pageView" style="width:595pt;height:842pt">{}</div>'
GOOD = f"<div>{PRINTED[0]}</div><div>{PRINTED[1]}</div>"


def page(inside="", style="", sibling=""):
    raw = xhtml(ONE.format(GOOD + inside), sibling)
    return raw.replace(b"p { font-size: 10pt }", style.encode()) if style else raw


def test_the_page_these_cases_start_from_is_accepted(tmp_path):
    assert asked(tmp_path, page(f'<img src="{PNG}" style="width:20pt;height:20pt"/>',
                                "@media all { p { margin: 0 } }", "<div></div>")).pages == 1


@pytest.mark.parametrize(("raw", "code", "says"), [
    (page(sibling=f'<div class="other"><img src="{PNG}"/></div>'), "register_text_outside_blocks", "outside"),
    (page(sibling=f'<div style="display:none"><img src="{PNG}"/></div>'), "register_text_outside_blocks",
     "outside"),
    (page(f'<img src="{OUTSIDE}"/>'), "register_not_understood", "image"),
    (page('<img src="pictures/a.png"/>'), "register_not_understood", "image"),
    (page(f'<img srcset="{OUTSIDE} 2x" src="{PNG}"/>'), "register_not_understood", "srcset"),
    (page('<img src="data:image/png;base64,AAAA"/>'), "register_not_understood", "image"),
    (page(style=f".a {{ background-image: url({OUTSIDE}) }}"), "register_not_understood", "not inside"),
    (page('<div style="background:url(back.png)">x</div>'), "register_not_understood", "not inside"),
    (page(style="@import 'other.css';"), "register_not_understood", "@import"),
    (page(style="p::after { content: 'a 30 de junio de 2025' }"), "register_not_understood", "adds"),
    (page('<object data="x.svg">table</object>'), "register_not_understood", "<object>"),
    (page('<svg xmlns="http://www.w3.org/2000/svg"><text>9</text></svg>'), "register_not_understood",
     "<svg>"),
    (page('<script>fill()</script>'), "register_not_understood", "<script>"),
    (page('<p style="visibility:hidden">1.234</p>'), "register_hidden", "1.234"),
    (page('<p style="display: none">1.234</p>'), "register_hidden", "1.234"),
    (page('<p hidden="">1.234</p>'), "register_hidden", "1.234"),
    (page('<p class="a">1.234</p>', ".a { display: none }"), "register_hidden", "1.234"),
    (page(style=".pageView { display: none }"), "register_hidden", "block 1"),
    (page(f'<div style="visibility:hidden"><img src="{PNG}"/></div>'), "register_hidden", "image"),
], ids=["sibling-image", "hidden-sibling-image", "outside-image", "relative-image", "srcset", "broken-image",
        "css-outside", "attribute-relative", "import", "added-text", "object",
        "svg", "script", "invisible", "no-display", "hidden-attribute", "hidden-by-class",
        "blank-block-by-class", "hidden-image"])
def test_what_it_does_not_understand_is_refused_with_its_reason_and_place(tmp_path, raw, code, says):
    got, message = refused(tmp_path, raw)
    assert got == code and says in message, message
    assert any(where in message for where in ("block 1", "outside", "style", "the page has")), message


@pytest.mark.parametrize(("raw", "says"), [
    (page('<div style="position:absolute;left:-2000pt;top:10pt">1.234</div>'), "outside the page"),
    (page('<div style="position:absolute;left:10pt;top:2000pt">1.234</div>'), "page"),
    (page('<div style="height:12pt;overflow:hidden"><div>seen</div><div style="margin-top:30pt">1.234</div>'
          "</div>"), "cannot be seen"),
    (page('<div style="color:#ffffff">1.234</div>'), "cannot be seen"),
    (page('<div style="opacity:0">1.234</div>'), "cannot be seen"),
    (page('<div style="transform:translate(-2000pt,0)">1.234</div>'), "page"),
    (page('<div style="font-size:0">1.234</div>'), "did not come out"),
    (page(f'<div style="height:5pt;overflow:hidden"><img src="{PNG}" style="margin-top:30pt;width:20pt;'
          'height:20pt;display:block"/></div>'), "image"),
], ids=["left-of-the-page", "below-the-page", "cut-by-a-fixed-height", "white", "transparent", "moved-away",
        "no-size", "image-cut"])
def test_what_does_not_come_out_is_refused(tmp_path, raw, says):
    got, message = refused(tmp_path, raw)
    assert got in ("register_not_printed", "register_page_count") and says in message, message
    assert "block 1" in message or got == "register_page_count", message


@pytest.mark.parametrize("hidden", [
    '<p style="visibility:hidden">Balance a 31 de diciembre de 2025</p>',
    '<p style="position:absolute;left:-2000pt">Balance a 31 de diciembre de 2025</p>'])
def test_a_date_that_is_not_printed_does_not_make_the_close(tmp_path, hidden):
    assert refused(tmp_path, said(HEAD, "Balance", hidden))[0] in ("register_hidden", "register_not_printed",
                                                                   "register_close_unknown")


@pytest.mark.parametrize("later", [
    ["30/06/2025"], ["30-06-25"], ["30 jun 2025"], ["30 jun. 2025"], ["30-jun-25"],
    ["(miles de euros)", "Nota", "Activo", "30 de junio de 2025"], ["Activo 30/06/2025 31/12/2024"],
], ids=["slashes", "short-year", "short-month", "dotted-month", "dashed-month", "four-lines-below",
        "among-words"])
def test_a_later_close_in_a_heading_refuses(tmp_path, later):
    lines = (HEAD, "Balance a 31 de diciembre de 2024", *later)
    code, message = refused(tmp_path, said(*lines), close=date(2024, 12, 31))
    assert code == "register_close_unknown", message


@pytest.mark.parametrize("after", [
    "Las cuentas anuales fueron formuladas el 31 de marzo de 2025",
    "Deuda con vencimiento 30/06/2025", "Madrid, 25 de febrero de 2025"])
def test_a_later_date_that_is_no_close_does_not_refuse(tmp_path, after):
    raw = said(HEAD, "Balance a 31 de diciembre de 2024", after)
    assert asked(tmp_path, raw, close=date(2024, 12, 31)).pages == 1


@pytest.mark.parametrize("lines", [
    ("La sociedad no formula cuentas consolidadas",),
    ("Véanse las cuentas anuales consolidadas",),
    ("Inversiones en sociedades dependientes",),
    ("y sociedades dependientes",),
    ("Cuentas anuales consolidadas: véase la nota 3 de la memoria.",),
], ids=["not-drawn-up", "see-the-group-s", "a-line-of-the-balance", "subsidiaries-alone", "a-reference"])
def test_the_perimeter_is_not_taken_from_beside_the_title(tmp_path, lines):
    raw = said(NAME, "Balance a 31 de diciembre de 2025", *lines, f"NIF {TAX_ID}")
    assert asked(tmp_path, raw).perimeter is None


def member(name):
    return context(LEI, "2025-12-31").replace(
        "</xbrli:identifier>", "</xbrli:identifier><xbrli:segment><xbrldi:explicitMember "
        'xmlns:xbrldi="http://xbrl.org/2006/xbrldi" dimension="ifrs-full:'
        f'ConsolidatedAndSeparateFinancialStatementsAxis">ifrs-full:{name}</xbrldi:explicitMember>'
        "</xbrli:segment>").replace('id="c', f'id="{name}')


@pytest.mark.parametrize(("title", "tags", "perimeter"), [
    ("Balance", member("SeparateMember"), "solo"),
    ("Balance", member("ConsolidatedMember"), "group"),
    ("Balance consolidado a 31/12/2025", member("SeparateMember"), None),
    ("Consolidated balance sheet 31/12/2025", context(LEI, "2025-12-31"), "group"),
], ids=["tag-separate", "tag-consolidated", "tag-against-title", "title-alone"])
def test_the_perimeter_of_the_tag(tmp_path, title, tags, perimeter):
    assert asked(tmp_path, said(NAME, title, hidden=tags)).perimeter == perimeter


@pytest.mark.parametrize("cover", [
    ("Banco Inventado en Portugal, S.A.",), ("Banco Inventado y Asociados, S.A.",),
    ("Informe anual de Inventado Leasing", NAME), ("Cuentas anuales de Inventado Leasing", NAME),
    ("Banco Inventado", "en Portugal, S.A."),
], ids=["in-portugal", "and-associates", "cover-of-another", "accounts-of-another", "on-two-lines"])
@pytest.mark.parametrize("name", [NAME, "Banco Inventado"], ids=["with-form", "without"])
def test_the_name_is_the_whole_name_of_the_company(tmp_path, cover, name):
    raw = said(*cover, "Balances al 31 de diciembre de 2025", f"NIF {TAX_ID}")
    assert refused(tmp_path, raw, name=name)[0] == "register_wrong_company"


@pytest.mark.parametrize("cover", [
    ("Cuentas anuales del ejercicio 2025", NAME), ("Informe de gestión", NAME),
    ("Cuentas anuales consolidadas del Banco Inventado, S.A.",),
    (NAME, "Balance de situación a 31 de diciembre de 2025"),
], ids=["of-the-year", "management-report", "of-the", "balance-de-situacion"])
def test_a_cover_of_ours_that_says_more_still_passes(tmp_path, cover):
    raw = said(*cover, "Balances al 31 de diciembre de 2025", f"NIF {TAX_ID}")
    assert asked(tmp_path, raw).pages == 1


def test_a_tagged_period_that_ends_after_the_close_does_not_move_it(tmp_path):
    periods = duration(LEI, "2025-01-01", "2025-12-31") + duration(LEI, "2026-01-01", "2026-03-31").replace(
        'id="d', 'id="e')
    raw = said("Balance", hidden=periods)
    assert asked(tmp_path, raw).pages == 1
    assert refused(tmp_path, raw, close=date(2026, 3, 31))[0] == "register_wrong_close"


def test_tagged_periods_of_less_than_a_year_say_no_close(tmp_path):
    raw = said("Balance", hidden=duration(LEI, "2025-01-01", "2025-06-30"))
    assert refused(tmp_path, raw, close=date(2025, 6, 30))[0] == "register_close_unknown"


@pytest.mark.parametrize("cover", [("Sociedad filial de", NAME), ("Memorando del grupo", NAME)])
def test_a_line_above_that_ends_in_of_makes_it_another_s_parent(tmp_path, cover):
    raw = said(*cover, "Balances al 31 de diciembre de 2025", f"NIF {TAX_ID}")
    assert refused(tmp_path, raw)[0] == "register_wrong_company"


@pytest.mark.parametrize(("inside", "says"), [
    ('<div style="position:absolute;left:580pt;top:50pt;white-space:nowrap">1.234.567</div>',
     "outside the page"),
    (f'<img src="{PNG}" style="width:0;height:0"/>', "an image did not come out")],
    ids=["half-off-the-page", "image-of-no-size"])
def test_what_comes_out_by_halves_is_refused(tmp_path, inside, says):
    got, message = refused(tmp_path, page(inside))
    assert got == "register_not_printed" and says in message, message


@pytest.mark.parametrize("line", [
    "Las comisiones se cobran al grupo consolidado", "Cuentas anuales consolidadas (véase la nota 3)",
    "Balance consolidado: la sociedad no formula este estado"])
def test_a_line_that_is_no_title_says_no_perimeter(tmp_path, line):
    raw = said(NAME, "Balance a 31 de diciembre de 2025", line, f"NIF {TAX_ID}")
    assert asked(tmp_path, raw).perimeter is None


BACKGROUND = f".logo {{ width: 20pt; height: 20pt; background-image: url({PNG}) }}"


@pytest.mark.parametrize(("raw", "code"), [
    (page('<input value="1.234"/>'), "register_not_understood"),
    (page('<video src="a.mp4"/>'), "register_not_understood"),
    (page(sibling='<div class="logo"></div>', style=BACKGROUND), "register_text_outside_blocks"),
    (page(sibling='<div class="other"><ix:header/>loose</div>'), "register_text_outside_blocks"),
    (page().replace(b"</body>", b"</body><div>1.234</div>"), "register_text_outside_blocks"),
], ids=["value-of-a-field", "video", "background-of-a-sibling", "after-the-hidden-header", "after-the-body"])
def test_nothing_is_dropped_with_no_word(tmp_path, raw, code):
    got, message = refused(tmp_path, raw)
    assert got == code, message


# ---- what the real pages have and is harmless: a drawing of lines, a hidden empty cell ----------------

SVG_NS = 'xmlns="http://www.w3.org/2000/svg"'
LINE = ('<path style="fill:transparent;stroke:#000000;stroke-width:1pt" d="M 49.13 724.08 H 315.80">'
        "</path>")


def data_svg(content, attributes=' style="pointer-events:none"', before=""):
    raw = f"{before}<svg {SVG_NS}{attributes}>{content}</svg>".encode()
    return "data:image/svg+xml;base64," + base64.b64encode(raw).decode()


def nested(inner):
    return data_svg(f'<image preserveAspectRatio="none" width="100%" height="100%" href="{inner}"/>', "")


def drawing(source):
    """As the real pages put it: a picture behind the text, over the whole page."""
    return ('<div style="position:absolute;left:-0pt;top:-0pt;z-index:-9223372036854775805">'
            f'<img src="{source}" style="width:595pt;height:842pt"/></div>')


@pytest.mark.parametrize("source", [
    nested(data_svg(LINE)), data_svg(LINE),
    data_svg('<line x1="10" y1="10" x2="300" y2="10" stroke="#000" fill="none"/>'
             '<rect x="10" y="20" width="200" height="30" style="fill:none;stroke:black"/>', ""),
], ids=["nested-as-the-real-one", "one-level", "line-and-rect"])
def test_a_drawing_of_lines_is_part_of_the_page(tmp_path, source):
    out = asked(tmp_path, page(drawing(source) * 11))
    with pymupdf.open(stream=out.pdf, filetype="pdf") as doc:
        assert doc[0].get_drawings() and "Balance" in doc[0].get_text()


def test_the_lines_are_no_picture_that_is_missing(tmp_path):
    photo = f'<img src="{PNG}" style="width:20pt;height:20pt"/>'
    assert asked(tmp_path, page(drawing(nested(data_svg(LINE))) + photo)).pages == 1
    empty = f'<img src="{PNG}" style="width:0;height:0"/>'
    assert refused(tmp_path, page(drawing(data_svg(LINE)) + empty))[0] == "register_not_printed"


COVERING = {  # drawings the reader takes, but not over the text
    "filled": '<path style="fill:#ffffff;stroke:#000" d="M 0 0 H 9 V 9 Z"/>',
    "no-fill-said": '<path style="stroke:#000" d="M 0 0 H 9"/>',
    "fill-in-style-wins": '<path fill="none" style="fill:red;stroke:#000" d="M 0 0 H 9"/>',
    "thick": '<path style="fill:none;stroke:#fff;stroke-width:400pt" d="M 0 0 H 900"/>',
    "style-sheet": "<style>path { fill: red }</style>" + LINE,
    "transform": '<path transform="scale(2)" style="fill:none;stroke:#000" d="M 0 0 H 9"/>',
    "another-element": '<circle r="9"/>',
}
BAD = {
    "text": "<text>30 de junio de 2025</text>",
    "loose-text": LINE + "30 de junio de 2025",
    "script": "<script>x()</script>",
    "filter": '<path filter="url(#f)" style="fill:none;stroke:#000" d="M 0 0 H 9"/>',
    "filter-in-style": '<path style="fill:none;stroke:#000;filter:url(#f)" d="M 0 0 H 9"/>',
    "outside-link": '<image href="https://elsewhere.example/a.svg" width="100%" height="100%"/>',
    "png-inside": f'<image href="{PNG}" width="9" height="9"/>',
    "three-levels": f'<image href="{nested(data_svg(LINE))}" width="100%" height="100%"/>',
    "bad-inner": f'<image href="{data_svg("<text>9</text>")}" width="100%" height="100%"/>',
    "two-images": f'<image href="{data_svg(LINE)}"/><image href="{data_svg(LINE)}"/>',
}


@pytest.mark.parametrize("content", COVERING.values(), ids=COVERING.keys())
def test_a_drawing_that_paints_over_the_text_refuses_the_only_block(tmp_path, content):
    got, message = refused(tmp_path, page(drawing(data_svg(content, ""))))
    assert got == "register_not_printed" and "block 1" in message and "drawing" in message, message


@pytest.mark.parametrize("content", BAD.values(), ids=BAD.keys())
def test_any_other_drawing_is_refused(tmp_path, content):
    got, message = refused(tmp_path, page(drawing(data_svg(content, ""))))
    assert got == "register_not_understood" and "block 1" in message and "drawing" in message, message


@pytest.mark.parametrize("source", [
    data_svg(LINE, ' onload="x()"'),
    data_svg("&a;", before='<!DOCTYPE svg [<!ENTITY a "9">]>'),
    data_svg(LINE, before='<?xml-stylesheet href="a.css"?>'),
    "data:image/svg+xml;base64," + base64.b64encode(b"<svg").decode(), "data:image/svg+xml,<svg/>",
], ids=["script-attribute", "entities", "processing-instruction", "not-xml", "not-base64"])
def test_a_drawing_that_is_not_plain_is_refused(tmp_path, source):
    assert refused(tmp_path, page(f'<img src="{source.replace("<", "&lt;").replace(chr(34), "")}"/>'))[0] \
        == "register_not_understood"


def cells(hidden):
    return f'<table><tr><td>1.234</td>{hidden}<td>5.678</td></tr></table>'


@pytest.mark.parametrize("hidden", [
    '<td colspan="2" style="display:none"></td>', '<td class="a"></td>', '<th style="display:none"> </th>'],
    ids=["cell", "by-class", "heading-cell"])
def test_a_hidden_element_that_carries_nothing_hides_nothing(tmp_path, hidden):
    assert asked(tmp_path, page(cells(hidden * 31), ".a { display: none }")).pages == 1


@pytest.mark.parametrize("hidden", [
    '<td style="display:none">9</td>', f'<td style="display:none"><img src="{PNG}"/></td>',
    '<td style="display:none"><ix:nonFraction name="a" contextRef="c"/></td>',
    f'<td style="display:none">{drawing(data_svg(LINE))}</td>', f'<img style="display:none" src="{PNG}"/>',
    '<ix:nonFraction style="display:none" name="a" contextRef="c"/>',
    '<td style="display:none"><div></div><input/></td>',
    f'<td style="display:none;background-image:url({PNG})"></td>',
], ids=["text", "picture", "tagged-figure", "drawing", "a-picture-itself", "a-tag-itself", "a-field",
        "background"])
def test_a_hidden_element_that_carries_something_refuses(tmp_path, hidden):
    assert refused(tmp_path, page(cells(hidden)))[0] in ("register_hidden", "register_not_understood")


# ---- only a register's own address --------------------------------------------------------------------

NOT_A_REGISTER = [
    "https://attacker.example/doc", "http://www.cnmv.es/doc", "https://micnmv.es/doc",
    "https://cnmv.es.attacker.example/doc", "https://attacker.example/www.cnmv.es",
    "https://attacker.example/doc?u=https://cnmv.es", "https://www.cnmv.es\\@attacker.example/doc",
    "ftp://www.cnmv.es/doc", "www.cnmv.es/doc"]


@pytest.mark.parametrize("address", NOT_A_REGISTER)
@pytest.mark.parametrize("saved", [True, False], ids=["file", "download"])
def test_only_the_address_of_a_listed_register_is_taken(tmp_path, address, saved):
    path = tmp_path / "page.xhtml"
    path.write_bytes(said(*PRINTED))
    served = httpx.MockTransport(lambda request: pytest.fail("asked"))
    with pytest.raises(register.RegisterError) as caught:
        register.print_page(address, str(path) if saved else None, lei=LEI, name=NAME, tax_id=TAX_ID,
                            close=CLOSE, transport=served)
    assert caught.value.code == "register_address"


@pytest.mark.parametrize("address", [
    "https://cnmv.es/a", "https://www.cnmv.es/a", "https://WWW.CNMV.ES/a", "https://sede.cnmv.es:443/a"])
def test_the_register_and_its_subdomains_are_taken(tmp_path, address):
    path = tmp_path / "page.xhtml"
    path.write_bytes(said(*PRINTED))
    out = register.print_page(address, str(path), lei=LEI, name=NAME, tax_id=TAX_ID, close=CLOSE)
    assert out.pages == 1


def test_the_address_that_served_is_looked_at_again(monkeypatch):
    monkeypatch.setattr(register.fetch, "download",
                        lambda *a, **k: (said(*PRINTED), "https://elsewhere.example/x"))
    with pytest.raises(register.RegisterError) as caught:
        register.print_page(ADDRESS, None, lei=LEI, name=NAME, tax_id=TAX_ID, close=CLOSE)
    assert caught.value.code == "register_address"


@pytest.mark.parametrize("location", ["https://other.example/x", "https://micnmv.es/x",
                                      "http://www.cnmv.es/x"])
def test_no_redirection_leaves_the_register(tmp_path, location):
    asked_for = []

    def answer(request):
        asked_for.append(str(request.url))
        return httpx.Response(302, headers={"location": location})

    with pytest.raises(PdfFetchError):
        register.print_page(ADDRESS, None, lei=LEI, name=NAME, tax_id=TAX_ID, close=CLOSE,
                            transport=httpx.MockTransport(answer))
    assert asked_for == [ADDRESS]


# ---- what is not understood spoils its own block, never the document ---------------------------------


def two(inside="", style="", second=""):
    """A page of two blocks: ``inside`` goes on the first, after the lines that identify it."""
    raw = xhtml(ONE.format(GOOD + inside), ONE.format(f"<div>segunda 222.222</div>{second}"))
    return raw.replace(b"p { font-size: 10pt }", style.encode()) if style else raw


def texts(out):
    with pymupdf.open(stream=out.pdf, filetype="pdf") as doc:
        return [" ".join(p.get_text().split()) for p in doc]


def left_out(tmp_path, raw):
    """The reason block 1 of ``raw`` is not read; the second block is read, and no text of the first is."""
    out = asked_two(tmp_path, raw)
    assert out.pages == 2 and [page for page, _, _ in out.not_read] == [1], out.not_read
    first, second = texts(out)
    assert "222.222" in second and "no leído" in first and "Balance" not in first and NAME not in first
    return out.not_read[0][1:]


def asked_two(tmp_path, raw):
    """``raw`` with block 1 perhaps not read: the title says whose it is and tagged facts say the close."""
    facts = duration(LEI, "2025-01-01", "2025-12-31")
    return asked(tmp_path, raw.replace(b"hidden facts", facts.encode()))


def svg(content, size="25.5pt", attributes="", raw_prefix=""):
    markup = f'{raw_prefix}<svg {SVG_NS} width="{size}" height="{size}"{attributes}>{content}</svg>'
    return "data:image/svg+xml;base64," + base64.b64encode(markup.encode()).decode()


def placed(source, left, top, width=25.5, height=25.5):
    return (f'<img src="{source}" style="position:absolute;left:{left}pt;top:{top}pt;'
            f'width:{width}pt;height:{height}pt"/>')


ICON = svg('<path fill="#2BD124" d="M0 0H25V25H0Z"/>')
BESIDE, OVER = (500, 500), (0, 0)  # the first lines of a block start at its corner


@pytest.mark.parametrize("source", [
    ICON, svg('<defs><clipPath id="a"><rect width="25" height="25"/></clipPath></defs>'
              '<g clip-path="url(#a)"><path fill="#2BD124" d="M0 0H25V25Z"/></g>'),
    svg('<circle r="9" fill="green"/><text/>'.replace("<text/>", ""), attributes=' viewBox="0 0 25 25"'),
], ids=["icon", "clipped", "view-box"])
def test_an_icon_beside_the_text_is_drawn_and_said(tmp_path, source):
    out = asked_two(tmp_path, two(placed(source, *BESIDE)))
    assert not out.not_read and out.unread == ((1, 1),)
    with pymupdf.open(stream=out.pdf, filetype="pdf") as doc:
        assert doc[0].get_drawings()


@pytest.mark.parametrize("source", [
    ICON, svg('<rect width="25" height="25" style="fill:#fff"/>'), svg('<path d="M0 0H25V25Z"/>'),
    svg('<path fill="none" stroke="#fff" stroke-width="3" d="M0 9H25"/>'),
    svg('<g fill="none" style="fill:red"><rect width="9" height="9"/></g>'),
    svg('<style>.p{fill:none}</style><rect class="p" width="9" height="9"/>'),
], ids=["icon", "white-box", "fill-by-default", "wide-stroke", "inherited", "by-a-class"])
def test_a_drawing_that_could_cover_a_figure_spoils_its_block_alone(tmp_path, source):
    code, reason = left_out(tmp_path, two(placed(source, *OVER)))
    assert code == "register_not_printed" and "drawing" in reason and "«" not in reason, reason


@pytest.mark.parametrize("content", [
    '<rect width="25" height="25" fill="#ffffff" fill-opacity="0"/>',
    '<rect width="25" height="25" style="fill:#FFFFFF;fill-opacity:0"/>',
    '<rect width="25" height="25" fill="#fff" opacity="0"/>',
    '<path style="fill:transparent;stroke:#000;stroke-width:1pt" d="M0 9H25"/>',
    '<line x1="0" y1="9" x2="25" y2="9" stroke="#000"/>',
    '<rect width="25" height="25" fill="none" stroke="none" stroke-width="9"/>',
], ids=["opacity-0", "opacity-0-in-style", "element-opacity", "transparent", "line", "no-stroke"])
def test_a_drawing_that_paints_nothing_opaque_may_lie_over_text(tmp_path, content):
    out = asked_two(tmp_path, two(placed(svg(content), *OVER, 300, 40)))
    assert not out.not_read and not out.unread, (out.not_read, out.unread)


LOGO = svg("<style>.a{fill:#036;fill-opacity:1}.b{fill:red;stroke:blue;stroke-width:1}</style>"
           '<rect class="a" width="134" height="60"/>')


def test_the_style_of_a_drawing_does_not_reach_the_page(tmp_path):
    out = asked_two(tmp_path, two('<p class="a">333.333</p>' + placed(LOGO, *BESIDE, 134, 60),
                                  ".a { font-size: 9pt }"))
    assert not out.not_read
    with pymupdf.open(stream=out.pdf, filetype="pdf") as doc:
        [span] = [s for s in doc[0].get_texttrace() if "".join(chr(c[0]) for c in s["chars"])[:3] == "333"]
        assert span["color"] == (0.0, 0.0, 0.0)


@pytest.mark.parametrize("source", [
    svg("<text>999</text>"), svg("<script>x()</script>"), svg("<foreignObject/>"),
    svg(f'<image href="{PNG}" width="9" height="9"/>'), svg('<use href="#a"/>'),
    svg('<path filter="url(#f)" d="M0 0"/>'), svg('<path fill="url(https://x.example/a)" d="M0 0"/>'),
    svg('<rect onclick="x()" width="9" height="9"/>'), svg("<style>@import url(a.css);</style>"),
    svg("<style>.a{display:none}</style>"), svg("<style>.a{fill:url(https://x.example/a)}</style>"),
    svg('<rect style="fill:none;filter:blur(3px)" width="9" height="9"/>'),
    svg("&a;", raw_prefix='<!DOCTYPE svg [<!ENTITY a "9">]>'),
    svg("<g/>", raw_prefix='<!DOCTYPE svg [<!ENTITY a "9">]>'), svg("<g>999</g>"),
    svg("<style>@font-face{fill:red}</style>"),
], ids=["text", "script", "foreign", "raster", "use", "filter", "outside-fill", "handler", "import",
        "style-that-hides", "style-that-fetches", "filter-in-style", "entities", "entity-declared",
        "loose-words", "at-rule"])
def test_a_drawing_that_is_not_one_spoils_its_block_wherever_it_is(tmp_path, source):
    code, reason = left_out(tmp_path, two(placed(source, *BESIDE)))
    assert code == "register_not_understood" and "drawing" in reason, reason


RASTER = ("data:image/png;base64," + base64.b64encode(
    pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False).tobytes("png")).decode())


def test_an_image_half_outside_is_cut_at_the_edge(tmp_path):
    out = asked_two(tmp_path, two(placed(PNG, 580, 400, 40, 40)))
    assert not out.not_read and out.unread == ((1, 1),), out.not_read


def test_an_image_wholly_outside_is_not_drawn_and_no_picture_is_missing(tmp_path):
    out = asked_two(tmp_path, two(placed(PNG, -300, 400, 40, 40)))
    assert not out.not_read, out.not_read


def test_an_image_that_sticks_out_over_text_spoils_its_block(tmp_path):
    code, reason = left_out(tmp_path, two(placed(PNG, -20, 0, 100, 40)))
    assert code == "register_not_printed" and "image" in reason, reason


@pytest.mark.parametrize("inside", [
    '<div style="display:none">111.111</div>', '<marquee>x</marquee>', f'<img src="{OUTSIDE}"/>',
    '<div style="background:url(https://x.example/a.png)">x</div>',
    '<div style="position:absolute;left:-2000pt">111.111</div>', '<p>a</p><p style="break-before:page">b</p>',
], ids=["hidden", "unknown-element", "outside-image", "outside-in-style", "off-page", "two-pages"])
def test_whatever_touches_one_block_spoils_that_block_alone(tmp_path, inside):
    left_out(tmp_path, two(inside))


def test_a_rule_that_touches_one_block_spoils_that_block_alone(tmp_path):
    code, reason = left_out(tmp_path, two('<p class="w">x</p>', '.w::before { content: "999" }'))
    assert code == "register_not_understood" and "text of its own" in reason
    assert refused(tmp_path, two(style='div::before { content: "999" }'))[0] == "register_not_understood"
    assert refused(tmp_path, two(style='body { background: url(https://x.example/a) }'))[0] \
        == "register_not_understood"


def test_a_block_not_read_says_nothing_of_the_document(tmp_path):
    """Its text gives no company, close or perimeter; a later close in it still stops an untagged page."""
    hidden = '<span style="display:none">x</span>'
    cover = ONE.format(f"<div>{NAME} NIF {TAX_ID}</div>{hidden}")
    year = ONE.format("<div>Balance a 31 de diciembre de 2025</div>")
    assert refused(tmp_path, xhtml(cover, year))[0] == "register_wrong_company"
    first = ONE.format(GOOD)
    later = ONE.format(f"<div>Balance consolidado</div><div>31/12/2026</div>{hidden}")
    assert refused(tmp_path, xhtml(first, later))[0] == "register_close_unknown"
    group = ONE.format(f"<div>Balance consolidado a 31 de diciembre de 2025</div>{hidden}")
    assert asked(tmp_path, xhtml(first, group)).perimeter is None


@pytest.mark.parametrize(("first", "second"), [
    (f"<div>{NAME} NIF {TAX_ID}</div>{{}}", "<div>x</div>"),
    (f"<div>{NAME}</div>", f"<div>NIF {TAX_ID}</div>{{}}"),
    (f"<div>{NAME}</div>{{}}", f"<div>NIF {TAX_ID}</div>"),
], ids=["all-on-the-cover", "number-not-read", "cover-not-read"])
def test_nothing_of_a_block_not_read_says_whose_the_page_is(tmp_path, first, second):
    hidden = '<span style="display:none">x</span>'
    year = "<div>Balance a 31 de diciembre de 2025</div>"
    raw = xhtml(ONE.format(first.format(hidden)), ONE.format(year + second.format(hidden)
                                                            if "{}" not in second else second.format(hidden)))
    if "{}" in second:
        raw = xhtml(ONE.format(first), ONE.format(second.format(hidden)), ONE.format(year))
    assert refused(tmp_path, raw)[0] == "register_wrong_company"


def test_the_reason_quotes_nothing_of_the_block(tmp_path):
    code, reason = left_out(tmp_path, two('<div style="display:none">111.111</div>'))
    assert code == "register_hidden" and "111" not in reason and "block 1" in reason, reason


def test_the_pages_keep_their_numbers_around_the_blocks_not_read():
    blocks = [BLOCK.format(w=600, h=800, n=n) for n in range(1, 6)]
    blocks[1] = blocks[1].replace("block 2", '<marquee>x</marquee>')
    blocks[3] = blocks[3].replace("block 4", '<span style="color:#fff">4</span>')
    out = register.print_blocks(*register.page_blocks(xhtml(*blocks)), chunk=2)
    with pymupdf.open(stream=out, filetype="pdf") as doc:
        assert [p.get_text().split()[:2] for p in doc] == [
            ["block", "1"], ["Bloque", "2"], ["block", "3"], ["Bloque", "4"], ["block", "5"]]
# ---- the second look: covered, nearly invisible, the perimeter, the name and later closes --------------


def over(inside, covering, style=""):
    """``inside`` at a place of the page and ``covering`` painted later over it."""
    place = "position:absolute;left:100pt;top:300pt;font-size:12pt;line-height:14pt"
    return page(f'<div style="{place};{style}">{inside}</div><div style="{place}">{covering}</div>')


BOX = '<div style="background:{};width:{};height:14pt;{}"></div>'


@pytest.mark.parametrize("covering", [
    '<span style="background:#ffffff">999.999</span>', BOX.format("#fff", "7pt", ""),
    BOX.format("#fff", "50pt", "border-bottom:1pt solid black"),
    BOX.format("#fff", "50pt", "")
    + '<div style="margin-top:-8pt;width:50pt;border-top:1pt solid black"></div>',
    BOX.format("#000", "50pt", ""), BOX.format("rgba(255,255,255,0.8)", "50pt", ""),
    f'<img src="{PNG}" style="width:50pt;height:14pt;display:block"/>',
    BOX.format("linear-gradient(#fff,#fff)", "3pt", "margin-left:8pt"),
    '<div style="margin-top:6pt;width:50pt;border-top:2pt solid white"></div>',
    '<div style="margin-top:7pt;width:50pt;border-top:0.8pt solid white"></div>',
    '<div style="margin-top:5pt;width:50pt;border-top:4pt solid #111"></div>',
], ids=["other-figure", "first-digit", "box-with-a-line", "line-in-a-box", "black-box", "half-opaque",
        "picture", "gradient-strip", "white-rule-across",
        "thin-white-rule", "wide-dark-rule"])
def test_a_figure_covered_by_what_is_painted_later_refuses(tmp_path, covering):
    code, message = refused(tmp_path, over("111.111", covering))
    assert code == "register_not_printed" and "block 1" in message, message
    assert "covered" in message or "an image cannot be seen" in message, message


TABLE_USUAL = ("<table style='border-collapse:collapse;font-size:9pt;line-height:1'>" + "".join(
    f"<tr style='background:{'#eef' if i % 2 else '#fff'}'><td style='border:0.5pt solid #000;padding:0'>"
    f"Activo «{i}», depósitos (nota {i})</td><td style='background:#dde;border-bottom:1pt solid black;"
    f"text-align:right;padding:0'><u>{i}.234.567</u></td></tr>" for i in range(25)) + "</table>"
    "<div style='background:#036;color:#fff;font-weight:bold;font-size:24pt'>■ CABECERA 1.000</div>"
    "<div style='color:#999;font-size:5pt'>nota al pie en gris <sup>1</sup></div>"
    "<div style='border-bottom:2pt solid black;font-size:10pt;line-height:1'>Total 9.999</div>")


def test_a_table_of_the_usual_shape_is_printed(tmp_path):
    assert asked(tmp_path, page(TABLE_USUAL)).pages == 1


@pytest.mark.parametrize("style", [
    "color:#fefefe", "color:#f4f4f4", "opacity:0.02", "color:rgba(0,0,0,0.05)", "font-size:0.6pt",
    "font-size:40pt;transform:scale(0.02);transform-origin:left top",
    "background:#000;color:#030303"],
    ids=["almost-white", "very-light", "almost-transparent", "almost-transparent-colour", "tiny",
         "scaled-to-nothing", "almost-black-on-black"])
def test_nearly_invisible_text_refuses(tmp_path, style):
    code, message = refused(tmp_path, page(f'<div style="{style}">111.111</div>'))
    assert code == "register_not_printed" and "block 1" in message, message


# the perimeter: only the title of a statement with its date


@pytest.mark.parametrize("lines", [
    ("cuentas anuales consolidadas del Grupo conforme a",),
    ("Cuentas anuales consolidadas del Grupo conforme a",),
    ("cuentas anuales consolidadas del Grupo a 31 de diciembre de 2025",),
    ("Cuentas anuales consolidadas",),
    ("Balance consolidado", "Balance a 31 de diciembre de 2025"),
    ("Cuentas anuales consolidadas", "que el Grupo formula desde el 31 de diciembre de 2025 en adelante y"
     " que se explican más abajo en la memoria"),
], ids=["wrapped-sentence", "sentence-with-capital", "lower-case-with-date", "no-date",
        "date-of-another-title", "date-in-a-sentence"])
def test_no_perimeter_from_a_line_that_is_no_dated_title(tmp_path, lines):
    second = "".join(f"<div>{line}</div>" for line in lines)
    assert asked(tmp_path, xhtml(ONE.format(GOOD), ONE.format(second))).perimeter is None

@pytest.mark.parametrize(("lines", "perimeter"), [
    (("Balance consolidado a 31 de diciembre de 2025",), "group"),
    (("Balances consolidados", "al 31 de diciembre de 2025 y 2024"), "group"),
    (("Cuentas anuales consolidadas", "31 de diciembre de 2025",
      "Balance a 31 de diciembre de 2025"), "group"),
    (("Balance individual", "(miles de euros)", "a 31 de diciembre de 2025"), "solo"),
], ids=["one-line", "date-below", "date-alone-below", "units-between"])
def test_the_perimeter_of_a_dated_title(tmp_path, lines, perimeter):
    assert asked(tmp_path, said(NAME, *lines, f"NIF {TAX_ID}")).perimeter == perimeter


# the name: the same legal form and no loose number


@pytest.mark.parametrize("cover", [
    "Banco Inventado 2000, S.A.", "Banco Inventado, S.L.", "Banco Inventado, S.L.U.", "Banco Inventado 2000",
    "Banco Inventado plc", "Banco Inventado, S.A. 7"])
def test_another_form_or_a_loose_number_is_another_company(tmp_path, cover):
    raw = said(cover, "Balances al 31 de diciembre de 2025", f"NIF {TAX_ID}")
    assert refused(tmp_path, raw)[0] == "register_wrong_company"


@pytest.mark.parametrize("cover", [
    f"{NAME} y sociedades dependientes que componen el Grupo Inventado",
    f"{NAME} y sus entidades dependientes que integran el Grupo",
    f"{NAME} (en adelante, el Banco)", "Banco Inventado, S.A.U.", f"{NAME} 2025",
    f"{NAME} y sociedades dependientes (en adelante, el Grupo)"],
    ids=["group-that", "group-that-2", "hereinafter", "single-shareholder", "year-after-form", "both"])
def test_the_usual_words_after_the_name_still_name_it(tmp_path, cover):
    raw = said(cover, "Balances al 31 de diciembre de 2025", f"NIF {TAX_ID}")
    assert asked(tmp_path, raw).pages == 1


# later closes in other words


@pytest.mark.parametrize("later", [
    ["31st December 2025"], ["December 31st, 2025"], ["ejercicio 2025"], ["junio 2025"], ["June 2025"],
    ["Activo junio 2025 diciembre 2024"], ["(miles de euros)", "junio de 2025"],
    ["Balance del ejercicio 2025"],
], ids=["ordinal", "month-first-ordinal", "financial-year", "month-year", "english-month-year",
        "columns", "below-units", "title-of-the-year"])
def test_a_later_close_in_other_words_refuses(tmp_path, later):
    lines = (HEAD, "Balance a 31 de diciembre de 2024", *later)
    code, message = refused(tmp_path, said(*lines), close=date(2024, 12, 31))
    assert code == "register_close_unknown", message


@pytest.mark.parametrize("after", [
    "ejercicio 2024", "diciembre 2024", "Madrid, febrero 2025", "31st December 2024",
    "Las cuentas del ejercicio 2025 se formularán en marzo"])
def test_what_is_no_later_close_does_not_refuse(tmp_path, after):
    raw = said(HEAD, "Balance a 31 de diciembre de 2024", after)
    assert asked(tmp_path, raw, close=date(2024, 12, 31)).pages == 1


# screen and print


def test_a_rule_for_print_is_applied_and_one_for_the_screen_ignored(tmp_path):
    screen = ("@media screen { .a { display: none } body { background: url(https://x.example/a.png) } } "
              "@media only screen and (max-width: 600px) { .a { visibility: hidden } } "
              "@media print { .b { font-weight: bold } }")
    out = asked(tmp_path, page('<p class="a b">1.234</p>', screen))
    with pymupdf.open(stream=out.pdf, filetype="pdf") as doc:
        assert "1.234" in doc[0].get_text()
    assert refused(tmp_path, page('<p class="a">1.234</p>', "@media print { .a { display: none } }"))[0] \
        == "register_hidden"
    for_screen = xhtml(ONE.format(GOOD)).replace(b"<style>", b'<style media="screen">div{display:none}'
                                                 b"</style><style>")
    assert asked(tmp_path, for_screen).pages == 1


@pytest.mark.parametrize("rule", ["(max-width: 600px)", "print and (orientation: portrait)", "speech"])
def test_a_rule_under_a_condition_is_refused(tmp_path, rule):
    assert refused(tmp_path, page(style=f"@media {rule} {{ p {{ margin: 0 }} }}"))[0] \
        == "register_not_understood"


# ---- only some blocks, and finding them ---------------------------------------------------------------

TOTAL = "<div>Balance consolidado</div><div>Total activo 131.018.892</div>"
FIVE = xhtml(ONE.format(GOOD), ONE.format(TOTAL),
             ONE.format("<div>Cuenta de resultados</div>"), ONE.format('<div style="display:none">x</div>'),
             ONE.format("<div>TOTAL ACTÍVO del grupo</div>"))


def test_only_the_blocks_asked_are_printed_and_keep_their_numbers(tmp_path, monkeypatch):
    laid_out = []
    original = register._check_printed
    monkeypatch.setattr(register, "_check_printed",
                        lambda doc, page, block, number, drawings: (
                            laid_out.append(number), original(doc, page, block, number, drawings)))
    out = asked(tmp_path, FIVE, only=[2, 4])
    assert laid_out == [2] and out.pages == 5 and [n for n, _, _ in out.not_read] == [4], out.not_read
    first, second, third, fourth, fifth = texts(out)
    assert "131.018.892" in second and "no leído" in fourth
    assert (first, third, fifth) == ("bloque 1: no impreso", "bloque 3: no impreso", "bloque 5: no impreso")


@pytest.mark.parametrize("only", [[0], [6], [2, 9], []])
def test_a_block_that_is_not_there_refuses(tmp_path, only):
    assert refused(tmp_path, FIVE, only=only)[0] == "register_no_blocks"


def test_the_company_and_close_are_asked_of_the_whole_page_whatever_is_printed(tmp_path):
    assert refused(tmp_path, FIVE, only=[2], close=date(2024, 12, 31))[0] == "register_wrong_close"
    assert refused(tmp_path, FIVE, only=[2], name="Otro Banco, S.A.", lei=None)[0] == "register_wrong_company"


def test_the_blocks_that_hold_some_words_are_found_with_no_pdf(tmp_path, monkeypatch):
    path = tmp_path / "page.xhtml"
    path.write_bytes(FIVE)
    monkeypatch.setattr(register, "_print", lambda *a: pytest.fail("printed"))
    found = register.find_blocks(ADDRESS, str(path), ["total activo"], offline=True)
    assert found == register.Found(blocks=5, found=((2, "Total activo 131.018.892"),
                                                   (5, "TOTAL ACTÍVO del grupo")), not_read=(4,))
    def numbers(*words):
        return [n for n, _ in register.find_blocks(ADDRESS, str(path), words, offline=True).found]

    assert numbers("activo", "consolidado") == [2] and numbers("131.018.892") == [2]
    assert numbers("018") == [] and numbers("x") == []
    for words, address, code in (([], ADDRESS, "register_no_words"), (["  "], ADDRESS, "register_no_words"),
                                 (["a"], "https://attacker.example/x", "register_address")):
        with pytest.raises(register.RegisterError) as caught:
            register.find_blocks(address, str(path), words, offline=True)
        assert caught.value.code == code


def test_the_line_of_context_is_short_and_holds_the_words(tmp_path):
    long = "antes " * 60 + "total activo 1.234 " + "después " * 60
    path = tmp_path / "page.xhtml"
    path.write_bytes(xhtml(ONE.format(GOOD), ONE.format(f"<div>Total</div><div>{long}</div>"),
                           ONE.format("<div>Total</div><div>activo</div>")))
    (_, line), (_, split) = register.find_blocks(ADDRESS, str(path), ["total activo"], offline=True).found
    assert "total activo 1.234" in line and len(line) <= register.CONTEXT
    assert split == "Total activo"  # the words are on two lines


def test_one_dark_dot_does_not_make_a_text_visible(tmp_path):
    dot = '<div style="position:absolute;left:9pt;top:7pt;width:0.6pt;height:0.6pt;background:#000"></div>'
    text = '<div style="position:absolute;left:0;top:0;color:#fefefe;font-size:12pt">111.111.111</div>'
    raw = page(f'<div style="position:absolute;left:100pt;top:300pt">{dot}{text}</div>')
    code, message = refused(tmp_path, raw)
    assert code == "register_not_printed" and "hardly" in message, message


def test_asking_only_for_a_block_that_is_not_read_refuses(tmp_path):
    assert refused(tmp_path, FIVE, only=[4])[0] == "register_hidden"


@pytest.mark.parametrize("stroke", ['stroke="#fff" stroke-width="1"', 'stroke="#000" stroke-width="2"'],
                         ids=["white-line", "wide-dark-line"])
def test_a_line_of_a_drawing_across_a_figure_covers_it(tmp_path, stroke):
    markup = (f'<svg {SVG_NS} width="50pt" height="14pt"><line x1="0" y1="9" x2="66" y2="9" fill="none" '
              f"{stroke}/></svg>")
    line = "data:image/svg+xml;base64," + base64.b64encode(markup.encode()).decode()
    code, message = refused(tmp_path, over("111.111", f'<img src="{line}" style="width:50pt;height:14pt;'
                                                      'display:block"/>'))
    assert code == "register_not_printed" and "covered" in message, message


@pytest.mark.parametrize("line", [
    "El perímetro consolidado a 31 de diciembre de 2025",
    "Cuentas anuales consolidadas no formuladas a 31 de diciembre de 2025",
    "Estados financieros consolidados, véase la nota al 31 de diciembre de 2025",
], ids=["starts-with-no-statement", "not-drawn-up", "see-elsewhere"])
def test_a_dated_line_that_is_no_title_says_no_perimeter(tmp_path, line):
    assert asked(tmp_path, xhtml(ONE.format(GOOD), ONE.format(f"<div>{line}</div>"))).perimeter is None


def test_a_refusal_with_no_lei_says_to_try_with_it(tmp_path):
    """The first blocks of a real report are images: no name on the cover, the tagged LEI says who files."""
    raw = said("Informe", "31 de diciembre de 2025", hidden=context(LEI, "2025-12-31"))
    code, message = refused(tmp_path, raw, lei=None)
    assert code == "register_wrong_company" and "try again with --lei" in message, message
    assert asked(tmp_path, raw, lei=LEI).pages == 1


def test_a_refusal_with_the_lei_does_not_say_to_try_with_it(tmp_path):
    code, message = refused(tmp_path, said("Otro Banco, S.A.", "31 de diciembre de 2025"), lei=LEI)
    assert code == "register_wrong_company" and "--lei" not in message, message
