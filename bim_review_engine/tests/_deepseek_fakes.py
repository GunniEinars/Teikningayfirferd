"""Shared offline DeepSeek wire fakes used by the engine test suite.

These fake the *actual* provider response contract (model id, choices,
``finish_reason`` and ``usage``) so tests never touch the network and always
exercise the same envelope shape. Keep this module in sync with
``bim_engine.deepseek`` when the provider contract changes.
"""

from __future__ import annotations

import json

from bim_engine.deepseek import DEEPSEEK_MODEL_ID

# A minimal, valid discovery response used across controller-level tests.
DISCOVERY_JSON = json.dumps({
    "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
    "observations": [],
    "potential_inconsistencies": [],
    "markers": [],
    "regions_requiring_deeper_inspection": [],
})

DEFAULT_USAGE = {
    "prompt_tokens": 800,
    "completion_tokens": 200,
    "total_tokens": 1000,
    "prompt_cache_hit_tokens": 0,
    "prompt_cache_miss_tokens": 800,
}


class FakeResponse:
    """Minimal file-like object returned by ``urllib.request.urlopen``."""

    def __init__(self, body: bytes, status: int = 200):
        self._body = body
        self._status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._body

    def getcode(self):
        return self._status


def ok_body(content: str, usage: dict | None = None, finish: str = "stop") -> bytes:
    """Serialize a successful (HTTP 200) DeepSeek chat-completions envelope."""
    payload = {
        "model": DEEPSEEK_MODEL_ID,
        "choices": [{"message": {"content": content}, "finish_reason": finish}],
    }
    if usage is not None:
        payload["usage"] = usage
    return json.dumps(payload).encode()
