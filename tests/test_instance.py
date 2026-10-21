from datetime import date
from decimal import Decimal

from valor.sec.instance import looks_like_inline_xbrl, parse_inline_facts

DOC = b"""<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"
      xmlns:xbrli="http://www.xbrl.org/2003/instance"
      xmlns:xbrldi="http://xbrl.org/2006/xbrldi"
      xmlns:us-gaap="http://fasb.org/us-gaap/2023"
      xmlns:acme="http://acme.example/20230930">
<body>
 <ix:header><ix:resources>
  <xbrli:context id="FY23"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   </xbrli:entity><xbrli:period><xbrli:startDate>2022-10-01</xbrli:startDate>
   <xbrli:endDate>2023-09-30</xbrli:endDate></xbrli:period></xbrli:context>
  <xbrli:context id="Q4"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   </xbrli:entity><xbrli:period><xbrli:startDate>2023-07-01</xbrli:startDate>
   <xbrli:endDate>2023-09-30</xbrli:endDate></xbrli:period></xbrli:context>
  <xbrli:context id="Seg"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   <xbrli:segment><xbrldi:explicitMember dimension="acme:RegionAxis">acme:EuropeMember
   </xbrldi:explicitMember></xbrli:segment></xbrli:entity><xbrli:period>
   <xbrli:startDate>2022-10-01</xbrli:startDate><xbrli:endDate>2023-09-30</xbrli:endDate>
   </xbrli:period></xbrli:context>
  <xbrli:context id="I23"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>
   </xbrli:entity><xbrli:period><xbrli:instant>2023-09-30</xbrli:instant></xbrli:period>
  </xbrli:context>
  <xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
  <xbrli:unit id="eps"><xbrli:divide><xbrli:unitNumerator><xbrli:measure>iso4217:USD
   </xbrli:measure></xbrli:unitNumerator><xbrli:unitDenominator><xbrli:measure>xbrli:shares
   </xbrli:measure></xbrli:unitDenominator></xbrli:divide></xbrli:unit>
 </ix:resources></ix:header>
 <p>Subscriptions <ix:nonFraction name="acme:SubscriptionRevenue" contextRef="FY23"
    unitRef="usd" decimals="-6" scale="6" format="ixt:num-dot-decimal">12,345</ix:nonFraction></p>
 <p>Loss <ix:nonFraction name="acme:OtherLoss" contextRef="FY23" unitRef="usd" scale="6"
    sign="-">1.5</ix:nonFraction> and nil
    <ix:nonFraction name="acme:Nothing" contextRef="FY23" unitRef="usd"
    format="ixt:fixed-zero">&#8212;</ix:nonFraction></p>
 <p>Quarter <ix:nonFraction name="acme:QuarterOnly" contextRef="Q4" unitRef="usd">5
    </ix:nonFraction> segment <ix:nonFraction name="acme:EuropeSales" contextRef="Seg"
    unitRef="usd">9</ix:nonFraction> standard
    <ix:nonFraction name="us-gaap:Revenues" contextRef="FY23" unitRef="usd">1</ix:nonFraction>
    balance <ix:nonFraction name="acme:Backlog" contextRef="I23" unitRef="usd" scale="3"
    format="ixt:num-comma-decimal">1.234,5</ix:nonFraction> per share
    <ix:nonFraction name="acme:Adj" contextRef="FY23" unitRef="eps">2.5</ix:nonFraction></p>
</body></html>"""

ARGS = dict(accession="0000999999-23-000001", form="10-K", filed=date(2023, 11, 1))


def by_name(facts):
    return {f.concept: f for f in facts}


def test_extension_facts_are_read_with_scale_sign_and_formats():
    facts, inline = parse_inline_facts(DOC, **ARGS)
    assert inline is True
    got = by_name(facts)
    assert got["acme:SubscriptionRevenue"].value == Decimal("12345000000")
    assert got["acme:SubscriptionRevenue"].start == date(2022, 10, 1)
    assert got["acme:SubscriptionRevenue"].end == date(2023, 9, 30)
    assert got["acme:SubscriptionRevenue"].unit == "USD"
    assert got["acme:OtherLoss"].value == Decimal("-1500000")  # sign + scale
    assert got["acme:Nothing"].value == 0  # em dash with a zero format
    assert got["acme:Backlog"].value == Decimal("1234500")  # comma decimal, scale 3
    assert got["acme:Backlog"].start is None and got["acme:Backlog"].end == date(2023, 9, 30)
    assert got["acme:Adj"].unit == "USD/shares"


def test_dimensional_and_standard_facts_are_not_returned():
    names = set(by_name(parse_inline_facts(DOC, **ARGS)[0]))
    assert "acme:EuropeSales" not in names  # segment context
    assert "us-gaap:Revenues" not in names  # companyfacts already has it


def test_filing_attributes_are_carried_and_fy_is_unknown():
    f = by_name(parse_inline_facts(DOC, **ARGS)[0])["acme:SubscriptionRevenue"]
    assert (f.accession, f.form, f.filed, f.fy) == (
        "0000999999-23-000001", "10-K", date(2023, 11, 1), None)


def test_a_document_without_inline_xbrl_is_reported_as_such():
    plain = b"<html><body><p>Revenue 1,000</p></body></html>"
    assert parse_inline_facts(plain, **ARGS) == ([], False)
    assert looks_like_inline_xbrl(DOC) and not looks_like_inline_xbrl(plain)


def test_garbage_does_not_crash():
    assert parse_inline_facts(b"not xml at all", **ARGS) == ([], False)


def test_standard_taxonomy_facts_are_skipped_unless_asked_for():
    ours = {f.concept for f in parse_inline_facts(DOC, accession="a", form="10-K",
                                                  filed=date(2023, 11, 3))[0]}
    assert ours and all(c.startswith("acme:") for c in ours)
    everything = DOC.replace(b'name="acme:OtherLoss"', b'name="us-gaap:OtherLoss"')
    both = {f.concept for f in parse_inline_facts(everything, accession="a", form="10-K",
                                                  filed=date(2023, 11, 3),
                                                  include_standard=True)[0]}
    assert "us-gaap:OtherLoss" in both and "acme:SubscriptionRevenue" in both
    default = {f.concept for f in parse_inline_facts(everything, accession="a", form="10-K",
                                                     filed=date(2023, 11, 3))[0]}
    assert "us-gaap:OtherLoss" not in default


def test_an_external_entity_is_never_expanded(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("424242")
    doc = DOC.replace(
        b'<html ', f'<!DOCTYPE html [<!ENTITY xxe SYSTEM "file://{secret}">]>\n<html '.encode(), 1
    ).replace(b">12,345<", b">&xxe;<")
    names = {f.concept: f.value for f in parse_inline_facts(doc, **ARGS)[0]}
    assert "acme:SubscriptionRevenue" not in names  # unreadable value is dropped, not read
    assert 424242 * 10**6 not in names.values()


def test_a_document_over_the_size_cap_is_reported_as_unscannable(monkeypatch):
    import valor.sec.instance as instance

    monkeypatch.setattr(instance, "MAX_DOCUMENT_BYTES", len(DOC) - 1)
    assert parse_inline_facts(DOC, **ARGS) == ([], False)
