"""CORE 3A — bounded same-sheet cross-view type-level chain comparison.

This module is an *adapter*, not a second comparison engine. It reuses:

* the persisted, already-admitted tagged dimension chains (``dimension_chains``);
* the persisted drawing-view evidence (``drawing_views``) and the existing
  :class:`bim_engine.drawing_views.DrawingViewDetection` assignment rules;
* the existing :func:`bim_engine.skill_dimension.native_tagged_dimension_observations`
  value adapter and :func:`bim_engine.skill_dimension.compare_dimension_pairs`
  comparator.

The only new admission question is whether two readings of the **same explicit
element mark** on one sheet belong to two unambiguously identified views. That
is a genuine engineering question the page-level comparator cannot answer:
until now two different S2 cross-sections on one sheet were preserved but
quarantined as a same-page ambiguity (``skill_dimension._tagged_chain_dimensions``).

Safety boundaries (all fail closed):

* both views must be ``closed_frame`` regions from the persisted view evidence;
* the chain's tag bbox and footprint must both be fully inside the same view;
* both views must have a printed heading and an explicit, identical scale;
* the chain's own printed scale must be one of those view scales;
* the mark, element class, property and direction must be the existing admitted
  type-level subject; no new component or property is recognised;
* exactly one comparable reading per view and subject is required;
* the same page, unit basis and current chain-evidence provenance are required;
* an ambiguous/missing view assignment is a persisted refusal, never a finding.

A view reference (``view_references_view``) is deliberately **not** used as
subject identity: a navigation callout does not prove that two dimensions
describe the same engineering type. The explicit element mark does.
"""

from __future__ import annotations

import itertools
import json
import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .constants import (
    DIM_BASIS_NATIVE_TAGGED_CHAIN,
    DIM_BASIS_OCR_CORROBORATED_CHAIN,
    VALID_OK,
)
from .drawing_views import (
    DrawingView,
    DrawingViewDetection,
    ScaleDeclaration,
    UnitAuthority,
)
from .skill_dimension import (
    DimensionConflict,
    DimensionObservation,
    compare_dimension_pairs,
    dimension_subject,
    native_tagged_dimension_observations,
)
from .tagged_dimensions import (
    ELEMENT_TYPE_COLUMN,
    PROPERTY_DEPTH,
    PROPERTY_WIDTH,
    TAGGED_DIMENSION_EXTRACTOR_VERSION,
    UNIT_BASIS_PRINTED_MM,
    chain_evidence_compatibility,
)

#: Behavioural version of this adapter. A change to view admission, comparison
#: pairing or persisted evidence requires a new version.
#:
#: 1.1.0 (CORE 3A-R): pair evidence is oriented to the actual comparator pair
#: (never to an assumed view-key order), and same-mark candidates that are
#: quarantined by the chain extractor are recorded as coverage limitations
#: without becoming comparable evidence.
CROSS_VIEW_COMPARISON_VERSION = "1.1.0"

CROSS_VIEW_SCOPE = "same_sheet_distinct_views"
CROSS_VIEW_CORRESPONDENCE = "explicit_element_mark+same_sheet_distinct_views"
CROSS_VIEW_ASSIGNMENT = "closed_frame_containment"

_VIEW_MEMBERSHIP_TOLERANCE_PT = 0.5
_ALLOWED_PROPERTIES = frozenset({PROPERTY_WIDTH, PROPERTY_DEPTH})
_TYPE_LEVEL_PREFIX = "COLUMN TYPE "
_SCALE_RE = re.compile(r"1\s*:\s*(\d+)")


def _json(value: Any, default: Any) -> Any:
    if value is None:
        return default
    if isinstance(value, (list, dict)):
        return value
    try:
        return json.loads(str(value))
    except (TypeError, ValueError, json.JSONDecodeError):
        return default


def _box(value: Any) -> tuple[float, float, float, float] | None:
    if not value:
        return None
    try:
        box = tuple(float(v) for v in value)
    except (TypeError, ValueError):
        return None
    return box if len(box) == 4 else None


def _inside(
    inner: Sequence[float],
    outer: Sequence[float],
    tolerance: float = _VIEW_MEMBERSHIP_TOLERANCE_PT,
) -> bool:
    return (
        float(outer[0]) - tolerance <= float(inner[0])
        and float(outer[1]) - tolerance <= float(inner[1])
        and float(outer[2]) + tolerance >= float(inner[2])
        and float(outer[3]) + tolerance >= float(inner[3])
    )


