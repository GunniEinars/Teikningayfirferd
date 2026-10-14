"""Stable, content-derived identities.

A page's identity is derived from the SHA-256 of its source file plus its
zero-based page index. Because the source hash is a content hash, the same page
content produces the same ``page_uid`` in every run, which is what allows safe
reuse of extraction results without conflating analysis runs.
"""

from __future__ import annotations

import hashlib


def page_uid(sha256: str, page_index: int) -> str:
    payload = f"{sha256}:{page_index}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def manifest_fingerprint(entries: dict[str, str | None]) -> str:
    """Deterministic fingerprint of a (rel_path -> sha256) manifest."""
    h = hashlib.sha256()
    for rel_path in sorted(entries):
        h.update(rel_path.encode("utf-8"))
        h.update(b"\x00")
        h.update((entries[rel_path] or "").encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()
