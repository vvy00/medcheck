"""Entrypoint for Vercel: it looks for a top-level ``app`` in index.py.

Locally you still run ``uvicorn app.main:app --reload``.
"""
from app.main import app  # noqa: F401