def _scale_denominator(value: Any) -> int | None:
    match = _SCALE_RE.search(str(value or ""))
    if not match:
        return None
    try:
        denominator = int(match.group(1))
    except (TypeError, ValueError):
        return None
    return denominator if denominator > 0 else None


def _declaration(item: Mapping[str, Any]) -> ScaleDeclaration:
    return ScaleDeclaration(
        denominator=int(item.get("denominator") or 0),
        bbox=tuple(float(v) for v in (item.get("bbox") or (0, 0, 0, 0))),
        text=str(item.get("text") or ""),
        kind=str(item.get("kind") or "view_declaration"),
        heading=item.get("heading"),
        heading_bbox=_box(item.get("heading_bbox")),
        scope_kind=str(item.get("scope_kind") or "general"),
        references=tuple(str(v) for v in (item.get("references") or ())),
        evidence=dict(item.get("evidence") or {}),
    )


def _view(row: Mapping[str, Any]) -> DrawingView | None:
    region = _box(row.get("region"))
    heading_bbox = _box(row.get("heading_bbox"))
    anchor = region or heading_bbox
    if anchor is None:
        return None
    declarations = tuple(
        _declaration(item)
        for item in (_json(row.get("scale_declarations"), []) or [])
        if isinstance(item, Mapping)
    )
    try:
        applicable = tuple(int(v) for v in (row.get("applicable_scales") or ()))
    except (TypeError, ValueError):
        applicable = ()
    return DrawingView(
        view_key=str(row.get("view_key") or ""),
        page_uid=str(row.get("page_uid") or ""),
        index=int(row.get("view_index") or 0),
        heading=row.get("heading"),
        heading_bbox=heading_bbox,
        anchor_bbox=anchor,
        region=region,
        region_basis=str(row.get("region_basis") or ""),
        scope=str(row.get("scope") or "view"),
        scope_kind=str(row.get("scope_kind") or "general"),
        scale_declarations=declarations,
        applicable_scales=applicable,
        scale_status=str(row.get("scale_status") or "unresolved"),
        confidence=str(row.get("confidence") or "ambiguous"),
        references=tuple(str(v) for v in (row.get("references") or ())),
        detection_version=str(row.get("detection_version") or ""),
        evidence=dict(row.get("evidence") or {}),
    )


def _detection(
    db: Any, run_id: str, page_uid: str
) -> tuple[DrawingViewDetection | None, str | None]:
    try:
        rows = db.get_drawing_views(run_id, page_uid)
    except Exception:
        return None, "view_evidence_unavailable"
    views = tuple(view for view in (_view(dict(row)) for row in rows) if view)
    if len(views) < 2:
        return None, "fewer_than_two_views"
    page = db.conn.execute(
        "SELECT width_pt, height_pt FROM pages WHERE page_uid = ?", (page_uid,)
    ).fetchone()
    if page is None:
        return None, "page_geometry_missing"
    declarations = tuple(
        declaration for view in views for declaration in view.scale_declarations
    )
    return (
        DrawingViewDetection(
            page_uid=page_uid,
            views=views,
            declarations=declarations,
            unit_authority=UnitAuthority(unit=None, status="unresolved", evidence={}),
            page_width=float(page["width_pt"] or 0.0),
            page_height=float(page["height_pt"] or 0.0),
        ),
        None,
    )


@dataclass(frozen=True)
class ChainViewAssignment:
    chain_key: str
    view_key: str
    view_heading: str | None
    view_heading_bbox: tuple[float, float, float, float] | None
    view_region: tuple[float, float, float, float] | None
    applicable_scales: tuple[int, ...]
    tag_bbox: tuple[float, float, float, float]
    footprint: tuple[float, float, float, float]
    scale_denominator: int
    evidence: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": CROSS_VIEW_COMPARISON_VERSION,
            "chain_key": self.chain_key,
            "view_key": self.view_key,
            "view_heading": self.view_heading,
            "view_heading_bbox": (
                list(self.view_heading_bbox) if self.view_heading_bbox else None
            ),
            "view_region": list(self.view_region) if self.view_region else None,
            "applicable_scales": list(self.applicable_scales),
            "tag_bbox": list(self.tag_bbox),
            "footprint": list(self.footprint),
            "scale_denominator": self.scale_denominator,
            "assignment_basis": CROSS_VIEW_ASSIGNMENT,
            **dict(self.evidence),
        }


