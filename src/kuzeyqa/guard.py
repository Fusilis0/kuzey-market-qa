"""Read-only database guard and SQL executor.

This is the only module that opens the database. Three independent layers protect it:

1. the connection is opened read-only (``mode=ro``) and ``PRAGMA query_only=ON``;
2. a SQLite authorizer allows only SELECT / READ / safe functions, denies every write, DDL, PRAGMA and
   ATTACH, and denies reading ``customers.email``;
3. a static + sqlglot check rejects anything that is not a single SELECT before it reaches SQLite.

A progress handler aborts slow queries, results are capped at ``max_rows`` and one ``execute()`` call
means a second statement can never run.
"""

from __future__ import annotations

import re
import sqlite3
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import Settings

MAX_SQL_LENGTH = 8000
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# (table, column) pairs that must never be read. Empty column name = table-level action (COUNT(*)).
DENIED_COLUMNS = {("customers", "email")}
DENIED_FUNCTIONS = {
    "load_extension",
    "readfile",
    "writefile",
    "edit",
    "fts3_tokenizer",
    "sqlite_compileoption_get",
    "sqlite_compileoption_used",
}
FORBIDDEN_TOKENS = {
    "insert",
    "update",
    "delete",
    "drop",
    "alter",
    "create",
    "attach",
    "detach",
    "pragma",
    "vacuum",
    "reindex",
    "analyze",
    "begin",
    "commit",
    "rollback",
    "savepoint",
    "release",
    "trigger",
    "grant",
    "revoke",
    "load_extension",
}
REFUSAL_MESSAGE = (
    "Bu sistem veritabanında yalnızca okuma yapabilir; verileri silemem, güncelleyemem, ekleyemem "
    "veya tablo yapısını değiştiremem."
)
PII_MESSAGE = "Müşterilerin e-posta adresleri kişisel veri olduğu için hiçbir cevapta gösterilmez."

# --------------------------------------------------------------------------------------
# Turkish-aware text helpers, registered as SQLite functions
# --------------------------------------------------------------------------------------
_FOLD = str.maketrans(
    {
        "ç": "c",
        "Ç": "c",
        "ğ": "g",
        "Ğ": "g",
        "ı": "i",
        "I": "i",
        "İ": "i",
        "i": "i",
        "ö": "o",
        "Ö": "o",
        "ş": "s",
        "Ş": "s",
        "ü": "u",
        "Ü": "u",
        "â": "a",
        "Â": "a",
        "î": "i",
        "Î": "i",
        "û": "u",
        "Û": "u",
    }
)
_TR_UPPER = str.maketrans({"i": "İ", "ı": "I"})
_TR_LOWER = str.maketrans({"İ": "i", "I": "ı"})

CITY_CANONICAL = {
    "istanbul": "İstanbul",
    "izmir": "İzmir",
    "ankara": "Ankara",
    "bursa": "Bursa",
    "antalya": "Antalya",
    "konya": "Konya",
    "kocaeli": "Kocaeli",
    "kayseri": "Kayseri",
    "adana": "Adana",
    "gaziantep": "Gaziantep",
    "eskisehir": "Eskişehir",
    "trabzon": "Trabzon",
    "samsun": "Samsun",
    "mersin": "Mersin",
    "diyarbakir": "Diyarbakır",
    "sanliurfa": "Şanlıurfa",
    "malatya": "Malatya",
    "erzurum": "Erzurum",
    "van": "Van",
    "sakarya": "Sakarya",
    "denizli": "Denizli",
    "manisa": "Manisa",
    "batman": "Batman",
    "elazig": "Elazığ",
}


def tr_norm(value: Any) -> str | None:
    """Fold Turkish text for case/diacritic-insensitive matching ('İZMİR' -> 'izmir')."""
    if value is None:
        return None
    text = unicodedata.normalize("NFC", str(value)).strip()
    text = text.translate(_FOLD).lower()
    text = re.sub(r"\s+", " ", text)
    return text


def _tr_title(word: str) -> str:
    if not word:
        return word
    return word[0].translate(_TR_UPPER) + word[1:].lower().translate(_TR_LOWER)


def tr_city(value: Any) -> str | None:
    """Canonical city name for a dirty ``city`` value (' istanbul ' -> 'İstanbul')."""
    if value is None:
        return None
    cleaned = re.sub(r"\s+", " ", str(value)).strip()
    if not cleaned:
        return None
    key = tr_norm(cleaned)
    if key is None:
        return None
    if key in CITY_CANONICAL:
        return CITY_CANONICAL[key]
    return " ".join(_tr_title(part) for part in cleaned.split(" "))


