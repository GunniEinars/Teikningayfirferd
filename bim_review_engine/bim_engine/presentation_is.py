"""Central Icelandic presentation contract for the PDF engine.

The persisted engine identifiers, reason strings and evidence text are never
changed. This module only resolves a user-facing Icelandic label from the same
JSON contract consumed by the desktop UI (``desktop/src/presentation_is.json``).
The file is packaged next to this module for the frozen engine.
"""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from typing import Any


_ICELANDIC = re.compile(r"[ðþæöáéíóúý]", re.IGNORECASE)


def _candidate_paths() -> list[str]:
    here = os.path.dirname(os.path.abspath(__file__))
    paths = [os.path.join(here, "presentation_is.json")]
    meipass = getattr(__import__("sys"), "_MEIPASS", None)
    if meipass:
        paths.append(os.path.join(meipass, "bim_engine", "presentation_is.json"))
    paths.append(
        os.path.abspath(
            os.path.join(here, "..", "..", "desktop", "src", "presentation_is.json")
        )
    )
    return paths


@lru_cache(maxsize=1)
def _data() -> dict[str, Any]:
    for path in _candidate_paths():
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
    raise RuntimeError(
        "The Icelandic presentation contract is missing from the application package."
    )


def _fill(template: str, values: tuple[str, ...]) -> str:
    text = template
    for index, value in enumerate(values):
        text = text.replace("{%d}" % index, value)
    if values:
        text = text.replace("{scale}", values[0]).replace("{declarations}", values[0])
    return text


def _apply_rules(text: str, rules: list[dict[str, str]]) -> str | None:
    for rule in rules:
        try:
            match = re.match(rule["pattern"], text)
        except re.error:
            continue
        if match:
            return _fill(rule["text"], match.groups())
    return None


def _has_icelandic(text: str) -> bool:
    return bool(_ICELANDIC.search(text))


_ENGLISH_PROSE = re.compile(
    r"\b(the|and|or|not|this|that|with|from|is|are|was|were|has|have|to|in|on|by|as|at|it|its|for|source|target|"
    r"measured|measurement|values?|comparison|property|properties|element|direction|equal|different|datum|unit|"
    r"evidence|model|supported|unsupported|conflict|incomplete|unresolved|failed|missing|refused|unknown)\b",
    re.IGNORECASE,
)


def is_likely_english(text: str) -> bool:
    """Detect English engine prose even when it contains an Icelandic token."""
    return bool(_ENGLISH_PROSE.search((text or "").strip()))


def human_review_heading() -> str:
    return _data()["human_review"]["heading"]


def human_review_statement() -> str:
    return _data()["human_review"]["statement"]


_STATE_ALIASES = {
    "source_conflict": "conflicting_source_observations",
    "evaluation_error": "incomplete_or_failed",
}


def _canonical_state(state: str | None) -> str | None:
    if not state:
        return state
    return _STATE_ALIASES.get(state, state)


def comparison_state_label(state: str | None, *, short: bool = False) -> str:
    data = _data()
    map_name = "comparison_state_short" if short else "comparison_states"
    labels = data[map_name]
    state = _canonical_state(state)
    if not state:
        return labels["unknown"]
    return labels.get(state, "Óskilgreint: %s" % state)


def comparison_group_key(state: str | None) -> str:
    state = _canonical_state(state)
    if not state:
        return "unknown"
    return _data()["comparison_groups"].get(state, "unknown")


def comparison_group_label(group: str) -> str:
    labels = _data()["comparison_group_labels"]
    return labels.get(group, labels["unknown"])


def comparison_group_note(group: str) -> str:
    data = _data()
    notes = data["comparison_group_notes"]
    return notes.get(group, notes["unknown"])


def comparison_note(state: str | None, *, measurement: bool = True) -> str:
    data = _data()
    if state == "model_claim_unsupported":
        return data["comparison_notes"]["modelClaim"]
    if state == "model_verdict_conflicts_with_evidence":
        return data["comparison_notes"]["modelConflict"]
    if state in ("conflicting_source_observations", "source_conflict"):
        return data["comparison_notes"]["conflictingSource"]
    if state in ("incomplete_or_failed", "evaluation_error"):
        return data["comparison_notes"]["incompleteFailed"]
    group = comparison_group_key(state)
    if group == "equal":
        key = "equal" if measurement else "equalIdentifier"
    elif group == "different":
        key = "different" if measurement else "differentIdentifier"
    else:
        key = {
            "notComparable": "notComparable",
            "unresolved": "unresolved",
            "incomplete": "incomplete",
        }.get(group, "unknown")
    return data["comparison_notes"][key]


def is_measurement_comparison(
    comparison_type: str | None, property_name: str | None
) -> bool:
    if comparison_type in ("numeric_measurement", "elevation_level"):
        return True
    if comparison_type:
        return False
    if not property_name:
        return True
    return not re.search(r"identifier|target|reference", property_name)


def comparison_authority_label(value: str | None) -> str:
    if not value:
        return "—"
    data = _data()
    return data["comparison_authorities"].get(value, value)


def comparison_outcome_label(value: str | None) -> str:
    if not value:
        return "—"
    data = _data()
    return data["comparison_outcomes"].get(value, value)


