"""Hand-made ESEF data in the published formats, for the offline tests of Plan 5.

``xbrl_json`` writes an xBRL-JSON report (OIM, the form filings.xbrl.org serves at ``json_url``):
``documentInfo`` with its namespaces and ``facts`` keyed by id, each with ``value``, ``decimals`` and
``dimensions`` (``concept``, ``entity``, ``period`` with an exclusive end, ``unit``). Nothing here comes
from a real filing: the company is invented, with a valid LEI of its own.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

LEI = "529900EJEMPLOIND0044"  # an invented LEI with a valid check (ISO 17442)
IFRS_NS = "https://xbrl.ifrs.org/taxonomy/2022-03-24/ifrs-full"
NAMESPACES = {
    "ifrs-full": IFRS_NS,
    "iso4217": "http://www.xbrl.org/2003/iso4217",
    "xbrli": "http://www.xbrl.org/2003/instance",
    "lei": "http://standards.iso.org/iso/17442",
    "ejm": "http://www.ejemplo-industrial.example/xbrl/2025-12-31",
}


def _end(day: date) -> str:
    return f"{(day + timedelta(days=1)).isoformat()}T00:00:00"


def period(start: date | None, end: date) -> str:
    """The OIM period of an inclusive last day: ``start/end`` or an instant, the end exclusive."""
    return _end(end) if start is None else f"{start.isoformat()}T00:00:00/{_end(end)}"


def fact(concept: str, value, end: date, *, start: date | None = None, unit: str | None = "iso4217:EUR",
         decimals: int | None = -6, lei: str = LEI, **dims) -> dict:
    dimensions = {"concept": concept, "entity": f"lei:{lei}", "period": period(start, end)}
    if unit is not None:
        dimensions["unit"] = unit
    dimensions.update(dims)
    out = {"value": None if value is None else str(value), "dimensions": dimensions}
    if decimals is not None:
        out["decimals"] = decimals
    return out


def year(y: int, month: int = 12, day: int = 31) -> tuple[date, date]:
    """(start, end) of a fiscal year ending on ``y``-``month``-``day``."""
    end = date(y, month, day)
    return date(y - 1, month, day) + timedelta(days=1), end


def xbrl_json(facts: list[dict], namespaces: dict[str, str] | None = None) -> bytes:
    return json.dumps({
        "documentInfo": {"documentType": "https://xbrl.org/2021/xbrl-json",
                         "namespaces": namespaces or NAMESPACES},
        "facts": {f"f-{i}": f for i, f in enumerate(facts, start=1)}}).encode()


def statements(fy: int, *, revenue: int, assets: int, month: int = 12, day: int = 31,
               comparative: dict | None = None, extra: list[dict] | None = None) -> list[dict]:
    """A small consolidated report for fiscal year ``fy`` (millions), with one comparative year: the
    face lines an ESEF report always tags, and the balance identity holding."""
    out: list[dict] = []
    for y, figures in ((fy, {"revenue": revenue, "assets": assets}), (fy - 1, comparative)):
        if figures is None:
            continue
        start, end = year(y, month, day)
        rev, total = figures["revenue"] * 10**6, figures["assets"] * 10**6
        out += [
            fact("ifrs-full:Revenue", rev, end, start=start),
            fact("ifrs-full:ProfitLossFromOperatingActivities", rev // 10, end, start=start),
            fact("ifrs-full:ProfitLoss", rev // 20, end, start=start),
            fact("ifrs-full:ProfitLossAttributableToOwnersOfParent", rev // 20, end, start=start),
            fact("ifrs-full:CashFlowsFromUsedInOperatingActivities", rev // 8, end, start=start),
            fact("ifrs-full:Assets", total, end),
            fact("ifrs-full:EquityAndLiabilities", total, end),
            fact("ifrs-full:Equity", total // 2, end),
            fact("ifrs-full:EquityAttributableToOwnersOfParent", total // 2, end),
            fact("ifrs-full:Liabilities", total - total // 2, end),
            fact("ifrs-full:CashAndCashEquivalents", total // 10, end),
        ]
    return out + (extra or [])


def filing_id(fiscal_end: date, country: str = "ES", variant: int = 0, lei: str = LEI) -> str:
    return f"{lei}-{fiscal_end.isoformat()}-ESEF-{country}-{variant}"


def filing_item(fiscal_end: date, *, country: str = "ES", variant: int = 0, lei: str = LEI,
                api_period_end: date | None = None, date_added: str | None = None,
                published: str | None = None, package: bool = True) -> dict:
    """One filing of ``/api/entities/<LEI>/filings`` (JSON:API), with relative file paths."""
    fxo = filing_id(fiscal_end, country, variant, lei)
    folder = f"/{lei}/{fiscal_end.isoformat()}/ESEF/{country}/{variant}"
    attributes = {
        "fxo_id": fxo, "period_end": (api_period_end or fiscal_end).isoformat(), "country": country,
        "date_added": date_added or f"{fiscal_end.year + (fiscal_end.month > 9)}-04-0{variant + 1} 10:00:00",
        "json_url": f"{folder}/{fxo}.json", "report_url": f"{folder}/reports/ejm-{fiscal_end}.xhtml",
        "package_url": f"{folder}/ejm-{fiscal_end}.zip" if package else None,
        "error_count": 0, "warning_count": 1, "inconsistency_count": 0}
    if published:
        attributes["published"] = published
    return {"type": "filing", "id": str(abs(hash(fxo)) % 10**6), "attributes": attributes}


def page(items: list[dict], next_url: str | None = None) -> bytes:
    links = {"self": "x"} | ({"next": next_url} if next_url else {})
    return json.dumps({"data": items, "links": links, "meta": {"count": len(items)}}).encode()


def entity_item(lei: str, name: str) -> dict:
    return {"type": "entity", "id": "17", "attributes": {"identifier": lei, "name": name}}


def lei_record(lei: str = LEI, name: str = "EJEMPLO INDUSTRIAL, S.A.", country: str = "ES") -> dict:
    """One record of the GLEIF API (``/lei-records``), as JSON:API."""
    return {"type": "lei-records", "id": lei, "attributes": {
        "lei": lei, "entity": {"legalName": {"name": name, "language": "es"},
                               "legalAddress": {"country": country, "city": "Madrid"},
                               "status": "ACTIVE", "category": "GENERAL"},
        "registration": {"status": "ISSUED"}}}


def isin_items(*isins: str) -> list[dict]:
    return [{"type": "isins", "attributes": {"lei": LEI, "isin": isin}} for isin in isins]



SEPARATE = {"ifrs-full:ConsolidatedAndSeparateFinancialStatementsAxis": "ifrs-full:SeparateMember"}
REPORT_TEXT = """<html><body>
<h1>Informe anual 2025</h1>
<h2>Note 2 - Accounting policies</h2>
<p>IFRS 16 Leases has been applied since 1 January 2019 using the modified retrospective approach.</p>
<h2>Note 9 - Net sales</h2>
<p>Net sales are presented net of sales taxes and excise duties.</p>
</body></html>"""


def leases(fy: int) -> list[dict]:
    """IFRS 16 lines and the costs of a lessee for fiscal year ``fy`` (millions)."""
    start, end = year(fy)
    m = 10**6
    return [fact("ifrs-full:CurrentLeaseLiabilities", 50 * m, end),
            fact("ifrs-full:NoncurrentLeaseLiabilities", 200 * m, end),
            fact("ifrs-full:RightofuseAssets", 240 * m, end),
            fact("ifrs-full:PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities", 45 * m, end,
                 start=start),
            fact("ifrs-full:FinanceCosts", 30 * m, end, start=start),
            fact("ifrs-full:PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", 60 * m, end,
                 start=start),
            fact("ifrs-full:PropertyPlantAndEquipment", 700 * m, end),
            fact("ejm:NetSales", 950 * m, end, start=start)]


def presentation(fy: int) -> list[dict]:
    """Sales 1000 (the tagged Revenue) - excise duties 50 = net sales 950 (``ejm:NetSales``, in
    ``leases``) - cost of sales 30 = gross profit 920: the identity gross profit = revenue - cost of
    sales holds only through the extension facts (revenue stays the tagged Revenue)."""
    start, end = year(fy)
    return [fact("ifrs-full:CostOfSales", 30 * 10**6, end, start=start),
            fact("ifrs-full:GrossProfit", 920 * 10**6, end, start=start),
            fact("ejm:ExciseDuties", 50 * 10**6, end, start=start)]


def package_zip(fy: int) -> bytes:
    """The report package of fiscal year ``fy``: its extension schema, labels and anchors."""
    import io
    import zipfile
    ns = NAMESPACES["ejm"]
    xsd = (f'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="{ns}">'
           '<xs:element id="ejm_NetSales" name="NetSales"/>'
           '<xs:element id="ejm_ExciseDuties" name="ExciseDuties"/></xs:schema>')
    ifrs = "https://xbrl.ifrs.org/taxonomy/2022-03-24/full_ifrs/full_ifrs-cor_2022-03-24.xsd"
    link = ('<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" '
            'xmlns:xlink="http://www.w3.org/1999/xlink">{}</link:linkbase>')
    definition = link.format(
        '<link:definitionLink xlink:type="extended">'
        f'<link:loc xlink:href="{ifrs}#ifrs-full_Revenue" xlink:label="a"/>'
        f'<link:loc xlink:href="ejm-{fy}-12-31.xsd#ejm_NetSales" xlink:label="b"/>'
        '<link:definitionArc xlink:arcrole="http://www.esma.europa.eu/xbrl/esef/arcrole/wider-narrower" '
        'xlink:from="a" xlink:to="b"/>'
        f'<link:loc xlink:href="ejm-{fy}-12-31.xsd#ejm_ExciseDuties" xlink:label="c"/>'
        '<link:definitionArc xlink:arcrole="http://www.esma.europa.eu/xbrl/esef/arcrole/wider-narrower" '
        'xlink:from="a" xlink:to="c"/></link:definitionLink>')
    labels = link.format(
        '<link:labelLink xlink:type="extended">'
        f'<link:loc xlink:href="ejm-{fy}-12-31.xsd#ejm_NetSales" xlink:label="b"/>'
        '<link:label xlink:label="l" xlink:role="http://www.xbrl.org/2003/role/label" '
        'xml:lang="en">Net sales</link:label><link:labelArc xlink:from="b" xlink:to="l"/>'
        f'<link:loc xlink:href="ejm-{fy}-12-31.xsd#ejm_ExciseDuties" xlink:label="c"/>'
        '<link:label xlink:label="m" xlink:role="http://www.xbrl.org/2003/role/label" '
        'xml:lang="en">Excise duties</link:label><link:labelArc xlink:from="c" xlink:to="m"/>'
        '</link:labelLink>')
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        root = f"ejm-{fy}-12-31/www.ejemplo-industrial.example/"
        archive.writestr(root + f"ejm-{fy}-12-31.xsd", xsd)
        archive.writestr(root + f"ejm-{fy}-12-31_def.xml", definition)
        archive.writestr(root + f"ejm-{fy}-12-31_lab-en.xml", labels)
        archive.writestr(f"ejm-{fy}-12-31/reports/ejm-{fy}-12-31.xhtml", REPORT_TEXT)
    return out.getvalue()


def seed_esef_world(cache_dir, fetched_on: str = "2026-10-31") -> dict:
    """A frozen register for the invented company: FY2023, FY2024 and FY2025 (an English original and
    its Spanish twin, which disagrees on the finance income), and a parent-only report of FY2025 that
    must be left out. FY2025 restates the revenue of FY2024 (880 -> 900). Returns the filing ids."""
    from valor.esef.client import BASE, URL_FILINGS
    from valor.http import seed_cache
    m = 10**6
    items, ids = [], {}
    start25, end25 = year(2025)
    income = lambda v: fact("ifrs-full:FinanceIncome", v * m, end25, start=start25)  # noqa: E731
    reports = {
        (2023, 0, "ES"): statements(2023, revenue=800, assets=4600, comparative={"revenue": 700,
                                                                                 "assets": 4400}),
        (2024, 0, "ES"): statements(2024, revenue=880, assets=4800, comparative={"revenue": 800,
                                                                                 "assets": 4600},
                                    extra=leases(2024)),
        (2025, 0, "ES"): statements(2025, revenue=1000, assets=5000, comparative={"revenue": 900,
                                                                                  "assets": 4800},
                                    extra=[*leases(2025), income(12), *presentation(2025)]),
        (2025, 1, "ES"): statements(2025, revenue=1000, assets=5000, comparative={"revenue": 900,
                                                                                  "assets": 4800},
                                    extra=[*leases(2025), income(13), *presentation(2025)]),
        (2025, 2, "ES"): [fact("ifrs-full:Revenue", 10 * m, end25, start=start25, **SEPARATE),
                          fact("ifrs-full:Assets", 90 * m, end25, **SEPARATE)],
    }
    for (fy, variant, country), facts in reports.items():
        item = filing_item(date(fy, 12, 31), country=country, variant=variant,
                           date_added=f"{fy + 1}-03-1{variant} 09:00:00")
        items.append(item)
        a = item["attributes"]
        ids[(fy, variant)] = a["fxo_id"]
        seed_cache(cache_dir, BASE + a["json_url"], xbrl_json(facts), fetched_on)
        seed_cache(cache_dir, BASE + a["report_url"], REPORT_TEXT.encode(), fetched_on)
        seed_cache(cache_dir, BASE + a["package_url"], package_zip(fy), fetched_on)
    seed_cache(cache_dir, URL_FILINGS.format(lei=LEI), page(items), fetched_on)
    return ids


ISIN = "ES0000EJEMP5"  # invented, with a valid check digit
SEC_CIK = 888888


def seed_gleif(cache_dir, fetched_on: str = "2026-10-31") -> None:
    """GLEIF's answers for the invented company: its record, its ISIN, and the ISINs of its LEI."""
    from valor.gleif import URL_BY_ISIN, URL_ISINS, URL_RECORD
    from valor.http import seed_cache
    record = lei_record()
    seed_cache(cache_dir, URL_RECORD.format(lei=LEI), json.dumps({"data": record}).encode(), fetched_on)
    seed_cache(cache_dir, URL_BY_ISIN.format(isin=ISIN), json.dumps({"data": [record]}).encode(), fetched_on)
    seed_cache(cache_dir, URL_ISINS.format(lei=LEI),
               json.dumps({"data": isin_items(ISIN, "XS0000EJEMP7")}).encode(), fetched_on)


def sec_20f_rows(*, revenue_2025: int = 1000) -> list[dict]:
    """The same company's 20-F at the SEC, in IFRS: 2020 to 2025 (millions). It agrees with the ESEF
    reports except, if asked, on the revenue of 2025."""
    m = 10**6
    figures = {2020: (600, 4000), 2021: (650, 4200), 2022: (700, 4400), 2023: (800, 4600),
               2024: (900, 4800), 2025: (revenue_2025, 5000)}
    rows = []
    for y, (revenue, assets) in figures.items():
        base = dict(taxonomy="ifrs-full", unit="EUR", accn=f"0000888888-{y - 1999:02d}-000001", fy=y,
                    form="20-F", filed=f"{y + 1}-04-01", end=f"{y}-12-31")
        rows += [dict(base, concept="Revenue", start=f"{y}-01-01", val=revenue * m),
                 dict(base, concept="Assets", val=assets * m),
                 dict(base, concept="EquityAndLiabilities", val=assets * m)]
    return rows
