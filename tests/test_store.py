import sqlite3
from decimal import Decimal

import pytest

import valor.store as store_module
from valor.model import Fact, Flag, Source, Status
from valor.store import Company, QuoteRow, Store, StoreError


@pytest.fixture
def store():
    s = Store(":memory:")
    s.upsert_company(Company("sec:0000320193", "Apple Inc.", ticker="AAPL", cik="0000320193"))
    yield s
    s.close()


def _fact(**kw):
    base = dict(company_id="sec:0000320193", line_item="revenue", fiscal_year=2023,
                period_start="2022-10-01", period_end="2023-09-30", source=Source.SEC_XBRL,
                status=Status.OFFICIAL, value=Decimal("383285000000"), unit="USD", currency="USD",
                document="0000320193-23-000106", concept="us-gaap:Revenues")
    base.update(kw)
    return Fact(**base)


def test_company_lookup_by_ticker_id_and_cik(store):
    assert store.company("aapl").name == "Apple Inc."
    assert store.company("sec:0000320193").ticker == "AAPL"
    assert store.company("0000320193").ticker == "AAPL"
    assert store.company("320193").ticker == "AAPL"  # an unpadded CIK finds it too
    assert store.company("nope") is None


def test_facts_round_trip_keeps_decimals_flags_and_detail(store):
    f = _fact(flags=(Flag.RESTATED,), detail={"original_value": "383000000000"})
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [f])
    [back] = store.facts("sec:0000320193")
    assert back == f
    assert isinstance(back.value, Decimal)


def test_replace_facts_is_idempotent_per_source(store):
    f = _fact()
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [f])
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [f])
    assert len(store.facts("sec:0000320193")) == 1


def test_missing_fact_round_trip(store):
    m = _fact(status=Status.MISSING, value=None, reason="not_tagged", concept=None)
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [m])
    [back] = store.facts("sec:0000320193")
    assert back.value is None and back.reason == "not_tagged"


def test_gaps_round_trip(store):
    store.replace_gaps("sec:0000320193", [
        {"concept": "aapl:Foo", "period_end": "2023-09-30", "value": Decimal("5"),
         "unit": "USD", "document": "0000320193-23-000106", "reason": "no_mapping"}])
    [g] = store.gaps("sec:0000320193")
    assert g["concept"] == "aapl:Foo" and g["value"] == "5"


def test_two_documents_of_the_same_source_kind_each_keep_their_row(store):
    a = _fact(document="0000320193-23-000106")
    b = _fact(document="0000320193-24-000999", value=Decimal("383000000000"))
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [a, b])
    assert {f.document for f in store.facts("sec:0000320193")} == {a.document, b.document}


def test_the_same_figure_from_the_same_document_twice_is_refused_even_without_a_document(store):
    for document in ("0000320193-23-000106", None):
        with pytest.raises(sqlite3.IntegrityError):
            store.replace_facts("sec:0000320193", Source.SEC_XBRL,
                                [_fact(document=document), _fact(document=document)])


