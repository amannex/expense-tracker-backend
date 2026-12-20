"""Checks the request we send to the Claude API and how the reply is parsed, without network or a key."""
import json
from datetime import date

import anthropic
import httpx2

from bot.extractor import extract

REPLY = {
    "expenses": [
        {"description": "Chai", "amount": 20, "category": "Food", "date": "2026-12-19", "uncertain": False},
        {"description": "Auto ride", "amount": 150, "category": "Transportation", "date": "2026-12-19",
         "uncertain": False},
    ],
    "needs_clarification": False,
    "clarification_question": "",
}


def test_extract_sends_structured_output_request_and_parses_reply():
    seen = {}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen["body"] = json.loads(request.content)
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
            "content": [{"type": "text", "text": json.dumps(REPLY)}],
            "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 700, "output_tokens": 90},
        })

    client = anthropic.Anthropic(api_key="test", http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))
    outcome = extract(client, "claude-haiku-5-5", "chai 20, auto 150 kal", date(2026, 12, 20), 5000)

    body = seen["body"]
    assert body["model"] == "claude-haiku-5-5"
    assert body["output_config"]["effort"] == "low"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert [e.amount for e in outcome.expenses] == [20, 150]
    assert not outcome.needs_confirmation
    assert (outcome.input_tokens, outcome.output_tokens) == (700, 90)
