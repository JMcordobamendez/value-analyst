"""A register's tagged page printed by page blocks, and only the page of the company and close asked."""

from __future__ import annotations

import socket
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
ADDRESS = "https://register.example/doc?e=1"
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
            f'<div style="display:none">{hidden}</div>'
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
    block = BLOCK.format(w=842, h=595, n=1).replace("block 1", '<img src="https://example.org/x.png"/>ok')
    asked_for: list[str] = []
    monkeypatch.setattr(URLFetcher, "fetch", lambda self, url, headers=None: asked_for.append(url))
    out = register.print_blocks(*register.page_blocks(xhtml(block)))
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
    said(f"{NAME}<div style='display: none'>{LEI}</div>", "Balance a 31 de diciembre de 2025"),
], ids=["name-alone", "tax-alone", "another-tax", "another-lei-tagged", "tagged-lei-contradicts",
        "hidden-inside-a-block"])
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
        register.print_page("https://u:p@register.example/x", str(tmp_path / "absent"), lei=LEI, close=CLOSE)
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
    "@media print { .gone { display: none } }"])
def test_text_hidden_by_the_stylesheet_counts_for_nothing(tmp_path, style):
    hidden = '<p class="gone" id="x">Balance a 31 de diciembre de 2025</p>'
    raw = said(HEAD, hidden, "Balance a 31 de diciembre de 2024").replace(
        b"p { font-size: 10pt }", style.encode())
    assert asked(tmp_path, raw, close=date(2024, 12, 31)).pages == 1


def test_the_hidden_attribute_counts_for_nothing(tmp_path):
    raw = said(HEAD, '<p hidden="">Balance a 31 de diciembre de 2025</p>')
    assert refused(tmp_path, raw)[0] == "register_close_unknown"


@pytest.mark.parametrize(("cover", "perimeter"), [
    ((f"Cuentas anuales consolidadas de {NAME}",), "group"),
    ((NAME, "y sociedades dependientes"), "group"),
    ((f"Cuentas anuales individuales de {NAME}",), "solo"),
    ((NAME, "Balance individual"), "solo"),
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
                                   "@media print { p {"])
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
    assert out.url == "https://register.example/real"


def test_the_register_is_not_followed_to_another_host():
    served = httpx.MockTransport(
        lambda request: httpx.Response(302, headers={"location": "https://other.example/x"}))
    with pytest.raises(PdfFetchError):
        register.read_page(ADDRESS, None, transport=served)


@pytest.mark.parametrize("cover", ["Banco Inventado Leasing", "Banco Inventado Seguros, S.A."])
def test_a_name_that_goes_on_is_another_company(tmp_path, cover):
    raw = said(cover, "Balances al 31 de diciembre de 2025", f"NIF {TAX_ID}")
    assert refused(tmp_path, raw, name="Banco Inventado")[0] == "register_wrong_company"
