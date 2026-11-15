"""Reusable Icelandic-parity harness for message conversions (EV-15B).

Workflow (see docs/EV-15B_CONVERSION_GUIDE.md):

1. BEFORE editing a producer, write ``tests/_<slice>_cases.py`` exposing deterministic
   inputs and ``run_case(name) -> dict[str, str]`` that calls the real producer and
   returns the Icelandic texts it produces. Capture the golden with ``capture``.
2. Convert the producer to catalogue messages.
3. The test calls ``assert_matches_golden``: every Icelandic string must be byte-identical.
4. ``english_checks`` asserts every produced text has a stored message, renders English,
   and shows no Icelandic-only letter outside declared data text.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable, Iterable, Mapping

from bim_engine import messages as m

GOLDEN_DIR = Path(__file__).parent / "golden"
ICELANDIC_ONLY = re.compile("[þðÞÐæÆöÖáéíóúýÁÉÍÓÚÝ]")


def capture(golden_name: str, names: Iterable[str], run_case: Callable[[str], Mapping[str, str]]) -> None:
    """Write the golden file from the CURRENT implementation (run once, before converting)."""
    data = {}
    for name in names:
        try:
            data[name] = dict(run_case(name))
        except Exception as exc:  # a failing case is part of the contract too
            data[name] = {"error": f"{type(exc).__name__}: {exc}"}
    GOLDEN_DIR.mkdir(exist_ok=True)
    (GOLDEN_DIR / golden_name).write_text(
        json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8"
    )


def load_golden(golden_name: str) -> dict:
    return json.loads((GOLDEN_DIR / golden_name).read_text(encoding="utf-8"))


def assert_matches_golden(golden_name: str, name: str, produced: Mapping[str, str]) -> None:
    expected = load_golden(golden_name)[name]
    assert dict(produced) == expected, f"Icelandic text changed for case {name!r}"


def english_checks(
    texts: Iterable[str],
    *,
    data_text: Iterable[str] = (),
    base_texts: Iterable[str] = (),
) -> None:
    """Every produced Icelandic text has a stored message whose English is clean.

    ``data_text``: drawing text legitimately carried through (view headings, file names).
    ``base_texts``: Icelandic inputs of unconverted producers (declared gaps).
    """
    pending = dict(m.core.take_pending())
    skip = set(base_texts)
    for text in set(texts):
        if not text or text in skip:
            continue
        doc = pending.get(m.text_sha256(text))
        assert doc is not None, f"no stored message for: {text[:70]!r}"
        msg = m.from_json(json.loads(doc))
        assert msg.render("is") == text
        english = msg.render("en")
        assert english.strip() and english != text, f"English missing/identical: {text[:70]!r}"
        stripped = english
        for gap in list(msg.untranslated_texts()) + list(data_text):
            stripped = stripped.replace(gap, "")
        assert not ICELANDIC_ONLY.search(stripped), f"Icelandic left in English: {english[:160]!r}"
