"""Folders and settings, in one place. SMM_ROOT moves every folder (tests use it)."""

from __future__ import annotations

import os
from pathlib import Path

# Which model does which job. Every reading of a filing uses a different model.
MODELS = {"read": "sonnet", "check": "haiku", "settle": "opus"}


def root() -> Path:
    return Path(os.environ.get("SMM_ROOT") or Path(__file__).resolve().parents[2])


def records_file() -> Path:
    """The forecast record. `records/` is a checkout of the `records` branch."""
    return root() / "records" / "ledger.jsonl"


def traces_file() -> Path:
    return root() / "state" / "traces.jsonl"


def setting(name: str, default: str = "") -> str:
    """An environment variable, else a line in this project's .env, else the default."""
    if os.environ.get(name):
        return os.environ[name]
    env = root() / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() == name and value.strip():
                return value.strip().strip("\"'")
    return default
