"""V2 localized response-schema extension — one explicit, versioned contract.

Root cause (recorded from the context-aware live DeepSeek requalification at
revision ``d2e3793``)
--------------------------------------------------------------------------------
The V2 region-read prompt advertised the shared, **frozen** discovery schema
(:data:`bim_engine.visual_schema.DISCOVERY_SCHEMA_DOC`), whose observation object
documented ``target_identifier`` and did **not** document ``element_identifier``,
``property`` or ``unit``. The prose DIMENSION BINDING CONTRACT in the same prompt
asked for ``element_identifier``; the parser and the E-1 dimension adapter also
read ``element_identifier``. The model followed the machine-readable schema and put
the grid span in ``target_identifier``, so the adapter saw no element and every
localized dimension was correctly refused (``element_not_a_grid_span``). The
advertised schema, the prompt, the parser and the adapter therefore disagreed:
an *application-side integration* failure, not a model-capability failure.

The frozen Phase 5H artifacts (``visual_schema.py`` and ``constants.py``) must not
be edited. This module therefore supplies a **compatible, versioned extension** of
the discovery schema for the V2 region read only:

* every shared field is preserved verbatim (the extension is a strict superset);
* the observation object additionally documents the localized **dimension-binding
  fields** the pipeline actually consumes — ``element_identifier`` (the element a
  value measures), ``property`` (e.g. ``span_length``), ``unit`` (the
  printed/declared unit) and the declared **coordinate** fields;
* the binding fields are described for the ``dimension`` observation the E-1
  adapter admits; other types may report them but they are preserved as evidence
  only (the adapter admits only ``dimension``);
* ``target_identifier`` keeps its distinct shared meaning — a cross-drawing
  **reference target** (a different drawing number), never the element a value
  measures. There is deliberately **no** automatic ``target_identifier`` ->
  ``element_identifier`` mapping. A grid span used in ``target_identifier`` is a
  schema misuse: the parser records it, the (frozen) validator classifies the
  reading ``unverified_target_reference``, and the E-1 adapter refuses it — it is
  never silently re-read as the measured element (a proposed model relationship must
  not masquerade as proven engineering fact). The corrective action is the contract:
  the model is told to put the measured element in ``element_identifier``, and the
  overview escalation re-reads the region under that corrected contract. Removing
  the fixture's ``GRID A-B`` example also avoids priming the model.

Versioning. :data:`V2_RESPONSE_SCHEMA_VERSION` **and** :func:`schema_digest` (a
digest of the rendered schema) are part of the provider request and content-reuse
identities (:mod:`bim_engine.v2_provider_boundary`,
:mod:`bim_engine.v2_provider_integration`), so a result produced under a superseded
schema is never reused as current — even if the version string is not bumped.
"""

from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

from .visual_schema import DISCOVERY_SCHEMA_DOC

#: Version of the V2 localized response-schema extension. Bumped when the
#: model-facing schema changes materially; carried in the request/content identity.
#: ``1.1.0`` clarifies the axis-family rule for ``element_identifier`` (a span is
#: bounded by two labels of the same family; never mix a letter with a numeral) so
#: the live ``GRID 1 - B`` mis-declaration is discouraged at the contract level.
#: ``1.2.0`` adds the explicit ``comparison_type`` field (the only durable
#: comparison identity the deterministic layer may rely on) and makes the datum
#: requirement for tagged elevation values explicit. The prompt, parser and
#: adapter therefore share one vocabulary; an absent field still stays ``None``.
V2_RESPONSE_SCHEMA_VERSION = "1.2.0"

