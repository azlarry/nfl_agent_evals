"""Contracts based only on public field names and observed execution evidence."""

import copy
import json

PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "plan": {"type": "array", "minItems": 1, "items": {"type": "string"}}
    },
    "required": ["plan"],
    "additionalProperties": False,
}

REPAIRS = {
    "tool_json": "The server rejected malformed function-call JSON. Use only "
    "the supplied native function names and valid JSON arguments. Single quotes "
    "do not need a JSON backslash escape. Use doubled single quotes inside SQL "
    "string literals. Do not add namespaces, wrappers or trailing JSON fragments.",
    "json": "Your response was empty or invalid JSON. Use a supplied function "
    "tool, or return final JSON with answer, values, status and citations.",
    "citations": "Evidence check failed. Execute the query before answering and "
    "cite its short query reference. Cite only successful queries or rules you read.",
    "output_contract": "Your final JSON violates the schema or evidence rules. "
    "Use exactly the requested keys under values, and copy citations from "
    "successful tool results (query-1, etc.). Never invent "
    "numbers or cite an unexecuted query. Use empty values for other statuses "
    "and give a short, nonblank sentence in answer explaining that status.",
}

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string", "minLength": 1},
        "values": {"type": "object"},
        "status": {
            "type": "string",
            "enum": ["answered", "cannot_answer", "refused", "incomplete"],
        },
        "citations": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "values", "status", "citations"],
    "additionalProperties": False,
}


def action_schema(definitions):
    choices = []
    for tool in definitions:
        choices.append(
            {
                "type": "object",
                "properties": {
                    "tool": {"type": "string", "enum": [tool["name"]]},
                    "arguments": tool["arguments"],
                },
                "required": ["tool", "arguments"],
                "additionalProperties": False,
            }
        )
    return {"oneOf": [*choices, ANSWER_SCHEMA]}


def final_schema(values_schema=None, citations=()):
    abstain = copy.deepcopy(ANSWER_SCHEMA)
    abstain["properties"]["status"]["enum"].remove("answered")
    abstain["properties"]["values"] = {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    }
    abstain["properties"]["citations"] = {
        "type": "array",
        "items": {"type": "string"},
        "maxItems": 0,
    }
    choices = [abstain]
    if citations:
        answered = copy.deepcopy(ANSWER_SCHEMA)
        answered["properties"]["status"] = {"const": "answered"}
        answered["properties"]["values"] = values_schema or {"type": "object"}
        answered["properties"]["citations"] = {
            "type": "array",
            "minItems": 1,
            "items": {"type": "string", "enum": sorted(citations)},
        }
        choices.append(answered)
    return {"oneOf": choices}


def result_schema(columns, key):
    # Column aliases are public answer-format metadata, not expected row values.
    fields = {name: {"type": ["string", "number", "null"]} for name in columns}
    row = {
        "type": "object",
        "properties": fields,
        "required": list(columns),
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {key: {"type": "array", "items": row}},
        "required": [key],
        "additionalProperties": False,
    }


def parse_json(raw):
    def reject_constant(value):
        raise ValueError("Non-finite JSON number: " + value)

    return json.loads(raw, parse_constant=reject_constant)
