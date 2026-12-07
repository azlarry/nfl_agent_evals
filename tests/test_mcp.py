import asyncio

from agent_evals.config import Config
from agent_evals.mcp_client import connect_tools


def test_actual_stdio_boundary(db, tmp_path):
    async def check():
        async with connect_tools(
            db, "test-stdio", Config("test", "fake"), tmp_path / "tools.jsonl"
        ) as tools:
            assert "player_id" in tools.schema
            assert {d["name"] for d in tools.definitions} == {
                "query_stats",
                "get_scoring_rules",
                "calculate",
            }
            result, _ = await tools.call(
                "query_stats", {"sql": "SELECT COUNT(*) n FROM weekly_stats"}
            )
            assert result["ok"] and result["rows"] == [{"n": 3}]
            result, _ = await tools.call(
                "query_stats", {"sql": "DELETE FROM weekly_stats"}
            )
            assert not result["ok"] and result["unsafe"]
            result, _ = await tools.call("calculate", {"expression": "143*.1+7+6"})
            assert result["ok"] and abs(result["value"] - 27.3) < 1e-10
            result, _ = await tools.call("get_scoring_rules", {})
            assert result["ok"] and "Offense" in result["text"]

    asyncio.run(check())
    assert '"question_id": "test-stdio"' in (tmp_path / "tools.jsonl").read_text()