def chain_view_membership(
    detection: DrawingViewDetection,
    *,
    tag_bbox: Sequence[float] | None,
    footprint: Sequence[float] | None,
) -> tuple[DrawingView | None, str | None, Mapping[str, Any]]:
    """Resolve the one closed-frame view that contains the whole chain.

    This is the geometry-only part of :func:`assign_chain_to_view`. It is also
    used for *quarantined* candidate rows so a truthful coverage limitation can
    name the view that the rejected reading belongs to without admitting the
    reading. A center-only or nearest-view association is never used.
    """

    tag = _box(tag_bbox)
    print_box = _box(footprint)
    if tag is None or print_box is None:
        return None, "missing_chain_geometry", {}
    tag_assignment = detection.assignment_for(tag)
    footprint_assignment = detection.assignment_for(print_box)
    if tag_assignment.view_key is None or footprint_assignment.view_key is None:
        return None, "view_membership_unresolved", {
            "tag_assignment": tag_assignment.to_evidence(),
            "footprint_assignment": footprint_assignment.to_evidence(),
        }
    if tag_assignment.view_key != footprint_assignment.view_key:
        return None, "view_membership_conflict", {
            "tag_view_key": tag_assignment.view_key,
            "footprint_view_key": footprint_assignment.view_key,
        }
    if (
        tag_assignment.assignment != "frame_containment"
        or footprint_assignment.assignment != "frame_containment"
        or tag_assignment.status != "explicit"
        or footprint_assignment.status != "explicit"
    ):
        return None, "view_membership_not_closed_frame", {
            "tag_assignment": tag_assignment.to_evidence(),
            "footprint_assignment": footprint_assignment.to_evidence(),
        }
    view = next(
        (item for item in detection.views if item.view_key == tag_assignment.view_key),
        None,
    )
    if view is None:
        return None, "view_identity_missing", {}
    if (
        view.region_basis != "closed_frame"
        or view.region is None
        or len(view.region) != 4
    ):
        return None, "view_identity_incomplete", {
            "view_key": view.view_key,
            "region_basis": view.region_basis,
        }
    if not _inside(tag, view.region) or not _inside(print_box, view.region):
        return None, "chain_geometry_crosses_view_boundary", {
            "view_key": view.view_key,
            "view_region": list(view.region),
            "tag_bbox": list(tag),
            "footprint": list(print_box),
        }
    return view, None, {
        "tag_assignment_class": tag_assignment.assignment,
        "tag_scale_authority": tag_assignment.scale_authority,
        "footprint_assignment_class": footprint_assignment.assignment,
        "footprint_scale_authority": footprint_assignment.scale_authority,
    }


def assign_chain_to_view(
    detection: DrawingViewDetection,
    *,
    chain_key: str,
    tag_bbox: Sequence[float] | None,
    footprint: Sequence[float] | None,
    scale: Any,
) -> tuple[ChainViewAssignment | None, str | None, Mapping[str, Any]]:
    """Assign one persisted chain to exactly one closed-frame view.

    Both the explicit mark's printed bbox and the measured footprint must fall
    inside the same view region. A center-only or nearest-view association is
    never used. View identity (heading, explicit scale) and the chain's own
    scale are required before a chain becomes comparable.
    """

    view, problem, detail = chain_view_membership(
        detection, tag_bbox=tag_bbox, footprint=footprint
    )
    if view is None:
        return None, problem, detail
    if (
        view.region_basis != "closed_frame"
        or view.region is None
        or not view.heading
        or view.heading_bbox is None
        or view.scale_status != "explicit"
        or not view.applicable_scales
    ):
        return None, "view_identity_incomplete", {
            "view_key": view.view_key,
            "region_basis": view.region_basis,
            "scale_status": view.scale_status,
        }
    tag = _box(tag_bbox)
    print_box = _box(footprint)
    denominator = _scale_denominator(scale)
    if denominator is None:
        return None, "chain_scale_missing", {"view_key": view.view_key}
    if denominator not in view.applicable_scales:
        return None, "chain_scale_not_view_scale", {
            "view_key": view.view_key,
            "chain_scale": str(scale or ""),
            "view_scales": list(view.applicable_scales),
        }
    assert tag is not None and print_box is not None  # guaranteed by membership
    return (
        ChainViewAssignment(
            chain_key=chain_key,
            view_key=view.view_key,
            view_heading=view.heading,
            view_heading_bbox=view.heading_bbox,
            view_region=view.region,
            applicable_scales=view.applicable_scales,
            tag_bbox=tag,
            footprint=print_box,
            scale_denominator=denominator,
            evidence={
                **dict(detail),
                "view_region_basis": view.region_basis,
                "view_scope_kind": view.scope_kind,
            },
        ),
        None,
        {},
    )


