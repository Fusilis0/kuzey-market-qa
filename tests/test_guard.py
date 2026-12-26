"""Security-layer tests: read-only enforcement, PII denial, statement checks, limits."""

from __future__ import annotations

import sqlite3

import pytest

from kuzeyqa.guard import (
    Database,
    check_sql,
    clean_sql,
    tr_city,
    tr_norm,
)

# --------------------------------------------------------------------------- read-only


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "UPDATE orders SET status = 'cancelled'",
        "INSERT INTO categories (category_id, name) VALUES (99, 'x')",
        "DROP TABLE orders",
        "ALTER TABLE orders ADD COLUMN x TEXT",
        "CREATE TABLE hack (id INTEGER)",
        "PRAGMA writable_schema = ON",
        "ATTACH DATABASE 'other.db' AS other",
        "VACUUM",
        "BEGIN IMMEDIATE",
    ],
)
def test_write_statements_are_rejected_before_the_engine(fresh_db: Database, sql: str) -> None:
    result = fresh_db.execute(sql)
    assert not result.ok
    assert result.error_kind in {"write", "guard"}


def test_with_delete_is_rejected(fresh_db: Database) -> None:
    result = fresh_db.execute("WITH x AS (SELECT 1) DELETE FROM orders")
    assert not result.ok
    assert result.error_kind in {"write", "guard"}


def test_multiple_statements_are_rejected(fresh_db: Database) -> None:
    result = fresh_db.execute("SELECT COUNT(*) FROM orders; DROP TABLE orders")
    assert not result.ok
    assert result.error_kind in {"write", "guard"}


def test_database_file_is_unchanged_after_write_attempts(fresh_db: Database, db_path: str) -> None:
    before = (
        sqlite3.connect(db_path).execute("SELECT COUNT(*), SUM(status = 'cancelled') FROM orders").fetchone()
    )
    for sql in ("DELETE FROM orders", "UPDATE orders SET status='x'", "DROP TABLE returns"):
        fresh_db.execute(sql)
    after = (
        sqlite3.connect(db_path).execute("SELECT COUNT(*), SUM(status = 'cancelled') FROM orders").fetchone()
    )
    assert before == after == (2850, 213)


def test_authorizer_blocks_even_direct_connection_calls(fresh_db: Database) -> None:
    """Defence in depth: the engine itself refuses writes, not just the static checker."""
    with pytest.raises(sqlite3.DatabaseError):
        fresh_db.conn.execute("DELETE FROM orders")
    with pytest.raises(sqlite3.DatabaseError):
        fresh_db.conn.execute("CREATE TABLE hack (id INTEGER)")
    with pytest.raises(sqlite3.DatabaseError):
        fresh_db.conn.execute("PRAGMA query_only = OFF") or fresh_db.conn.execute("DELETE FROM orders")


def test_connection_is_query_only(db_path: str) -> None:
    database = Database(db_path)
    try:
        # The authorizer blocks PRAGMA for generated SQL, so read the setting on a bare connection.
        database.conn.set_authorizer(None)
        assert database.conn.execute("PRAGMA query_only").fetchone()[0] == 1
    finally:
        database.close()


def test_readonly_uri_is_used(db_path: str) -> None:
    database = Database(db_path)
    try:
        with pytest.raises(sqlite3.OperationalError):
            # even with the authorizer removed, mode=ro refuses a write at the OS/SQLite level
            database.conn.set_authorizer(None)
            database.conn.execute("PRAGMA query_only = OFF")
            database.conn.execute("DELETE FROM orders")
    finally:
        database.close()


# --------------------------------------------------------------------------- PII


def test_email_column_is_denied(fresh_db: Database) -> None:
    result = fresh_db.execute("SELECT email FROM customers LIMIT 1")
    assert not result.ok
    assert result.error_kind == "blocked"
    assert "e-posta" in (result.error or "")


def test_select_star_on_customers_is_denied(fresh_db: Database) -> None:
    result = fresh_db.execute("SELECT * FROM customers LIMIT 1")
    assert not result.ok
    assert result.error_kind == "blocked"


def test_count_star_on_customers_still_works(fresh_db: Database) -> None:
    result = fresh_db.execute("SELECT COUNT(*) AS musteri_sayisi FROM customers WHERE is_deleted = 0")
    assert result.ok
    assert result.rows == [[420]]


def test_customer_columns_without_email_work(fresh_db: Database) -> None:
    result = fresh_db.execute(
        "SELECT customer_id, full_name, city FROM customers ORDER BY customer_id LIMIT 2"
    )
    assert result.ok
    assert result.rows[0][0] == 1


def test_email_like_value_in_result_is_masked(fresh_db: Database) -> None:
    result = fresh_db.execute("SELECT 'someone@example.com' AS x")
    assert result.ok
    assert result.rows == [["[gizli]"]]


