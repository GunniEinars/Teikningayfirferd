"""Language-independent message catalogue (EV-15B-0).

A *message* is ``Msg(key, params)``: a catalogue key plus values. It renders to
Icelandic (the authority, byte-identical to the former f-strings) or English.
Only the message, never a translated string, is persisted (see ``store``), so a
wording correction in the catalogue reaches already analysed projects.

Rules for params
----------------
* a ``str``/``int``/``float``/``bool``/``None`` is pass-through (identifiers,
  file names, numbers, drawing text); it must be language neutral;
* any word that differs between languages must be a ``Msg`` (use ``term``
  from ``glossary`` or ``define``);
* use ``join`` to concatenate parts; literal ``str`` parts of a ``join`` must
  carry no letters (separators, punctuation, line breaks);
* ``known(text)`` embeds the message that rendered exactly ``text`` earlier in
  this process, or a flagged *untranslated* literal when none exists.
"""
from __future__ import annotations

import hashlib
import json
import string
import threading
from typing import Any, Iterable, Mapping

LOCALES = ("is", "en")
DEFAULT_LOCALE = "is"
CATALOG_VERSION = "1.0.0"

_SEQ = "_seq"
_UNTRANSLATED = "_untranslated"
_PAIR = "_pair"

_REGISTRY: dict[str, "_Template"] = {}
_LOCK = threading.Lock()
_PENDING: dict[str, str] = {}      # sha256(IS text) -> msg json
_KNOWN: dict[str, "Msg"] = {}      # IS text -> Msg (process local)
_KNOWN_LIMIT = 200_000
_FORMATTER = string.Formatter()
_SCALARS = (str, int, float, bool, type(None))


class MessageError(Exception):
    """Catalogue misuse or an unrenderable stored message."""


def _placeholders(template: str) -> frozenset[str]:
    names: set[str] = set()
    for _lit, field, _spec, _conv in _FORMATTER.parse(template):
        if field is None:
            continue
        if field == "" or field.isdigit():
            raise MessageError(f"positional placeholder in template: {template[:40]!r}")
        names.add(field.split(".")[0].split("[")[0])
    return frozenset(names)


class _Template:
    __slots__ = ("key", "is_", "en", "names")

    def __init__(self, key: str, is_: str, en: str) -> None:
        names_is, names_en = _placeholders(is_), _placeholders(en)
        if names_is != names_en:
            raise MessageError(
                f"{key}: placeholder sets differ (is={sorted(names_is)} en={sorted(names_en)})"
            )
        if not en.strip():
            raise MessageError(f"{key}: empty English template")
        self.key, self.is_, self.en, self.names = key, is_, en, names_is


class Msg:
    """One message instance: catalogue key plus params. Immutable by convention."""

    __slots__ = ("key", "params")

    def __init__(self, key: str, params: Mapping[str, Any] | None = None) -> None:
        self.key = key
        self.params = dict(params or {})

    # -- rendering -------------------------------------------------------
    def render(self, locale: str = DEFAULT_LOCALE) -> str:
        """Pure rendering; raises ``MessageError`` for an unknown key."""
        if locale not in LOCALES:
            raise MessageError(f"unsupported locale {locale!r}")
        if self.key == _SEQ:
            sep = str(self.params.get("sep", ""))
            return sep.join(_render_part(p, locale) for p in self.params["parts"])
        if self.key == _UNTRANSLATED:
            return str(self.params["text"])
        if self.key == _PAIR:
            return str(self.params["is" if locale == "is" else "en"])
        template = _REGISTRY.get(self.key)
        if template is None:
            raise MessageError(f"unknown message key {self.key!r}")
        missing = [n for n in template.names if n not in self.params]
        if missing:
            raise MessageError(f"{self.key}: missing params {missing}")
        values = {
            name: (
                self.params[name].render(locale)
                if isinstance(self.params[name], Msg)
                else self.params[name]
            )
            for name in template.names
        }
        return _FORMATTER.vformat(template.is_ if locale == "is" else template.en, (), values)

    def icelandic(self) -> str:
        """Render Icelandic and remember the message for persistence/lookup."""
        text = self.render("is")
        remember(text, self)
        return text

    def untranslated_texts(self) -> list[str]:
        """Icelandic literals embedded as *untranslated* (a gap in the catalogue)."""
        out: list[str] = []
        _collect_untranslated(self, out)
        return out

    def to_json(self) -> dict:
        return {"k": self.key, "p": {k: _param_json(v) for k, v in self.params.items()}}

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Msg({self.key!r}, {self.params!r})"


def _render_part(part: Any, locale: str) -> str:
    if isinstance(part, Msg):
        return part.render(locale)
    return "" if part is None else str(part)


def _param_json(value: Any) -> Any:
    if isinstance(value, Msg):
        return value.to_json()
    if isinstance(value, (list, tuple)):
        return [_param_json(v) for v in value]
    return value