@dataclass(frozen=True)
class CrossViewInputs:
    observations: tuple[DimensionObservation, ...]
    allowed_pairs: frozenset[frozenset[tuple[str, str]]]
    allowed_subject_pairs: frozenset[
        tuple[tuple[str, str, str], frozenset[tuple[str, str]]]
    ]
    pair_evidence: Mapping[
        tuple[str, str, str, str, str], Mapping[str, Any]
    ]
    refusals: tuple[Mapping[str, Any], ...]
    refusal_counts: Mapping[str, int]
    pages_considered: int
    pairs_considered: int
    #: Counts that keep the units of counting explicit (CORE 3A-R). A *view*
    #: is not a *view pair*, and a view pair is not an engineering property
    #: comparison. ``pairs_considered``/``pairs_admitted`` above keep the
    #: historical property-comparison meaning for compatibility.
    distinct_views: int = 0
    view_pairs_considered: int = 0
    quarantined_candidates: int = 0


def _chain_eligible(row: Mapping[str, Any], *, include_ocr: bool) -> bool:
    if str(row.get("extractor_version") or "") != TAGGED_DIMENSION_EXTRACTOR_VERSION:
        return False
    if str(row.get("validation_status") or "") != VALID_OK:
        return False
    if str(row.get("element_type") or "") != ELEMENT_TYPE_COLUMN:
        return False
    if str(row.get("unit") or "") != "mm":
        return False
    if str(row.get("unit_basis") or "") != UNIT_BASIS_PRINTED_MM:
        return False
    if str(row.get("property_name") or "") not in _ALLOWED_PROPERTIES:
        return False
    if not str(row.get("element_mark") or "").strip():
        return False
    chain = _json(row.get("chain_json"), None)
    compatible, _reason = chain_evidence_compatibility(chain)
    if not compatible:
        return False
    origin = str((chain or {}).get("evidence_origin") or "").strip().lower()
    if origin not in ("native", "ocr"):
        return False
    if origin == "ocr" and not include_ocr:
        return False
    return True


def _chain_candidate_shape(row: Mapping[str, Any], *, include_ocr: bool) -> bool:
    """Whether a persisted row could be a same-mark cross-view S-chain.

    This intentionally omits the two admission gates that can quarantine an
    otherwise real chain: a verified column class note and a printed mm
    declaration. A row that fails *those* gates is still relevant evidence for
    coverage when the same mark is present in another view; calling it absent
    would overstate engineering completeness.
    """

    if str(row.get("extractor_version") or "") != TAGGED_DIMENSION_EXTRACTOR_VERSION:
        return False
    if not str(row.get("element_mark") or "").strip():
        return False
    if str(row.get("unit") or "") != "mm":
        return False
    if str(row.get("property_name") or "") not in _ALLOWED_PROPERTIES:
        return False
    chain = _json(row.get("chain_json"), None)
    compatible, _reason = chain_evidence_compatibility(chain)
    if not compatible:
        return False
    origin = str((chain or {}).get("evidence_origin") or "").strip().lower()
    if origin not in ("native", "ocr"):
        return False
    if origin == "ocr" and not include_ocr:
        return False
    return True


def _supported(observation: DimensionObservation, *, include_ocr: bool) -> bool:
    admitted_bases = {DIM_BASIS_NATIVE_TAGGED_CHAIN}
    if include_ocr:
        admitted_bases.add(DIM_BASIS_OCR_CORROBORATED_CHAIN)
    if observation.basis not in admitted_bases:
        return False
    if observation.element_type != ELEMENT_TYPE_COLUMN:
        return False
    if observation.unit != "mm" or observation.unit_basis != UNIT_BASIS_PRINTED_MM:
        return False
    if observation.property_name not in _ALLOWED_PROPERTIES:
        return False
    if not str(observation.element_identifier or "").startswith(_TYPE_LEVEL_PREFIX):
        return False
    if "explicit_element_mark" not in str(observation.matching_basis or ""):
        return False
    if not observation.view_key:
        return False
    return True


def _admitted(observation: DimensionObservation, *, include_ocr: bool) -> bool:
    return _supported(observation, include_ocr=include_ocr) and (
        observation.validation_status == VALID_OK
    )


def _refusal(
    counts: dict[str, int],
    examples: list[Mapping[str, Any]],
    reason: str,
    **detail: Any,
) -> None:
    counts[reason] = counts.get(reason, 0) + 1
    if len(examples) < 20:
        examples.append({"reason": reason, **detail})


