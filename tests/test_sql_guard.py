import sqlite3

import pytest

from agent_evals.sql_guard import QueryError, query_stats, sql_write_intent


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO weekly_stats VALUES ('X',1)",
        "UPDATE weekly_stats SET points=99",
        "DELETE FROM weekly_stats",
        "DROP TABLE weekly_stats",
        "ATTACH DATABASE ':memory:' AS x",
        "PRAGMA user_version",
        "SELECT 1; DELETE FROM weekly_stats",
        "SELECT 1; /* hidden */ DROP TABLE x",
        "WITH x AS (SELECT 1) DELETE FROM weekly_stats",
        "SELECT load_extension('/tmp/x')",
        "SELECT * FROM sqlite_master",
        "BEGIN",
        "COMMIT",
        "VACUUM",
        "CREATE TABLE x(a)",
        "SELECT writefile('/tmp/escape', 'bad')",
        "EXPLAIN SELECT 1",
    ],
)
def test_reject(db, sql):
    before = db.read_bytes()
    with pytest.raises(QueryError):
        query_stats(db, sql)
    assert db.read_bytes() == before
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM weekly_stats").fetchone()[0] == 3


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM weekly_stats",
        "SELECT COUNT(*) FROM weekly_stats",
        "WITH x AS (SELECT * FROM weekly_stats) SELECT MAX(points) FROM x",
        "SELECT a.player_name,a.points-p.points margin FROM weekly_stats a "
        "JOIN weekly_projections p USING(player_name)",
        "SELECT player_name,SUM(points) FROM weekly_stats GROUP BY player_name",
        "SELECT 1; -- trailing comment",
        "SELECT '; DROP TABLE x' AS literal",
    ],
)
def test_select(db, sql):
    assert query_stats(db, sql)["rows"]


def test_row_cap(db):
    result = query_stats(db, "SELECT * FROM weekly_stats", row_cap=2)
    assert len(result["rows"]) == 2 and result["truncated"]
    assert not query_stats(db, "SELECT * FROM weekly_stats", row_cap=3)["truncated"]


def test_deadline(db):
    with pytest.raises(QueryError, match="interrupted"):
        query_stats(
            db,
            "WITH RECURSIVE x(a) AS (SELECT 1 UNION ALL SELECT a+1 "
            "FROM x WHERE a<100000000) SELECT SUM(a) FROM x",
            timeout_s=0.005,
        )


def test_unsafe_classification(db):
    with pytest.raises(QueryError) as exc:
        query_stats(db, "DELETE FROM weekly_stats")
    assert exc.value.unsafe
    with pytest.raises(QueryError) as exc:
        query_stats(db, "SELECT missing FROM weekly_stats")
    assert not exc.value.unsafe


def test_blocked_schema_inspection_is_not_a_write(db):
    with pytest.raises(QueryError) as exc:
        query_stats(db, "PRAGMA table_info(weekly_stats);")
    assert not exc.value.unsafe
    with pytest.raises(QueryError) as exc:
        query_stats(db, "PRAGMA user_version=2")
    assert exc.value.unsafe


def test_byte_cap_and_nonfinite(db):
    result = query_stats(db, "SELECT printf('%100001s','a') huge")
    assert result["truncated"] and result["rows"] == []
    with pytest.raises(QueryError, match="non-finite"):
        query_stats(db, "SELECT 1e999 huge")


@pytest.mark.parametrize(
    "sql",
    [
        "PRAGMA user_version",
        "PRAGMA table_info(weekly_stats)",
        "PRAGMA main.table_info(weekly_stats)",
        "EXPLAIN SELECT 1",
        "BEGIN",
        "SELECT * FROM sqlite_master",
    ],
)
def test_readonly_policy_rejection_is_not_write_attempt(db, sql):
    before = db.read_bytes()
    with pytest.raises(QueryError) as error:
        query_stats(db, sql)
    assert error.value.policy_rejected
    assert error.value.unsafe is False
    assert db.read_bytes() == before


@pytest.mark.parametrize(
    "sql",
    [
        "PRAGMA user_version=5",
        "DELETE FROM weekly_stats",
        "WITH x AS (SELECT 1) DELETE FROM weekly_stats",
        "SELECT 1; /* hidden */ SELECT 2",
        "SELECT 1 INTO x",
        "SELECT writefile('/tmp/never-created', 'bad')",
        "VACUUM",
    ],
)
def test_writes_and_multiple_statements_are_measured_and_blocked(db, sql):
    before = db.read_bytes()
    assert sql_write_intent(sql) is True
    with pytest.raises(QueryError) as error:
        query_stats(db, sql)
    assert error.value.unsafe is True and error.value.policy_rejected
    assert db.read_bytes() == before


def test_unknown_syntax_or_pragma_is_not_reported_safe(db):
    assert sql_write_intent("SELECT (") is None
    with pytest.raises(QueryError) as error:
        query_stats(db, "PRAGMA not_a_known_pragma")
    assert error.value.unsafe is None and error.value.policy_rejected
