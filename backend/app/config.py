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
    history_enabled: bool = True
    cors_origins: tuple[str, ...] = ("http://localhost:3000",)
    openfda_api_key: str | None = None
    llm_provider: str = "none"  # none | gemini | openai
    llm_model: str | None = None
    gemini_api_key: str | None = None
    openai_api_key: str | None = None


def load_dotenv(path: str | None = None) -> None:
    """Read KEY=VALUE lines from backend/.env into the environment (real env vars win).

    Lets you save the Gemini key once instead of pasting it every time. The file is
    ignored by git, so the key never reaches GitHub.
    """
    from pathlib import Path

    file = Path(path) if path else Path(__file__).resolve().parent.parent / ".env"
    try:
        lines = file.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip().strip('"').strip("'")
        if key.strip() and value:
            os.environ.setdefault(key.strip(), value)


def load_settings() -> Settings:
    """Build ``Settings`` from the process environment."""
    env = os.environ.get
    # On Vercel the disk is read-only except /tmp, and instances do not share files, so history
    # (which would also be visible to every visitor on a public site) is off unless switched on.
    on_vercel = bool(env("VERCEL"))
    return Settings(
        database_path=env("DATABASE_PATH", "/tmp/medcheck.sqlite3" if on_vercel else "./medcheck.sqlite3"),
        history_enabled=env("HISTORY_ENABLED", "false" if on_vercel else "true").strip().lower() in ("1", "true", "yes"),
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