def test_a_new_database_records_its_schema_version(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    assert s.schema_version == len(store_module.MIGRATIONS)
    s.close()


def test_a_database_from_an_earlier_version_is_upgraded_and_keeps_its_data(tmp_path, monkeypatch):
    path = tmp_path / "old.sqlite"
    first = Store(path)  # the current version; a later plan will add the next migration
    first.upsert_company(Company("sec:1", "Old Co", ticker="OLD", cik="1"))
    first.close()
    later = "ALTER TABLE gap ADD COLUMN note TEXT;\nCREATE TABLE quarantine (id INTEGER PRIMARY KEY);"
    monkeypatch.setattr(store_module, "MIGRATIONS", [*store_module.MIGRATIONS, later])
    upgraded = Store(path)
    assert upgraded.schema_version == len(store_module.MIGRATIONS)
    assert upgraded.company("OLD").name == "Old Co"
    upgraded.conn.execute("SELECT note FROM gap")  # the new column and table exist
    upgraded.conn.execute("SELECT id FROM quarantine")
    upgraded.close()
    assert Store(path).schema_version == len(store_module.MIGRATIONS)  # a second open migrates nothing


def test_a_database_written_by_a_newer_program_is_not_opened(tmp_path):
    path = tmp_path / "new.sqlite"
    raw = sqlite3.connect(path)
    raw.execute("PRAGMA user_version = 99")
    raw.close()
    with pytest.raises(StoreError, match="newer valor"):
        Store(path)


def test_interim_figures_are_stored_apart_and_the_quarter_and_the_nine_months_both_fit(store):
    annual = _fact()
    quarter = _fact(period_start="2023-04-01", period_end="2023-06-30", fiscal_year=2023,
                    flags=(Flag.INTERIM,), document="0000320193-23-000077")
    nine = _fact(period_start="2022-10-01", period_end="2023-06-30", fiscal_year=2023,
                 flags=(Flag.INTERIM,), document="0000320193-23-000077",
                 value=Decimal("200000000000"))
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [annual, quarter, nine])
    assert store.facts("sec:0000320193") == [annual]  # the 10-year series never sees them
    assert {f.period_start for f in store.facts("sec:0000320193", interim=True)} == {
        "2023-04-01", "2022-10-01"}
    [back] = [f for f in store.facts("sec:0000320193", interim=True) if f.value == nine.value]
    assert back == nine and back.flags == (Flag.INTERIM,)


def test_carve_out_and_judgement_flags_round_trip(store):
    f = _fact(flags=(Flag.CARVE_OUT, Flag.JUDGEMENT), detail={"prospectus": "p. 112"})
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [f])
    [back] = store.facts("sec:0000320193")
    assert back == f and back.flags == (Flag.CARVE_OUT, Flag.JUDGEMENT)


def test_company_lookup_compares_tickers_the_way_the_sec_adapter_does():
    s = Store(":memory:")
    s.upsert_company(Company("sec:0001067983", "Berkshire Hathaway Inc", ticker="BRK-B",
                             cik="0001067983", detail={"tickers": ["BRK-B", "BRK-A"]}))
    for spelling in ("BRK.B", "brk b", "BRK/B", "brk_b", "BRK-B", " brk-b "):
        assert s.company(spelling).name == "Berkshire Hathaway Inc", spelling
    assert s.company("BRK.A").company_id == "sec:0001067983"  # its other share class
    assert s.company("BRK") is None and s.company("BRKB") is None
    s.close()


def test_a_ticker_shared_by_two_companies_after_normalising_is_ambiguous():
    s = Store(":memory:")
    s.upsert_company(Company("sec:1", "One Co", ticker="AA.PL", cik="0000000001"))
    s.upsert_company(Company("sec:2", "Two Co", ticker="AA-PL", cik="0000000002"))
    with pytest.raises(StoreError, match="ambiguous") as err:
        s.company("aa pl")
    assert "sec:1" in str(err.value) and "sec:2" in str(err.value)
    assert s.company("sec:1").name == "One Co"  # an id or CIK stays unambiguous
    assert s.company("2").name == "Two Co"
    s.close()


def test_a_failed_replace_leaves_the_previous_rows_untouched(store):
    old = _fact()
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, [old])
    with pytest.raises(sqlite3.IntegrityError):
        store.replace_facts("sec:0000320193", Source.SEC_XBRL,
                            [_fact(value=Decimal("1")), _fact(value=Decimal("1"))])
    assert store.facts("sec:0000320193") == [old]


def test_an_exception_inside_a_transaction_rolls_everything_back(store):
    with pytest.raises(RuntimeError):
        with store.transaction() as db:
            db.execute("UPDATE company SET name = 'Changed'")
            raise RuntimeError("boom")
    assert store.company("AAPL").name == "Apple Inc."


def test_a_failing_migration_rolls_back_and_releases_the_file(tmp_path, monkeypatch):
    path = tmp_path / "bad.sqlite"
    Store(path).close()
    bad = "CREATE TABLE half (id INTEGER);\nTHIS IS NOT SQL;"
    monkeypatch.setattr(store_module, "MIGRATIONS", [*store_module.MIGRATIONS, bad])
    with pytest.raises(sqlite3.Error):
        Store(path)
    good = "CREATE TABLE fine (id INTEGER PRIMARY KEY);"
    monkeypatch.setattr(store_module, "MIGRATIONS", [*store_module.MIGRATIONS[:-1], good])
    reopened = Store(path)  # needs to write: not "database is locked"
    assert reopened.schema_version == len(store_module.MIGRATIONS)
    with pytest.raises(sqlite3.OperationalError):
        reopened.conn.execute("SELECT id FROM half")  # the half-applied table is gone
    reopened.close()


