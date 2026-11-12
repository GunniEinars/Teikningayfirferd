"""Value-independent geometric subject evidence for printed dimensions.

GENERALIZATION-4B established *which view* a printed dimension belongs to. This
module answers the next, narrower question:

    What does the printed dimension geometrically measure?

The answer is deliberately split into explicit evidence stages so a qualified
geometric measurement is never mistaken for a semantic engineering object:

``A`` printed value recognized
    The native (or explicitly advisory OCR) text span is a dimension-like value.

``B`` dimension line and terminations qualified
    A real native dimension line and a real termination at **both** boundaries
    (extension line or termination tick). This is placement/geometry evidence,
    not yet a physical measurement.

``C`` view membership qualified
    The annotation is attributed to exactly one view whose printed scale
    declaration is explicit. Page-global scale is never substituted.

``D`` measured geometric span established
    B plus C plus agreement between the termination-bounded drawn span and the
    assigned *view-local* scale. The span is then recorded in points and, only
    because the scale is qualified, converted to millimetres. Without a valid
    scale the span stays documentary evidence and is not converted.

``E`` engineering property/subject identity qualified
    Only when an explicit existing subject rule (a printed element mark, a
    structural-profile designation, or a view-heading subject) binds the span to
    a value-independent ``(identifier, property, direction)`` identity. Generic
    geometry never becomes "wall", "beam", "column" or "opening".

``F`` cross-view subject correspondence qualified
    Requires a validated view relationship/transform. This slice does not
    establish one; the stage is recorded as withheld rather than guessed.

``G`` comparison admitted
    Remains owned by the existing native comparison pass. This module never
    writes a comparison or a finding.

The subject identity key is computed from geometry only (page, view, coordinate
frame, orientation, termination-bounded boundaries and denominator). The printed
numeric value, the text position and the annotation key are deliberately absent,
so the same geometric span can be recognised even when a producer prints a
different value against it.
"""

from __future__ import annotations

import hashlib
import math
from typing import Any, Mapping, Sequence

from .source_pointer import (
    STATUS_AMBIGUOUS as SOURCE_POINTER_AMBIGUOUS,
    STATUS_NO_CONTACT as SOURCE_POINTER_NO_CONTACT,
    STATUS_NO_POINTER as SOURCE_POINTER_NO_POINTER,
)

#: 1.3.0 adds GENERALIZATION-4F source-pointer localization and the explicit
#: region/assembly stage-F outcome. 1.4.0 adds the ADAPTIVE ENGINE-2A
#: measurement-subject representation: a stage-D span may additionally carry a
#: value-independent non-rectangular engineering subject (a native grid-axis
#: pair). 1.5.0 adds the CONSTRUCTION REVIEW-17 native feature-line span subject
#: (a value-independent *geometric* subject, never a building-element identity).
#: It never writes a comparison.
SUBJECT_BINDING_VERSION = "1.5.0"
#: Evidence-stage schema version. 1.2.0 added the explicit printed-callout view
#: relationship and the component-instance key; 1.3.0 adds the source-pointer
#: localization and the region/assembly outcome; 1.4.0 adds the additive
#: ``measurement_subject`` payload; 1.5.0 adds the ``feature_span`` class. A-D
#: never imply E/F.
EVIDENCE_STAGE_VERSION = "1.5.0"

#: Points-to-millimetres conversion for a printed 1:N drawing scale.
MM_PER_PT_PER_SCALE = 25.4 / 72.0
#: Mirrors ``dimension_annotations.SCALE_AGREEMENT_TOLERANCE``. Kept local so
#: this module has no import cycle with the annotation extractor.
SCALE_AGREEMENT_TOLERANCE = 0.02

STAGE_A = "A"
STAGE_B = "B"
STAGE_C = "C"
STAGE_D = "D"
STAGE_E = "E"
STAGE_F = "F"
STAGE_G = "G"

STAGE_NAMES = {
    STAGE_A: "printed_value_recognized",
    STAGE_B: "dimension_line_and_terminations_qualified",
    STAGE_C: "view_membership_qualified",
    STAGE_D: "measured_geometric_span_established",
    STAGE_E: "engineering_property_subject_qualified",
    STAGE_F: "cross_view_subject_correspondence_qualified",
    STAGE_G: "comparison_admitted",
}

SUBJECT_CATEGORY_GENERIC = "generic_geometric_span"
SUBJECT_CATEGORY_MARKED_ELEMENT = "marked_element_extent"
SUBJECT_CATEGORY_MEMBER_PROFILE = "member_profile_transverse_extent"
SUBJECT_CATEGORY_VIEW_OVERALL = "view_overall_extent"
SUBJECT_CATEGORY_NOTE_BOUND = "note_bound_local_type"
SUBJECT_CATEGORY_LEADER_COMPONENT = "leader_bound_component_extent"
#: ADAPTIVE ENGINE-2A: the engineering subject is the distance between two
#: identified native grid axes. The identity is the canonical axis pair, not the
#: printed value, and it is page-scoped until a cross-page grid identity exists.
SUBJECT_CATEGORY_GRID_AXIS_SPAN = "grid_axis_span"
PROPERTY_GRID_SPAN_LENGTH = "grid_span_length"
IDENTITY_SCOPE_PAGE_GRID_AXIS_PAIR = "page_grid_axis_pair"
#: CONSTRUCTION REVIEW-17: the subject is the distance between two independently
#: reconstructed native feature lines at the measured boundaries. It is a
#: *geometric* subject, not a building-element identity: no wall/opening/duct
#: label is invented. The identity contains the two boundary coordinates and the
#: reconstructed feature extents, never the printed value.
SUBJECT_CATEGORY_FEATURE_SPAN = "feature_span"
PROPERTY_FEATURE_SPACING = "feature_to_feature_spacing"
IDENTITY_SCOPE_PAGE_FEATURE_PAIR = "page_feature_pair"

#: Subject classes this module knows how to describe at stage E. An unknown class
#: stays documentary evidence and never becomes an engineering property by
#: accident.
MEASUREMENT_SUBJECT_CATEGORIES = frozenset(
    {SUBJECT_CATEGORY_GRID_AXIS_SPAN, SUBJECT_CATEGORY_FEATURE_SPAN}
)

SEMANTIC_WITHHELD = "withheld"
SEMANTIC_QUALIFIED = "qualified"

ADMISSION_ADMITTED = "admitted"
ADMISSION_REFUSED = "refused"

