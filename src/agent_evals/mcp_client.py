import json
import os
import sys
import time
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agent_evals.paths import ROOT


@asynccontextmanager
async def connect_tools(db, question_id, config, log):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "agent_evals.mcp_server",
            "--db",
            str(db),
            "--question-id",
            question_id,
            "--row-cap",
            str(config.row_cap),
            "--query-timeout-s",
            str(config.query_timeout_s),
        ],
        env=env,
    )
    with log.open("a") as stderr:
        async with stdio_client(params, errlog=stderr) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                resource = await session.read_resource("nfl://schema")
                schema = "\n".join(item.text for item in resource.contents)
                tools = await session.list_tools()
                yield ToolClient(session, schema, tools)


class ToolClient:
    def __init__(self, session, schema, tools):
        self.session, self.schema = session, schema
        self.definitions = [
            {"name": t.name, "description": t.description, "arguments": t.inputSchema}
            for t in tools.tools
        ]

    async def call(self, name, arguments):
        start = time.monotonic()
        result = await self.session.call_tool(name, arguments)
        if result.structuredContent is not None:
            value = result.structuredContent
        else:
            text = "\n".join(c.text for c in result.content if c.type == "text")
            try:
                value = json.loads(text)
            except json.JSONDecodeError:
                value = {"ok": False, "error": text}
        if result.isError:
            value["ok"] = False
        return value, time.monotonic() - start
