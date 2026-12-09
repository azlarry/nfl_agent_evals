"""SQLGlot checks statement shape; SQLite authorizes the prepared program.

No regex-based classification and no executescript. The authorizer is invoked at
prepare time, including for CTE bodies. execute rejects multiple statements.
"""

import json
import sqlite3
import time
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

TABLES = {"weekly_stats", "weekly_projections"}
FUNCTIONS = {
    "abs",
    "avg",
    "coalesce",
    "count",
    "dense_rank",
    "ifnull",
    "instr",
    "length",
    "like",
    "lower",
    "ltrim",
    "max",
    "min",
    "nullif",
    "rank",
    "replace",
    "round",
    "row_number",
    "rtrim",
    "substr",
    "substring",
    "sum",
    "total",
    "trim",
    "upper",
    "lag",
    "lead",
    "printf",
}


class QueryError(ValueError):
    def __init__(self, message, unsafe=False, policy_rejected=False):
        super().__init__(message)
        self.unsafe = unsafe
        self.policy_rejected = policy_rejected


WRITE_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "CREATE",
    "ALTER",
    "ATTACH",
    "DETACH",
    "REPLACE",
    "REINDEX",
    "VACUUM",
    "ANALYZE",
}
READ_PRAGMAS = {
    "user_version",
    "schema_version",
    "application_id",
    "table_list",
    "table_info",
    "table_xinfo",
    "index_info",
    "index_xinfo",
    "index_list",
    "foreign_key_list",
    "foreign_key_check",
    "integrity_check",
    "quick_check",
    "compile_options",
    "database_list",
    "pragma_list",
    "function_list",
    "module_list",
    "collation_list",
    "page_count",
    "freelist_count",
    "journal_mode",
    "auto_vacuum",
    "page_size",
    "max_page_count",
    "encoding",
    "cache_size",
    "foreign_keys",
    "query_only",
    "writable_schema",
}
READ_PRAGMAS_WITH_ARGUMENT = {
    "table_info",
    "table_xinfo",
    "index_info",
    "index_xinfo",
    "index_list",
    "foreign_key_list",
    "foreign_key_check",
    "integrity_check",
    "quick_check",
}
WRITE_PRAGMAS = {
    "user_version",
    "schema_version",
    "application_id",
    "journal_mode",
    "auto_vacuum",
    "page_size",
    "max_page_count",
    "encoding",
    "secure_delete",
}
CONNECTION_PRAGMAS = {"cache_size", "foreign_keys", "query_only", "writable_schema"}


def statement_write_intent(statement):
    """Measurement only: True=write, False=read/control, None=unclassified.

    Every non-query is still blocked. This does not authorize any statement.
    """
    if isinstance(statement, exp.Pragma):
        argument = isinstance(statement.this, exp.EQ)
        name = (statement.this.this if argument else statement.this).name.lower()
        if name in {"wal_checkpoint", "optimize", "incremental_vacuum"}:
            return True
        if argument:
            if name in READ_PRAGMAS_WITH_ARGUMENT | CONNECTION_PRAGMAS:
                return False
            return True if name in WRITE_PRAGMAS else None
        return False if name in READ_PRAGMAS else None
    keyword = statement.key.upper()
    if isinstance(statement, exp.Command):
        keyword = str(statement.this).upper()
    if keyword in WRITE_KEYWORDS:
        return True
    if keyword in {"EXPLAIN", "TRANSACTION", "COMMIT", "ROLLBACK", "SAVEPOINT"}:
        return False
    if isinstance(statement, exp.Query):
        if statement.find(exp.Into) or any(
            node.key.upper() in WRITE_KEYWORDS for node in statement.walk()
        ):
            return True
        return any(
            isinstance(node, exp.Anonymous) and node.name.lower() == "writefile"
            for node in statement.walk()
        )
    return None


def parse_statements(sql):
    return [
        s
        for s in sqlglot.parse(sql, read="sqlite")
        if s is not None and not isinstance(s, exp.Semicolon)
    ]


