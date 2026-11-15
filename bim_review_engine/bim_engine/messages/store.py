"""Persistence of message documents, keyed by the exact Icelandic text (EV-15B-0).

``message_index(text_sha256, msg_json)`` maps the SHA-256 of an Icelandic text
to the message that rendered it. Keying by the text itself means an English
rendering can never be attached to different Icelandic text, whatever merged,
replaced or re-produced the stored finding. Rows are append-only; a text that
already has a row keeps it. Findings analysed before this table existed simply
have no row and render Icelandic.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any, Iterable, Mapping

from . import core
from .core import CATALOG_VERSION, Msg, MessageError

_CHUNK = 400


_UPSERT = (
    "INSERT INTO message_index(text_sha256, msg_json, catalog_version, created_at) "
    "VALUES (?, ?, ?, strftime('%Y-%m-%dT%H:%M:%fZ','now')) "
    "ON CONFLICT(text_sha256) DO UPDATE SET msg_json = excluded.msg_json, "
    "catalog_version = excluded.catalog_version "
    # A row is append-only EXCEPT that a gap-free message replaces one that still embeds an
    # untranslated Icelandic fragment (the producer of that fragment has since been converted).
    "WHERE message_index.msg_json LIKE '%\"_untranslated\"%' "
    "AND excluded.msg_json NOT LIKE '%\"_untranslated\"%'"
)


def flush_pending(cursor: Any, owner: Any = None) -> int:
    """Write every pending message through ``cursor`` (inside the caller's transaction).

    ``owner`` (the ``Database``) remembers the drained rows until the transaction commits; if it
    rolls back, ``Database.transaction`` puts them back in the buffer so nothing is lost.
    """
    rows = core.take_pending()
    if not rows:
        return 0
    try:
        cursor.executemany(_UPSERT, [(sha, doc, CATALOG_VERSION) for sha, doc in rows])
    except sqlite3.OperationalError:
        # Table missing (a database that is not at the current schema): nothing is lost,
        # the texts simply stay Icelandic-only. Keep them for a later flush.
        core.requeue_pending(rows)
        return 0
    if owner is not None:
        owner._message_rows_in_flight = list(rows)
    return len(rows)


def lookup(conn: Any, texts: Iterable[str]) -> dict[str, Msg]:
    """``{icelandic_text: Msg}`` for the texts that have a stored message."""
    wanted = {t for t in texts if t}
    if not wanted:
        return {}
    by_sha = {core.text_sha256(t): t for t in wanted}
    shas = list(by_sha)
    out: dict[str, Msg] = {}
    try:
        for i in range(0, len(shas), _CHUNK):
            chunk = shas[i:i + _CHUNK]
            marks = ",".join("?" * len(chunk))
            for row in conn.execute(
                f"SELECT text_sha256, msg_json FROM message_index WHERE text_sha256 IN ({marks})",
                chunk,
            ):
                try:
                    out[by_sha[row[0]]] = core.from_json(json.loads(row[1]))
                except (ValueError, MessageError):
                    continue
    except sqlite3.OperationalError:
        return {}
    return out


class EnglishResolver:
    """Resolve Icelandic stored texts to English renderings for one contract build."""

    def __init__(self, conn: Any) -> None:
        self._conn = conn
        self._cache: dict[str, str | None] = {}
        self.requested = 0
        self.translated = 0
        self.untranslated_fragments = 0

    def prefetch(self, texts: Iterable[str]) -> None:
        need = [t for t in texts if t and t not in self._cache]
        for text, msg in lookup(self._conn, need).items():
            self._cache[text] = self._render(msg, text)
        for text in need:
            self._cache.setdefault(text, None)

    @staticmethod
    def _render(msg: Msg, text: str) -> str | None:
        """English rendering, only when the message still renders EXACTLY the stored Icelandic
        text (a catalogue edit under the same key must never attach English to other text)."""
        try:
            if msg.render("is") != text:
                return None
            return msg.render("en")
        except MessageError:
            return None

    def english(self, text: str | None) -> str | None:
        """English rendering of ``text`` or ``None`` when no message is stored/renderable."""
        if not text:
            return None
        self.requested += 1
        if text not in self._cache:
            self.prefetch([text])
        value = self._cache.get(text)
        if value is not None:
            self.translated += 1
        return value

    def fields(self, record: Mapping[str, Any], names: Iterable[str]) -> dict[str, str | None]:
        return {f"{name}_en": self.english(record.get(f"{name}_is")) for name in names}

    def coverage(self) -> dict[str, int]:
        return {"texts": self.requested, "english": self.translated}