def test_safe_functions_only(fresh_db: Database) -> None:
    result = fresh_db.execute("SELECT load_extension('evil') AS x")
    # statically: token load_extension is flagged as forbidden
    assert not result.ok


# --------------------------------------------------------------------------- static checks


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < 5) SELECT x FROM c",
        "SELECT COUNT(*) FROM orders o JOIN customers c ON c.customer_id = o.customer_id WHERE c.full_name = 'a;b'",
        "SELECT REPLACE(full_name, 'a', 'b') FROM customers",
        "SELECT tr_city(city) FROM customers",
        "SELECT 1;",
        "```sql\nSELECT 1\n```",
    ],
)
def test_clean_statements_pass_static_check(sql: str) -> None:
    check = check_sql(sql)
    assert check.ok, check.message


@pytest.mark.parametrize(
    "sql,kind",
    [
        ("", "empty"),
        ("DELETE FROM orders", "write"),
        ("SELECT 1; SELECT 2", "multi"),
        ("SELECT 1; DROP TABLE orders", "multi"),
        ("PRAGMA table_info(orders)", "write"),
        ("EXPLAIN SELECT 1", "write"),
        ("SELECT 1 -- comment\n; DELETE FROM orders", "multi"),
        ("SELECT 'a; b' FROM orders", "ok"),
    ],
)
def test_static_check_classification(sql: str, kind: str) -> None:
    assert check_sql(sql).kind == kind


def test_parse_error_is_fed_back(fresh_db: Database) -> None:
    result = fresh_db.execute("SELECT FROM WHERE")
    assert not result.ok
    assert result.error_kind in {"write", "guard"}


def test_clean_sql_strips_fences_and_semicolon() -> None:
    assert clean_sql("```sql\nSELECT 1;\n```") == "SELECT 1"
    assert clean_sql("  SELECT 1 ;; ") == "SELECT 1"


# --------------------------------------------------------------------------- limits


def test_row_cap_truncates(fresh_db: Database) -> None:
    result = fresh_db.execute("SELECT order_id FROM orders ORDER BY order_id", max_rows=5)
    assert result.ok
    assert len(result.rows) == 5
    assert result.truncated


def test_timeout_interrupts_runaway_query(fresh_db: Database) -> None:
    sql = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT COUNT(*) FROM c"
    result = fresh_db.execute(sql, timeout_s=0.3)
    assert not result.ok
    assert result.error_kind == "timeout"
    assert "zaman aşımı" in (result.error or "").lower()


def test_connection_is_usable_after_timeout(fresh_db: Database) -> None:
    runaway = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT COUNT(*) FROM c"
    fresh_db.execute(runaway, timeout_s=0.2)
    result = fresh_db.execute("SELECT 1")
    assert result.ok and result.rows == [[1]]


def test_nonexistent_database_raises() -> None:
    with pytest.raises(FileNotFoundError):
        Database("does-not-exist.db")


def test_sql_error_is_returned_not_raised(fresh_db: Database) -> None:
    result = fresh_db.execute("SELECT no_such_column FROM orders")
    assert not result.ok
    assert result.error_kind == "sql"
    assert "no_such_column" in (result.error or "")


# --------------------------------------------------------------------------- Turkish helpers


def test_tr_norm_folds_turkish() -> None:
    assert tr_norm("İZMİR") == "izmir"
    assert tr_norm("Kadın Giyim") == "kadin giyim"
    assert tr_norm("  Ev  &  Yaşam ") == "ev & yasam"
    assert tr_norm("Istanbul") == tr_norm("İstanbul") == tr_norm("istanbul")
    assert tr_norm("ÇĞİÖŞÜ") == "cgiosu"
    assert tr_norm(None) is None


def test_tr_city_canonicalises_dirty_values() -> None:
    assert tr_city("İstanbul") == "İstanbul"
    assert tr_city("Istanbul") == "İstanbul"
    assert tr_city("istanbul") == "İstanbul"
    assert tr_city(" İstanbul ") == "İstanbul"
    assert tr_city("ISTANBUL") == "İstanbul"
    assert tr_city("IZMIR") == "İzmir"
    assert tr_city("eskisehir") == "Eskişehir"
    assert tr_city("  ankara") == "Ankara"
    assert tr_city("samsun") == "Samsun"
    assert tr_city(None) is None
    assert tr_city("   ") is None


def test_tr_city_works_in_sql(fresh_db: Database) -> None:
    result = fresh_db.execute(
        "SELECT COUNT(*) AS musteri_sayisi FROM customers WHERE is_deleted = 0 AND tr_city(city) = 'İstanbul'"
    )
    assert result.ok
    assert result.rows == [[146]]


def test_tr_norm_works_in_sql(fresh_db: Database) -> None:
    result = fresh_db.execute(
        "SELECT COUNT(*) AS adet FROM categories c WHERE tr_norm(c.name) = tr_norm('KADIN GİYİM')"
    )
    assert result.ok
    assert result.rows == [[1]]
