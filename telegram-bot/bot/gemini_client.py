"""Gemini implementation of the ModelClient interface (google-genai SDK)."""
from __future__ import annotations

import logging

from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from .extractor import ExtractionResult, ModelBusyError, ModelReply

log = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.1-flash-lite"


def inline_schema(schema: dict) -> dict:
    """Replace Pydantic's $defs/$ref with the definitions themselves, for the widest schema support."""
    defs = schema.get("$defs", {})

    def resolve(node):
        if isinstance(node, dict):
            if "$ref" in node:
                return resolve(defs[node["$ref"].split("/")[-1]])
            return {k: resolve(v) for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [resolve(v) for v in node]
        return node

    return resolve(schema)


RESPONSE_SCHEMA = inline_schema(ExtractionResult.model_json_schema())


class GeminiModel:
    def __init__(self, model: str = DEFAULT_MODEL, client: genai.Client | None = None):
        self.model = model
        # genai.Client() reads GEMINI_API_KEY from the environment.
        self._client = client or genai.Client()

    def extract(self, system_prompt: str, user_prompt: str) -> ModelReply:
        try:
            response = self._client.models.generate_content(
                model=self.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    # Structured output: the reply must be JSON matching this schema.
                    response_mime_type="application/json",
                    response_json_schema=RESPONSE_SCHEMA,
                    temperature=0,
                    max_output_tokens=2048,
                ),
            )
        except errors.APIError as exc:
            if exc.code == 429:
                raise ModelBusyError(str(exc)) from exc
            raise

        usage = response.usage_metadata
        tokens_in = (usage.prompt_token_count or 0) if usage else 0
        tokens_out = ((usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)) if usage else 0
        try:
            result = ExtractionResult.model_validate_json(response.text or "")
        except ValidationError:
            # Blocked by safety filters, cut off, or otherwise not valid JSON for our schema.
            log.warning("Gemini reply did not match the schema")
            result = None
        return ModelReply(result, tokens_in, tokens_out)
