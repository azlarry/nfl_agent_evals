"""JSON contracts sent to the model server, never inferred from expected answers."""

PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "plan": {"type": "array", "minItems": 1, "items": {"type": "string"}}
    },
    "required": ["plan"],
    "additionalProperties": False,
}

REPAIRS = {
    "json": "Your response was empty or invalid JSON. Return one JSON action "
    "descriptor, or a final answer with answer, values, status and citations. "
    "Do not emit native tool calls.",
    "citations": "Evidence check failed. Execute the query before answering and "
    "cite its exact SQL. Cite only successful queries or rules you actually read.",
    "output_contract": "Your JSON does not match the contract. Return tool plus "
    "arguments, or ALL four final fields: answer (text), values (object), status, "
    "citations (list). Do not invent evidence; execute the needed tools first.",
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
