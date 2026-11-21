"""The extension taxonomy of a report package: labels, definitions and the IFRS anchor of each
extension (evidence for an override, never applied), read from a zip within limits."""

import io
import time
import zipfile

import pytest

from valor.esef import package
from valor.esef.package import PackageError, read_package

EXT = {"ejm": "http://www.ejemplo-industrial.example/xbrl/2025-12-31"}
XSD = """<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="{ns}">
  <xs:element id="ejm_NetSales" name="NetSales"/>
  <xs:element id="ejm_TotalSales" name="TotalSales"/>
  <xs:element id="ejm_Orphan" name="Orphan"/>
</xs:schema>"""
IFRS = "https://xbrl.ifrs.org/taxonomy/2022-03-24/full_ifrs/full_ifrs-cor_2022-03-24.xsd"
DEF = f"""<?xml version="1.0"?>
<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
 <link:definitionLink
     xlink:type="extended"
     xlink:role="http://www.esma.europa.eu/xbrl/esef/role/esef_role-999999">
  <link:loc xlink:type="locator" xlink:href="{IFRS}#ifrs-full_Revenue" xlink:label="rev"/>
  <link:loc xlink:type="locator" xlink:href="ejm-2025-12-31.xsd#ejm_NetSales" xlink:label="net"/>
  <link:loc xlink:type="locator" xlink:href="ejm-2025-12-31.xsd#ejm_TotalSales" xlink:label="tot"/>
  <link:loc xlink:type="locator" xlink:href="{IFRS}#ifrs-full_RevenueFromSaleOfGoods" xlink:label="goods"/>
  <link:definitionArc
      xlink:type="arc"
      xlink:arcrole="http://www.esma.europa.eu/xbrl/esef/arcrole/wider-narrower"
      xlink:from="rev"
      xlink:to="net"/>
  <link:definitionArc
      xlink:type="arc"
      xlink:arcrole="http://www.esma.europa.eu/xbrl/esef/arcrole/wider-narrower"
      xlink:from="tot"
      xlink:to="goods"/>
  <link:definitionArc
      xlink:type="arc"
      xlink:arcrole="http://xbrl.org/int/dim/arcrole/domain-member"
      xlink:from="rev"
      xlink:to="tot"/>
 </link:definitionLink>
</link:linkbase>"""
LAB = """<?xml version="1.0"?>
<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
 <link:labelLink xlink:type="extended">
  <link:loc xlink:type="locator" xlink:href="ejm-2025-12-31.xsd#ejm_NetSales" xlink:label="net"/>
  <link:label
      xlink:type="resource"
      xlink:label="l_es"
      xlink:role="http://www.xbrl.org/2003/role/label"
      xml:lang="es">Importe neto de ventas</link:label>
  <link:label
      xlink:type="resource"
      xlink:label="l_en"
      xlink:role="http://www.xbrl.org/2003/role/label"
      xml:lang="en">Net  sales</link:label>
  <link:label
      xlink:type="resource"
      xlink:label="l_doc"
      xlink:role="http://www.xbrl.org/2003/role/documentation"
      xml:lang="en">Sales net of excise duties</link:label>
  <link:labelArc
      xlink:type="arc"
      xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-label"
      xlink:from="net"
      xlink:to="l_es"/>
  <link:labelArc
      xlink:type="arc"
      xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-label"
      xlink:from="net"
      xlink:to="l_en"/>
  <link:labelArc
      xlink:type="arc"
      xlink:arcrole="http://www.xbrl.org/2003/arcrole/concept-label"
      xlink:from="net"
      xlink:to="l_doc"/>
 </link:labelLink>
</link:linkbase>"""