def test_a_nested_transaction_is_refused(store):
    with pytest.raises(StoreError, match="nested transaction"):
        with store.transaction():
            with store.transaction():
                pass
    with store.transaction():  # and the flag is released afterwards
        pass


def test_replace_facts_refuses_a_fact_of_another_source(store):
    with pytest.raises(ValueError, match="source"):
        store.replace_facts("sec:0000320193", Source.SEC_XBRL, [_fact(source=Source.PDF)])
    assert store.facts("sec:0000320193") == []


def test_a_cik_is_stored_padded_so_both_spellings_find_it():
    s = Store(":memory:")
    s.upsert_company(Company("sec:1", "One Co", ticker="ONE", cik="1"))
    assert s.company("1").name == "One Co" and s.company("0000000001").name == "One Co"
    assert s.company("ONE").cik == "0000000001"
    s.close()


def test_decimals_that_floats_cannot_hold_round_trip_exactly(store):
    tricky = [Decimal("0.1"), Decimal("12345678901234567890.123456789")]
    facts = [_fact(line_item=f"li{i}", value=v) for i, v in enumerate(tricky)]
    store.replace_facts("sec:0000320193", Source.SEC_XBRL, facts)
    assert sorted(f.value for f in store.facts("sec:0000320193")) == sorted(tricky)


def test_a_company_whose_detail_tickers_is_null_still_looks_up_by_its_ticker():
    s = Store(":memory:")
    s.upsert_company(Company("sec:1", "One Co", ticker="ONE", cik="0000000001",
                             detail={"tickers": None}))
    assert s.company("one").name == "One Co" and s.company("two") is None
    s.close()


def test_atomic_joins_the_writes_of_the_store_methods_into_one_commit(store, tmp_path):
    path = tmp_path / "a.sqlite"
    disk = Store(path)
    disk.upsert_company(Company("sec:1", "One", ticker="ONE"))
    with pytest.raises(RuntimeError):
        with disk.atomic():
            disk.upsert_company(Company("sec:1", "Changed", ticker="ONE"))
            disk.replace_facts("sec:1", Source.SEC_XBRL, [_fact(company_id="sec:1")])
            disk.replace_gaps("sec:1", [])
            raise RuntimeError("boom")
    assert disk.company("ONE").name == "One" and disk.facts("sec:1") == []
    other = sqlite3.connect(path)  # and nothing reached the file
    assert other.execute("SELECT name FROM company").fetchall() == [("One",)]
    other.close()
    with disk.atomic():
        disk.upsert_company(Company("sec:1", "Changed", ticker="ONE"))
        disk.replace_facts("sec:1", Source.SEC_XBRL, [_fact(company_id="sec:1")])
    assert disk.company("ONE").name == "Changed" and len(disk.facts("sec:1")) == 1
    disk.close()


def test_atomic_cannot_be_nested_and_releases_its_flag(store):
    with pytest.raises(StoreError, match="nested"):
        with store.atomic():
            with store.atomic():
                pass
    with store.atomic():
        store.upsert_company(Company("sec:2", "Two"))
    with pytest.raises(StoreError, match="nested transaction"):
        with store.transaction():  # plain transactions still refuse to nest
            with store.transaction():
                pass


def test_a_ticker_matching_two_companies_raises_an_error_that_lists_them(store):
    store.upsert_company(Company("sec:2", "Twin", ticker="AAPL"))
    from valor.store import AmbiguousCompany
    with pytest.raises(AmbiguousCompany) as caught:
        store.company("AAPL")
    assert {c.company_id for c in caught.value.matches} == {"sec:0000320193", "sec:2"}
    assert isinstance(caught.value, StoreError)


