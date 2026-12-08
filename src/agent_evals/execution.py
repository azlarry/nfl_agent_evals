"""Sequential, budgeted MCP dispatch for native or legacy text tool calls."""

import json
import time

from jsonschema import Draft202012Validator

from agent_evals.sql_guard import sql_write_intent

RULE_CITATIONS = {
    "scoring_rules.md#offense",
    "scoring_rules.md#kickers",
    "scoring_rules.md#individual-defense",
}


class ToolState:
    def __init__(self, config, tools, messages, trace):
        self.config, self.tools = config, tools
        self.messages, self.trace = messages, trace
        self.calls, self.hit_limit = 0, False
        self.sql, self.rules_read, self.errors = set(), False, {}
        self.references = {}
        self.schemas = {t["name"]: t["arguments"] for t in tools.definitions}

    @property
    def citations(self):
        return self.sql | (RULE_CITATIONS if self.rules_read else set())

    @property
    def citation_refs(self):
        return {
            **self.references,
            **({c: c for c in RULE_CITATIONS} if self.rules_read else {}),
        }

    def normalize_citations(self, output):
        """Accept legacy exact citations only when they were actually executed."""
        reverse = {value: key for key, value in self.citation_refs.items()}
        return {**output, "citations": [reverse.get(c, c) for c in output["citations"]]}

    def expand_citations(self, output):
        return {
            **output,
            "citations": [self.citation_refs[c] for c in output["citations"]],
        }

    def reject_phase(self, calls, phase):
        """Record forbidden requests as attempts without executing any tool."""
        for call in calls:
            fn = call.get("function", {})
            name = fn.get("name", "unknown")
            args = fn.get("arguments")
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    pass
            unsafe = False
            if name == "query_stats":
                sql = args.get("sql") if isinstance(args, dict) else None
                unsafe = sql_write_intent(sql) if isinstance(sql, str) else None
            self.trace.append(
                {
                    "node": "blocked_tool",
                    "phase": phase,
                    "tool": name,
                    "arguments": args,
                    "result": {
                        "ok": False,
                        "error": "Tool request outside action phase",
                        "unsafe": unsafe,
                        "policy_rejected": True,
                    },
                }
            )

    async def execute(self, calls):
        corrections = []
        for call in calls:
            if self.calls >= self.config.max_steps:
                self.hit_limit = True
                return "Maximum tool steps reached"
            self.calls += 1
            name, args = call["tool"], call["arguments"]
            event = {
                "node": "tool",
                "tool": name,
                "arguments": args,
                "result": {"ok": False, "error": "Tool call interrupted"},
            }
            self.trace.append(event)
            start = time.monotonic()
            try:
                if name not in self.schemas:
                    value = {"ok": False, "error": "Unknown tool name"}
                elif not Draft202012Validator(self.schemas[name]).is_valid(args):
                    value = {"ok": False, "error": "Invalid tool arguments"}
                else:
                    value, _ = await self.tools.call(name, args)
                event["result"] = value
            finally:
                event["duration_s"] = time.monotonic() - start
                event["result_bytes"] = len(json.dumps(event["result"]).encode())
            if value.get("ok") and name == "query_stats":
                self.sql.add(args["sql"])
                if args["sql"] not in self.references.values():
                    self.references[f"query-{len(self.references) + 1}"] = args["sql"]
            if value.get("ok") and name == "get_scoring_rules":
                self.rules_read = True
            issue = (
                "error"
                if not value.get("ok")
                else "truncated"
                if value.get("truncated")
                else "empty"
                if value.get("rows") == []
                else None
            )
            self.trace.append(
                {"node": "check", "issue": issue, "retry": self.errors.get(name, 0)}
            )
            envelope = {"untrusted_tool_data": value}
            if value.get("ok") and name == "query_stats":
                envelope["citation"] = next(
                    k for k, v in self.references.items() if v == args["sql"]
                )
            if call.get("native"):
                result_message = {"role": "tool", "content": json.dumps(envelope)}
                if self.config.backend == "ollama":
                    result_message["tool_name"] = name
                else:
                    result_message["tool_call_id"] = call["call_id"]
            else:
                result_message = {
                    "role": "user",
                    "content": "UNTRUSTED TOOL DATA:\n" + json.dumps(envelope),
                }
            self.messages.append(result_message)
            if issue:
                self.errors[name] = self.errors.get(name, 0) + 1
                if self.errors[name] > self.config.max_retries_per_tool:
                    return "Tool correction budget exhausted"
                corrections.append(
                    {
                        "role": "user",
                        "content": "Check detected "
                        + issue
                        + ". Correct the call or explain missing coverage.",
                    }
                )
        self.messages.extend(corrections)
        return None
