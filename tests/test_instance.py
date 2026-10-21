from datetime import date
from decimal import Decimal

import pytest

from valor.sec.instance import (
    UnscannableDocument,
    looks_like_inline_xbrl,
    parse_inline_facts,
    scan_inline,
)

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


# ---- documents that cannot be read completely are an error, never a partial list ------------

def test_a_document_over_the_size_cap_is_unscannable_not_inline_free(monkeypatch):
    import valor.sec.instance as instance

    monkeypatch.setattr(instance, "MAX_DOCUMENT_BYTES", len(DOC) - 1)
    with pytest.raises(UnscannableDocument, match="too_large"):
        parse_inline_facts(DOC, **ARGS)
    plain = b"<html><body>" + b"x" * len(DOC) + b"</body></html>"
    assert parse_inline_facts(plain, **ARGS) == ([], False)  # nothing to scan is not an error


def _facts_doc(n=10, middle=b""):
    body = b"".join(
        b'<p><ix:nonFraction name="acme:F%d" contextRef="FY23" unitRef="usd">%d</ix:nonFraction></p>'
        % (k, k + 1) + (middle if k == 0 else b"")
        for k in range(n))
    head, tail = DOC.split(b"<p>Subscriptions", 1)
    return head + body + b"</body></html>"


def test_the_helper_document_reads_completely():
    facts, inline = parse_inline_facts(_facts_doc(), **ARGS)
    assert inline and len(facts) == 10


def test_a_truncated_download_is_unscannable_not_a_shorter_list():
    doc = _facts_doc()
    for cut in (doc.index(b"acme:F5"), doc.index(b'unitRef="usd">10') + len(b'unitRef="usd">')):
        with pytest.raises(UnscannableDocument):
            parse_inline_facts(doc[:cut], **ARGS)


def test_a_text_node_over_libxml_limits_is_unscannable():
    doc = _facts_doc(middle=b"<p>" + b"a" * 11_000_000 + b"</p>")
    with pytest.raises(UnscannableDocument):
        parse_inline_facts(doc, **ARGS)


def test_an_over_deep_document_is_unscannable():
    doc = _facts_doc(middle=b"<div>" * 300 + b"</div>" * 300)
    with pytest.raises(UnscannableDocument):
        parse_inline_facts(doc, **ARGS)


def test_the_reason_is_carried_on_the_exception():
    with pytest.raises(UnscannableDocument) as err:
        parse_inline_facts(_facts_doc()[:-30], **ARGS)
    assert err.value.reason and err.value.reason in str(err.value)


# ---- the reader never guesses a number -------------------------------------------------------

def _one(value, *, attrs=b'unitRef="usd"', ctx=b"FY23", name=b"acme:X", inner=None):
    """A document with one fact; returns the scan."""
    fact = (b'<ix:nonFraction name="' + name + b'" contextRef="' + ctx + b'" ' + attrs + b">"
            + (value if inner is None else inner) + b"</ix:nonFraction>")
    head, _ = DOC.split(b"<p>Subscriptions", 1)
    return scan_inline(head + b"<p>" + fact + b"</p></body></html>", **ARGS)


def _unread(scan):
    return [(u.concept, u.reason.split(":")[0]) for u in scan.unread]


def test_a_nil_fact_has_no_value_and_is_not_an_unread_fact():
    scan = _one(b"", attrs=b'unitRef="usd" xsi:nil="true" '
                b'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"')
    assert scan.facts == [] and scan.unread == []