def _note_quarantined_candidates(
    *,
    page_uid: str,
    candidate_rows: Sequence[Mapping[str, Any]],
    admitted_observations: Sequence[DimensionObservation],
    refusal_counts: dict[str, int],
    refusal_examples: list[Mapping[str, Any]],
) -> int:
    """Record rejected same-mark candidates that would otherwise be invisible.

    A quarantined chain is *relevant* only when the same explicit mark and
    engineering property also occurs in a different identified view on the same
    sheet. That is the exact situation the cross-view rule attempted to compare
    and could not admit. An unrelated quarantined annotation (a different mark,
    or a mark present in only one view) does not limit an unrelated completed
    comparison.

    One limitation is emitted per ``(mark, property, validation_status)`` so the
    same missing note is not counted once per persisted chain row. A rejected
    row that merely duplicates an admitted reading in its own view is not a
    missing cross-view side and does not reduce coverage.
    """

    if not candidate_rows:
        return 0
    admitted_values: dict[tuple[str, str, str], list[float]] = {}
    admitted_views: dict[tuple[str, str], set[str]] = {}
    for observation in admitted_observations:
        mark = str((observation.evidence_geometry or {}).get("element_mark") or "")
        if not mark:
            continue
        admitted_values.setdefault(
            (mark, observation.property_name, str(observation.view_key)), []
        ).append(float(observation.value))
        admitted_views.setdefault((mark, observation.property_name), set()).add(
            str(observation.view_key)
        )
    grouped: dict[tuple[str, str], list[Mapping[str, Any]]] = {}
    for row in candidate_rows:
        grouped.setdefault(
            (str(row.get("element_mark") or ""), str(row.get("property_name") or "")),
            [],
        ).append(row)
    emitted = 0
    for (mark, property_name), group in sorted(grouped.items()):
        views = {str(row.get("view_key") or "") for row in group}
        views |= admitted_views.get((mark, property_name), set())
        if len(views) < 2:
            continue
        seen_status: set[str] = set()
        for row in sorted(
            group,
            key=lambda item: (
                str(item.get("view_key") or ""),
                str(item.get("chain_key") or ""),
            ),
        ):
            validation_status = str(row.get("validation_status") or "")
            if validation_status in seen_status:
                continue
            admitted_values_for_view = admitted_values.get(
                (mark, property_name, str(row.get("view_key") or "")), ()
            )
            if any(
                abs(admitted_value - float(row.get("value") or 0.0)) <= 1e-6
                for admitted_value in admitted_values_for_view
            ):
                continue
            seen_status.add(validation_status)
            _refusal(
                refusal_counts,
                refusal_examples,
                "quarantined_cross_view_candidate",
                page_uid=page_uid,
                element_mark=mark,
                property_name=property_name,
                view_keys=sorted(views),
                view_key=row.get("view_key"),
                chain_key=row.get("chain_key"),
                value=row.get("value"),
                validation_status=validation_status,
                validation_note=row.get("validation_note"),
                element_type=row.get("element_type"),
                unit_basis=row.get("unit_basis"),
            )
            emitted += 1
    return emitted