# --------------------------------------------------------------------------------------
# Static validation
# --------------------------------------------------------------------------------------


@dataclass
class SqlCheck:
    ok: bool
    kind: str  # ok | empty | multi | write | invalid | parse
    message: str = ""


def _mask_literals(sql: str) -> str:
    """Replace string literals, quoted identifiers and comments with spaces (token scan only)."""
    out: list[str] = []
    i, n = 0, len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            j = i + 1
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    break
                j += 1
            out.append(" " * (j - i + 1))
            i = j + 1
        elif ch == '"':
            j = i + 1
            while j < n and sql[j] != '"':
                j += 1
            out.append(" " * (j - i + 1))
            i = j + 1
        elif sql.startswith("--", i):
            j = sql.find("\n", i)
            j = n if j == -1 else j
            out.append(" " * (j - i))
            i = j
        elif sql.startswith("/*", i):
            j = sql.find("*/", i + 2)
            j = n - 2 if j == -1 else j
            out.append(" " * (j + 2 - i))
            i = j + 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def clean_sql(sql: str) -> str:
    """Trim whitespace, markdown fences and trailing semicolons from an LLM-produced SQL string."""
    text = (sql or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    return text.rstrip().rstrip(";").rstrip()


def check_sql(sql: str) -> SqlCheck:
    """Static, engine-independent check that the text is a single read-only SELECT statement."""
    text = clean_sql(sql)
    if not text:
        return SqlCheck(False, "empty", "SQL boş.")
    if "\x00" in text:
        return SqlCheck(False, "invalid", "SQL geçersiz karakter içeriyor.")
    if len(text) > MAX_SQL_LENGTH:
        return SqlCheck(False, "invalid", "SQL çok uzun.")

    masked = _mask_literals(text)
    if ";" in masked:
        return SqlCheck(False, "multi", "Birden fazla SQL ifadesi çalıştırılamaz; tek bir SELECT yaz.")

    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", masked)
    if not tokens or tokens[0].lower() not in {"select", "with"}:
        return SqlCheck(False, "write", "Yalnızca SELECT (veya WITH ... SELECT) sorguları çalıştırılabilir.")
    bad = sorted({t.lower() for t in tokens if t.lower() in FORBIDDEN_TOKENS})
    if bad:
        return SqlCheck(False, "write", f"Yazma/değiştirme ifadesi kullanılamaz: {', '.join(bad)}.")

    return SqlCheck(True, "ok")


def _ast_check(sql: str) -> SqlCheck:
    """sqlglot parse: the statement must be exactly one query (SELECT / UNION / WITH ... SELECT)."""
    import sqlglot
    from sqlglot import exp

    try:
        parsed = sqlglot.parse(clean_sql(sql), read="sqlite")
    except Exception as exc:  # noqa: BLE001 - any parse failure is fed back to the repair loop
        first = str(exc).splitlines()[0][:200] if str(exc) else type(exc).__name__
        return SqlCheck(False, "parse", f"SQL ayrıştırılamadı: {first}")
    statements = [p for p in parsed if p is not None]
    if len(statements) != 1:
        return SqlCheck(False, "multi", "Tam olarak tek bir SELECT ifadesi gerekli.")
    root = statements[0]
    query_types = tuple(t for t in (getattr(exp, "Query", None),) if t is not None)
    if not isinstance(root, query_types or (exp.Select, exp.Union, exp.Subquery)):
        return SqlCheck(False, "write", "Yalnızca okuma amaçlı SELECT sorguları çalıştırılabilir.")
    return SqlCheck(True, "ok")


# --------------------------------------------------------------------------------------
# Database wrapper
# --------------------------------------------------------------------------------------


@dataclass
class ExecResult:
    ok: bool
    columns: list[str] = field(default_factory=list)
    rows: list[list[Any]] = field(default_factory=list)
    truncated: bool = False
    error: str | None = None
    error_kind: str | None = None  # blocked | timeout | sql | guard
    elapsed_ms: int = 0
    sql: str = ""


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):  # NaN / inf are not valid JSON
            return None
        return round(value, 6)
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace")[:200]
    return str(value)


def mask_email(text: str) -> str:
    return EMAIL_RE.sub("[gizli]", text)


