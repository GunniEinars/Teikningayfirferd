"""Structural printed-note specialization for local cast-element sizes.

The common annotation/view/unit layer must not assume that every dimensioned
rectangle is a structural column or wall. This module owns the (currently only)
structural note semantics: "Steypt súla 1000x1000mm" and the equivalent wall
column wording. The common layer treats the parsed result as an optional
type-level property candidate and preserves the discipline and specialization in
evidence.

Future architectural, mechanical, plumbing or electrical notes belong in their
own specialization modules and must not be added here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

DISCIPLINE = "structural"
SPECIALIZATION = "cast_element_size_note"

_SIZE_NOTE_RE = re.compile(
    r"steypt\s+(?:vegg)?s[uúý]la[^\d]{0,50}?(\d{3,4})\s*[xX\u00d7]\s*(\d{3,4})\s*mm",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class StructuralSizeNote:
    width_mm: int
    height_mm: int
    element_type: str
    discipline: str = DISCIPLINE
    specialization: str = SPECIALIZATION


def parse_size_note(text: str) -> StructuralSizeNote | None:
    """Parse only the explicit structural cast-element size-note form.

    A bare ``1000x300mm`` is not enough: the note must say ``steypt`` (cast) so
    a generic equipment/component size is not silently promoted to a structural
    member. The printed unit is explicit in the note.
    """
    normalized = " ".join((text or "").split())
    lowered = normalized.casefold()
    if "mm" not in lowered or "steypt" not in lowered:
        return None
    match = _SIZE_NOTE_RE.search(normalized)
    if not match:
        return None
    element_type = "wall_column" if "vegg" in lowered else "column"
    return StructuralSizeNote(
        width_mm=int(match.group(1)),
        height_mm=int(match.group(2)),
        element_type=element_type,
    )
