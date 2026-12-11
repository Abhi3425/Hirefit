"""Vercel entry point: Vercel looks for a top-level Flask `app` in this file.

Render and local runs use backend.app directly (gunicorn backend.app:app / python run.py).
"""
from backend.app import app  # noqa: F401
