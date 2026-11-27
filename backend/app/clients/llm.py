"""LLM layer (node 4): plain-English explanations of flags the engine already raised.

The model is *grounded*: it receives only the engine's flags and openFDA label
excerpts, and is told not to add warnings. Whatever it returns is validated by
the orchestrator; anything malformed is discarded in favour of template text.

Providers: ``gemini`` or ``openai`` (REST via httpx, no SDK needed).
Model names change often, so set ``LLM_MODEL`` in your .env rather than
relying on the defaults below.
"""
from __future__ import annotations

import json
import re

import httpx

SYSTEM_PROMPT = """You explain medication safety flags to a non-expert in plain English.
Rules:
- The flags are authoritative. Do not add, remove, or change any flag or severity.
- Use only the flags and FDA label excerpts provided. If the excerpts do not support a statement, do not make it.
- Never tell the user to start, stop, or change a medication. Suggest asking a pharmacist or doctor instead.
- Keep each explanation under 60 words.
Respond with JSON only, in exactly this shape:
{"summary": "<2-3 sentence overview>", "per_flag": [{"index": <flag index>, "explanation": "<text>"}]}"""


class LLMError(RuntimeError):
    """The LLM call failed or returned unusable output."""


def _extract_json(text: str) -> dict:
    """Parse JSON, tolerating a Markdown code fence around it."""
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(cleaned)
    except ValueError as exc:
        raise LLMError(f"LLM did not return valid JSON: {exc}") from exc


def build_user_prompt(flags: list[dict], labels: dict) -> str:
    return json.dumps(
        {
            "flags": [{"index": i, **{k: f[k] for k in ("code", "severity", "title", "detail")}} for i, f in enumerate(flags)],
            "fda_label_excerpts": labels,
        }
    )


class GeminiClient:
    DEFAULT_MODEL = "gemini-2.0-flash"  # verify the current model name in Google's docs

    def __init__(self, api_key: str, model: str | None = None, client: httpx.Client | None = None):
        self._key, self._model = api_key, model or self.DEFAULT_MODEL
        self._http = client or httpx.Client(timeout=30.0)

    def explain(self, flags: list[dict], labels: dict) -> dict:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self._model}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": build_user_prompt(flags, labels)}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        try:
            resp = self._http.post(url, params={"key": self._key}, json=body)
            resp.raise_for_status()
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"Gemini request failed: {exc}") from exc
        return _extract_json(text)


class OpenAIClient:
    DEFAULT_MODEL = "gpt-4o-mini"  # verify the current model name in OpenAI's docs

    def __init__(self, api_key: str, model: str | None = None, client: httpx.Client | None = None):
        self._key, self._model = api_key, model or self.DEFAULT_MODEL
        self._http = client or httpx.Client(timeout=30.0)

    def explain(self, flags: list[dict], labels: dict) -> dict:
        body = {
            "model": self._model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_prompt(flags, labels)},
            ],
        }
        try:
            resp = self._http.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self._key}"},
                json=body,
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"OpenAI request failed: {exc}") from exc
        return _extract_json(text)


def make_llm(provider: str, model: str | None, gemini_key: str | None, openai_key: str | None):
    """Return a configured client, or ``None`` when no LLM is set up."""
    if provider == "gemini" and gemini_key:
        return GeminiClient(gemini_key, model)
    if provider == "openai" and openai_key:
        return OpenAIClient(openai_key, model)
    return None
