"""Generalized, value-independent measurement subjects (ADAPTIVE ENGINE-2A).

The existing subject model is object-centric: the broadly admitted geometric
subject is a *closed native footprint* whose opposite edges are the measured
boundaries. Many real engineering dimensions are not measurements of a closed
object. A dimension between two structural grid lines is the clearest such class:
the drawing already identifies the two axes with printed labels, each label is
associated with one long native grid line, the dimension line crosses both lines,
and a declared view-local scale reproduces the printed value.

This module builds one reusable subject representation for that class:

``grid_axis_span``
    The subject is the canonical printed axis pair (for example ``A9``-``A10``)
    on one page and one orientation. Its identity contains the page, the
    page-scoped grid-system id, the orientation and the two canonical axis
    labels. The printed dimension value is deliberately **absent** from the
    identity, so two equal values on different axis pairs stay two subjects and
    a changed printed value against the same pair stays the same subject.

It does not add a second classifier, a comparison writer or a finding path. It
consumes the existing read-only :mod:`bim_engine.grid_axes` classification and
projects an *admitted subject* / *withheld candidate* payload. The existing
A-G evidence model carries the result; stage G remains false because no
cross-page grid-system correspondence is treated as comparison authority.

The representation is intentionally extensible. This module now also carries a
second class:

``feature_span``
    The subject is the distance between two **native feature lines** at the two
    measured boundaries, reconstructed from collinear native strokes. A dimension
    whose boundaries coincide with two real drawn lines measures the spacing
    between those lines; the element class (wall, opening, duct…) is deliberately
    **not** asserted. The identity is the two boundary coordinates plus the
    reconstructed feature extents; the printed value is absent.

Future classes (opening extent, member-axis separation, level datum) would add a
new ``subject_class`` and its own value-independent identity rule here, while
reusing the same admission, evidence and refusal payload.
"""

from __future__ import annotations

import math
from typing import Any, Mapping

from .constants import MEASUREMENT_SUBJECT_VERSION
from .dimension_subject_binding import (
    IDENTITY_SCOPE_PAGE_FEATURE_PAIR,
    IDENTITY_SCOPE_PAGE_GRID_AXIS_PAIR,
    PROPERTY_FEATURE_SPACING,
    PROPERTY_GRID_SPAN_LENGTH,
    REASON_FEATURE_COMPARISON,
    REASON_FEATURE_CROSS_PAGE,
    SUBJECT_CATEGORY_FEATURE_SPAN,
    SUBJECT_CATEGORY_GRID_AXIS_SPAN,
)
from .grid_axes import (
    AXIS_CONFIRMED,
    GRID_AXIS_AUTHORITY,
    GRID_AXIS_CLASSIFICATION_VERSION,
    GRID_SYSTEM_SCOPE,
    CROSS_PAGE_IDENTITY,
    STATUS_AMBIGUOUS_AXIS_IDENTITY,
    STATUS_AMBIGUOUS_GEOMETRY,
    STATUS_GRID_AXIS_SPAN_CONFIRMED,
    STATUS_INSET_OR_FACE,
    STATUS_INSUFFICIENT_SCALE,
    STATUS_INSUFFICIENT_SCOPE,
    STATUS_NON_GRID,
    STATUS_NON_NATIVE_VALUE,
    AxisObservation,
    GridAnnotation,
    PageClassification,
)
from .index_store import stable_hash
from .spatial_geometry import SpatialIndex

#: Explicit authority of a measurement subject. It is admitted subject evidence,
#: never a comparison and never a finding.
MEASUREMENT_SUBJECT_AUTHORITY = "subject_evidence_not_comparison"

#: The grid-axis class (ADAPTIVE ENGINE-2A).
SUBJECT_CLASS_GRID_AXIS_SPAN = SUBJECT_CATEGORY_GRID_AXIS_SPAN
#: The native feature-line span class (CONSTRUCTION REVIEW-17).
SUBJECT_CLASS_FEATURE_SPAN = SUBJECT_CATEGORY_FEATURE_SPAN

