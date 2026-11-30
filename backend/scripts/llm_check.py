"""Check the LLM connection on its own (needs internet and your settings).

    python -m scripts.llm_check

Reads LLM_PROVIDER, LLM_MODEL and GEMINI_API_KEY / OPENAI_API_KEY from the
environment (the same settings the backend uses), sends one small request, and
says exactly what happened. Your key is never printed.
"""
from __future__ import annotations

import os
import sys

from app.clients.llm import LLMError, make_llm

SAMPLE_FLAGS = [
    {
        "code": "PAIR_INTERACTION",
        "severity": "high",
        "title": "Opioid with a benzodiazepine",
        "detail": "oxycodone + alprazolam: Combining these can cause extreme drowsiness and slowed breathing.",
    }
]


def main() -> int:
    provider = (os.environ.get("LLM_PROVIDER") or "none").lower()
    model = os.environ.get("LLM_MODEL") or None
    gem, oai = os.environ.get("GEMINI_API_KEY"), os.environ.get("OPENAI_API_KEY")

    print("Settings seen by this window:")
    print(f"  LLM_PROVIDER   = {provider}")
    print(f"  LLM_MODEL      = {model or '(not set, will use the default)'}")
    print(f"  GEMINI_API_KEY = {'set, ' + str(len(gem)) + ' characters' if gem else 'NOT SET'}")
    print(f"  OPENAI_API_KEY = {'set, ' + str(len(oai)) + ' characters' if oai else 'not set'}")

    llm = make_llm(provider, model, gem, oai)
    if llm is None:
        print("\nPROBLEM: no LLM would be created. Set LLM_PROVIDER to gemini (or openai) AND the matching key,")
        print("in this same PowerShell window, then run this again.")
        return 1

    print("\nSending one small test request...")
    try:
        out = llm.explain(SAMPLE_FLAGS, {})
    except LLMError as exc:
        print(f"\nFAILED: {exc}")
        print("\nIf this mentions HTTP 404 or the model name, try another model from your list (for example gemini-3.8-flash).")
        print("If it mentions HTTP 400/401/403, the key may be invalid, deleted, or not allowed to use this model.")
        print("If it mentions 429, you hit a rate or quota limit; wait a minute and retry.")
        return 1
    except Exception as exc:  # unexpected: show the type only, never a message that could hold a secret
        print(f"\nFAILED with an unexpected error: {type(exc).__name__}")
        return 1

    print("\nSUCCESS. The model answered:")
    print(f"  summary: {out.get('summary')}")
    for item in out.get("per_flag", []):
        print(f"  flag {item.get('index')}: {item.get('explanation')}")
    print("\nThe LLM connection works. Start the backend in this same window and re-run your check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