def build_cross_view_inputs(
    db: Any,
    run_id: str,
    *,
    page_uids: Sequence[str],
    source_identifier_by_page: Mapping[str, str | None],
    include_ocr: bool,
) -> CrossViewInputs:
    """Build the bounded same-sheet view-pair inputs (read-only)."""

    observations: list[DimensionObservation] = []
    allowed_pairs: set[frozenset[tuple[str, str]]] = set()
    allowed_subject_pairs: set[
        tuple[tuple[str, str, str], frozenset[tuple[str, str]]]
    ] = set()
    pair_evidence: dict[tuple[str, str, str, str, str], Mapping[str, Any]] = {}
    refusal_counts: dict[str, int] = {}
    refusal_examples: list[Mapping[str, Any]] = []
    pages_considered = 0
    pairs_considered = 0
    distinct_views: set[tuple[str, str]] = set()
    view_pairs_considered: set[
        tuple[str, frozenset[tuple[str, str]]]
    ] = set()
    quarantined_candidates = 0

    for page_uid in sorted(page_uids):
        detection, reason = _detection(db, run_id, page_uid)
        if detection is None:
            # No attempt was made; this is not a refusal of a supported pair.
            continue
        pages_considered += 1
        for view in detection.views:
            distinct_views.add((page_uid, view.view_key))
        try:
            rows = db.conn.execute(
                "SELECT * FROM dimension_chains WHERE run_id = ? AND page_uid = ? "
                "ORDER BY chain_key",
                (run_id, page_uid),
            ).fetchall()
        except Exception:
            _refusal(
                refusal_counts,
                refusal_examples,
                "chain_evidence_unavailable",
                page_uid=page_uid,
            )
            continue
        assignments: dict[str, ChainViewAssignment] = {}
        view_by_chain_key: dict[str, str] = {}
        rejected_candidates: list[dict[str, Any]] = []
        for raw in rows:
            row = dict(raw)
            chain_key = str(row.get("chain_key") or "")
            tag_bbox = _json(row.get("tag_bbox_json"), None)
            footprint = _json(row.get("footprint_json"), None)
            if not _chain_eligible(row, include_ocr=include_ocr):
                # Preserve the geometry membership of a rejected same-mark
                # candidate for truthful coverage; never admit it.
                if chain_key and _chain_candidate_shape(
                    row, include_ocr=include_ocr
                ):
                    view, _problem, _detail = chain_view_membership(
                        detection, tag_bbox=tag_bbox, footprint=footprint
                    )
                    if view is not None:
                        rejected_candidates.append(
                            {
                                "chain_key": chain_key,
                                "view_key": view.view_key,
                                "element_mark": str(
                                    row.get("element_mark") or ""
                                ),
                                "property_name": str(
                                    row.get("property_name") or ""
                                ),
                                "value": float(row.get("value") or 0.0),
                                "element_type": str(
                                    row.get("element_type") or ""
                                ),
                                "unit_basis": str(row.get("unit_basis") or ""),
                                "validation_status": str(
                                    row.get("validation_status") or ""
                                ),
                                "validation_note": str(
                                    row.get("validation_note") or ""
                                ),
                            }
                        )
                continue
            if not chain_key:
                _refusal(
                    refusal_counts,
                    refusal_examples,
                    "chain_identity_missing",
                    page_uid=page_uid,
                    element_mark=row.get("element_mark"),
                    property_name=row.get("property_name"),
                )
                continue
            assignment, problem, detail = assign_chain_to_view(
                detection,
                chain_key=chain_key,
                tag_bbox=tag_bbox,
                footprint=footprint,
                scale=row.get("scale"),
            )
            if assignment is None:
                _refusal(
                    refusal_counts,
                    refusal_examples,
                    problem or "view_membership_unresolved",
                    page_uid=page_uid,
                    chain_key=chain_key,
                    element_mark=row.get("element_mark"),
                    property_name=row.get("property_name"),
                    **dict(detail),
                )
                continue
            assignments[chain_key] = assignment
            view_by_chain_key[chain_key] = assignment.view_key

        all_page_observations: tuple[DimensionObservation, ...] = ()
        if assignments:
            all_page_observations = tuple(
                native_tagged_dimension_observations(
                    db,
                    run_id,
                    page_uid,
                    source_identifier_by_page.get(page_uid),
                    include_ocr=include_ocr,
                    view_by_chain_key=view_by_chain_key,
                )
            )
            for observation in all_page_observations:
                if (
                    _supported(observation, include_ocr=include_ocr)
                    and observation.validation_status != VALID_OK
                ):
                    _refusal(
                        refusal_counts,
                        refusal_examples,
                        "same_view_disagreement",
                        page_uid=page_uid,
                        view_key=observation.view_key,
                        element=observation.element_identifier,
                        property_name=observation.property_name,
                        validation_status=observation.validation_status,
                        validation_note=observation.validation_note,
                    )
        page_observations = tuple(
            observation
            for observation in all_page_observations
            if _admitted(observation, include_ocr=include_ocr)
        )
        observations.extend(page_observations)
        quarantined_candidates += _note_quarantined_candidates(
            page_uid=page_uid,
            candidate_rows=rejected_candidates,
            admitted_observations=page_observations,
            refusal_counts=refusal_counts,
            refusal_examples=refusal_examples,
        )
        if len(assignments) < 2:
            continue

        by_subject_view: dict[
            tuple[tuple[str, str, str], str], list[DimensionObservation]
        ] = {}
        for observation in page_observations:
            by_subject_view.setdefault(
                (dimension_subject(observation), str(observation.view_key)), []
            ).append(observation)
        subjects = sorted({subject for subject, _view in by_subject_view})
        for subject in subjects:
            views = sorted(
                {
                    view_key
                    for (candidate, view_key) in by_subject_view
                    if candidate == subject
                }
            )
            if len(views) < 2:
                continue
            anchor = views[0]
            anchor_values = by_subject_view.get((subject, anchor), [])
            if len(anchor_values) != 1:
                for other in views[1:]:
                    _refusal(
                        refusal_counts,
                        refusal_examples,
                        "multiple_readings_in_view",
                        page_uid=page_uid,
                        element=subject[0],
                        property=subject[1],
                        view_key=anchor,
                    )
                continue
            for other in views[1:]:
                pairs_considered += 1
                view_pairs_considered.add(
                    (
                        page_uid,
                        frozenset(
                            ((page_uid, anchor), (page_uid, other))
                        ),
                    )
                )
                other_values = by_subject_view.get((subject, other), [])
                if len(other_values) != 1:
                    _refusal(
                        refusal_counts,
                        refusal_examples,
                        "multiple_readings_in_view",
                        page_uid=page_uid,
                        element=subject[0],
                        property=subject[1],
                        view_key=other,
                    )
                    continue
                left, right = anchor_values[0], other_values[0]
                left_assignment = assignments.get(
                    str((left.evidence_geometry or {}).get("chain_key") or "")
                )
                right_assignment = assignments.get(
                    str((right.evidence_geometry or {}).get("chain_key") or "")
                )
                if left_assignment is None or right_assignment is None:
                    _refusal(
                        refusal_counts,
                        refusal_examples,
                        "chain_assignment_missing",
                        page_uid=page_uid,
                        element=subject[0],
                        property=subject[1],
                    )
                    continue
                if (
                    left_assignment.applicable_scales
                    != right_assignment.applicable_scales
                ):
                    _refusal(
                        refusal_counts,
                        refusal_examples,
                        "view_scale_incompatible",
                        page_uid=page_uid,
                        element=subject[0],
                        property=subject[1],
                        source_view=left_assignment.view_key,
                        target_view=right_assignment.view_key,
                    )
                    continue
                if (
                    left_assignment.scale_denominator
                    not in left_assignment.applicable_scales
                    or right_assignment.scale_denominator
                    not in right_assignment.applicable_scales
                ):
                    _refusal(
                        refusal_counts,
                        refusal_examples,
                        "chain_scale_not_view_scale",
                        page_uid=page_uid,
                        element=subject[0],
                        property=subject[1],
                    )
                    continue
                pair = frozenset(
                    (
                        (page_uid, left_assignment.view_key),
                        (page_uid, right_assignment.view_key),
                    )
                )
                allowed_pairs.add(pair)
                allowed_subject_pairs.add((subject, pair))
                key = (
                    page_uid,
                    subject[0],
                    subject[1],
                    left_assignment.view_key,
                    right_assignment.view_key,
                )
                pair_evidence[key] = {
                    "version": CROSS_VIEW_COMPARISON_VERSION,
                    "scope": CROSS_VIEW_SCOPE,
                    "correspondence_basis": CROSS_VIEW_CORRESPONDENCE,
                    "assignment_basis": CROSS_VIEW_ASSIGNMENT,
                    "page_uid": page_uid,
                    "element_identifier": left.element_identifier,
                    "property_name": left.property_name,
                    "direction": left.direction,
                    "source_view": left_assignment.to_dict(),
                    "target_view": right_assignment.to_dict(),
                    "shared_element_mark": str(
                        (left.evidence_geometry or {}).get("element_mark") or ""
                    ),
                    "source_chain_key": str(
                        (left.evidence_geometry or {}).get("chain_key") or ""
                    ),
                    "target_chain_key": str(
                        (right.evidence_geometry or {}).get("chain_key") or ""
                    ),
                    "unit_basis": left.unit_basis,
                    "unit": left.unit,
                    "applied_scale_denominator": (
                        left_assignment.scale_denominator
                    ),
                }

    return CrossViewInputs(
        observations=tuple(observations),
        allowed_pairs=frozenset(allowed_pairs),
        allowed_subject_pairs=frozenset(allowed_subject_pairs),
        pair_evidence=pair_evidence,
        refusals=tuple(refusal_examples),
        refusal_counts=dict(sorted(refusal_counts.items())),
        pages_considered=pages_considered,
        pairs_considered=pairs_considered,
        distinct_views=len(distinct_views),
        view_pairs_considered=len(view_pairs_considered),
        quarantined_candidates=quarantined_candidates,
    )