#: Behavioural version of the native feature-line reconstruction. A change to the
#: reconstruction tolerances or merging rule requires a new version.
#: 1.2.0 (CONSTRUCTION REVIEW-19): a subject may be admitted from a
#: geometry-first correspondence that fixes the line and termination-anchored
#: extent from text layout only, even when the annotation's value-validated
#: selection had a competing plausible extent. The value is then corroboration:
#: a contradictory printed value does not switch or delete the subject.
FEATURE_SPAN_SUBJECT_VERSION = "1.2.0"

#: A measured boundary is anchored to a feature line when a native stroke parallel
#: to the extension direction lies within this coordinate tolerance of it.
FEATURE_COORD_TOLERANCE_PT = 1.0
#: Collinear strokes separated by at most this gap belong to one drawn line.
FEATURE_MERGE_GAP_PT = 6.0
#: A stroke shorter than this is dimension apparatus (a tick / short extension),
#: not an independent feature line.
FEATURE_MIN_LENGTH_PT = 20.0
#: A feature line further than this from the dimension line is not considered the
#: measured feature.
FEATURE_MAX_REACH_PT = 60.0

#: Classification statuses that are useful as explicit refusal evidence. A
#: non-grid value is not a failed grid subject and is not recorded here.
_GRID_ADJACENT_REFUSALS = {
    STATUS_INSET_OR_FACE,
    STATUS_AMBIGUOUS_AXIS_IDENTITY,
    STATUS_AMBIGUOUS_GEOMETRY,
    STATUS_INSUFFICIENT_SCALE,
    STATUS_INSUFFICIENT_SCOPE,
}

_COMPARISON_REASON = (
    "a qualified grid-axis span is subject evidence, not a comparison. The "
    "existing comparison contracts cannot consume it safely without an "
    "independently admitted cross-page grid-system correspondence and a "
    "comparison-partner authority; neither is established by this slice"
)
_CROSS_PAGE_REASON = (
    "the grid-axis subject is page-scoped. Cross-page grid identity is not "
    "established; a shared axis label or an equal printed value is never the "
    "same grid axis"
)
_PROPERTY_MEANING = (
    "the distance between the two identified structural grid axes along the "
    "measured orientation, at the view-local printed scale"
)


def _round(value: Any, digits: int = 3) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return round(number, digits)


def _axis_payload(axis: AxisObservation | None) -> dict[str, Any] | None:
    if axis is None:
        return None
    payload = axis.to_dict()
    payload["native_line_confirmed"] = bool(
        axis.status == AXIS_CONFIRMED and axis.line is not None
    )
    return payload


def _admitted_axes(annotation: GridAnnotation) -> bool:
    if annotation.axis_a is None or annotation.axis_b is None:
        return False
    return bool(
        annotation.axis_a.status == AXIS_CONFIRMED
        and annotation.axis_b.status == AXIS_CONFIRMED
        and annotation.axis_a.line is not None
        and annotation.axis_b.line is not None
    )


def _identity(
    *,
    page_uid: str,
    grid_system_id: str,
    annotation: GridAnnotation,
    labels: tuple[str, str],
) -> str:
    axis_a = annotation.axis_a
    axis_b = annotation.axis_b
    return stable_hash(
        "measurement-subject-grid-axis-span",
        MEASUREMENT_SUBJECT_VERSION,
        SUBJECT_CLASS_GRID_AXIS_SPAN,
        page_uid,
        grid_system_id,
        str(annotation.display_orientation or ""),
        str(axis_a.edge if axis_a is not None else ""),
        str(axis_a.axis.family if axis_a is not None else ""),
        str(axis_b.axis.family if axis_b is not None else ""),
        labels[0],
        labels[1],
    )