def zipped(files: dict[str, str | bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return out.getvalue()


def a_package(**extra) -> bytes:
    root = "ejm-2025-12-31/"
    return zipped({root + "META-INF/taxonomyPackage.xml": "<taxonomyPackage/>",
                   root + "www.ejemplo-industrial.example/xbrl/ejm-2025-12-31.xsd": XSD.format(ns=EXT["ejm"]),
                   root + "www.ejemplo-industrial.example/xbrl/ejm-2025-12-31_def.xml": DEF,
                   root + "www.ejemplo-industrial.example/xbrl/ejm-2025-12-31_lab-en.xml": LAB,
                   root + "reports/ejm-2025-12-31-es.xhtml": "<html/>", **extra})


def test_each_extension_has_its_anchor_label_and_definition():
    info = read_package(a_package(), EXT)
    assert info.anchors == {
        "ejm:NetSales": [{"concept": "ifrs-full:Revenue", "relation": "narrower_than"}],
        "ejm:TotalSales": [{"concept": "ifrs-full:RevenueFromSaleOfGoods", "relation": "wider_than"}]}
    assert info.labels == {"ejm:NetSales": "Net sales"}  # English first, spaces folded
    assert info.definitions == {"ejm:NetSales": "Sales net of excise duties"}
    assert info.reports == ["ejm-2025-12-31/reports/ejm-2025-12-31-es.xhtml"]
    assert info.evidence("ejm:Orphan") == {"label": None, "definition": None, "anchors": []}


def test_only_the_wider_narrower_arcs_anchor_and_only_to_ifrs_elements():
    info = read_package(a_package(), EXT)
    assert all(a["concept"].startswith("ifrs-full:") for found in info.anchors.values() for a in found)
    assert "ifrs-full:Revenue" not in info.anchors  # the domain-member arc anchors nothing


def test_a_schema_of_another_namespace_names_no_extension():
    info = read_package(a_package(), {"other": "http://other.example/x"})
    assert info.anchors == {} and info.labels == {}


def test_a_package_that_is_not_a_zip_or_holds_broken_xml_is_refused():
    with pytest.raises(PackageError, match="not a zip archive"):
        read_package(b"PK-not-really", EXT)
    with pytest.raises(PackageError, match="not well-formed XML") as caught:
        read_package(a_package(**{"ejm-2025-12-31/broken_lab.xml": "<link:linkbase"}), EXT)
    assert caught.value.code == "package_unreadable"


def test_an_entity_in_a_linkbase_is_never_expanded():
    bomb = ('<?xml version="1.0"?><!DOCTYPE l [<!ENTITY e "boom">]>'
            '<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" '
            'xmlns:xlink="http://www.w3.org/1999/xlink"><link:labelLink xlink:type="extended">'
            '<link:loc xlink:href="ejm-2025-12-31.xsd#ejm_Orphan" xlink:label="o"/>'
            '<link:label xlink:label="t" xlink:role="http://www.xbrl.org/2003/role/label">&e;</link:label>'
            '<link:labelArc xlink:from="o" xlink:to="t"/></link:labelLink></link:linkbase>')
    info = read_package(a_package(**{"ejm-2025-12-31/x_lab.xml": bomb}), EXT)
    assert "boom" not in info.labels.get("ejm:Orphan", "")
    assert info.labels["ejm:NetSales"] == "Net sales"


def test_a_package_beyond_the_limits_is_refused_whole(monkeypatch):
    monkeypatch.setattr(package, "MAX_UNPACKED", 1000)
    with pytest.raises(PackageError, match="beyond the limits") as caught:
        read_package(a_package(), EXT)
    assert caught.value.code == "package_too_large"
    monkeypatch.setattr(package, "MAX_UNPACKED", 300_000_000)
    monkeypatch.setattr(package, "MAX_ENTRIES", 3)
    with pytest.raises(PackageError, match="files in the package"):
        read_package(a_package(), EXT)


def _shared_label_linkbase(order: tuple[str, str]) -> str:
    """One xlink:label carrying a standard label and a documentation resource (as Pluxee's package does)."""
    kinds = {"label": ("http://www.xbrl.org/2003/role/label", "Orphan label"),
             "documentation": ("http://www.xbrl.org/2003/role/documentation", "Orphan documentation")}
    resources = "".join(
        f'<link:label xlink:type="resource" xlink:label="shared" xlink:role="{kinds[k][0]}" '
        f'xml:lang="en">{kinds[k][1]}</link:label>' for k in order)
    return ('<?xml version="1.0"?><link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" '
            'xmlns:xlink="http://www.w3.org/1999/xlink"><link:labelLink xlink:type="extended">'
            '<link:loc xlink:type="locator" xlink:href="ejm-2025-12-31.xsd#ejm_Orphan" xlink:label="o"/>'
            f'{resources}<link:labelArc xlink:type="arc" xlink:from="o" xlink:to="shared"/>'
            '</link:labelLink></link:linkbase>')


@pytest.mark.parametrize("order", [("label", "documentation"), ("documentation", "label")])
def test_a_label_and_a_documentation_sharing_one_xlink_label_are_both_kept(order):
    shared = {"ejm-2025-12-31/shared_lab.xml": _shared_label_linkbase(order)}
    info = read_package(a_package(**shared), EXT)
    assert info.evidence("ejm:Orphan") == {"label": "Orphan label", "definition": "Orphan documentation",
                                           "anchors": []}


LB = ('<?xml version="1.0"?><link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" '
      'xmlns:xlink="http://www.w3.org/1999/xlink">{}</link:linkbase>')
ROLE_LABEL, ROLE_DOC = "http://www.xbrl.org/2003/role/label", "http://www.xbrl.org/2003/role/documentation"


def _loc(label: str, concept: str) -> str:
    href = f"ejm-2025-12-31.xsd#ejm_{concept}"
    return f'<link:loc xlink:type="locator" xlink:href="{href}" xlink:label="{label}"/>'


def _res(label: str, role: str, lang: str, text: str) -> str:
    return (f'<link:label xlink:type="resource" xlink:label="{label}" xlink:role="{role}" '
            f'xml:lang="{lang}">{text}</link:label>')


def _label_arc(src: str, to: str) -> str:
    return f'<link:labelArc xlink:type="arc" xlink:from="{src}" xlink:to="{to}"/>'


def _label_package(*parts: str, xsd: str | None = None) -> bytes:
    body = '<link:labelLink xlink:type="extended">' + "".join(parts) + "</link:labelLink>"
    return zipped({"p/ejm-2025-12-31.xsd": xsd or XSD.format(ns=EXT["ejm"]), "p/x_lab.xml": LB.format(body)})


def _definition_package(*parts: str) -> bytes:
    body = '<link:definitionLink xlink:type="extended">' + "".join(parts) + "</link:definitionLink>"
    return zipped({"p/ejm-2025-12-31.xsd": XSD.format(ns=EXT["ejm"]), "p/x_def.xml": LB.format(body)})


def _wider_narrower(src: str, to: str) -> str:
    return (f'<link:definitionArc xlink:type="arc" xlink:arcrole="{package.WIDER_NARROWER}" '
            f'xlink:from="{src}" xlink:to="{to}"/>')


def test_a_label_reaches_every_locator_that_shares_the_arcs_label():
    info = read_package(_label_package(_loc("o", "NetSales"), _loc("o", "TotalSales"),
                                       _res("t", ROLE_LABEL, "en", "Shared"), _label_arc("o", "t")), EXT)
    assert info.labels == {"ejm:NetSales": "Shared", "ejm:TotalSales": "Shared"}


def test_a_locator_without_a_concept_does_not_hide_the_one_that_shares_its_label():
    nothing = '<link:loc xlink:type="locator" xlink:href="elsewhere.xsd#nothing" xlink:label="o"/>'
    info = read_package(_label_package(_loc("o", "NetSales"), nothing,
                                       _res("t", ROLE_LABEL, "en", "Kept"), _label_arc("o", "t")), EXT)
    assert info.labels == {"ejm:NetSales": "Kept"}


def test_a_definition_arc_anchors_every_locator_that_shares_its_label():
    ifrs = f'<link:loc xlink:type="locator" xlink:href="{IFRS}#ifrs-full_Revenue" xlink:label="rev"/>'
    info = read_package(_definition_package(ifrs, _loc("n", "NetSales"), _loc("n", "TotalSales"),
                                            _wider_narrower("rev", "n")), EXT)
    assert sorted(info.anchors) == ["ejm:NetSales", "ejm:TotalSales"]


def test_a_repeated_locator_does_not_repeat_the_anchor():
    ifrs = f'<link:loc xlink:type="locator" xlink:href="{IFRS}#ifrs-full_Revenue" xlink:label="rev"/>'
    info = read_package(_definition_package(ifrs, _loc("n", "NetSales"), _loc("n", "NetSales"),
                                            _wider_narrower("rev", "n")), EXT)
    assert info.anchors == {"ejm:NetSales": [{"concept": "ifrs-full:Revenue", "relation": "narrower_than"}]}


@pytest.mark.parametrize("order", [("nl", "en"), ("en", "nl")])
def test_the_english_documentation_is_the_definition_whatever_the_order(order):
    docs = [_res("t", ROLE_DOC, lang, f"definition {lang}") for lang in order]
    info = read_package(_label_package(_loc("o", "NetSales"), *docs, _label_arc("o", "t")), EXT)
    assert info.definitions == {"ejm:NetSales": "definition en"}


def test_the_first_documentation_of_one_language_is_the_definition():
    docs = [_res("t", ROLE_DOC, "en", text) for text in ("zzz first", "aaa second")]
    info = read_package(_label_package(_loc("o", "NetSales"), *docs, _label_arc("o", "t")), EXT)
    assert info.definitions == {"ejm:NetSales": "zzz first"}


@pytest.mark.parametrize("shape", ["one_arc", "many_arcs"])
def test_a_linkbase_that_fans_out_beyond_the_cap_is_refused_whole_and_at_once(shape):
    n = 2000  # 4,000,000 pairs against a cap of 1,000,000: a quadratic walk would take half a minute
    resources = [_res("t", ROLE_LABEL, "en", f"label {i}") for i in range(n)]
    many = "".join(f'<xs:element id="ejm_Concept{i}" name="Concept{i}"/>' for i in range(n))
    xsd = XSD.replace("</xs:schema>", many + "</xs:schema>").format(ns=EXT["ejm"])
    if shape == "one_arc":  # n locators of one label to n resources of one label, a single arc
        parts = [_loc("o", f"Concept{i}") for i in range(n)] + resources + [_label_arc("o", "t")]
    else:  # one locator, n resources of one label, n identical arcs
        parts = [_loc("o", "NetSales")] + resources + [_label_arc("o", "t")] * n
    with pytest.raises(PackageError, match="relationships") as refused:
        read_package(_label_package(*parts, xsd=xsd), EXT)
    assert refused.value.code == "package_too_large"


def test_the_cap_counts_the_pairs_of_the_whole_package(monkeypatch):
    monkeypatch.setattr(package, "MAX_RELATIONSHIPS", 3)
    parts = [_loc("o", "NetSales"), _res("t", ROLE_LABEL, "en", "x")] + [_label_arc("o", "t")] * 3
    assert read_package(_label_package(*parts), EXT).labels == {"ejm:NetSales": "x"}  # 3 pairs: at the cap
    with pytest.raises(PackageError, match="relationships"):
        read_package(_label_package(*parts, _label_arc("o", "t")), EXT)  # the 4th pair: beyond it


def _definition_over_cap(n: int) -> bytes:
    ifrs = "".join(f'<link:loc xlink:type="locator" xlink:href="{IFRS}#ifrs-full_C{i}" xlink:label="w"/>'
                   for i in range(n))
    many = "".join(f'<xs:element id="ejm_E{i}" name="E{i}"/>' for i in range(n))
    xsd = XSD.replace("</xs:schema>", many + "</xs:schema>").format(ns=EXT["ejm"])
    body = "".join(_loc("n", f"E{i}") for i in range(n)) + ifrs + _wider_narrower("w", "n")
    link = '<link:definitionLink xlink:type="extended">' + body + "</link:definitionLink>"
    return zipped({"p/ejm-2025-12-31.xsd": xsd, "p/x_def.xml": LB.format(link)})


def test_a_definition_linkbase_that_fans_out_beyond_the_cap_is_refused_whole():
    with pytest.raises(PackageError, match="relationships") as refused:
        read_package(_definition_over_cap(2000), EXT)  # 4,000,000 pairs from one arc
    assert refused.value.code == "package_too_large"


class _Counting(str):
    """A role that counts how often it is compared: a pair walked is a comparison made."""

    seen = 0

    def __eq__(self, other):
        _Counting.seen += 1
        return str.__eq__(self, other)

    __hash__ = str.__hash__


def test_the_cap_refuses_an_arc_before_walking_any_of_its_pairs(monkeypatch):
    monkeypatch.setattr(package, "MAX_RELATIONSHIPS", 3)
    monkeypatch.setattr(package, "DOCUMENTATION_ROLE", _Counting(ROLE_DOC))
    _Counting.seen = 0
    parts = [_loc("o", "NetSales"), _loc("o", "TotalSales"), _res("t", ROLE_LABEL, "en", "a"),
             _res("t", ROLE_LABEL, "en", "b"), _label_arc("o", "t")]  # 2 x 2 = 4 pairs against 3
    with pytest.raises(PackageError, match="relationships"):
        read_package(_label_package(*parts), EXT)
    assert _Counting.seen == 0


def _two_linkbase_package(arcs_per_file: int, links_per_file: int = 1) -> bytes:
    link = ('<link:labelLink xlink:type="extended">' + _loc("o", "NetSales")
            + _res("t", ROLE_LABEL, "en", "x") + _label_arc("o", "t") * arcs_per_file + "</link:labelLink>")
    return zipped({"p/ejm-2025-12-31.xsd": XSD.format(ns=EXT["ejm"]),
                   "p/a_lab.xml": LB.format(link * links_per_file),
                   "p/b_lab.xml": LB.format(link * links_per_file)})


def test_the_cap_counts_every_file_and_every_link_of_the_package_together(monkeypatch):
    monkeypatch.setattr(package, "MAX_RELATIONSHIPS", 4)
    assert read_package(_two_linkbase_package(2), EXT).labels == {"ejm:NetSales": "x"}  # 2 + 2: at the cap
    with pytest.raises(PackageError, match="relationships"):
        read_package(_two_linkbase_package(3), EXT)  # each file under it (3 <= 4), together beyond
    with pytest.raises(PackageError, match="relationships"):
        read_package(_two_linkbase_package(1, links_per_file=3), EXT)  # 3 links a file: 6 in all


def test_a_great_many_locators_of_one_label_keep_their_order_and_are_read_in_linear_time():
    n = 50_000  # a quadratic membership test over the list of a label took 35 s here, the set 0.2 s
    locs = "".join(f'<link:loc xlink:type="locator" xlink:href="{IFRS}#ifrs-full_C{i}" xlink:label="o"/>'
                   for i in range(n))
    body = _label_package(locs, _res("t", ROLE_LABEL, "en", "x"), _label_arc("o", "t"))
    started = time.perf_counter()
    info = read_package(body, EXT)
    assert time.perf_counter() - started < 5  # 20 times the linear cost, 7 times under the quadratic one
    assert list(info.labels) == [f"ifrs-full:C{i}" for i in range(n)]


class _CountingExtensions(dict):
    """The extensions dict of a read, counting how often a concept is tested against it."""

    seen = 0

    def __contains__(self, key):
        type(self).seen += 1
        return super().__contains__(key)


def test_the_cap_refuses_a_definition_arc_before_walking_any_of_its_pairs(monkeypatch):
    monkeypatch.setattr(package, "MAX_RELATIONSHIPS", 3)
    _CountingExtensions.seen = 0
    ifrs = "".join(f'<link:loc xlink:type="locator" xlink:href="{IFRS}#ifrs-full_{c}" xlink:label="w"/>'
                   for c in ("Revenue", "RevenueFromSaleOfGoods"))
    parts = [ifrs, _loc("n", "NetSales"), _loc("n", "TotalSales"), _wider_narrower("w", "n")]  # 2 x 2 = 4
    with pytest.raises(PackageError, match="relationships"):
        read_package(_definition_package(*parts), _CountingExtensions(EXT))
    assert _CountingExtensions.seen == 0