def comparison_value_label(value: str | None) -> str:
    if not value or value == "-":
        return "–"
    if value.startswith("project:"):
        return "verkefnisviðmið " + value.split(":", 1)[1]
    data = _data()
    return data["comparison_values"].get(value, value)


def comparison_type_label(value: str | None) -> str:
    if not value:
        return "–"
    data = _data()
    return data["comparison_types"].get(value, value)


def element_type_label(value: str | None) -> str:
    if not value:
        return "–"
    data = _data()
    return data["element_types"].get(value, value)


def direction_label(value: str | None) -> str:
    if not value:
        return ""
    data = _data()
    return data["directions"].get(value, value)


def property_label(value: str | None) -> str:
    if not value:
        return "–"
    data = _data()
    return data["properties"].get(value, value)


def location_label(value: str | None) -> str:
    if not value:
        return "–"
    data = _data()
    return data["locations"].get(value, value)


def reference_status_label(value: str | None) -> str:
    if not value:
        return "—"
    data = _data()
    return data["reference_statuses"].get(value, value)


def _mapped(section: str, value: str | None) -> str:
    if not value:
        return "–"
    data = _data()
    return data[section].get(value, value)


def _mapped_or_unknown(section: str, value: str | None) -> str:
    """Map a controlled vocabulary value; never leak an unmapped raw token."""
    if not value:
        return "–"
    data = _data()
    labels = data[section]
    return labels.get(value, labels["unknown"])


def drawing_set_availability_label(value: str | None) -> str:
    return _mapped_or_unknown("drawing_set_availability", value)


def drawing_set_evidence_label(value: str | None) -> str:
    return _mapped_or_unknown("drawing_set_evidence_states", value)


def drawing_set_review_status_label(value: str | None) -> str:
    return _mapped_or_unknown("drawing_set_review_statuses", value)


def scale_status_label(value: str | None) -> str:
    return _mapped("scale_statuses", value)


def scale_authority_label(value: str | None) -> str:
    return _mapped("scale_authorities", value)


def identity_scope_label(value: str | None) -> str:
    return _mapped("identity_scopes", value)


def orientation_label(value: str | None) -> str:
    return _mapped("orientations", value)


def scope_kind_label(value: str | None) -> str:
    return _mapped("scope_kinds", value)


def association_status_label(value: str | None) -> str:
    return _mapped("association_statuses", value)


def property_status_label(value: str | None) -> str:
    return _mapped("property_statuses", value)


def localize_reason(value: str | None) -> str:
    """Return a user-facing Icelandic explanation, never mutating the source."""
    if not value:
        return "—"
    text = value.strip()
    if not text:
        return "—"
    data = _data()
    exact = data["reasons"].get(text)
    if exact:
        return exact
    patterned = _apply_rules(text, data["reason_patterns"])
    if patterned:
        return patterned
    if is_likely_english(text):
        return data["fallbacks"]["reason"]
    if _has_icelandic(text):
        return text
    return data["fallbacks"]["reason"]


def localize_reason_or_none(value: str | None) -> str | None:
    """Localize only when a faithful mapping exists; otherwise return None."""
    if not value:
        return None
    text = value.strip()
    if not text:
        return None
    data = _data()
    exact = data["reasons"].get(text)
    if exact:
        return exact
    patterned = _apply_rules(text, data["reason_patterns"])
    if patterned:
        return patterned
    if is_likely_english(text):
        return None
    if _has_icelandic(text):
        return text
    return None


def localize_dimension_reason(value: str | None) -> str | None:
    """Compose an Icelandic clause summary; None if any clause is unmapped."""
    if not value:
        return None
    text = value.strip()
    if not text:
        return None
    if not is_likely_english(text) and _has_icelandic(text):
        return text
    data = _data()
    clauses = [clause.strip().rstrip(".") for clause in text.split(";") if clause.strip()]
    if not clauses:
        return None
    out: list[str] = []
    for clause in clauses:
        exact = data["dimension_clauses"].get(clause)
        if exact:
            out.append(exact)
            continue
        patterned = _apply_rules(clause, data["dimension_patterns"])
        if patterned:
            out.append(patterned)
            continue
        if is_likely_english(clause):
            return None
        if _has_icelandic(clause):
            out.append(clause)
            continue
        return None
    normalized = [out[0]] + [part[:1].lower() + part[1:] for part in out[1:]]
    joined = "; ".join(normalized)
    return joined[:1].upper() + joined[1:] + "."


def technical_label() -> str:
    return _data()["fallbacks"]["technical"]


def note_text(key: str) -> str:
    """Expose one controlled comparison note (used by tests and reports)."""
    return _data()["comparison_notes"].get(key, _data()["comparison_notes"]["unknown"])


_MARKER_TYPE = re.compile(r"\(gerð:\s*([A-Za-z_]+)\)")


def localize_finding_detail(text: str | None) -> str:
    """Localize only the marker-type token; all other evidence stays verbatim."""
    if not text:
        return "—"
    data = _data()
    labels = data["marker_types"]

    def _replace(match: re.Match[str]) -> str:
        kind = match.group(1)
        return "(gerð: %s)" % labels.get(kind, labels["unknown"])

    return _MARKER_TYPE.sub(_replace, text)