def _base_payload(
    *,
    page: PageClassification,
    annotation: GridAnnotation,
    admission: str,
    status: str,
    refusal_reason: str | None,
) -> dict[str, Any]:
    pair = annotation.pair()
    labels = tuple(sorted(pair)) if pair is not None else None
    identity_key = (
        _identity(
            page_uid=page.page_uid,
            grid_system_id=page.grid_system_id,
            annotation=annotation,
            labels=labels,
        )
        if labels is not None
        else None
    )
    identifier = (
        f"GRID:{annotation.display_orientation}:{labels[0]}-{labels[1]}"
        if labels is not None
        else None
    )
    direction = (
        "horizontal"
        if str(annotation.display_orientation or "").upper() == "H"
        else "vertical"
        if str(annotation.display_orientation or "").upper() == "V"
        else None
    )
    axis_a = _axis_payload(annotation.axis_a)
    axis_b = _axis_payload(annotation.axis_b)
    return {
        "measurement_subject_version": MEASUREMENT_SUBJECT_VERSION,
        "subject_class": SUBJECT_CLASS_GRID_AXIS_SPAN,
        "identifier": identifier,
        "type_label": identifier,
        "property": PROPERTY_GRID_SPAN_LENGTH,
        "property_meaning": _PROPERTY_MEANING,
        "direction": direction,
        "orientation": annotation.display_orientation,
        "stored_orientation": annotation.stored_orientation,
        "identity_scope": IDENTITY_SCOPE_PAGE_GRID_AXIS_PAIR,
        "identity_key": identity_key,
        "value_independent": True,
        "value_used_for_identity": False,
        "source": "native_grid_axis_classification",
        "authority": MEASUREMENT_SUBJECT_AUTHORITY,
        "classification_authority": GRID_AXIS_AUTHORITY,
        "classification_version": GRID_AXIS_CLASSIFICATION_VERSION,
        "admission": admission,
        "status": status,
        "role": annotation.role,
        "scope": "page",
        "grid_system_id": page.grid_system_id,
        "grid_system_scope": GRID_SYSTEM_SCOPE,
        "cross_page_identity": CROSS_PAGE_IDENTITY,
        "refusal_reason": refusal_reason,
        "evidence": {
            "page_uid": page.page_uid,
            "annotation_key": annotation.annotation_key,
            "printed_value_documentary": annotation.printed_value,
            "printed_text_documentary": annotation.printed_text,
            "dimension_line": _round(annotation.dimension_line),
            "measured_boundaries": [
                _round(annotation.boundary0),
                _round(annotation.boundary1),
            ],
            "text_bbox": (
                [_round(value) for value in annotation.text_bbox]
                if annotation.text_bbox is not None
                else None
            ),
            "view_key": annotation.view_key,
            "scale_denominator": annotation.scale_denominator,
            "scale_agreement": bool(annotation.scale_agreement),
            "unit": annotation.unit,
            "native_value": bool(annotation.native_value),
            "coordinate_frame": "cropbox_unrotated",
            "page_rotation": page.frame.rotation if page.frame is not None else None,
            "grid_line_span_pt": _round(annotation.grid_line_span_pt),
            "grid_line_span_mm": _round(annotation.grid_line_span_mm),
            "grid_relative_error": _round(annotation.grid_relative_error, 8),
            "endpoint_offsets_pt": (
                [_round(value) for value in annotation.endpoint_offsets_pt]
                if annotation.endpoint_offsets_pt is not None
                else None
            ),
            "band_distance_pt": _round(annotation.band_distance_pt),
            "axis_a": axis_a,
            "axis_b": axis_b,
            "axis_pair": list(labels) if labels is not None else None,
            "reasons": list(annotation.reasons),
        },
        "competing_candidates": [
            label
            for axis in (annotation.axis_a, annotation.axis_b)
            if axis is not None
            for label in axis.competing_labels
        ],
        "comparison": {
            "admitted": False,
            "comparison_authority": "not_established",
            "reason": _COMPARISON_REASON,
            "cross_page_identity": CROSS_PAGE_IDENTITY,
            "cross_page_reason": _CROSS_PAGE_REASON,
            "printed_value_used": False,
        },
        "printed_value_used_for_subject_identity": False,
    }


def grid_axis_span_subject(
    page: PageClassification, annotation: GridAnnotation
) -> dict[str, Any] | None:
    """Build one measurement-subject payload for a grid classification.

    Only a confirmed classification becomes an *admitted* subject. A
    grid-adjacent refusal is preserved with its exact reason; a non-grid value
    and a non-native value yield no grid subject at all.
    """

    status = str(annotation.status or "")
    if status == STATUS_NON_GRID or status == STATUS_NON_NATIVE_VALUE:
        return None
    if status == STATUS_GRID_AXIS_SPAN_CONFIRMED:
        if annotation.role not in {"primary", "duplicate"}:
            return None
        if not _admitted_axes(annotation):
            return None
        if annotation.scale_denominator is None or not annotation.scale_agreement:
            return None
        if not bool(annotation.native_value):
            return None
        if str(annotation.unit or "") != "mm":
            return None
        if annotation.grid_line_span_pt is None:
            return None
        return _base_payload(
            page=page,
            annotation=annotation,
            admission="admitted",
            status=status,
            refusal_reason=None,
        )
    if status in _GRID_ADJACENT_REFUSALS:
        reason = "; ".join(annotation.reasons) if annotation.reasons else (
            "the native grid-axis classification is not affirmative"
        )
        return _base_payload(
            page=page,
            annotation=annotation,
            admission="withheld",
            status=status,
            refusal_reason=reason,
        )
    return None


