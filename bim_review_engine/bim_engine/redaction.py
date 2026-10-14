"""Presence-only credential checks and secret redaction.

Phase 4B.1 hardening (security correction). The engine never needs to print,
log, store or transport a credential value or any part of it. This module
provides:

* :func:`key_present` – a *presence-only* check. It answers "is a non-empty
  value configured for this environment variable?" and never returns, formats or
  exposes the value (not even a prefix or length).
* :func:`secret_values` – collects the values of known secret environment
  variables **in memory only**, so they can be scrubbed from text that might
  otherwise leak them (e.g. a provider echoing a request back in an error body).
* :func:`redact_text` / :func:`redact_mapping` – replace any known secret value
  (and common bearer-token shapes) with ``[REDACTED]`` before text is written to
  a log, a diagnostic, a report or the database.

Nothing here reads a credential out of a file or a caller argument; only named
environment variables are inspected, and only their presence is ever reported.
"""

from __future__ import annotations

import os
import re

REDACTED = "[REDACTED]"

# Environment variables that are treated as secret-bearing. Only *values* of
# these variables are ever scrubbed; their names are safe to print.
SECRET_ENV_NAMES = (
    "DEEPSEEK_API_KEY",
    "BIM_VISUAL_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
)

# Names that look secret-ish. Used to strip accidental secret keys from a config
# snapshot or a params dict before it is persisted.
SECRET_NAME_TOKENS = (
    "api_key", "apikey", "api-key", "secret", "password", "passwd",
    "authorization", "auth_token", "access_token", "bearer",
)

# A generic bearer/API-token shape that must never survive into a log even when
# the exact value is unknown (e.g. a header echoed by a misbehaving provider).
_TOKEN_SHAPE = re.compile(
    r"\b(?:sk|pk|rk)-[A-Za-z0-9_\-]{8,}\b"
    r"|\b(?:Bearer)\s+[A-Za-z0-9\._\-]{8,}\b",
    re.IGNORECASE,
)

# Authentication header / assignment shapes that must be scrubbed from free text
# even when the credential value and its env-var name are unknown: a provider that
# echoes back the request headers (e.g. ``Authorization: ApiKey …``,
# ``x-api-key: …``, ``api_key=…``) must not leak them into a log or diagnostic.
_HEADER_SHAPE = re.compile(
    r"(?i)\b(?:authorization|x-api-key|api[_-]?key|apikey)\b\s*[:=]\s*"
    r"(?:[A-Za-z]+\s+)?[^\s,;\"']{4,}"
    r"|\b(?:bearer|apikey|token|api[_-]?key)\s+[^\s,;\"']{6,}",
)


def is_secret_name(name: str | None) -> bool:
    if not name:
        return False
    low = name.lower()
    return any(tok in low for tok in SECRET_NAME_TOKENS)


def key_present(env_name: str, environ: dict | None = None) -> bool:
    """Presence-only credential check.

    Returns True when the named environment variable holds a non-empty value.
    The value is never returned, formatted, measured (no length is exposed) or
    logged; only its truthiness is observed.
    """
    env = environ if environ is not None else os.environ
    value = env.get(env_name)
    return bool(value and value.strip())


def secret_values(environ: dict | None = None, extra_names: tuple[str, ...] = ()) -> list[str]:
    """Return the *values* of known secret environment variables.

    The result is only ever used to scrub occurrences out of text. Callers must
    not print, persist or transmit the returned list, and short/empty values are
    ignored so a placeholder cannot redact the whole page.
    """
    env = environ if environ is not None else os.environ
    names = list(SECRET_ENV_NAMES) + [n for n in extra_names if n]
    values: list[str] = []
    for name in names:
        value = env.get(name)
        if value and len(value.strip()) >= 6:
            values.append(value.strip())
    return values


def redact_text(text: str | None, secrets: list[str] | None = None,
                environ: dict | None = None) -> str | None:
    """Replace secret values and token-shaped strings in ``text``.

    Returns ``None`` unchanged. When ``secrets`` is not supplied the known secret
    environment variables are used. Never raises.
    """
    if text is None:
        return None
    if not isinstance(text, str):
        text = str(text)
    if secrets is None:
        secrets = secret_values(environ)
    out = text
    for value in secrets:
        if value:
            out = out.replace(value, REDACTED)
    out = _TOKEN_SHAPE.sub(REDACTED, out)
    out = _HEADER_SHAPE.sub(REDACTED, out)
    return out


def redact_mapping(mapping: dict | None) -> dict:
    """Return a shallow copy with secret-named keys removed or redacted."""
    if not mapping:
        return {}
    out: dict = {}
    for key, value in mapping.items():
        if is_secret_name(str(key)):
            out[key] = REDACTED if value else value
        elif isinstance(value, str):
            out[key] = redact_text(value)
        else:
            out[key] = value
    return out


__all__ = [
    "REDACTED",
    "SECRET_ENV_NAMES",
    "is_secret_name",
    "key_present",
    "secret_values",
    "redact_text",
    "redact_mapping",
]
