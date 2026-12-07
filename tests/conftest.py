import sqlite3

import pytest


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.db"
    with sqlite3.connect(path) as conn:
        conn.executescript("""
            CREATE TABLE weekly_stats(player_name TEXT, points REAL);
            CREATE TABLE weekly_projections(player_name TEXT, points REAL);
            INSERT INTO weekly_stats VALUES ('A', 10), ('B', 10), ('C', 4);
            INSERT INTO weekly_projections VALUES ('A', 8), ('B', 7);
        """)
    return path