def test_atomic_cannot_start_inside_a_plain_transaction(store):
    with pytest.raises(StoreError, match="nested"):
        with store.transaction():
            with store.atomic():
                pass
    with store.atomic():  # and the flags were released
        store.upsert_company(Company("sec:3", "Three"))


def test_atomic_says_when_it_commits(store):
    assert store.committed is False
    with store.atomic():
        store.upsert_company(Company("sec:3", "Three"))
        assert store.committed is False
    assert store.committed is True
    with pytest.raises(RuntimeError):
        with store.atomic():
            raise RuntimeError("no")
    assert store.committed is False  # a new run starts again from "not committed"


def test_a_second_writer_fails_fast_with_a_clear_message(tmp_path, monkeypatch):
    monkeypatch.setattr(store_module, "BUSY_TIMEOUT", 0.05)
    path = tmp_path / "v.sqlite"
    first, second = Store(path), Store(path)
    with first.atomic():
        with pytest.raises(StoreError, match="another valor command is writing; try again"):
            with second.atomic():  # the lock is taken up front, not at the first write
                pytest.fail("the body must not run")
        with pytest.raises(StoreError, match="another valor command is writing; try again"):
            second.upsert_company(Company("sec:9", "Nine"))
    second.upsert_company(Company("sec:9", "Nine"))  # free again
    first.close()
    second.close()


def test_readers_are_not_blocked_by_an_open_atomic(tmp_path):
    path = tmp_path / "v.sqlite"
    writer, reader = Store(path), Store(path)
    writer.upsert_company(Company("sec:1", "One", ticker="ONE"))
    with writer.atomic():
        writer.upsert_company(Company("sec:1", "Changed", ticker="ONE"))
        assert reader.company("ONE").name == "One"
    assert reader.company("ONE").name == "Changed"
    writer.close()
    reader.close()


def test_a_sqlite_error_that_is_not_a_lock_is_raised_unchanged(tmp_path):
    store = Store(tmp_path / "v.sqlite")
    store.conn.execute("DROP TABLE company")
    with pytest.raises(sqlite3.OperationalError, match="no such table"):
        store.upsert_company(Company("sec:1", "One"))  # not "another valor command is writing"
    store.close()


def test_a_database_left_at_version_1_by_plan_1_is_upgraded_with_the_quote_and_fx_tables(
        tmp_path):
    path = tmp_path / "plan1.sqlite"
    raw = sqlite3.connect(path)
    raw.executescript(store_module.SCHEMA_V1 + "PRAGMA user_version = 1;")
    raw.execute("INSERT INTO company (company_id, name, ticker) VALUES ('sec:1', 'Old', 'OLD')")
    raw.commit()
    raw.close()
    upgraded = Store(path)
    assert upgraded.schema_version == len(store_module.MIGRATIONS)
    assert upgraded.company("OLD").name == "Old"
    upgraded.conn.execute("SELECT price FROM quote")
    upgraded.conn.execute("SELECT rate FROM fx_rate")
    upgraded.close()
    again = Store(path)
    assert again.schema_version == len(store_module.MIGRATIONS)
    again.close()


def test_a_quote_round_trips_with_its_decimals_and_the_latest_one_wins(store):
    cid = "sec:0000320193"
    older = QuoteRow(cid, "2026-10-20T10:00:00+00:00", "agreed", Decimal("150.25"), "USD",
                     "2026-10-19", detail={"sources": {"alphavantage": {"price": "150.25"}}})
    newer = QuoteRow(cid, "2026-10-21T10:00:00+00:00", "single_source",
                     detail={"errors": {"alphavantage": "HTTP 429"}})
    store.add_quote(older)
    assert store.latest_quote(cid) == older
    assert isinstance(store.latest_quote(cid).price, Decimal)
    store.add_quote(newer)
    assert store.latest_quote(cid) == newer  # a failure is the latest quote: no silent fallback
    assert store.latest_quote(cid).price is None
    assert store.latest_quote("sec:nobody") is None


def test_an_adr_ratio_round_trips_as_a_decimal(store):
    cid = "sec:0000320193"
    row = QuoteRow(cid, "2026-10-21T10:00:00+00:00", "manual", Decimal("30"), "USD",
                   "2026-10-20", Decimal("3"))
    store.add_quote(row)
    assert store.latest_quote(cid).adr_ratio == Decimal("3")


