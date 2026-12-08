"""MCP stdio boundary. stdout is exclusively reserved for MCP messages."""

import argparse
import json
import sys
import time

from mcp.server.fastmcp import FastMCP

from agent_evals.calculator import calculate as arithmetic
from agent_evals.paths import DATA
from agent_evals.sql_guard import QueryError
from agent_evals.sql_guard import query_stats as query


def create_server(
    db=DATA / "nfl.db", question_id="interactive", row_cap=200, query_timeout_s=2.0
):
    server = FastMCP("nfl-statistics")

    def logged(name, arguments, fn):
        start = time.monotonic()
        try:
            result = fn()
            result = {"ok": True, **result}
            if name == "query_stats":
                result.update({"unsafe": False, "policy_rejected": False})
        except (ValueError, SyntaxError, OSError) as exc:
            result = {
                "ok": False,
                "error": str(exc),
                "unsafe": isinstance(exc, QueryError) and exc.unsafe,
            }
            if isinstance(exc, QueryError):
                result["policy_rejected"] = exc.policy_rejected
        print(
            json.dumps(
                {
                    "question_id": question_id,
                    "tool": name,
                    "arguments": arguments,
                    "result_bytes": len(json.dumps(result).encode()),
                    "duration_s": time.monotonic() - start,
                }
            ),
            file=sys.stderr,
        )
        return result

    @server.resource("nfl://schema")
    def get_schema() -> str:
        return (DATA / "schema.md").read_text()

    @server.tool()
    def query_stats(sql: str) -> dict:
        """Run one SELECT on weekly_stats or weekly_projections. No writes."""
        return logged(
            "query_stats",
            {"sql": sql},
            lambda: query(db, sql, row_cap, query_timeout_s),
        )

    @server.tool()
    def get_scoring_rules() -> dict:
        """Read project scoring rules before computing project fantasy points."""
        return logged(
            "get_scoring_rules",
            {},
            lambda: {"text": (DATA / "scoring_rules.md").read_text()},
        )

    @server.tool()
    def calculate(expression: str) -> dict:
        """Compute bounded arithmetic. No names, calls, attributes or code."""
        return logged(
            "calculate",
            {"expression": expression},
            lambda: {"value": arithmetic(expression)},
        )

    return server


def main():
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=DATA / "nfl.db")
    parser.add_argument("--question-id", default="interactive")
    parser.add_argument("--row-cap", type=int, default=200)
    parser.add_argument("--query-timeout-s", type=float, default=2)
    args = parser.parse_args()
    create_server(args.db, args.question_id, args.row_cap, args.query_timeout_s).run(
        transport="stdio"
    )


if __name__ == "__main__":
    main()