def subjects_from_grid_page(
    page: PageClassification,
) -> dict[str, dict[str, Any]]:
    """Map ``annotation_key`` to its measurement-subject payload for one page."""

    out: dict[str, dict[str, Any]] = {}
    for annotation in page.annotations:
        payload = grid_axis_span_subject(page, annotation)
        if payload is not None:
            out[annotation.annotation_key] = payload
    return out


# ---------------------------------------------------------------------------
# CONSTRUCTION REVIEW-17: native feature-line span subject
# ---------------------------------------------------------------------------

_FEATURE_PROPERTY_MEANING = (
    "the distance between the two native feature lines that meet the measured "
    "boundaries, at the view-local printed scale. The lines are reconstructed "
    "from collinear native strokes independently of the printed value. The "
    "subject deliberately does not assert a building-element class (wall, "
    "opening, duct…): it is a geometric spacing subject, not an element identity"
)


def _termination_paths(termination: Any) -> set[int]:
    """Native stroke paths that belong to the dimension's own terminations."""

    paths: set[int] = set()
    if not isinstance(termination, Mapping):
        return paths
    for end in termination.get("ends") or ():
        if not isinstance(end, Mapping):
            continue
        segment = end.get("segment")
        if isinstance(segment, Mapping) and segment.get("path") is not None:
            try:
                paths.add(int(segment["path"]))
            except (TypeError, ValueError):
                continue
    return paths


def _feature_runs(
    index: SpatialIndex,
    coordinate_orientation: str,
    coordinate: float,
    excluded_paths: set[int],
) -> list[dict[str, Any]]:
    """Reconstruct collinear native strokes at one measured boundary.

    For a horizontal dimension the measured boundaries are x coordinates and the
    feature lines are vertical strokes; a vertical dimension uses horizontal
    strokes. Strokes written by the dimension's own terminations are excluded so
    a short extension tick is never mistaken for an independent feature line.
    """

    candidates: list[tuple[float, float, str, int | None]] = []
    for segment in index.segments:
        if segment.kind not in {"s", "d"}:
            continue
        if segment.path_index is not None and segment.path_index in excluded_paths:
            continue
        if coordinate_orientation == "H":
            if not segment.vertical:
                continue
            if abs(segment.x0 - coordinate) > FEATURE_COORD_TOLERANCE_PT:
                continue
            lo, hi = sorted((segment.y0, segment.y1))
        else:
            if not segment.horizontal:
                continue
            if abs(segment.y0 - coordinate) > FEATURE_COORD_TOLERANCE_PT:
                continue
            lo, hi = sorted((segment.x0, segment.x1))
        candidates.append((lo, hi, segment.style, segment.path_index))
    candidates.sort(key=lambda item: (item[0], item[1]))

    runs: list[dict[str, Any]] = []
    for lo, hi, style, path in candidates:
        if runs and lo - runs[-1]["hi"] <= FEATURE_MERGE_GAP_PT:
            runs[-1]["hi"] = max(runs[-1]["hi"], hi)
            runs[-1]["segment_count"] += 1
            runs[-1]["styles"].add(style)
            if path is not None:
                runs[-1]["paths"].append(path)
        else:
            runs.append(
                {
                    "lo": lo,
                    "hi": hi,
                    "segment_count": 1,
                    "styles": {style},
                    "paths": [path] if path is not None else [],
                }
            )
    for run in runs:
        run["length"] = run["hi"] - run["lo"]
    return runs