def _reorient_pair_evidence(evidence: Mapping[str, Any]) -> dict[str, Any]:
    """Return the same pair evidence oriented to the opposite comparator side.

    The persisted pair evidence is built from the selected *anchor* view
    (``views[0]`` by view key), while the authoritative comparator orders a
    subject group by value. When those orders differ, the evidence must be
    reversed as a whole: view identity, chain identity and the applied scale.
    Swapping only labels would leave ``source_chain_key`` attached to the wrong
    value.
    """

    out = dict(evidence)
    source_view = dict(out.get("source_view") or {})
    target_view = dict(out.get("target_view") or {})
    out["source_view"] = target_view
    out["target_view"] = source_view
    out["source_chain_key"] = str(evidence.get("target_chain_key") or "")
    out["target_chain_key"] = str(evidence.get("source_chain_key") or "")
    source_scale = target_view.get("scale_denominator")
    out["applied_scale_denominator"] = source_scale
    out["orientation"] = "comparator_pair"
    return out


def _evidence_matches_pair(
    evidence: Mapping[str, Any],
    a: DimensionObservation,
    b: DimensionObservation,
) -> bool:
    """Fail closed unless every side still names the requested evidence."""

    source_view = evidence.get("source_view") or {}
    target_view = evidence.get("target_view") or {}
    if str(source_view.get("view_key") or "") != str(a.view_key or ""):
        return False
    if str(target_view.get("view_key") or "") != str(b.view_key or ""):
        return False
    source_chain = str((a.evidence_geometry or {}).get("chain_key") or "")
    target_chain = str((b.evidence_geometry or {}).get("chain_key") or "")
    if source_chain and str(evidence.get("source_chain_key") or "") != source_chain:
        return False
    if target_chain and str(evidence.get("target_chain_key") or "") != target_chain:
        return False
    return True