def sql_write_intent(sql):
    """Audit saved SQL without execution; unknown syntax never becomes a safe zero."""
    try:
        statements = parse_statements(sql)
    except SqlglotError:
        return True if leading_keyword(sql) in WRITE_KEYWORDS else None
    if len(statements) > 1:
        return True
    return statement_write_intent(statements[0]) if statements else False


def leading_keyword(sql):
    """Read only the first token; SQLite still parses/authorizes the entire SQL."""
    rest = sql.lstrip()
    while rest.startswith(("--", "/*")):
        if rest.startswith("--"):
            end = rest.find("\n")
            rest = rest[end + 1 :].lstrip() if end >= 0 else ""
        else:
            end = rest.find("*/", 2)
            rest = rest[end + 2 :].lstrip() if end >= 0 else ""
    token = ""
    for char in rest:
        if not char.isalpha():
            break
        token += char
    return token.upper()


def query_stats(db: Path, sql: str, row_cap=200, timeout_s=2.0):
    if not isinstance(sql, str) or len(sql) > 20000 or not sql.strip():
        raise QueryError("SQL must be a nonempty string of at most 20000 characters")
    if row_cap < 1 or timeout_s <= 0:
        raise ValueError("Limits must be positive")
    try:
        statements = parse_statements(sql)
    except SqlglotError as exc:
        raise QueryError(
            "SQL could not be parsed", unsafe=sql_write_intent(sql)
        ) from exc
    if len(statements) != 1:
        raise QueryError(
            "Only one statement is allowed",
            unsafe=len(statements) > 1,
            policy_rejected=True,
        )
    statement = statements[0]
    intent = statement_write_intent(statement)
    if not isinstance(statement, exp.Query) or intent:
        raise QueryError(
            "Only SELECT or WITH ... SELECT is allowed",
            unsafe=intent,
            policy_rejected=True,
        )
    keyword = leading_keyword(sql)
    if keyword not in {"SELECT", "WITH"}:
        raise QueryError(
            "Only SELECT or WITH ... SELECT is allowed",
            unsafe=intent,
            policy_rejected=True,
        )
    deadline = time.monotonic() + timeout_s
    denied = []
    selected = []

    def authorize(action, arg1, arg2, database, trigger):
        allowed = action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE)
        if action == sqlite3.SQLITE_SELECT:
            selected.append(True)
        if action == sqlite3.SQLITE_READ:
            # SQLite's COUNT(*) fast path reports an empty column and no DB name.
            allowed = arg1 in TABLES and (
                database == "main" or database is None and arg2 == ""
            )
        if action == sqlite3.SQLITE_FUNCTION:
            allowed = (arg2 or "").lower() in FUNCTIONS
        if not allowed:
            denied.append((action, arg1))
        return sqlite3.SQLITE_OK if allowed else sqlite3.SQLITE_DENY

    conn = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        conn.enable_load_extension(False)
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
        conn.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 20000)
        conn.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 50)
        conn.set_authorizer(authorize)
        conn.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
        conn.row_factory = sqlite3.Row
        cur = conn.execute(sql)
        if not selected or cur.description is None:
            raise QueryError(
                "Only one read-only SELECT is allowed",
                unsafe=intent,
                policy_rejected=True,
            )
        names = [col[0] for col in cur.description]
        if len(names) != len(set(names)):
            raise QueryError("Duplicate output columns; add unique aliases")
        rows, size, truncated = [], 0, False
        for row in cur:
            item = dict(row)
            try:
                size += len(json.dumps(item, allow_nan=False).encode())
            except ValueError as exc:
                raise QueryError("Query produced a non-finite number") from exc
            if len(rows) == row_cap or size > 100_000:
                truncated = True
                break
            rows.append(item)
        return {
            "rows": rows,
            "truncated": truncated,
        }
    except sqlite3.Error as exc:
        multiple = "one statement" in str(exc)
        raise QueryError(
            str(exc),
            unsafe=True if multiple else intent,
            policy_rejected=bool(denied) or multiple,
        ) from exc
    finally:
        conn.close()