def _param_from_json(value: Any) -> Any:
    if isinstance(value, Mapping) and "k" in value and "p" in value:
        return from_json(value)
    if isinstance(value, list):
        return [_param_from_json(v) for v in value]
    return value


def from_json(data: Mapping[str, Any]) -> Msg:
    if not isinstance(data, Mapping) or "k" not in data:
        raise MessageError("not a message document")
    params = {k: _param_from_json(v) for k, v in dict(data.get("p") or {}).items()}
    return Msg(str(data["k"]), params)


def _collect_untranslated(value: Any, out: list[str]) -> None:
    if isinstance(value, Msg):
        if value.key == _UNTRANSLATED:
            out.append(str(value.params.get("text", "")))
        for v in value.params.values():
            _collect_untranslated(v, out)
    elif isinstance(value, (list, tuple)):
        for v in value:
            _collect_untranslated(v, out)


# -- definition and construction ------------------------------------------
class MsgFactory:
    """Callable returned by :func:`define`; ``factory(**params)`` builds a ``Msg``."""

    __slots__ = ("key", "_names")

    def __init__(self, key: str, names: frozenset[str]) -> None:
        self.key, self._names = key, names

    def __call__(self, **params: Any) -> Msg:
        unknown = set(params) - self._names
        missing = self._names - set(params)
        if unknown or missing:
            raise MessageError(
                f"{self.key}: params mismatch (unknown={sorted(unknown)} missing={sorted(missing)})"
            )
        for name, value in params.items():
            if not isinstance(value, _SCALARS + (Msg,)):
                raise MessageError(f"{self.key}.{name}: unsupported param type {type(value).__name__}")
        return Msg(self.key, params)


def define(key: str, *, is_: str, en: str) -> MsgFactory:
    """Register a template pair once (module import time)."""
    template = _Template(key, is_, en)
    with _LOCK:
        existing = _REGISTRY.get(key)
        if existing is not None:
            if (existing.is_, existing.en) != (is_, en):
                raise MessageError(f"{key}: redefined with different text")
        else:
            _REGISTRY[key] = template
    return MsgFactory(key, template.names)


def join(*parts: "Msg | str", sep: str = "") -> Msg:
    """Concatenate parts. Literal ``str`` parts must be letter-free."""
    checked: list[Any] = []
    for part in parts:
        if isinstance(part, str):
            if any(ch.isalpha() for ch in part):
                raise MessageError(f"join literal carries letters: {part[:30]!r}")
        elif not isinstance(part, Msg):
            raise MessageError(f"join part must be Msg or str, got {type(part).__name__}")
        checked.append(part)
    if any(ch.isalpha() for ch in sep):
        raise MessageError("join separator carries letters")
    return Msg(_SEQ, {"parts": checked, "sep": sep})


def untranslated(text: str) -> Msg:
    """A literal Icelandic text with no English counterpart (a flagged gap)."""
    return Msg(_UNTRANSLATED, {"text": text})


def locale_pair(is_text: str, en_text: str) -> Msg:
    """A contract-supplied ``*_is``/``*_en`` pair: each side renders as given.

    Used for text that a producer stores in both languages (for example the local-VLM
    note) but whose message is no longer available in this process.
    """
    return Msg(_PAIR, {"is": is_text, "en": en_text})


def known(text: str) -> Msg:
    """The message that produced ``text`` in this process, else an untranslated literal."""
    if not text:
        return Msg(_SEQ, {"parts": [], "sep": ""})
    with _LOCK:
        found = _KNOWN.get(text)
    return found if found is not None else untranslated(text)


def normalize_locale(value: object) -> str:
    """``"is"`` or ``"en"``; anything else (missing, stale, tampered) is Icelandic."""
    text = str(value or "").strip().lower()
    return text if text in LOCALES else DEFAULT_LOCALE


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def remember(text: str, msg: Msg) -> None:
    """Record ``text -> msg`` for lookup and for the next persistence flush."""
    if not text:
        return
    with _LOCK:
        if len(_KNOWN) >= _KNOWN_LIMIT:
            _KNOWN.clear()
        _KNOWN[text] = msg
        sha = text_sha256(text)
        if sha not in _PENDING:
            _PENDING[sha] = json.dumps(msg.to_json(), ensure_ascii=False, sort_keys=True)


def take_pending() -> list[tuple[str, str]]:
    """Drain pending ``(sha256, msg_json)`` rows (used by the store flush)."""
    with _LOCK:
        rows = list(_PENDING.items())
        _PENDING.clear()
    return rows


def requeue_pending(rows: Iterable[tuple[str, str]]) -> None:
    with _LOCK:
        for sha, doc in rows:
            _PENDING.setdefault(sha, doc)


def registry_keys() -> list[str]:
    with _LOCK:
        return sorted(_REGISTRY)


def template_pair(key: str) -> tuple[str, str] | None:
    with _LOCK:
        t = _REGISTRY.get(key)
    return (t.is_, t.en) if t else None
