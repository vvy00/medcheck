"""Runtime configuration, read from environment variables.

Nothing here does I/O beyond reading ``os.environ``; ``load_settings`` is
called once at startup in ``main.py`` and tests build ``Settings`` directly.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_path: str = "./medcheck.sqlite3"
    cache_ttl_seconds: int = 7 * 24 * 3600
    cors_origins: tuple[str, ...] = ("http://localhost:3000",)
    openfda_api_key: str | None = None
    llm_provider: str = "none"  # none | gemini | openai
    llm_model: str | None = None
    gemini_api_key: str | None = None
    openai_api_key: str | None = None


def load_settings() -> Settings:
    """Build ``Settings`` from the process environment."""
    env = os.environ.get
    return Settings(
        database_path=env("DATABASE_PATH", "./medcheck.sqlite3"),
        cache_ttl_seconds=int(env("CACHE_TTL_SECONDS", str(7 * 24 * 3600))),
        cors_origins=tuple(
            o.strip() for o in env("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()
        ),
        openfda_api_key=env("OPENFDA_API_KEY") or None,
        llm_provider=(env("LLM_PROVIDER", "none") or "none").lower(),
        llm_model=env("LLM_MODEL") or None,
        gemini_api_key=env("GEMINI_API_KEY") or None,
        openai_api_key=env("OPENAI_API_KEY") or None,
    )