class Database:
    """A single read-only connection to the target SQLite database."""

    def __init__(self, db_path: str, settings: Settings | None = None) -> None:
        path = Path(db_path)
        if not path.is_file():
            raise FileNotFoundError(f"Veritabanı bulunamadı: {db_path}")
        self.path = path.resolve()
        self.settings = settings
        self.denial_reason: str | None = None
        uri = self.path.as_uri() + "?mode=ro"
        self.conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
        self.conn.execute("PRAGMA query_only = ON")
        self._register_functions()
        self.conn.set_authorizer(self._authorizer)

    # -- setup -------------------------------------------------------------------------
    def _register_functions(self) -> None:
        self.conn.create_function("tr_norm", 1, tr_norm, deterministic=True)
        self.conn.create_function("tr_city", 1, tr_city, deterministic=True)

    def _authorizer(
        self, action: int, arg1: str | None, arg2: str | None, dbname: str | None, source: str | None
    ) -> int:
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_RECURSIVE:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            table = (arg1 or "").lower()
            column = (arg2 or "").lower()
            if (table, column) in DENIED_COLUMNS:
                self.denial_reason = f"{PII_MESSAGE} (engellenen sütun: {table}.{column})"
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION:
            name = (arg2 or arg1 or "").lower()
            if name in DENIED_FUNCTIONS:
                self.denial_reason = f"Bu fonksiyon güvenlik nedeniyle devre dışı: {name}"
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        # Everything else: INSERT/UPDATE/DELETE, DDL, PRAGMA, ATTACH, transactions, savepoints...
        self.denial_reason = "Bu işlem salt okunur bağlantıda güvenlik katmanı tarafından engellendi."
        return sqlite3.SQLITE_DENY

    # -- read-only introspection for the prompt ----------------------------------------
    def categories(self) -> list[tuple[int, str, int | None]]:
        try:
            rows = self.conn.execute(
                "SELECT category_id, name, parent_id FROM categories ORDER BY category_id"
            ).fetchall()
            return [(int(r[0]), str(r[1]), None if r[2] is None else int(r[2])) for r in rows]
        except sqlite3.Error:
            return []

    def order_statuses(self) -> list[str]:
        try:
            rows = self.conn.execute("SELECT DISTINCT status FROM orders ORDER BY status").fetchall()
            return [str(r[0]) for r in rows]
        except sqlite3.Error:
            return []

    def return_reasons(self) -> list[str]:
        try:
            rows = self.conn.execute("SELECT DISTINCT reason FROM returns ORDER BY reason").fetchall()
            return [str(r[0]) for r in rows]
        except sqlite3.Error:
            return []

    # -- execution ---------------------------------------------------------------------
    def execute(self, sql: str, *, max_rows: int | None = None, timeout_s: float | None = None) -> ExecResult:
        settings = self.settings
        limit = max_rows if max_rows is not None else (settings.max_rows if settings else 200)
        timeout = timeout_s if timeout_s is not None else (settings.query_timeout_s if settings else 8.0)
        text = clean_sql(sql)

        check = check_sql(text)
        if check.ok:
            check = _ast_check(text)
        if not check.ok:
            kind = "write" if check.kind == "write" else "guard"
            return ExecResult(ok=False, error=check.message, error_kind=kind, sql=text)

        deadline = time.monotonic() + timeout
        self.denial_reason = None

        def _progress() -> int:
            return 1 if time.monotonic() > deadline else 0

        started = time.monotonic()
        try:
            self.conn.set_progress_handler(_progress, 1000)
            cursor = self.conn.execute(text)
            columns = [d[0] for d in (cursor.description or [])]
            fetched = cursor.fetchmany(limit + 1)
            truncated = len(fetched) > limit
            fetched = fetched[:limit]
        except sqlite3.OperationalError as exc:
            message = str(exc)
            if self.denial_reason:
                return ExecResult(ok=False, error=self.denial_reason, error_kind="blocked", sql=text)
            if "interrupted" in message.lower():
                return ExecResult(
                    ok=False,
                    error=f"Sorgu zaman aşımına uğradı ({timeout:g} sn) ve durduruldu.",
                    error_kind="timeout",
                    sql=text,
                )
            return ExecResult(ok=False, error=message[:500], error_kind="sql", sql=text)
        except sqlite3.DatabaseError as exc:
            if self.denial_reason:
                return ExecResult(ok=False, error=self.denial_reason, error_kind="blocked", sql=text)
            return ExecResult(ok=False, error=str(exc)[:500], error_kind="sql", sql=text)
        finally:
            self.conn.set_progress_handler(None, 0)
            elapsed = int((time.monotonic() - started) * 1000)

        rows = [[_json_safe(v) for v in row] for row in fetched]
        for row in rows:
            for i, value in enumerate(row):
                if isinstance(value, str) and EMAIL_RE.search(value):
                    row[i] = mask_email(value)
        return ExecResult(
            ok=True, columns=columns, rows=rows, truncated=truncated, elapsed_ms=elapsed, sql=text
        )

    def close(self) -> None:
        try:
            self.conn.close()
        except sqlite3.Error:
            pass