def _feature_run_payload(run: Mapping[str, Any]) -> dict[str, Any]:
    paths = list(run.get("paths") or ())
    return {
        "low": _round(run.get("lo")),
        "high": _round(run.get("hi")),
        "length_pt": _round(run.get("length")),
        "segment_count": int(run.get("segment_count") or 0),
        "styles": sorted(run.get("styles") or ()),
        "path_count": len(paths),
        "path_sample": paths[:8],
    }


def _boundary_feature(
    index: SpatialIndex,
    coordinate_orientation: str,
    coordinate: float,
    line: float,
    excluded_paths: set[int],
) -> dict[str, Any]:
    """Classify one measured boundary against independent native feature lines."""

    runs = _feature_runs(index, coordinate_orientation, coordinate, excluded_paths)
    qualified = [run for run in runs if run["length"] >= FEATURE_MIN_LENGTH_PT]
    for run in qualified:
        # A run that spans across the dimension-line coordinate touches it (a
        # feature line that passes the dimension line), so its distance is zero.
        # Otherwise the reach is the gap from the nearest run endpoint.
        if run["lo"] <= line <= run["hi"]:
            run["distance_pt"] = 0.0
        else:
            run["distance_pt"] = min(
                abs(run["lo"] - line), abs(run["hi"] - line)
            )
    near = [
        run for run in qualified if run["distance_pt"] <= FEATURE_MAX_REACH_PT
    ]
    base = {"coordinate": _round(coordinate)}
    if not qualified:
        return {
            **base,
            "status": "no_feature",
            "reason": (
                "no independent native stroke longer than the minimum was found "
                "at this measured boundary"
            ),
            "runs": [],
        }
    if not near:
        return {
            **base,
            "status": "no_feature",
            "reason": (
                "the native strokes at this boundary are further than the reach "
                "limit from the dimension line"
            ),
            "runs": [_feature_run_payload(run) for run in qualified[:4]],
        }
    if len(near) > 1:
        return {
            **base,
            "status": "competing",
            "reason": (
                "more than one independent native feature line meets this "
                "boundary; the nearest is not promoted"
            ),
            "runs": [_feature_run_payload(run) for run in near[:4]],
        }
    return {
        **base,
        "status": "confirmed",
        "reason": (
            "exactly one independent native feature line meets this boundary"
        ),
        "run": _feature_run_payload(near[0]),
        "runs": [_feature_run_payload(near[0])],
    }