#: The additional observation fields the V2 localized contract advertises on top of
#: the shared discovery schema. Documented with the exact semantics the downstream
#: pipeline expects, so prompt/schema/parser/adapter agree.
_V2_OBSERVATION_FIELDS: dict[str, Any] = {
    "element_identifier": (
        "string or null (for a `dimension` observation: the grid span or element the "
        "value measures — e.g. `GRID 1-2`. A grid span is bounded by TWO axis labels "
        "of the SAME family: two letters (A, B) for a horizontal span or two numerals "
        "(1, 2) for a vertical span. Never mix a letter with a numeral, and never use "
        "a section-marker numeral or a detail number as an axis label. If the two "
        "bounding labels are not both clearly visible, or their families disagree, "
        "use null — never guess a mixed span; the engine reconstructs the span from "
        "the labels you located. For other observation types report it only when the "
        "drawing visibly supports it; it is preserved as evidence)"
    ),
    "property": (
        "string or null (a short technical property name; use `span_length` for a "
        "grid-span dimension; null if unknown)"
    ),
    "unit": (
        "string or null (the unit printed with the value, e.g. `mm`; null when no "
        "unit is printed and none is declared for the drawing set)"
    ),
    "comparison_type": (
        "string or null (`numeric_measurement` for a length/dimension value, "
        "`elevation_level` for a tagged printed level such as `+41.10_TS.10`; null "
        "when the reading is not a comparison-ready engineering value)"
    ),
    "datum": (
        "string or null (the reference datum of an elevation value — report the "
        "printed project/level datum tag when one is visibly present; null if none "
        "is shown. Never infer a datum from the drawing set)"
    ),
    "coordinate_space": (
        "string or null (`normalized` or `pixel`; see the COORDINATE CONTRACT in the "
        "task text)"
    ),
    "x_norm": "number or null (normalized 0.0-1.0 x of THIS image, when coordinate_space=normalized)",
    "y_norm": "number or null (normalized 0.0-1.0 y of THIS image, when coordinate_space=normalized)",
    "box_norm": (
        "array of four numbers or null ([x0, y0, x1, y1] normalized 0.0-1.0 bounding "
        "box of the text, when coordinate_space=normalized)"
    ),
}


def build_v2_discovery_schema_doc() -> dict:
    """The V2 localized response schema doc (a strict superset of the shared one)."""
    doc = deepcopy(DISCOVERY_SCHEMA_DOC)
    observations = doc.get("observations")
    if isinstance(observations, list) and observations and isinstance(observations[0], dict):
        entry = observations[0]
        for key, value in _V2_OBSERVATION_FIELDS.items():
            entry.setdefault(key, value)
        # Keep `target_identifier`'s shared, distinct meaning explicit in the V2
        # contract too, so the two identifiers can never be conflated by the model.
        entry["target_identifier"] = (
            "string or null (a CROSS-REFERENCE to a DIFFERENT drawing: the other "
            "drawing's number this drawing points to. This is NOT the element a "
            "dimension measures — use `element_identifier` for that. Do not put this "
            "drawing's own title-block number here either)"
        )
    return doc


#: The V2 localized response schema doc as rendered to the model.
V2_DISCOVERY_SCHEMA_DOC = build_v2_discovery_schema_doc()


def schema_field_names() -> tuple[str, ...]:
    """The observation field names the V2 schema advertises (for tests/assertions)."""
    observations = V2_DISCOVERY_SCHEMA_DOC.get("observations")
    if not (isinstance(observations, list) and observations and isinstance(observations[0], dict)):
        return ()
    return tuple(observations[0].keys())


def schema_digest() -> str:
    """A stable digest of the *rendered* schema doc.

    The version string alone is hand-maintained: editing a field description without
    bumping :data:`V2_RESPONSE_SCHEMA_VERSION` would otherwise silently reuse a stale
    result. Both the request and content identities include this digest, so any
    change to the advertised schema changes the identity even if the version string
    is forgotten.
    """
    from .index_store import stable_hash

    canonical = json.dumps(V2_DISCOVERY_SCHEMA_DOC, sort_keys=True, ensure_ascii=False)
    return stable_hash("v2-response-schema", canonical)


__all__ = [
    "V2_RESPONSE_SCHEMA_VERSION",
    "V2_DISCOVERY_SCHEMA_DOC",
    "build_v2_discovery_schema_doc",
    "schema_field_names",
    "schema_digest",
]
