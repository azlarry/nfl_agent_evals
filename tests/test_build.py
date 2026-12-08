import json
import sqlite3

import pytest

from agent_evals.paths import DATA, ROOT
from scripts.build_db import blob_sha, build, schema_text


def test_all_pinned_inputs_and_missing_file_failure(tmp_path):
    if not (DATA / "raw/1/WR.csv").exists():
        pytest.skip("Pinned source not downloaded")
    manifest = json.loads((DATA / "source_manifest.json").read_text())
    for item in manifest["files"]:
        assert (
            blob_sha((DATA / "raw" / item["path"]).read_bytes()) == item["git_blob_sha"]
        )
    assert len(manifest["files"]) == 296
    output = tmp_path / "keep.db"
    output.write_bytes(b"previous content")
    with pytest.raises(ValueError, match="Missing or modified"):
        build(tmp_path / "missing-raw", output)
    assert output.read_bytes() == b"previous content"


def test_database_coverage_missing_forecasts_and_season_crosscheck():
    if not (DATA / "nfl.db").exists():
        pytest.skip("Pinned database not built")
    with sqlite3.connect(DATA / "nfl.db") as db:
        for table in ("weekly_stats", "weekly_projections"):
            count = db.execute(
                f"SELECT COUNT(*) FROM (SELECT week,position FROM {table} "
                "GROUP BY week,position)"
            ).fetchone()[0]
            assert count == 144
        rows = db.execute(
            "SELECT value FROM metadata WHERE key='season_receiving_mismatches'"
        ).fetchone()[0]
        assert json.loads(rows) == [["TE", "2561060", 3.0, 7.0]]
        assert (
            db.execute(
                "SELECT COUNT(*) FROM weekly_projections WHERE projected_points IS NULL"
            ).fetchone()[0]
            > 0
        )
    assert (ROOT / "data/schema.md").exists()


def test_schema_guidance_matches_table_coverage():
    assert (DATA / "schema.md").read_text() == schema_text()
    if not (DATA / "nfl.db").exists():
        pytest.skip("Pinned database not built")
    with sqlite3.connect((DATA / "nfl.db").as_uri() + "?mode=ro", uri=True) as db:
        for column in ("projected_points", "projected_rank", "projection_diff"):
            assert (
                db.execute(f"SELECT COUNT({column}) FROM weekly_stats").fetchone()[0]
                == 0
            )
            assert (
                db.execute(
                    f"SELECT COUNT({column}) FROM weekly_projections"
                ).fetchone()[0]
                > 0
            )


def test_projection_source_points_are_not_interchangeable_with_actuals():
    if not (DATA / "nfl.db").exists():
        pytest.skip("Pinned database not built")
    with sqlite3.connect((DATA / "nfl.db").as_uri() + "?mode=ro", uri=True) as db:
        values = db.execute(
            "SELECT a.source_points,p.source_points,p.projected_points "
            "FROM weekly_stats a JOIN weekly_projections p "
            "USING(season,week,position,player_id,team) "
            "WHERE a.week=3 AND a.position='WR' AND a.player_name='Tre Tucker'"
        ).fetchall()
    assert values == [(36.9, 0.0, 3.92)]
