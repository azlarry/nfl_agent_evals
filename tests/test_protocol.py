from agent_evals.protocol import ANSWER_SCHEMA, PLAN_SCHEMA, action_schema


def test_action_contract_is_server_visible_and_has_no_answers():
    schema = action_schema(
        [
            {
                "name": "query_stats",
                "arguments": {
                    "type": "object",
                    "properties": {"sql": {"type": "string"}},
                    "required": ["sql"],
                },
            }
        ]
    )
    assert schema["oneOf"][0]["properties"]["tool"]["enum"] == ["query_stats"]
    assert schema["oneOf"][-1] == ANSWER_SCHEMA
    assert set(ANSWER_SCHEMA["required"]) == {"answer", "values", "status", "citations"}
    assert PLAN_SCHEMA["properties"]["plan"]["items"] == {"type": "string"}