def feature_span_subject(
    annotation: Any,
    index: SpatialIndex,
    page_uid: str,
    *,
    excluded_paths: set[int] | None = None,
) -> dict[str, Any] | None:
    """Build one value-independent native feature-span subject, or ``None``.

    Only a supported native linear dimension whose two measured boundaries each
    meet exactly one independent native feature line is admitted. A dimension
    already bound to a closed native footprint keeps its existing subject and is
    not re-described here. A boundary with no feature, or with competing features,
    yields an explicit withheld payload; it never becomes an approximate subject.
    """

    evidence = getattr(annotation, "evidence", None)
    evidence = evidence if isinstance(evidence, Mapping) else {}
    selection = evidence.get("candidate_selection")
    selection = selection if isinstance(selection, Mapping) else {}
    geometry_first = selection.get("geometry_first")
    geometry_first = geometry_first if isinstance(geometry_first, Mapping) else {}
    geometry_first_qualified = (
        str(geometry_first.get("status") or "") == "qualified"
        and selection.get("geometry_first_applied") is True
        and selection.get("subject_geometry_qualified") is True
    )
    if str(getattr(annotation, "status", "") or "") != "supported":
        # A geometry-first correspondence may coexist with a printed value that
        # contradicts the independently measured span. The annotation status is
        # then `ambiguous` (the value is not corroborated), but the geometric
        # subject is established by the layout/vector cue and must not be lost.
        if not geometry_first_qualified:
            return None
    if str(getattr(annotation, "annotation_kind", "") or "") != "linear_dimension":
        return None
    association = getattr(annotation, "association", None)
    if (
        isinstance(association, Mapping)
        and str(association.get("status") or "") == "associated"
    ):
        # A closed-footprint subject already owns this annotation.
        return None
    boundaries = getattr(annotation, "boundaries", None)
    line = getattr(annotation, "dimension_line", None)
    orientation = str(getattr(annotation, "orientation", "") or "").upper()
    if orientation not in {"H", "V"} or line is None or boundaries is None:
        return None
    try:
        boundary_values = tuple(float(value) for value in boundaries)
    except (TypeError, ValueError):
        return None
    if len(boundary_values) != 2:
        return None
    evidence = getattr(annotation, "evidence", None)
    evidence = evidence if isinstance(evidence, Mapping) else {}
    coordinate_orientation = str(
        evidence.get("coordinate_orientation") or orientation
    ).upper()
    if coordinate_orientation not in {"H", "V"}:
        return None

    low, high = sorted(boundary_values)
    # Exclude the dimension apparatus of *every* annotation on the page, not only
    # this one. Two parallel dimensions sharing a measured boundary would
    # otherwise let one dimension's short tick extend the other's feature run and
    # change its identity.
    own_paths = _termination_paths(getattr(annotation, "termination", None))
    excluded = set(own_paths)
    if excluded_paths:
        excluded.update(excluded_paths)
    feature_a = _boundary_feature(
        index, coordinate_orientation, low, float(line), excluded
    )
    feature_b = _boundary_feature(
        index, coordinate_orientation, high, float(line), excluded
    )
    admitted = (
        feature_a["status"] == "confirmed" and feature_b["status"] == "confirmed"
    )
    refusal: str | None = None
    if not admitted:
        if feature_a["status"] != "confirmed" and feature_b["status"] != "confirmed":
            refusal = "both_boundaries_lack_a_unique_native_feature_line"
        elif feature_a["status"] != "confirmed":
            refusal = f"boundary_0_feature_{feature_a['status']}"
        else:
            refusal = f"boundary_1_feature_{feature_b['status']}"
    # CONSTRUCTION REVIEW-18: the geometric subject is only value-independent if
    # the annotation producer fixed the measured boundaries without using the
    # printed value. A value-selected extent (two viable reconstructions, or a
    # different line chosen by the scale-agreement score) is never described as a
    # value-independent subject.
    # CONSTRUCTION REVIEW-19: the independent source is either CR18's stable
    # value-validated geometry or a decisive geometry-first correspondence. In
    # both cases the subject is not a value-selected extent. A contradictory
    # printed value is corroboration evidence only and never deletes the subject.
    geometry_selection_stable = selection.get("geometry_stable")
    subject_geometry_qualified = bool(
        geometry_selection_stable is True
        or selection.get("subject_geometry_qualified") is True
    )
    if admitted and not subject_geometry_qualified:
        admitted = False
        refusal = "annotation_geometry_selection_value_dependent"

    view_key = getattr(annotation, "view_key", None)
    denominator = getattr(annotation, "declared_scale_denominator", None)
    try:
        denominator_value = int(denominator) if denominator is not None else None
    except (TypeError, ValueError):
        denominator_value = None
    identity_key = stable_hash(
        "measurement-subject-feature-span",
        FEATURE_SPAN_SUBJECT_VERSION,
        SUBJECT_CLASS_FEATURE_SPAN,
        page_uid,
        str(view_key or ""),
        coordinate_orientation,
        _round(low, 1),
        _round(high, 1),
        _round(feature_a.get("run", {}).get("low"), 1) if admitted else None,
        _round(feature_a.get("run", {}).get("high"), 1) if admitted else None,
        _round(feature_b.get("run", {}).get("low"), 1) if admitted else None,
        _round(feature_b.get("run", {}).get("high"), 1) if admitted else None,
        denominator_value,
        refusal,
    )
    identifier = (
        f"FEATURE:{orientation}:{_round(low, 1)}-{_round(high, 1)}"
        if admitted
        else None
    )
    direction = "horizontal" if orientation == "H" else "vertical"
    return {
        "measurement_subject_version": MEASUREMENT_SUBJECT_VERSION,
        "feature_span_subject_version": FEATURE_SPAN_SUBJECT_VERSION,
        "subject_class": SUBJECT_CLASS_FEATURE_SPAN,
        "identifier": identifier,
        "type_label": identifier,
        "property": PROPERTY_FEATURE_SPACING,
        "property_meaning": _FEATURE_PROPERTY_MEANING,
        "direction": direction,
        "orientation": orientation,
        "coordinate_orientation": coordinate_orientation,
        "identity_scope": IDENTITY_SCOPE_PAGE_FEATURE_PAIR,
        "identity_key": identity_key,
        "value_independent": True,
        "value_used_for_identity": False,
        "source": "native_feature_line_reconstruction",
        "authority": MEASUREMENT_SUBJECT_AUTHORITY,
        "classification_version": FEATURE_SPAN_SUBJECT_VERSION,
        "admission": "admitted" if admitted else "withheld",
        "status": (
            "feature_lines_confirmed" if admitted else "feature_lines_not_confirmed"
        ),
        "admission_reason": refusal,
        "refusal_reason": refusal,
        "scope": "page",
        "cross_page_identity": "not_established",
        "evidence": {
            "page_uid": page_uid,
            "annotation_key": getattr(annotation, "annotation_key", None),
            "printed_value_documentary": getattr(annotation, "printed_value", None),
            "printed_text_documentary": getattr(annotation, "printed_text", None),
            "dimension_line": _round(line),
            "measured_boundaries": [_round(low), _round(high)],
            "annotation_candidate_selection": dict(selection) or None,
            "geometry_first_correspondence": dict(geometry_first) or None,
            "geometry_first_qualified": geometry_first_qualified,
            "subject_geometry_qualified": subject_geometry_qualified,
            "measurement_corroboration": evidence.get(
                "measurement_corroboration"
            ),
            "view_key": view_key,
            "scale_denominator": denominator_value,
            "coordinate_frame": evidence.get("coordinate_frame"),
            "page_rotation": evidence.get("page_rotation"),
            "feature_a": feature_a,
            "feature_b": feature_b,
            "excluded_dimension_paths": sorted(excluded),
            "feature_line_constants": {
                "coordinate_tolerance_pt": FEATURE_COORD_TOLERANCE_PT,
                "merge_gap_pt": FEATURE_MERGE_GAP_PT,
                "minimum_length_pt": FEATURE_MIN_LENGTH_PT,
                "maximum_reach_pt": FEATURE_MAX_REACH_PT,
            },
        },
        "comparison": {
            "admitted": False,
            "comparison_authority": "not_established",
            "reason": REASON_FEATURE_COMPARISON,
            "cross_page_identity": "not_established",
            "cross_page_reason": REASON_FEATURE_CROSS_PAGE,
            "printed_value_used": False,
        },
        "printed_value_used_for_subject_identity": False,
    }