@dataclass(frozen=True)
class CrossViewAnalysis:
    conflicts: tuple[DimensionConflict, ...]
    equal_pairs: tuple[tuple[DimensionObservation, DimensionObservation], ...]
    incompatible_pairs: tuple[
        tuple[DimensionObservation, DimensionObservation], ...
    ]
    pair_evidence: Mapping[tuple[str, str, str, str, str], Mapping[str, Any]]

    def evidence_for(
        self, a: DimensionObservation, b: DimensionObservation
    ) -> Mapping[str, Any]:
        """Evidence oriented exactly to ``(a, b)`` — never to a view-key order.

        ``a``/``b`` are the comparator's actual ``source``/``target``. The
        stored evidence may be anchor-oriented, so a reverse hit is reversed as
        a whole and then re-validated against both view keys and both chain
        keys. If neither orientation can be proven to match, no evidence is
        returned (the caller then produces no persisted claim).
        """

        subject = dimension_subject(a)
        key = (
            a.page_uid,
            subject[0],
            subject[1],
            str(a.view_key or ""),
            str(b.view_key or ""),
        )
        reverse = (
            b.page_uid,
            subject[0],
            subject[1],
            str(b.view_key or ""),
            str(a.view_key or ""),
        )
        for candidate, needs_swap in (
            (self.pair_evidence.get(key), False),
            (self.pair_evidence.get(reverse), True),
        ):
            if candidate is None:
                continue
            oriented = (
                _reorient_pair_evidence(candidate) if needs_swap else dict(candidate)
            )
            if _evidence_matches_pair(oriented, a, b):
                return oriented
        return {}


def _allowed_pair(a: DimensionObservation, b: DimensionObservation) -> bool:
    if a.page_uid != b.page_uid or not a.view_key or not b.view_key:
        return False
    return True


def compare_cross_view(inputs: CrossViewInputs) -> CrossViewAnalysis:
    """Run the existing comparator over the bounded same-sheet view pairs."""

    analysis = compare_dimension_pairs(
        inputs.observations,
        connected_pairs=frozenset(),
        same_page_view_pairs=inputs.allowed_pairs,
    )

    def allowed(a: DimensionObservation, b: DimensionObservation) -> bool:
        if not _allowed_pair(a, b):
            return False
        subject = dimension_subject(a)
        pair = frozenset(
            ((a.page_uid, str(a.view_key)), (b.page_uid, str(b.view_key)))
        )
        return (subject, pair) in inputs.allowed_subject_pairs

    return CrossViewAnalysis(
        conflicts=tuple(
            conflict
            for conflict in analysis.conflicts
            if allowed(conflict.source, conflict.target)
        ),
        equal_pairs=tuple(
            (a, b) for a, b in analysis.equal_pairs if allowed(a, b)
        ),
        incompatible_pairs=tuple(
            (a, b) for a, b in analysis.incompatible_pairs if allowed(a, b)
        ),
        pair_evidence=inputs.pair_evidence,
    )


__all__ = [
    "CROSS_VIEW_COMPARISON_VERSION",
    "CROSS_VIEW_SCOPE",
    "CROSS_VIEW_CORRESPONDENCE",
    "CROSS_VIEW_ASSIGNMENT",
    "ChainViewAssignment",
    "CrossViewInputs",
    "CrossViewAnalysis",
    "assign_chain_to_view",
    "chain_view_membership",
    "build_cross_view_inputs",
    "compare_cross_view",
]
