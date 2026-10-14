"""Minimal, safe ``.env`` loader for local credentials.

Design rules (deliberately conservative):

* Only variables whose name is on an explicit allowlist are ever set. A stray
  ``.env`` cannot inject arbitrary environment variables into the process.
* An existing process-environment value always wins; the loader never
  overrides a variable that is already set (unless ``override=True``).
* Values are never printed, logged, persisted or returned. Only the *names* of
  the variables that were set are returned so a caller can report "loaded N
  variable names" without leaking a secret.
* The file is looked up only in well-known locations (the engine directory and
  the current working directory), never searched recursively.
"""

from __future__ import annotations

import os
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parent.parent

# A configured API key is the only credential the engine understands.
ALLOWED_EXACT = {"DEEPSEEK_API_KEY"}
ALLOWED_PREFIXES = ("BIM_",)


def is_allowed(name: str) -> bool:
    return name in ALLOWED_EXACT or name.startswith(ALLOWED_PREFIXES)


def _parse(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        name, _, value = line.partition("=")
        name = name.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if not name or not is_allowed(name):
            continue
        values[name] = value
    return values


def load_env_file(path: str | Path, *, override: bool = False) -> list[str]:
    """Load an explicit ``.env`` file; return the names of variables that were set."""
    p = Path(path)
    if not p.is_file():
        return []
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return []
    set_names: list[str] = []
    for name, value in _parse(text).items():
        if name in os.environ and not override:
            continue
        os.environ[name] = value
        set_names.append(name)
    return set_names


def load_default_env(*, override: bool = False) -> list[str]:
    """Load ``.env`` from the engine directory, then the current directory.

    Returns the names of variables set (never values).
    """
    set_names: list[str] = []
    seen: set[str] = set()
    for candidate in (ENGINE_DIR / ".env", Path.cwd() / ".env"):
        if candidate in seen:
            continue
        seen.add(candidate)
        for name in load_env_file(candidate, override=override):
            if name not in set_names:
                set_names.append(name)
    return set_names


__all__ = [
    "ENGINE_DIR",
    "ALLOWED_EXACT",
    "ALLOWED_PREFIXES",
    "is_allowed",
    "load_env_file",
    "load_default_env",
]