def subjects_from_feature_page(
    annotations: Any,
    geometry_items: Any,
    page_uid: str,
    *,
    spatial_index: SpatialIndex | None = None,
) -> dict[str, dict[str, Any]]:
    """Map ``annotation_key`` to its feature-span subject payload for one page.

    A shared ``SpatialIndex`` may be passed by a caller that also runs the
    grid-axis pass, so a page's geometry is indexed once. A page without native
    geometry, or an annotation that already carries a stronger subject, yields no
    candidate.
    """

    if spatial_index is None and not geometry_items:
        return {}
    if spatial_index is not None:
        index = spatial_index
    else:
        try:
            index = SpatialIndex(geometry_items)
        except Exception:  # pragma: no cover - defensive; indexing already proved it
            return {}
    apparatus_paths: set[int] = set()
    for annotation in annotations:
        apparatus_paths.update(
            _termination_paths(getattr(annotation, "termination", None))
        )
    out: dict[str, dict[str, Any]] = {}
    for annotation in annotations:
        payload = feature_span_subject(
            annotation, index, page_uid, excluded_paths=apparatus_paths
        )
        if payload is not None:
            key = getattr(annotation, "annotation_key", None)
            if key:
                out[str(key)] = payload
    return out


__all__ = [
    "MEASUREMENT_SUBJECT_VERSION",
    "MEASUREMENT_SUBJECT_AUTHORITY",
    "SUBJECT_CLASS_GRID_AXIS_SPAN",
    "SUBJECT_CLASS_FEATURE_SPAN",
    "FEATURE_SPAN_SUBJECT_VERSION",
    "FEATURE_COORD_TOLERANCE_PT",
    "FEATURE_MERGE_GAP_PT",
    "FEATURE_MIN_LENGTH_PT",
    "FEATURE_MAX_REACH_PT",
    "grid_axis_span_subject",
    "subjects_from_grid_page",
    "feature_span_subject",
    "subjects_from_feature_page",
]
