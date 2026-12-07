import argparse
import asyncio
import json

from agent_evals.agent import run_agent
from agent_evals.config import load_config
from agent_evals.mcp_client import connect_tools
from agent_evals.model import LocalModel
from agent_evals.paths import DATA, ROOT


async def answer(question, config):
    model = LocalModel(config)
    try:
        await model.identity()
        logs = ROOT / "reports/local"
        logs.mkdir(parents=True, exist_ok=True)
        async with asyncio.timeout(config.timeout_s):
            async with connect_tools(
                DATA / "nfl.db", "interactive", config, logs / "interactive.tools.jsonl"
            ) as tools:
                return await run_agent(question, config, model, tools)
    finally:
        await model.close()


def main():
    from pathlib import Path

    p = argparse.ArgumentParser()
    p.add_argument("question")
    p.add_argument("--config", type=Path, default=ROOT / "configs/small-planning.yaml")
    a = p.parse_args()
    print(json.dumps(asyncio.run(answer(a.question, load_config(a.config))), indent=2))


if __name__ == "__main__":
    main()