BOUNDARY_BASIS_STROKE = "dimension_line_stroke"
BOUNDARY_BASIS_TERMINATION = "dimension_line_termination"

#: Existing subject-association kinds that carry a value-independent identity.
_MARKED_KINDS = {
    "printed_element_mark": SUBJECT_CATEGORY_MARKED_ELEMENT,
    "member_profile_designation": SUBJECT_CATEGORY_MEMBER_PROFILE,
    "view_heading_mark": SUBJECT_CATEGORY_VIEW_OVERALL,
    "leader_bound_component_designation": SUBJECT_CATEGORY_LEADER_COMPONENT,
}

REASON_LINE_OR_TERMINATION = "dimension_line_or_termination_not_qualified"
REASON_VIEW_OR_SCALE = "view_membership_or_view_scale_not_qualified"
REASON_STATUS_NOT_QUALIFIED = "annotation_status_not_unambiguously_supported"
REASON_NON_NATIVE = "ocr_or_non_native_evidence_not_eligible_for_physical_measurement"
REASON_SCALE_DISAGREEMENT = "printed_value_does_not_agree_with_view_local_scale"
REASON_SCALE_UNAVAILABLE = "view_local_scale_unavailable"
REASON_COMPETING_SPANS = "multiple_scale_consistent_geometric_spans"
REASON_TERMINATION_BOUNDARY_MISMATCH = (
    "recorded_terminations_do_not_bound_the_recorded_span"
)
REASON_GENERIC_SUBJECT = (
    "the termination-bounded geometric span is established, but no explicit "
    "printed element mark, structural-profile designation or view-heading "
    "subject binds it to a semantic engineering property; no wall/beam/column/"
    "opening label is invented from generic geometry"
)
REASON_CROSS_VIEW = (
    "no validated view correspondence or coordinate transform is available to "
    "this annotation layer; the same span in another view is not treated as the "
    "same subject"
)
REASON_COMPARISON = (
    "comparison admission remains owned by the native dimension comparison pass"
)
REASON_GRID_CROSS_PAGE = (
    "the grid-axis subject is page-scoped. Cross-page grid-system identity is "
    "not established by this slice; the native grid-axis classifier and the "
    "cross-page grid correspondence remain read-only evidence. A shared axis "
    "label or an equal printed value is never treated as the same grid axis"
)
REASON_GRID_COMPARISON = (
    "a qualified grid-axis span is subject evidence, not a comparison. The "
    "existing comparison contracts cannot consume it safely without an "
    "independently admitted cross-page grid-system correspondence and a "
    "comparison-partner authority; none is established here"
)
REASON_GRID_COMPETING_SUBJECT = (
    "a native grid-axis span was classified for this annotation, but an existing "
    "value-independent element subject already owns the annotation. The two "
    "subject classes describe different engineering properties, so the grid "
    "identity is preserved as competing evidence rather than promoting both"
)
REASON_GRID_STAGE_D = (
    "the grid-axis classification is affirmative, but the measured geometric "
    "span (stage D) is not qualified; the subject is withheld rather than "
    "borrowing a measurement it did not establish"
)
REASON_FEATURE_CROSS_PAGE = (
    "the feature-span subject is page-scoped. A second drawing's feature line at "
    "the same coordinate or with the same printed value is never the same "
    "feature; no cross-page feature correspondence is established by this slice"
)
REASON_FEATURE_COMPARISON = (
    "a qualified native feature-span subject is evidence, not a comparison. The "
    "subject class deliberately does not assert a building-element identity, and "
    "no validated cross-view/cross-page feature correspondence or "
    "comparison-partner authority exists"
)
REASON_FEATURE_COMPETING_SUBJECT = (
    "a native feature-span subject was reconstructed for this annotation, but an "
    "existing value-independent element subject already owns the annotation. The "
    "feature identity is preserved as competing evidence rather than promoting "
    "both"
)
REASON_FEATURE_STAGE_D = (
    "the native feature lines were reconstructed, but the measured geometric span "
    "(stage D) is not qualified; the subject is withheld rather than borrowing a "
    "measurement it did not establish"
)


