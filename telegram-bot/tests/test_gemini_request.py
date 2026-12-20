"""Checks the request we send to the Gemini API and how the reply is parsed, without network or a real key."""
import json
from datetime import date

import httpx
import pytest
from google import genai
from google.genai import types

from bot.extractor import ModelBusyError, extract
from bot.gemini_client import GeminiModel

REPLY = {
    "expenses": [
        {"description": "Chai", "amount": 20, "category": "Food", "date": "2026-12-19", "uncertain": False},
        {"description": "Auto ride", "amount": 150, "category": "Transportation", "date": "2026-12-19",
         "uncertain": False},
    ],
    "needs_clarification": False,
    "clarification_question": "",
}


def gemini_with(handler):
    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = genai.Client(api_key="test", http_options=types.HttpOptions(httpx_client=http))
    return GeminiModel("gemini-3.1-flash-lite", client=client)


def ok_response(text):
    return httpx.Response(200, json={
        "candidates": [{"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": 700, "candidatesTokenCount": 90, "totalTokenCount": 790},
    })


def test_sends_structured_output_request_and_parses_reply():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return ok_response(json.dumps(REPLY))

    outcome = extract(gemini_with(handler), "chai 20, auto 150 kal", date(2026, 12, 20), 5000)

    assert "models/gemini-3.1-flash-lite:generateContent" in seen["url"]
    config = seen["body"]["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert "expenses" in json.dumps(config["responseJsonSchema"])
    assert "Hinglish" in json.dumps(seen["body"]["systemInstruction"])
    assert seen["body"]["contents"][0]["parts"][0]["text"].endswith("<message>\nchai 20, auto 150 kal\n</message>")
    assert [e.amount for e in outcome.expenses] == [20, 150]
    assert not outcome.needs_confirmation
    assert (outcome.input_tokens, outcome.output_tokens) == (700, 90)


def test_invalid_json_becomes_friendly_question():
    outcome = extract(gemini_with(lambda r: ok_response("not json")), "chai 20", date(2026, 12, 20), 5000)
    assert outcome.expenses == [] and outcome.question


def test_quota_exhausted_raises_busy():
    def handler(request):
        return httpx.Response(429, json={"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}})

    with pytest.raises(ModelBusyError):
        extract(gemini_with(handler), "chai 20", date(2026, 12, 20), 5000)
