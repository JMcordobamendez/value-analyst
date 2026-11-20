"""The extension taxonomy of a report package: labels, definitions and the IFRS anchor of each
extension (evidence for an override, never applied), read from a zip within limits."""

import io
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