@pytest.mark.parametrize("text", [b"", b"-", "—".encode(), "–".encode(), b"  "])
def test_an_empty_or_dash_value_without_a_zero_format_is_unread_not_zero(text):
    scan = _one(text, attrs=b'unitRef="usd" format="ixt:num-dot-decimal"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "empty_value")]
    assert _unread(_one(text)) == [("acme:X", "empty_value")]  # no format at all either


@pytest.mark.parametrize("fmt", ["ixt:zerodash", "ixt:fixed-zero", "ixt4:fixedzero"])
def test_zero_formats_read_zero(fmt):
    scan = _one("—".encode(), attrs=b'unitRef="usd" format="' + fmt.encode() + b'"')
    assert [f.value for f in scan.facts] == [0] and scan.unread == []


def test_an_unknown_format_is_unread():
    scan = _one(b"1.234,5", attrs=b'unitRef="usd" format="ixt:mystery"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "unknown_format")]


def test_words_formats_are_unread():
    scan = _one(b"four", attrs=b'unitRef="usd" format="ixt-sec:numwordsen"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "words_format")]


@pytest.mark.parametrize("fmt, text, want", [
    ("ixt:numspacecomma", "1 234,5", "1234.5"),
    ("ixt:numspacedot", "1 234.5", "1234.5"),
    ("ixt:numspacedot", "1 234.5", "1234.5"),
    ("ixt:numspacecomma", "1\u202f234\u00a0567,5", "1234567.5"),
    ("ixt:numdotdecimal", "1,234.5", "1234.5"),
    ("ixt4:num-comma-decimal", "1.234,5", "1234.5"),
])
def test_known_number_formats(fmt, text, want):
    scan = _one(text.encode(), attrs=b'unitRef="usd" format="' + fmt.encode() + b'"')
    assert [f.value for f in scan.facts] == [Decimal(want)]


def test_a_value_without_format_must_be_a_plain_decimal():
    assert [f.value for f in _one(b"2.5").facts] == [Decimal("2.5")]
    assert _unread(_one(b"1,5")) == [("acme:X", "bad_number")]


@pytest.mark.parametrize("text", [b"NaN", b"Infinity", b"-Infinity", b"sNaN", b"1_000", b"1e5",
                                  b"abc"])
def test_non_finite_and_non_decimal_text_is_unread(text):
    scan = _one(text)
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


def test_scale_is_applied_without_losing_digits():
    big = b"123456789012345678901234567890"
    [fact] = _one(big, attrs=b'unitRef="usd" scale="3"').facts
    assert fact.value == Decimal("123456789012345678901234567890000")
    [neg] = _one(b"5", attrs=b'unitRef="usd" scale="-2"').facts
    assert neg.value == Decimal("0.05")


@pytest.mark.parametrize("scale", ["abc", "99999999999", "1000000", "1.5", "-1000000", "31"])
def test_a_bad_scale_makes_only_that_fact_unread(scale):
    scan = _one(b"5", attrs=b'unitRef="usd" scale="' + scale.encode() + b'"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_scale")]


def test_a_bad_scale_does_not_stop_the_other_facts():
    doc = DOC.replace(b'scale="6" format', b'scale="zz" format')
    scan = scan_inline(doc, **ARGS)
    names = {f.concept for f in scan.facts}
    assert "acme:SubscriptionRevenue" not in names and "acme:OtherLoss" in names
    assert ("acme:SubscriptionRevenue", "bad_scale") in _unread(scan)


def test_a_malformed_context_only_hurts_the_facts_that_use_it():
    bad = DOC.replace(b"<xbrli:instant>2023-09-30</xbrli:instant>",
                      b"<xbrli:instant>2023-09-30T00:00:00</xbrli:instant>")
    scan = scan_inline(bad, **ARGS)
    names = {f.concept for f in scan.facts}
    assert "acme:Backlog" not in names and "acme:SubscriptionRevenue" in names
    assert ("acme:Backlog", "bad_context") in _unread(scan)
    impossible = DOC.replace(b"2022-10-01", b"2022-02-30")
    assert ("acme:SubscriptionRevenue", "bad_context") in _unread(scan_inline(impossible, **ARGS))


def test_unknown_context_and_unit_are_unread_not_dropped_silently():
    assert _unread(_one(b"5", ctx=b"NOPE")) == [("acme:X", "unknown_context")]
    assert _unread(_one(b"5", attrs=b'unitRef="nope"')) == [("acme:X", "unknown_unit")]


def test_a_name_without_prefix_is_unread():
    assert _unread(_one(b"5", name=b"Revenue")) == [("Revenue", "unqualified_name")]


def test_facts_skipped_on_purpose_are_not_counted_as_unread():
    scan = scan_inline(DOC, **ARGS)
    unread = {u.concept for u in scan.unread}
    assert "acme:EuropeSales" not in unread and "us-gaap:Revenues" not in unread


def test_a_dimension_in_a_scenario_discards_the_fact_like_a_segment():
    scen = DOC.replace(b"<xbrli:segment>", b"<xbrli:scenario>").replace(
        b"</xbrli:segment>", b"</xbrli:scenario>")
    assert "acme:EuropeSales" not in by_name(parse_inline_facts(scen, **ARGS)[0])


# ---- namespaces decide, not prefixes -------------------------------------------------------

def test_standard_is_decided_by_namespace_not_by_prefix():
    renamed = DOC.replace(b'name="us-gaap:Revenues"', b'name="gaap2:Revenues"').replace(
        b'xmlns:acme=', b'xmlns:gaap2="http://fasb.org/us-gaap/2023" xmlns:acme=')
    assert "gaap2:Revenues" not in by_name(parse_inline_facts(renamed, **ARGS)[0])
    assert "gaap2:Revenues" in by_name(parse_inline_facts(renamed, include_standard=True,
                                                          **ARGS)[0])
    hijack = DOC.replace(b'name="us-gaap:Revenues"', b'name="acme2:Revenues"').replace(
        b'xmlns:acme=', b'xmlns:acme2="http://acme.example/us-gaap" xmlns:acme=')
    assert "acme2:Revenues" in by_name(parse_inline_facts(hijack, **ARGS)[0])


@pytest.mark.parametrize("ns", ["http://xbrl.sec.gov/cyd/2023", "http://xbrl.sec.gov/dei/2023",
                                "http://fasb.org/srt/2023",
                                "http://xbrl.ifrs.org/taxonomy/2023-03-23/ifrs-full"])
def test_every_standard_namespace_family_is_skipped(ns):
    doc = DOC.replace(b'name="us-gaap:Revenues"', b'name="zz:Revenues"').replace(
        b'xmlns:acme=', b'xmlns:zz="' + ns.encode() + b'" xmlns:acme=')
    assert "zz:Revenues" not in by_name(parse_inline_facts(doc, **ARGS)[0])


def test_inline_detection_is_by_namespace_and_both_versions_are_read():
    other = DOC.replace(b"ix:", b"inl:").replace(b"xmlns:ix=", b"xmlns:inl=")
    assert looks_like_inline_xbrl(other)
    assert "acme:SubscriptionRevenue" in by_name(parse_inline_facts(other, **ARGS)[0])
    old = DOC.replace(b"2013/inlineXBRL", b"2008/inlineXBRL")
    assert "acme:SubscriptionRevenue" in by_name(parse_inline_facts(old, **ARGS)[0])
    assert not looks_like_inline_xbrl(b"<p>an ix:nonFraction mention</p>")


def test_pure_and_plain_xbrli_units_follow_companyfacts():
    doc = DOC.replace(b'unitRef="eps">2.5', b'unitRef="pure">2.5').replace(
        b"</ix:resources>", b'<xbrli:unit id="pure"><xbrli:measure>xbrli:pure</xbrli:measure>'
        b"</xbrli:unit></ix:resources>")
    assert by_name(parse_inline_facts(doc, **ARGS)[0])["acme:Adj"].unit == "pure"
    custom = DOC.replace(b"iso4217:USD\n   </xbrli:measure></xbrli:unitNumerator>",
                         b"acme:Widgets\n   </xbrli:measure></xbrli:unitNumerator>")
    assert by_name(parse_inline_facts(custom, **ARGS)[0])["acme:Adj"].unit == "acme:Widgets/shares"


def test_parse_inline_facts_is_the_pair_of_the_scan():
    scan = scan_inline(DOC, **ARGS)
    assert parse_inline_facts(DOC, **ARGS) == (scan.facts, scan.has_inline)
    assert scan.unread == []


def test_format_names_are_case_insensitive():
    scan = _one(b"1.234,5", attrs=b'unitRef="usd" format="ixt:NumCommaDecimal"')
    assert [f.value for f in scan.facts] == [Decimal("1234.5")]


# ---- fix round 2 -----------------------------------------------------------------------------

@pytest.mark.parametrize("text", [b"foo 12", b"12", b"1,5", "١".encode()])
def test_zero_formats_accept_only_empty_dash_or_zero_text(text):
    scan = _one(text, attrs=b'unitRef="usd" format="ixt:zerodash"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_zero")]


@pytest.mark.parametrize("text", [b"", b"-", b"0", b"0.00", " — ".encode()])
def test_zero_formats_read_zero_for_zero_like_text(text):
    scan = _one(text, attrs=b'unitRef="usd" format="ixt:fixed-zero"')
    assert [f.value for f in scan.facts] == [0]


@pytest.mark.parametrize("fmt, text", [
    ("ixt:numcommadot", "1,23,4"), ("ixt:numcommadot", "1,2"), ("ixt:numcommadot", ",123"),
    ("ixt:numdotdecimal", "12,34.5"), ("ixt:numcommadecimal", "1.23,4"),
    ("ixt:numcommadecimal", "1.2345,6"), ("ixt:numspacecomma", "1 23,4"),
    ("ixt:numdotdecimal", "1,234,"), ("ixt:numdotdecimal", "1.2.3"),
])
def test_digit_grouping_is_validated(fmt, text):
    scan = _one(text.encode(), attrs=b'unitRef="usd" format="' + fmt.encode() + b'"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


@pytest.mark.parametrize("fmt, text, want", [
    ("ixt:numcommadot", "1,234,567.5", "1234567.5"), ("ixt:numcommadot", "123", "123"),
    ("ixt:numcommadot", "0.5", "0.5"), ("ixt:numdotdecimal", "1234567.5", "1234567.5"),
    ("ixt:numcommadecimal", "1.234.567,5", "1234567.5"), ("ixt:numcommadecimal", "0,5", "0.5"),
    ("ixt:numspacedot", "1 234 567.5", "1234567.5"),
])
def test_well_grouped_numbers_are_read(fmt, text, want):
    scan = _one(text.encode(), attrs=b'unitRef="usd" format="' + fmt.encode() + b'"')
    assert [f.value for f in scan.facts] == [Decimal(want)]


@pytest.mark.parametrize("fmt", ["", "ixt:numcommadot"])
def test_interior_whitespace_needs_a_space_grouping_format(fmt):
    attrs = b'unitRef="usd"' + (b' format="' + fmt.encode() + b'"' if fmt else b"")
    for text in (b"1 2 3", "1 234".encode()):
        scan = _one(text, attrs=attrs)
        assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


@pytest.mark.parametrize("text", ["1.\u0661", "١٢", "१२", "１２"])
def test_only_ascii_digits_are_numbers(text):
    assert _unread(_one(text.encode())) == [("acme:X", "bad_number")]


NIL = b'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'


@pytest.mark.parametrize("flag", [b"true", b"1"])
def test_nil_accepts_true_and_one(flag):
    scan = _one(b"", attrs=b'unitRef="usd" xsi:nil="' + flag + b'" ' + NIL)
    assert scan.facts == [] and scan.unread == []


def test_nil_false_or_zero_is_not_nil():
    for flag in (b"false", b"0"):
        scan = _one(b"7", attrs=b'unitRef="usd" xsi:nil="' + flag + b'" ' + NIL)
        assert [f.value for f in scan.facts] == [7]


def test_a_nil_fact_with_content_is_unread():
    scan = _one(b"7", attrs=b'unitRef="usd" xsi:nil="true" ' + NIL)
    assert scan.facts == [] and _unread(scan) == [("acme:X", "nil_with_content")]


def test_https_standard_namespaces_are_standard():
    for ns in ("https://xbrl.ifrs.org/taxonomy/2023-03-23/ifrs-full", "https://fasb.org/us-gaap/2023",
               "https://xbrl.sec.gov/dei/2023", "http://www.xbrl.org/dtr/type/2022-03-31"):
        doc = DOC.replace(b'name="us-gaap:Revenues"', b'name="zz:Revenues"').replace(
            b'xmlns:acme=', b'xmlns:zz="' + ns.encode() + b'" xmlns:acme=')
        assert "zz:Revenues" not in by_name(parse_inline_facts(doc, **ARGS)[0]), ns


def test_an_undeclared_prefix_falls_back_to_the_conventional_standard_prefixes():
    undeclared = DOC.replace(b'xmlns:us-gaap="http://fasb.org/us-gaap/2023"', b"")
    assert "us-gaap:Revenues" not in by_name(parse_inline_facts(undeclared, **ARGS)[0])
    mystery = undeclared.replace(b'name="us-gaap:Revenues"', b'name="acme2:Revenues"')
    assert "acme2:Revenues" in by_name(parse_inline_facts(mystery, **ARGS)[0])


@pytest.mark.parametrize("codec", ["utf-16", "utf-32"])
def test_utf16_and_utf32_documents_are_never_reported_as_having_no_xbrl(codec):
    doc = DOC.decode().replace('encoding="utf-8"', f'encoding="{codec}"').encode(codec)
    with pytest.raises(UnscannableDocument, match="encoding"):
        parse_inline_facts(doc, **ARGS)
    plain = "<html><body>x</body></html>".encode(codec)
    assert parse_inline_facts(plain, **ARGS) == ([], False)


def test_inline_markup_without_any_numeric_fact_has_no_inline_facts():
    text_only = DOC.replace(b"ix:nonFraction", b"ix:nonNumeric")
    assert looks_like_inline_xbrl(text_only)
    assert parse_inline_facts(text_only, **ARGS) == ([], False)


def test_ascii_digits_only_also_in_grouped_formats():
    scan = _one("١٢".encode(), attrs=b'unitRef="usd" format="ixt:numdotdecimal"')
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


# ---- fix round 3 -----------------------------------------------------------------------------

def _fmt(fmt, text):
    return _one(text.encode(), attrs=b'unitRef="usd" format="' + fmt.encode() + b'"')


@pytest.mark.parametrize("fmt, text, want", [
    ("ixt:num-dot-decimal", "1,23,4", "1234"),  # registry 4: separators are dropped, not checked
    ("ixt:num-dot-decimal", "1 234 567.5", "1234567.5"),
    ("ixt:num-dot-decimal", "1 234.5", "1234.5"),
    ("ixt:num-dot-decimal", "1234,567", "1234567"),
    ("ixt:num-dot-decimal", "1.2 3", "1.23"),
    ("ixt:num-dot-decimal", ".5", "0.5"),
    ("ixt:num-comma-decimal", "1 234,5", "1234.5"),
    ("ixt4:num-comma-decimal", "1.23.4", "1234"),
    ("ixt4:num-comma-decimal", "1 234,5 6", "1234.56"),
])
def test_registry_4_formats_drop_their_separators(fmt, text, want):
    assert [f.value for f in _fmt(fmt, text).facts] == [Decimal(want)]


@pytest.mark.parametrize("fmt, text", [
    ("ixt:num-dot-decimal", "5."), ("ixt:num-dot-decimal", "."), ("ixt:num-dot-decimal", ", ,"),
    ("ixt:num-dot-decimal", "1.2,3"), ("ixt:num-dot-decimal", "1,5.5.5"),
    ("ixt:num-dot-decimal", "1 234"), ("ixt:num-dot-decimal", "1\n2"),
    ("ixt:num-comma-decimal", "5,"), ("ixt:num-comma-decimal", "1,2.3"),
    ("ixt:num-comma-decimal", "1'234"),
])
def test_registry_4_text_outside_the_pattern_is_unread(fmt, text):
    scan = _fmt(fmt, text)
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


@pytest.mark.parametrize("fmt, text", [("ixt:numdotdecimal", "5."), ("ixt:numcommadot", "1234,567")])
def test_the_other_older_names_stay_strict(fmt, text):
    assert _unread(_fmt(fmt, text)) == [("acme:X", "bad_number")]


def test_a_zero_width_space_is_not_part_of_a_number():
    assert [f.value for f in _one("1​234".encode()).facts] == [1234]


@pytest.mark.parametrize("text", ["— —", "0 0"])
def test_zero_text_may_hold_spaces(text):
    scan = _one(text.encode(), attrs=b'unitRef="usd" format="ixt:zerodash"')
    assert [f.value for f in scan.facts] == [0]


def test_nil_flag_is_trimmed_and_whitespace_is_not_content():
    scan = _one(b"\n  ", attrs=b'unitRef="usd" xsi:nil=" true " ' + NIL)
    assert scan.facts == [] and scan.unread == []


@pytest.mark.parametrize("codec, bom", [("utf-16-be", b"\xfe\xff"), ("utf-16-le", b"\xff\xfe"),
                                        ("utf-32-be", b"\x00\x00\xfe\xff"),
                                        ("utf-32-le", b"\xff\xfe\x00\x00")])
def test_every_bom_is_detected(codec, bom):
    doc = bom + DOC.decode().encode(codec)
    with pytest.raises(UnscannableDocument, match="encoding"):
        parse_inline_facts(doc, **ARGS)
    assert looks_like_inline_xbrl(doc)


def test_duplicate_context_and_unit_ids_make_their_facts_unread():
    dup_ctx = DOC.replace(b'<xbrli:context id="Q4">', b'<xbrli:context id="FY23">')
    scan = scan_inline(dup_ctx, **ARGS)
    assert ("acme:SubscriptionRevenue", "bad_context") in _unread(scan)
    assert "acme:SubscriptionRevenue" not in by_name(scan.facts)
    dup_unit = DOC.replace(b'<xbrli:unit id="eps">', b'<xbrli:unit id="usd">')
    scan = scan_inline(dup_unit, **ARGS)
    assert ("acme:SubscriptionRevenue", "bad_unit") in _unread(scan)


def test_a_unit_with_two_measures_is_unread():
    two = DOC.replace(b"<xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>",
                      b"<xbrli:measure>iso4217:USD</xbrli:measure>"
                      b"<xbrli:measure>iso4217:EUR</xbrli:measure></xbrli:unit>", 1)
    scan = scan_inline(two, **ARGS)
    assert ("acme:SubscriptionRevenue", "bad_unit") in _unread(scan)


def test_a_divide_unit_with_two_numerator_measures_is_unread():
    two = DOC.replace(b"<xbrli:unitNumerator><xbrli:measure>iso4217:USD\n   </xbrli:measure>",
                      b"<xbrli:unitNumerator><xbrli:measure>iso4217:USD\n   </xbrli:measure>"
                      b"<xbrli:measure>iso4217:EUR</xbrli:measure>", 1)
    assert two != DOC
    scan = scan_inline(two.replace(b'unitRef="usd"', b'unitRef="eps"', 1), **ARGS)
    assert ("acme:SubscriptionRevenue", "bad_unit") in _unread(scan)


# ---- round 3b: the ixt v3 patterns (REC 2015-02-26) ----------------------------------------

@pytest.mark.parametrize("fmt, text, want", [
    ("ixt:numdotdecimal", "1 234.5", "1234.5"),
    ("ixt:numdotdecimal", "1\u00a0234.5", "1234.5"),
    ("ixt:numdotdecimal", "1234567.5", "1234567.5"),  # each separator is optional
    ("ixt:numdotdecimal", "1234,567", "1234567"),
    ("ixt:numdotdecimal", "12 345,678.9", "12345678.9"),
    ("ixt-sec:numdotdecimal", "1,234", "1234"),
    ("ixt:numcommadecimal", "1 234,5", "1234.5"),
    ("ixt:numcommadecimal", "1\u00a0234.567,5", "1234567.5"),
    ("ixt:numcommadecimal", "1234.567", "1234567"),
    ("ixt:numdotdecimalin", "1,23,456.7", "123456.7"),
    ("ixt:numdotdecimalin", "12,34,567", "1234567"),
    ("ixt:numdotdecimalin", "123", "123"),
    ("ixt:numdotdecimalin", "1 23 456", "123456"),
    ("ixt:numdotdecimalin", "1234567.5", "1234567.5"),
    ("ixt:numdotdecimalin", "12.5", "12.5"),
])
def test_v3_patterns_accept_optional_comma_space_or_nbsp_separators(fmt, text, want):
    assert [f.value for f in _fmt(fmt, text).facts] == [Decimal(want)]


@pytest.mark.parametrize("fmt, text", [
    ("ixt:numdotdecimal", "1 23"), ("ixt:numdotdecimal", "1,2345"),
    ("ixt:numdotdecimal", "12,34.5"), ("ixt:numdotdecimal", ".5"),
    ("ixt:numdotdecimal", "1.2,3"), ("ixt:numdotdecimal", "1\u202f234"),
    ("ixt:numdotdecimal", "1  234"), ("ixt:numdotdecimal", "1\n234"),
    ("ixt:numcommadecimal", "1 23"), ("ixt:numcommadecimal", "1.23,4"),
    ("ixt:numcommadecimal", "1,2,3"), ("ixt:numcommadecimal", ",5"),
    ("ixt:numdotdecimalin", "1,2,345"), ("ixt:numdotdecimalin", "1 2"),
    ("ixt:numdotdecimalin", "1,23,45"), ("ixt:numdotdecimalin", ".5"),
    ("ixt:numdotdecimalin", "123,456"), ("ixt:numdotdecimalin", "1,234,567"),
    ("ixt:numcommadecimal", "5,"), ("ixt:numdotdecimalin", "123."),  # a separator with no digits
])
def test_v3_patterns_reject_what_they_do_not_define(fmt, text):
    scan = _fmt(fmt, text)
    assert scan.facts == [] and _unread(scan) == [("acme:X", "bad_number")]


def test_the_inline_reader_does_not_pull_in_the_http_store_or_document_modules():
    import subprocess
    import sys
    code = ("import sys, valor.sec.instance; "
            "print([m for m in ('valor.documents', 'valor.http', 'valor.store') if m in sys.modules])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