def test_a_price_with_more_than_fifteen_significant_digits_round_trips_exactly(store):
    cid = "sec:0000320193"
    price = Decimal("1234567890.123456789012")
    assert Decimal(float(price)) != price  # a float would corrupt it
    store.add_quote(QuoteRow(cid, "2026-10-21T10:00:00+00:00", "manual", price, "USD"))
    assert store.latest_quote(cid).price == price


def test_a_quote_is_never_replaced_a_collision_raises(store):
    cid = "sec:0000320193"
    row = QuoteRow(cid, "2026-10-21T10:00:00+00:00", "manual", Decimal("1"), "USD")
    store.add_quote(row)
    with pytest.raises(sqlite3.IntegrityError):
        store.add_quote(QuoteRow(cid, row.fetched_at, "manual", Decimal("2"), "USD"))
    assert store.latest_quote(cid).price == Decimal("1")



def test_fx_rates_are_kept_per_currency_in_date_order_and_refetching_replaces_them(store):
    from datetime import date

    rows = [(date(2026, 10, 2), Decimal("1.1225")), (date(2026, 10, 1), Decimal("1.1298"))]
    assert store.replace_fx("USD", rows, "2026-10-21") == []
    store.replace_fx("GBP", [(date(2026, 10, 1), Decimal("0.85373"))], "2026-10-21")
    assert store.fx_rates("USD") == [(date(2026, 10, 1), Decimal("1.1298")),
                                     (date(2026, 10, 2), Decimal("1.1225"))]
    store.replace_fx("USD", [(date(2026, 10, 2), Decimal("1.2000"))], "2026-10-22")
    assert dict(store.fx_rates("USD"))[date(2026, 10, 2)] == Decimal("1.2000")
    assert len(store.fx_rates("USD")) == 2 and len(store.fx_rates("GBP")) == 1
    assert store.fx_rates("JPY") == []


def _dump(conn):
    """Every table's rows and every object's SQL, to compare a database before and after a migration."""
    names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' "
                                        "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    return ({n: [tuple(r) for r in conn.execute(f"SELECT * FROM {n} ORDER BY rowid")] for n in names},
            {r[0]: r[1] for r in conn.execute("SELECT name, sql FROM sqlite_master WHERE sql IS NOT NULL")})


def test_a_database_at_schema_5_gets_the_share_count_table_without_losing_a_fact(tmp_path, monkeypatch):
    path = tmp_path / "v5.sqlite"
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:5])
    old = Store(path)
    assert old.schema_version == 5
    old.upsert_company(Company("sec:0000320193", "Apple Inc.", ticker="AAPL", cik="0000320193"))
    old.replace_facts("sec:0000320193", Source.SEC_XBRL,
                      [_fact(), _fact(line_item="net_income", value=Decimal("97000000000"))])
    with pytest.raises(sqlite3.OperationalError):
        old.conn.execute("SELECT * FROM share_count")
    before = _dump(old.conn)
    old.close()
    monkeypatch.undo()
    new = Store(path)
    assert new.schema_version == len(store_module.MIGRATIONS) >= 6
    after_rows, after_sql = _dump(new.conn)
    before_rows, before_sql = before
    assert before_rows["fact"] and before_rows["company"]  # the fixture is populated
    assert {n: r for n, r in after_rows.items() if n in before_rows} == before_rows  # every row unchanged
    redefined = {"basis_reading", "basis_reading_event"}  # V13: the name of a perimeter and its index
    assert {n: s for n, s in after_sql.items() if n in before_sql and n not in redefined} == {
        n: s for n, s in before_sql.items() if n not in redefined}  # no other object redefined
    added = {"document_mark", "group_lender", "group_part", "image_refusal", "own_cash", "printed_measure",
             "share_count"}
    assert set(after_rows) - set(before_rows) == added  # the only additions
    assert after_rows["share_count"] == []
    assert sorted(f.line_item for f in new.facts("sec:0000320193")) == ["net_income", "revenue"]
    new.close()