def _stable_key(*parts: Any) -> str:
    payload = "\x1f".join(str(part) for part in parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def _round(value: Any, digits: int = 3) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return round(number, digits)


def _segment(termination: Mapping[str, Any] | None) -> Mapping[str, Any] | None:
    if not isinstance(termination, Mapping):
        return None
    segment = termination.get("segment")
    return segment if isinstance(segment, Mapping) else None


def _segment_coords(segment: Mapping[str, Any] | None) -> tuple[float, float, float, float] | None:
    if segment is None:
        return None
    try:
        return (
            float(segment["x0"]),
            float(segment["y0"]),
            float(segment["x1"]),
            float(segment["y1"]),
        )
    except (KeyError, TypeError, ValueError):
        return None


def termination_anchor(
    termination: Mapping[str, Any] | None,
    coordinate_orientation: str,
) -> float | None:
    """The coordinate this termination marks along the dimension line.

    Mirrors the annotation extractor's own anchor rule: an extension line is a
    constant-coordinate stroke, a tick is centred on the boundary. It never uses
    the printed value.
    """

    segment = _segment(termination)
    coords = _segment_coords(segment)
    if coords is None:
        return None
    x0, y0, x1, y1 = coords
    kind = str((termination or {}).get("kind") or "")
    if kind == "extension_line":
        if coordinate_orientation == "H":
            if abs(x1 - x0) > 0.6:
                return None
            return x0
        if abs(y1 - y0) > 0.6:
            return None
        return y0
    return (x0 + x1) / 2.0 if coordinate_orientation == "H" else (y0 + y1) / 2.0


def extension_far_point(
    termination: Mapping[str, Any] | None,
    *,
    line: float | None,
    coordinate_orientation: str,
) -> tuple[float, float] | None:
    """The endpoint of an extension line away from the dimension line.

    That far endpoint is where the extension line reaches the element boundary.
    A tick has no long extension; its centre is returned.
    """

    segment = _segment(termination)
    coords = _segment_coords(segment)
    if coords is None:
        return None
    x0, y0, x1, y1 = coords
    kind = str((termination or {}).get("kind") or "")
    if kind != "extension_line" or line is None:
        return (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if coordinate_orientation == "H":
        return (x0, y0) if abs(y0 - line) >= abs(y1 - line) else (x1, y1)
    return (x0, y0) if abs(x0 - line) >= abs(x1 - line) else (x1, y1)


def _termination_payload(
    ends: Sequence[Mapping[str, Any] | None],
    *,
    line: float | None,
    coordinate_orientation: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[tuple[float, float]], list[float]]:
    terminations: list[dict[str, Any]] = []
    extension_lines: list[dict[str, Any]] = []
    far_points: list[tuple[float, float]] = []
    anchors: list[float] = []
    for end in ends:
        if not isinstance(end, Mapping):
            continue
        segment = _segment(end)
        coords = _segment_coords(segment)
        if coords is None:
            continue
        anchor = termination_anchor(end, coordinate_orientation)
        far = extension_far_point(
            end, line=line, coordinate_orientation=coordinate_orientation
        )
        kind = str(end.get("kind") or "")
        payload = {
            "kind": kind,
            "segment": {
                "x0": _round(coords[0]),
                "y0": _round(coords[1]),
                "x1": _round(coords[2]),
                "y1": _round(coords[3]),
                "orientation": (
                    "H" if abs(coords[1] - coords[3]) <= 0.6 else "V"
                ),
            },
            "anchor_coordinate": _round(anchor),
            "far_point": (
                [_round(far[0]), _round(far[1])] if far is not None else None
            ),
        }
        terminations.append(payload)
        if kind == "extension_line":
            extension_lines.append(payload)
        if far is not None:
            far_points.append(far)
        if anchor is not None:
            anchors.append(anchor)
    return terminations, extension_lines, far_points, anchors


def _semantic_subject(
    mark_association: Mapping[str, Any] | None,
    *,
    property_name: str | None,
    element_type: str | None,
    identity_scope: str | None,
    note_binding: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """Return an existing explicit subject, or the value-dependent note binding.

    Only the printed-mark/profile/view-heading rules are value-independent. A
    size-note binding is preserved as existing evidence but is marked
    value-dependent because it pairs readings by their printed values.
    """

    if isinstance(mark_association, Mapping) and mark_association.get("status") == "associated":
        kind = str(mark_association.get("kind") or "")
        category = _MARKED_KINDS.get(kind)
        identifier = (
            str(mark_association.get("subject_identifier") or "").strip()
            or str(mark_association.get("mark") or "").strip()
        )
        prop = str(mark_association.get("property_name") or property_name or "").strip()
        scope = str(mark_association.get("identity_scope") or identity_scope or "").strip()
        if category and identifier and prop and scope:
            # GENERALIZATION-4E: a printed designation is a *type* label, not a
            # unique component instance. ``Flatstál t=6mm`` or ``RHS 70x70x4``
            # may describe many objects. When the existing leader rule supplies
            # the exact closed footprint it measured, that geometry is the
            # instance evidence. Two different footprints with the same label
            # therefore never share an identity, while the two principal
            # extents of the same footprint still do (direction remains part of
            # the identity key).
            footprint = mark_association.get("footprint")
            footprint_key = None
            if isinstance(footprint, Sequence) and len(footprint) == 4:
                try:
                    footprint_key = [
                        round(float(value), 1) for value in footprint
                    ]
                except (TypeError, ValueError):
                    footprint_key = None
            component_instance_key = (
                _stable_key(
                    "component-instance",
                    SUBJECT_BINDING_VERSION,
                    scope,
                    identifier,
                    *footprint_key,
                )
                if footprint_key is not None
                else None
            )
            identity_key = _stable_key(
                "semantic-subject",
                SUBJECT_BINDING_VERSION,
                identifier,
                prop,
                scope,
                str(mark_association.get("direction") or ""),
                *(
                    footprint_key
                    if kind == "leader_bound_component_designation"
                    and footprint_key is not None
                    else ()
                ),
            )
            return {
                "category": category,
                "identifier": identifier,
                "type_label": str(mark_association.get("mark") or identifier),
                "property": prop,
                "direction": mark_association.get("direction"),
                "identity_scope": scope,
                "instance_scope": (
                    "view_component_instance"
                    if kind == "leader_bound_component_designation"
                    and component_instance_key
                    else scope
                ),
                "component_instance_key": component_instance_key,
                "source": kind,
                "element_type": element_type,
                "value_independent": True,
                "identity_key": identity_key,
            }
    if isinstance(note_binding, Mapping) and note_binding.get("status") == "bound_local_type":
        prop = str(property_name or "").strip()
        element = str(note_binding.get("element_type") or element_type or "").strip()
        scope = str(note_binding.get("identity_scope") or identity_scope or "").strip()
        if prop and element:
            return {
                "category": SUBJECT_CATEGORY_NOTE_BOUND,
                "identifier": f"NOTE:{element}",
                "property": prop,
                "direction": None,
                "identity_scope": scope or "type_level_local_detail",
                "source": "printed_size_note",
                "element_type": element,
                "value_independent": False,
                "identity_key": _stable_key(
                    "semantic-subject-note",
                    SUBJECT_BINDING_VERSION,
                    element,
                    prop,
                ),
            }
    return None


def _measurement_semantic_subject(
    measurement_subject: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """Project an admitted generalized measurement subject onto stage E.

    The subject class is explicit. This function deliberately accepts only the
    subject classes this module knows how to describe at stage E; an unknown
    class stays evidence and never becomes an engineering property by accident.
    """

    if not isinstance(measurement_subject, Mapping):
        return None
    if str(measurement_subject.get("admission") or "") != ADMISSION_ADMITTED:
        return None
    if not bool(measurement_subject.get("value_independent")):
        return None
    subject_class = str(measurement_subject.get("subject_class") or "")
    if subject_class not in MEASUREMENT_SUBJECT_CATEGORIES:
        return None
    identifier = str(measurement_subject.get("identifier") or "").strip()
    prop = str(measurement_subject.get("property") or "").strip()
    identity_key = str(measurement_subject.get("identity_key") or "").strip()
    if not identifier or not prop or not identity_key:
        return None
    is_feature = subject_class == SUBJECT_CATEGORY_FEATURE_SPAN
    return {
        "category": subject_class,
        "identifier": identifier,
        "type_label": str(
            measurement_subject.get("type_label") or identifier
        ).strip(),
        "property": prop,
        "direction": measurement_subject.get("direction"),
        "identity_scope": str(
            measurement_subject.get("identity_scope")
            or (
                IDENTITY_SCOPE_PAGE_FEATURE_PAIR
                if is_feature
                else IDENTITY_SCOPE_PAGE_GRID_AXIS_PAIR
            )
        ),
        "source": str(
            measurement_subject.get("source")
            or (
                "native_feature_line_reconstruction"
                if is_feature
                else "native_grid_axis_classification"
            )
        ),
        "element_type": None,
        "value_independent": True,
        "identity_key": identity_key,
        "subject_class": subject_class,
        "measurement_subject_version": measurement_subject.get(
            "measurement_subject_version"
        ),
        "scope": measurement_subject.get("scope"),
        "cross_page_identity": measurement_subject.get("cross_page_identity"),
        "authority": measurement_subject.get("authority"),
        "comparison_admitted": False,
        "comparison_authority": (
            REASON_FEATURE_COMPARISON if is_feature else REASON_GRID_COMPARISON
        ),
    }


def _competing_spans(
    boundaries: Sequence[float] | None,
    alternatives: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Alternative candidate lines that also agree with an assigned scale.

    Only a different, scale-consistent boundary pair competes for the same
    printed value; farther candidates outside the local text window are not
    dragged in as "competition".
    """

    if boundaries is None or len(boundaries) != 2:
        return []
    low, high = sorted(float(value) for value in boundaries)
    competing: list[dict[str, Any]] = []
    for alternative in alternatives:
        if not isinstance(alternative, Mapping):
            continue
        if not bool(alternative.get("scale_agrees")):
            continue
        raw = alternative.get("boundaries")
        if not isinstance(raw, Sequence) or len(raw) != 2:
            continue
        try:
            alt_low, alt_high = sorted(float(value) for value in raw)
        except (TypeError, ValueError):
            continue
        if abs(alt_low - low) <= 0.5 and abs(alt_high - high) <= 0.5:
            continue
        competing.append(
            {
                "dimension_line": _round(alternative.get("dimension_line")),
                "boundaries": [_round(alt_low), _round(alt_high)],
                "boundary_basis": alternative.get("boundary_basis"),
                "declared_scale": alternative.get("declared_scale"),
                "scale_error": _round(alternative.get("scale_error"), 6),
                "reconstruction": alternative.get("reconstruction"),
            }
        )
    return competing


def cross_view_correspondence_payload(
    *,
    callout: Mapping[str, Any],
    target_subjects: Sequence[Mapping[str, Any]],
    source_subjects: Sequence[Mapping[str, Any]] = (),
    source_pointer: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the explicit stage-F cross-view evidence for one printed callout.

    The function separates three facts that must never be conflated:

    * the printed view relationship itself (source view -> target view);
    * the target component instance localized by the target view;
    * a same-property subject pair across the two views.

    A callout can admit the first without the third. A type label alone is not
    instance identity: the target must reduce to exactly one component instance
    (or there is no subject correspondence). No comparison is admitted here.
    """

    target_instances: dict[str, dict[str, Any]] = {}
    for subject in target_subjects:
        key = str(
            subject.get("component_instance_key")
            or subject.get("identity_key")
            or subject.get("annotation_key")
            or ""
        )
        entry = target_instances.setdefault(key, {**dict(subject), "properties": []})
        entry["properties"].append(
            {
                "annotation_key": subject.get("annotation_key"),
                "property": subject.get("property"),
                "direction": subject.get("direction"),
                "value": subject.get("value"),
                "unit": subject.get("unit"),
            }
        )
    target_ambiguous = len(target_instances) > 1

    source_instances: dict[str, dict[str, Any]] = {}
    for subject in source_subjects:
        key = str(
            subject.get("component_instance_key")
            or subject.get("identity_key")
            or subject.get("annotation_key")
            or ""
        )
        entry = source_instances.setdefault(key, {**dict(subject), "properties": []})
        entry["properties"].append(
            {
                "annotation_key": subject.get("annotation_key"),
                "property": subject.get("property"),
                "direction": subject.get("direction"),
                "value": subject.get("value"),
                "unit": subject.get("unit"),
            }
        )

    property_pairs: list[dict[str, Any]] = []
    type_match = False
    if len(target_instances) == 1 and len(source_instances) == 1:
        target = next(iter(target_instances.values()))
        source = next(iter(source_instances.values()))
        type_match = (
            str(source.get("category") or "") == str(target.get("category") or "")
            and bool(str(source.get("type_label") or "").strip())
            and str(source.get("type_label") or "").strip()
            == str(target.get("type_label") or "").strip()
        )
        if type_match:
            property_pairs.append(
                {
                    "category": target.get("category"),
                    "type_label": target.get("type_label"),
                    "source_property": source.get("property"),
                    "source_direction": source.get("direction"),
                    "source_value": source.get("value"),
                    "source_unit": source.get("unit"),
                    "target_property": target.get("property"),
                    "target_direction": target.get("direction"),
                    "target_value": target.get("value"),
                    "target_unit": target.get("unit"),
                    "same_property_and_direction": (
                        str(source.get("property") or "")
                        == str(target.get("property") or "")
                        and str(source.get("direction") or "")
                        == str(target.get("direction") or "")
                    ),
                }
            )

    pointer_status = (
        str(source_pointer.get("status") or "")
        if isinstance(source_pointer, Mapping)
        else ""
    )
    region_correspondence_admitted = False
    correspondence_scope = "view_only"

    if target_ambiguous:
        status = "withheld_target_has_competing_component_instances"
        reason = (
            "the target view contains more than one distinct component instance "
            "for the printed callout; the callout names the view, not one of the "
            "competing components"
        )
        qualified = False
    elif not target_instances:
        status = "withheld_target_has_no_admitted_component_instance"
        reason = (
            "the target view has no admitted stage-E component instance; a view "
            "relationship alone does not identify an engineering subject"
        )
        qualified = False
    elif source_pointer is None:
        # GENERALIZATION-4E behaviour, preserved for callers that do not supply
        # source-pointer geometry. The source subject was already selected by the
        # caller's proximity rule.
        if len(source_instances) != 1:
            status = "view_correspondence_admitted_subject_property_withheld"
            reason = (
                "the printed callout admits the view relationship, but the source "
                "view has no single admitted engineering subject at the callout "
                "pointer; the detail's component is localized, not the source "
                "property"
            )
            qualified = False
        elif not type_match:
            status = "withheld_source_and_target_components_differ"
            reason = (
                "the callout localizes one source and one target component, but "
                "their value-independent type identities differ; the shared view "
                "is not evidence that they are the same component"
            )
            qualified = False
        elif not property_pairs or not property_pairs[0].get("same_property_and_direction"):
            status = "view_and_component_correspondence_admitted_property_pair_withheld"
            reason = (
                "the callout localizes one source and one target component instance "
                "of the same type, but no compatible property/direction pair exists; "
                "the correspondence is not a comparison"
            )
            qualified = False
        else:
            status = "cross_view_subject_correspondence_admitted"
            reason = (
                "the printed callout, the source view's localized component instance "
                "and the target view's single component instance agree on type, "
                "property and direction without using the dimension value"
            )
            qualified = True
            region_correspondence_admitted = True
            correspondence_scope = "component_property"
    elif pointer_status in (SOURCE_POINTER_NO_POINTER, SOURCE_POINTER_NO_CONTACT):
        status = "view_correspondence_admitted_source_pointer_unlocalized"
        reason = (
            "the printed callout admits the view relationship, but its pointer tip "
            "does not reach native source drawing geometry; no source subject can "
            "be localized"
        )
        qualified = False
    elif pointer_status == SOURCE_POINTER_AMBIGUOUS:
        status = "withheld_source_pointer_has_competing_components"
        reason = (
            "the callout pointer reaches more than one competing closed source "
            "component; the view reference names the detail, not one of the "
            "competing components"
        )
        qualified = False
    else:
        # The pointer reaches native drawing geometry (one closed component or a
        # region). That admits region/assembly correspondence at most. A
        # same-instance subject still requires one source stage-E subject bound to
        # the same localized component, an equal value-independent type identity
        # and a compatible property/direction pair.
        region_correspondence_admitted = True
        if len(source_instances) == 0:
            status = "region_or_assembly_correspondence_admitted"
            correspondence_scope = "region_or_assembly"
            reason = (
                "the printed callout and its source pointer reach real source "
                "geometry, so the detail describes that source region or assembly; "
                "no single source component instance of the target's type is "
                "localized, so subject identity is withheld"
            )
            qualified = False
        elif len(source_instances) > 1:
            status = "withheld_source_has_competing_component_instances"
            correspondence_scope = "region_or_assembly"
            reason = (
                "more than one source component instance is bound to the localized "
                "region; the callout does not select one of them"
            )
            qualified = False
        elif not type_match:
            status = "withheld_source_and_target_components_differ"
            correspondence_scope = "region_or_assembly"
            reason = (
                "the pointer localizes a source component and the target view "
                "localizes a component, but their value-independent type identities "
                "differ; the shared view is not evidence that they are the same "
                "component"
            )
            qualified = False
        elif not property_pairs or not property_pairs[0].get("same_property_and_direction"):
            status = "view_and_component_correspondence_admitted_property_pair_withheld"
            correspondence_scope = "component"
            reason = (
                "the callout localizes one source and one target component instance "
                "of the same type, but no compatible property/direction pair exists; "
                "the correspondence is not a comparison"
            )
            qualified = False
        else:
            status = "cross_view_subject_correspondence_admitted"
            correspondence_scope = "component_property"
            reason = (
                "the printed callout, the source pointer's localized component "
                "instance and the target view's single component instance agree on "
                "type, property and direction without using the dimension value"
            )
            qualified = True

    return {
        "stage": STAGE_F,
        "qualified": qualified,
        "status": status,
        "reason": reason,
        "correspondence_scope": correspondence_scope,
        "correspondence_admitted": bool(qualified),
        "region_correspondence_admitted": bool(region_correspondence_admitted),
        "type_match": bool(type_match),
        "source_pointer_localization": (
            dict(source_pointer) if isinstance(source_pointer, Mapping) else None
        ),
        "view_relationship": {
            "admitted": True,
            "basis": str(callout.get("basis") or "printed_detail_callout"),
            "page_uid": callout.get("page_uid"),
            "label": callout.get("label"),
            "drawing_number": callout.get("drawing_number"),
            "source_view_key": callout.get("source_view_key"),
            "source_view_heading": callout.get("source_view_heading"),
            "target_view_key": callout.get("target_view_key"),
            "target_view_heading": callout.get("target_view_heading"),
            "callout_bbox": callout.get("callout_bbox"),
            "pointer_tip": callout.get("pointer_tip"),
            "evidence_origin": callout.get("evidence_origin") or "native",
            "printed_value_used_for_correspondence": False,
        },
        "subject_correspondence": {
            "admitted": qualified,
            "correspondence_scope": correspondence_scope,
            "source_pointer_status": pointer_status or None,
            "type_match": bool(type_match),
            "target_component_instances": [
                dict(item) for item in target_instances.values()
            ],
            "source_component_instances": [
                dict(item) for item in source_instances.values()
            ],
            "property_pairs": property_pairs,
            "target_ambiguous": target_ambiguous,
        },
        "comparison_admitted": False,
        "printed_value_used_for_correspondence": False,
        "required_evidence": (
            []
            if qualified
            else (
                ["a source component of the same value-independent type"]
                if pointer_status in (SOURCE_POINTER_NO_POINTER, SOURCE_POINTER_NO_CONTACT, SOURCE_POINTER_AMBIGUOUS)
                else [
                    "one source component instance of the target's type bound to the localized component",
                    "a compatible property and direction on both sides",
                ]
            )
        ),
    }



def build_subject_evidence(
    *,
    annotation_key: str,
    page_uid: str,
    printed_text: str | None,
    printed_value: float | None,
    orientation: str | None,
    coordinate_orientation: str | None,
    dimension_line: float | None,
    boundaries: Sequence[float] | None,
    span_pt: float | None,
    termination: Mapping[str, Any] | None,
    declared_scale_denominator: int | None,
    scale_error: float | None,
    scale_agreement: bool,
    view_key: str | None,
    view_assignment: str | None,
    view_scale_status: str | None,
    applicable_scales: Sequence[int],
    scale_authority: str | None,
    association: Mapping[str, Any] | None,
    mark_association: Mapping[str, Any] | None,
    mark_refusal: Mapping[str, Any] | None,
    member_profile_refusal: Mapping[str, Any] | None,
    note_binding: Mapping[str, Any] | None,
    property_name: str | None,
    element_type: str | None,
    identity_scope: str | None,
    alternatives: Sequence[Mapping[str, Any]],
    status: str | None,
    unit_status: str | None,
    coordinate_frame: str | None,
    page_rotation: int | None,
    evidence_origin: str | None = "native",
    leader_component_refusal: Mapping[str, Any] | None = None,
    measurement_subject: Mapping[str, Any] | None = None,
    geometry_first_qualified: bool = False,
) -> dict[str, Any]:
    """Build the persisted geometric-subject evidence for one annotation."""

    evidence_origin_value = str(evidence_origin or "native")
    geometry_first_value = bool(geometry_first_qualified)

    termination = termination if isinstance(termination, Mapping) else {}
    ends = tuple(termination.get("ends") or ())
    line_value = _round(dimension_line)
    boundary_values: list[float] | None = None
    if boundaries is not None and len(boundaries) == 2:
        boundary_values = sorted(float(value) for value in boundaries)

    terminations, extension_lines, far_points, anchors = _termination_payload(
        ends,
        line=float(dimension_line) if dimension_line is not None else None,
        coordinate_orientation=str(coordinate_orientation or orientation or "H"),
    )
    termination_count = len(terminations)

    # GENERALIZATION-4D: a stage-D span is *termination-bounded*. The recorded
    # stroke boundaries are the measured span, so each real termination's own
    # anchor coordinate must coincide with its boundary. Six real plumbing rows
    # paired a long crossing line 2.8 pt away from the recorded boundary while
    # the stroke span itself was correct; the extractor now ranks by anchor
    # distance, and this guard makes the evidence layer fail closed if a future
    # producer reintroduces the mismatch.
    termination_anchors_bound = False
    if boundary_values is not None and len(anchors) == 2:
        anchor_low, anchor_high = sorted(float(value) for value in anchors)
        termination_anchors_bound = (
            abs(anchor_low - boundary_values[0]) <= 1.0
            and abs(anchor_high - boundary_values[1]) <= 1.0
        )

    competing = _competing_spans(boundary_values, alternatives)

    stages: dict[str, dict[str, Any]] = {}

    qualified_a = printed_value is not None and bool(str(printed_text or "").strip())
    stages["A_printed_value_recognized"] = {
        "stage": STAGE_A,
        "qualified": qualified_a,
        "reason": (
            "a standalone dimension-like printed value was recognised"
            if qualified_a
            else "no standalone dimension-like printed value"
        ),
    }

    qualified_b = bool(
        qualified_a
        and line_value is not None
        and boundary_values is not None
        and termination_count == 2
        and span_pt is not None
        and float(span_pt) > 0.0
    )
    stages["B_dimension_line_and_terminations_qualified"] = {
        "stage": STAGE_B,
        "qualified": qualified_b,
        "terminations": termination_count,
        "termination_anchors": [_round(value) for value in anchors],
        "termination_anchors_bound": termination_anchors_bound,
        "boundary_basis": termination.get("boundary_basis"),
        "reason": (
            "a real dimension line and a real termination at both boundaries "
            "were located from native geometry"
            if qualified_b
            else "the dimension line or one/both terminations are not established"
        ),
    }

    qualified_c = bool(
        qualified_b
        and view_key
        and str(view_scale_status or "") == "explicit"
        and len(tuple(applicable_scales or ())) > 0
        and str(view_assignment or "") not in {
            "unknown",
            "ambiguous_view_boundary",
            "ambiguous_view_region",
        }
    )
    stages["C_view_membership_qualified"] = {
        "stage": STAGE_C,
        "qualified": qualified_c,
        "view_key": view_key,
        "view_assignment": view_assignment,
        "view_scale_status": view_scale_status,
        "applicable_scales": [int(value) for value in applicable_scales or ()],
        "scale_authority": scale_authority,
        "reason": (
            "the annotation belongs to exactly one view with an explicit printed "
            "scale declaration"
            if qualified_c
            else "the annotation is not bound to exactly one view with an explicit "
            "view-local scale"
        ),
    }

    denominator = (
        int(declared_scale_denominator)
        if declared_scale_denominator is not None
        else None
    )
    scale_agrees = bool(
        scale_agreement
        and scale_error is not None
        and float(scale_error) <= SCALE_AGREEMENT_TOLERANCE
    )
    qualified_d = bool(
        qualified_c
        and evidence_origin_value == "native"
        and (
            str(status or "") == "supported"
            or geometry_first_value
        )
        and len(anchors) == 2
        and termination_anchors_bound
        and (scale_agrees or geometry_first_value)
        and denominator is not None
        and denominator in {int(value) for value in applicable_scales or ()}
        and not competing
    )
    mm_per_pt = (
        MM_PER_PT_PER_SCALE * denominator
        if qualified_d and denominator is not None
        else None
    )
    span_mm = (
        float(span_pt) * mm_per_pt
        if qualified_d and span_pt is not None and mm_per_pt is not None
        else None
    )
    if qualified_d:
        stage_d_reason = (
            "the termination-bounded drawn span agrees with the assigned "
            "view-local printed scale; the span is recorded in points and "
            "millimetres"
            if scale_agrees
            else "the termination-bounded extent is independently fixed by "
            "text-layout/vector geometry; the printed value contradicts it at "
            "the declared scale, so the span is recorded without treating the "
            "number as the measurement"
        )
    elif competing:
        stage_d_reason = REASON_COMPETING_SPANS
    elif len(anchors) != 2 or not termination_anchors_bound:
        stage_d_reason = REASON_TERMINATION_BOUNDARY_MISMATCH
    elif evidence_origin_value != "native":
        stage_d_reason = REASON_NON_NATIVE
    elif str(status or "") != "supported":
        stage_d_reason = REASON_STATUS_NOT_QUALIFIED
    elif not qualified_c:
        stage_d_reason = REASON_VIEW_OR_SCALE
    elif denominator is None:
        stage_d_reason = REASON_SCALE_UNAVAILABLE
    else:
        stage_d_reason = REASON_SCALE_DISAGREEMENT
    stages["D_measured_geometric_span_established"] = {
        "stage": STAGE_D,
        "qualified": qualified_d,
        "span_pt": _round(span_pt),
        "span_mm": _round(span_mm, 3),
        "mm_per_pt": _round(mm_per_pt, 6),
        "scale_denominator": denominator,
        "scale_error": _round(scale_error, 6),
        "scale_agrees": scale_agrees,
        "printed_value_corroborated": bool(scale_agrees and not geometry_first_value),
        "geometry_first_qualified": geometry_first_value,
        "termination_anchors_bound": termination_anchors_bound,
        "boundary_basis": termination.get("boundary_basis"),
        "reason": stage_d_reason,
    }

    explicit_semantic = _semantic_subject(
        mark_association,
        property_name=property_name,
        element_type=element_type,
        identity_scope=identity_scope,
        note_binding=note_binding,
    )
    measurement_semantic = _measurement_semantic_subject(measurement_subject)
    subject_class = str(
        (measurement_subject or {}).get("subject_class") or ""
    )
    is_feature_subject = subject_class == SUBJECT_CATEGORY_FEATURE_SPAN
    semantic = explicit_semantic
    selected_measurement: dict[str, Any] | None = None
    competing_measurements: list[dict[str, Any]] = []
    if measurement_semantic is not None:
        candidate = dict(measurement_subject or {})
        if not qualified_d:
            candidate["admission"] = "withheld"
            candidate["admission_reason"] = (
                REASON_FEATURE_STAGE_D if is_feature_subject else REASON_GRID_STAGE_D
            )
            selected_measurement = candidate
        elif explicit_semantic is not None:
            candidate["admission"] = "withheld_competing_explicit_subject"
            candidate["admission_reason"] = (
                REASON_FEATURE_COMPETING_SUBJECT
                if is_feature_subject
                else REASON_GRID_COMPETING_SUBJECT
            )
            competing_measurements.append(candidate)
        else:
            semantic = measurement_semantic
            selected_measurement = candidate
    elif isinstance(measurement_subject, Mapping):
        # A refused or withheld classification is preserved as explicit evidence.
        selected_measurement = dict(measurement_subject)

    semantic_withheld_reason = None
    if semantic is None:
        semantic_withheld_reason = REASON_GENERIC_SUBJECT
    elif not semantic.get("value_independent"):
        semantic_withheld_reason = (
            "the only subject evidence is a value-paired printed size note; it is "
            "preserved as existing evidence but is not a value-independent "
            "engineering identity"
        )
    qualified_e = bool(
        qualified_d
        and semantic is not None
        and bool(semantic.get("value_independent"))
    )
    if qualified_e and semantic is not None and (
        str(semantic.get("category") or "") == SUBJECT_CATEGORY_GRID_AXIS_SPAN
    ):
        stage_e_reason = (
            "a native grid-axis classification binds this measured span to a "
            "value-independent grid-axis pair identity; the printed value is "
            "documentary and did not select or rank the subject"
        )
    elif qualified_e and semantic is not None and (
        str(semantic.get("category") or "") == SUBJECT_CATEGORY_FEATURE_SPAN
    ):
        stage_e_reason = (
            "both measured boundaries coincide with independently reconstructed "
            "native feature lines; the subject is the value-independent geometric "
            "spacing between those lines. No building-element class is asserted "
            "and the printed value did not select the feature lines"
        )
    else:
        stage_e_reason = (
            "an explicit existing subject rule binds this measured span to a "
            "value-independent identifier/property identity"
            if qualified_e
            else semantic_withheld_reason
        )
    stages["E_engineering_property_subject_qualified"] = {
        "stage": STAGE_E,
        "qualified": qualified_e,
        "subject_category": (
            semantic.get("category") if semantic else SUBJECT_CATEGORY_GENERIC
        ),
        "semantic_status": SEMANTIC_QUALIFIED if qualified_e else SEMANTIC_WITHHELD,
        "reason": stage_e_reason,
    }

    stages["F_cross_view_subject_correspondence_qualified"] = {
        "stage": STAGE_F,
        "qualified": False,
        "status": "not_established",
        "reason": REASON_CROSS_VIEW,
    }
    stages["G_comparison_admitted"] = {
        "stage": STAGE_G,
        "qualified": False,
        "comparison_admitted": False,
        "reason": REASON_COMPARISON,
    }

    stage = STAGE_A if qualified_a else None
    for candidate_stage, qualified in (
        (STAGE_B, qualified_b),
        (STAGE_C, qualified_b and qualified_c),
        (STAGE_D, qualified_d),
        (STAGE_E, qualified_e),
    ):
        if qualified:
            stage = candidate_stage
        else:
            break

    refusal_reason = None
    admission = ADMISSION_REFUSED
    if qualified_d:
        if competing:
            refusal_reason = REASON_COMPETING_SPANS
        else:
            admission = ADMISSION_ADMITTED
    elif not qualified_b:
        refusal_reason = REASON_LINE_OR_TERMINATION
    elif not qualified_c:
        refusal_reason = REASON_VIEW_OR_SCALE
    elif competing:
        refusal_reason = REASON_COMPETING_SPANS
    elif len(anchors) != 2 or not termination_anchors_bound:
        refusal_reason = REASON_TERMINATION_BOUNDARY_MISMATCH
    elif evidence_origin_value != "native":
        refusal_reason = REASON_NON_NATIVE
    elif str(status or "") != "supported":
        refusal_reason = REASON_STATUS_NOT_QUALIFIED
    elif denominator is None:
        refusal_reason = REASON_SCALE_UNAVAILABLE
    else:
        refusal_reason = REASON_SCALE_DISAGREEMENT

    identity_scope_value = (
        "view" if view_key else "page_unqualified"
    )
    identity_key = (
        _stable_key(
            "geometric-span",
            SUBJECT_BINDING_VERSION,
            page_uid,
            identity_scope_value,
            str(view_key or ""),
            str(coordinate_orientation or orientation or ""),
            str(coordinate_frame or ""),
            _round(boundary_values[0], 1) if boundary_values else None,
            _round(boundary_values[1], 1) if boundary_values else None,
            denominator if qualified_d else None,
        )
        if boundary_values is not None
        else None
    )

    competing_semantic = []
    for refusal, label in (
        (mark_refusal, "printed_element_mark"),
        (member_profile_refusal, "member_profile_designation"),
        (leader_component_refusal, "leader_bound_component_designation"),
    ):
        if isinstance(refusal, Mapping) and refusal.get("status") in {
            "ambiguous",
            "refused",
        }:
            competing_semantic.append(
                {
                    "kind": label,
                    "status": refusal.get("status"),
                    "marks": list(refusal.get("marks") or ()),
                    "reason": refusal.get("reason"),
                }
            )

    # GENERALIZATION-4D preparation, not correspondence: a qualified stage-E
    # subject may be *considered* for a cross-view relationship, but no
    # relationship is admitted here. The run must supply an independent
    # validated view/section relationship or a second value-independent
    # same-component subject. A matching printed label or an equal value is
    # never correspondence.
    if (
        qualified_e
        and semantic is not None
        and str(semantic.get("category") or "") == SUBJECT_CATEGORY_GRID_AXIS_SPAN
    ):
        cross_view_correspondence = {
            "stage": STAGE_F,
            "status": "withheld_grid_axis_cross_page_identity_not_established",
            "subject_class": SUBJECT_CATEGORY_GRID_AXIS_SPAN,
            "subject_identity_key": semantic.get("identity_key"),
            "observation_view_key": view_key,
            "page_uid": page_uid,
            "correspondence_admitted": False,
            "comparison_admitted": False,
            "required_evidence": [
                "an independently admitted cross-page grid-system correspondence "
                "covering both mounted axes",
                "and an accepted comparison-partner authority for the same "
                "canonical axis pair and orientation",
            ],
            "reason": REASON_GRID_CROSS_PAGE,
        }
    elif (
        qualified_e
        and semantic is not None
        and str(semantic.get("category") or "") == SUBJECT_CATEGORY_FEATURE_SPAN
    ):
        cross_view_correspondence = {
            "stage": STAGE_F,
            "status": "withheld_feature_span_cross_page_identity_not_established",
            "subject_class": SUBJECT_CATEGORY_FEATURE_SPAN,
            "subject_identity_key": semantic.get("identity_key"),
            "observation_view_key": view_key,
            "page_uid": page_uid,
            "correspondence_admitted": False,
            "comparison_admitted": False,
            "required_evidence": [
                "an independently validated view/section correspondence between "
                "the two observations",
                "and a comparison-partner authority for the same feature pair and "
                "property",
            ],
            "reason": REASON_FEATURE_CROSS_PAGE,
        }
    elif qualified_e and semantic is not None:
        cross_view_correspondence = {
            "stage": STAGE_F,
            "status": "withheld_no_validated_view_relationship",
            "subject_identity_key": semantic.get("identity_key"),
            "observation_view_key": view_key,
            "page_uid": page_uid,
            "correspondence_admitted": False,
            "comparison_admitted": False,
            "required_evidence": [
                "a validated printed section/detail callout between the two views",
                "or another independently admitted, value-independent "
                "same-component subject in the second view",
                "with compatible property type and direction and an independent "
                "local scale authority",
            ],
            "reason": (
                "stage E names one component within one view; this run does not "
                "contain an independent cross-view relationship for it. A shared "
                "printed label or an equal numerical value is not accepted as "
                "correspondence."
            ),
        }
    else:
        cross_view_correspondence = {
            "stage": STAGE_F,
            "status": "not_applicable_no_semantic_subject",
            "correspondence_admitted": False,
            "comparison_admitted": False,
            "reason": (
                "stage E is not qualified, so a cross-view correspondence "
                "cannot be prepared without inventing a subject"
            ),
        }

    return {
        "subject_binding_version": SUBJECT_BINDING_VERSION,
        "evidence_stage_version": EVIDENCE_STAGE_VERSION,
        "stage": stage,
        "stage_name": STAGE_NAMES.get(stage) if stage else None,
        "highest_stage": stage,
        "stages": stages,
        "cross_view_correspondence": cross_view_correspondence,
        "geometric_subject": {
            "subject_category": SUBJECT_CATEGORY_GENERIC,
            "semantic_status": SEMANTIC_QUALIFIED if qualified_e else SEMANTIC_WITHHELD,
            "value_independent": True,
            "identity_scope": identity_scope_value,
            "identity_key": identity_key,
            "page_uid": page_uid,
            "view_key": view_key,
            "evidence_origin": evidence_origin_value,
            "orientation": orientation,
            "coordinate_orientation": coordinate_orientation,
            "coordinate_frame": coordinate_frame,
            "page_rotation": page_rotation,
            "dimension_line": line_value,
            "measured_boundaries": (
                [_round(boundary_values[0]), _round(boundary_values[1])]
                if boundary_values
                else None
            ),
            "boundary_basis": termination.get("boundary_basis"),
            "stroke_span_pt": termination.get("stroke_span_pt"),
            "span_pt": _round(span_pt),
            "span_mm": _round(span_mm, 3),
            "mm_per_pt": _round(mm_per_pt, 6),
            "physical_measurement_status": (
                "scale_qualified_view_local" if qualified_d else "withheld_no_valid_scale"
            ),
            "terminations": terminations,
            "extension_lines": [
                {
                    "segment": item["segment"],
                    "far_point": item["far_point"],
                }
                for item in extension_lines
            ],
            "termination_anchors": [_round(value) for value in anchors],
            "far_points": [
                [_round(point[0]), _round(point[1])] for point in far_points
            ],
            "association": dict(association) if isinstance(association, Mapping) else None,
        },
        "semantic_subject": semantic,
        "measurement_subject": selected_measurement,
        "competing_measurement_subjects": competing_measurements,
        "competing_geometric_spans": competing,
        "competing_semantic_subjects": competing_semantic,
        "admission": admission,
        "admission_reason": refusal_reason,
        "documentary_status": status,
        "unit_status": unit_status,
        "printed_value_used_for_subject_selection": False,
        "comparison_admitted": False,
        "note": (
            "the printed value is recorded as documentary evidence; it never "
            "selects or ranks the geometric subject"
        ),
        "annotation_key": annotation_key,
    }


__all__ = [
    "SUBJECT_BINDING_VERSION",
    "EVIDENCE_STAGE_VERSION",
    "STAGE_A",
    "STAGE_B",
    "STAGE_C",
    "STAGE_D",
    "STAGE_E",
    "STAGE_F",
    "STAGE_G",
    "STAGE_NAMES",
    "SUBJECT_CATEGORY_GENERIC",
    "SUBJECT_CATEGORY_MARKED_ELEMENT",
    "SUBJECT_CATEGORY_MEMBER_PROFILE",
    "SUBJECT_CATEGORY_VIEW_OVERALL",
    "SUBJECT_CATEGORY_NOTE_BOUND",
    "SUBJECT_CATEGORY_GRID_AXIS_SPAN",
    "SUBJECT_CATEGORY_FEATURE_SPAN",
    "PROPERTY_GRID_SPAN_LENGTH",
    "PROPERTY_FEATURE_SPACING",
    "IDENTITY_SCOPE_PAGE_GRID_AXIS_PAIR",
    "IDENTITY_SCOPE_PAGE_FEATURE_PAIR",
    "MEASUREMENT_SUBJECT_CATEGORIES",
    "REASON_FEATURE_CROSS_PAGE",
    "REASON_FEATURE_COMPARISON",
    "REASON_FEATURE_COMPETING_SUBJECT",
    "REASON_FEATURE_STAGE_D",
    "ADMISSION_ADMITTED",
    "ADMISSION_REFUSED",
    "REASON_COMPETING_SPANS",
    "REASON_GRID_CROSS_PAGE",
    "REASON_GRID_COMPARISON",
    "build_subject_evidence",
    "termination_anchor",
    "extension_far_point",
]
