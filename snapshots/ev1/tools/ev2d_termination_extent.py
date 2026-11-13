"""EV-2D: rebuild the chain from the persisted extension-line geometry (read-only).

EV-2C concluded that the pre-typo extent is not persisted on the extent-shifted
planted typos. That looked only at ``candidate_selection.plausible_extents`` and
``alternatives_json``. The reviewer opened ``termination_json`` and found that a
stroke-basis row still persists the two real ``extension_line`` terminations with
full segment coordinates, and that those coordinates are the ones the identity
row measured between.

EV-2D therefore does three things, read-only and with counts only:

1. defines ``ends_extent(row)`` -- the two coordinates of the persisted
   ``termination_json.ends`` extension lines along the dimension axis (x for an
   H dimension, y for a V dimension), which is a copy of persisted geometry and
   never a function of the printed value;
2. applies it **uniformly** to every reconstructed row (falling back to the
   selected boundaries only when no such pair exists) and re-measures planted
   recall and untouched noise;
3. publishes a bounded verdict on the two untouched set-b signatures EV-2B/2C
   left unadjudicated (booleans, classes and buckets only).

Nothing is written back to any database. No PDF geometry is re-derived, no
production module is imported for its behaviour beyond the unchanged EV-2A
grouping replay, and every published number is a count, a class name, a boolean
or a bucket.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Mapping, Sequence

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import ev1b_harness as harness  # noqa: E402
import ev2a_chain_contradiction as ev2a  # noqa: E402
import ev2b_targeted_plants as ev2b  # noqa: E402
import ev2c_recover_drift as ev2c  # noqa: E402
from bim_engine.dimension_chain import LINE_TOLERANCE_PT  # noqa: E402

PHASE = "EV-2D"

#: Production's own extension-line perpendicularity tolerance
#: (``dimension_annotations._termination_anchor``): a real extension line is
#: vertical for an H dimension and horizontal for a V dimension within 0.6 pt.
ENDS_PERPENDICULAR_TOLERANCE_PT = 0.6
#: The phase's "equal to the selected boundaries" tolerance.
ENDS_MATCH_TOLERANCE_PT = 0.01

ENDS_AVAILABLE = "available"
ENDS_MISSING = "ends_missing"
ENDS_NOT_TWO_EXTENSION_LINES = "not_two_extension_lines"
ENDS_NOT_PERPENDICULAR = "not_perpendicular"
ENDS_ZERO_SPAN = "zero_span"
ENDS_REASONS = (
    ENDS_AVAILABLE,
    ENDS_MISSING,
    ENDS_NOT_TWO_EXTENSION_LINES,
    ENDS_NOT_PERPENDICULAR,
    ENDS_ZERO_SPAN,
)

#: Which frame the orientation used by the perpendicularity test came from.
FRAME_STORED = "coordinate_orientation"
FRAME_ROW_FALLBACK = "row_orientation"
FRAME_UNAVAILABLE = "unavailable"

#: Perpendicularity skew buckets for refused pairs (EV-2D-F step 3).
SKEW_NOT_APPLICABLE = "not_applicable"
SKEW_UNKNOWN = "unknown"
SKEW_LE_06 = "le_0_6_pt"
SKEW_06_TO_5 = "0_6_to_5_pt"
SKEW_OVER_5 = "over_5_pt"
SKEW_BUCKETS = (
    SKEW_NOT_APPLICABLE,
    SKEW_UNKNOWN,
    SKEW_LE_06,
    SKEW_06_TO_5,
    SKEW_OVER_5,
)

#: Extent-difference buckets for the faithfulness table.
DIFF_EQUAL = "eq_001"
DIFF_BUCKETS = (DIFF_EQUAL,) + ev2c.SHIFT_BUCKETS

#: Uniform-anchor application outcome.
ANCHOR_ENDS = "ends_extent"
ANCHOR_SELECTED = "selected_boundaries"


# ---------------------------------------------------------------------------
# ends_extent (pure; unit-tested)
# ---------------------------------------------------------------------------


def _object(value: Any) -> Mapping[str, Any]:
    return ev2a._object(value)


def _as_float(value: Any) -> float | None:
    return ev2a._as_float(value)


def _segment_anchor(segment: Mapping[str, Any], orientation: str) -> float | None:
    """The coordinate one extension line marks along the dimension axis.

    Mirrors ``dimension_annotations._termination_anchor`` exactly: an H
    dimension's extension line is vertical within 0.6 pt and its constant x is
    the boundary; a V dimension's extension line is horizontal within 0.6 pt and
    its constant y is the boundary.
    """

    x0 = _as_float(segment.get("x0"))
    y0 = _as_float(segment.get("y0"))
    x1 = _as_float(segment.get("x1"))
    y1 = _as_float(segment.get("y1"))
    if x0 is None or y0 is None or x1 is None or y1 is None:
        return None
    if orientation == "H":
        if abs(x1 - x0) > ENDS_PERPENDICULAR_TOLERANCE_PT:
            return None
        return x0
    if abs(y1 - y0) > ENDS_PERPENDICULAR_TOLERANCE_PT:
        return None
    return y0


def frame_orientation_with_source(
    row: Mapping[str, Any],
    term: Mapping[str, Any] | None = None,
) -> tuple[str | None, str]:
    """The orientation of the frame the segment coordinates live in.

    EV-2D read ``row["orientation"]``, which is the engineering/display
    orientation. The persisted segment coordinates are stored in the unrotated
    CropBox frame (``termination_json.coordinate_orientation``), exactly as
    ``dimension_annotations._termination_anchor`` receives it
    (``_LineCandidate.orientation = span.orientation``). On a rotated sheet the
    two differ and an H display dimension is measured along y, so the H test was
    applied to horizontal extension lines and they were mislabelled diagonal.
    """

    block = term if term is not None else _object(row.get("termination_json"))
    stored = str(block.get("coordinate_orientation") or "")
    if stored in ("H", "V"):
        return stored, FRAME_STORED
    row_orientation = str(row.get("orientation") or "")
    if row_orientation in ("H", "V"):
        return row_orientation, FRAME_ROW_FALLBACK
    return None, FRAME_UNAVAILABLE


def frame_orientation(row: Mapping[str, Any]) -> str | None:
    return frame_orientation_with_source(row)[0]


def _perpendicular_skew(segment: Mapping[str, Any], orientation: str) -> float | None:
    """How far an extension line deviates from the perpendicular the rule wants."""

    x0 = _as_float(segment.get("x0"))
    y0 = _as_float(segment.get("y0"))
    x1 = _as_float(segment.get("x1"))
    y1 = _as_float(segment.get("y1"))
    if x0 is None or y0 is None or x1 is None or y1 is None:
        return None
    return abs(x1 - x0) if orientation == "H" else abs(y1 - y0)


def skew_bucket(skew: float | None) -> str:
    if skew is None:
        return SKEW_UNKNOWN
    if skew <= ENDS_PERPENDICULAR_TOLERANCE_PT:
        return SKEW_LE_06
    if skew <= 5.0:
        return SKEW_06_TO_5
    return SKEW_OVER_5


def ends_extent_detail(
    row: Mapping[str, Any],
) -> tuple[tuple[float, float] | None, str, str, str]:
    """``(extent, reason, skew_bucket, frame_source)`` for the persisted ends.

    Value-free by construction: it reads only ``termination_json.ends`` segment
    coordinates and the stored-frame orientation that describes their frame.
    It refuses (never guesses) unless exactly two entries exist and both are
    ``extension_line`` terminations whose own constant coordinate lies on the
    dimension axis.
    """

    term = _object(row.get("termination_json"))
    if not term:
        return None, ENDS_MISSING, SKEW_NOT_APPLICABLE, FRAME_UNAVAILABLE
    orientation, frame_source = frame_orientation_with_source(row, term)
    ends = term.get("ends")
    if not isinstance(ends, list) or len(ends) != 2:
        return None, ENDS_MISSING, SKEW_NOT_APPLICABLE, frame_source
    if not all(
        isinstance(item, Mapping) and str(item.get("kind") or "") == "extension_line"
        for item in ends
    ):
        return None, ENDS_NOT_TWO_EXTENSION_LINES, SKEW_NOT_APPLICABLE, frame_source
    if orientation not in ("H", "V"):
        return None, ENDS_NOT_PERPENDICULAR, SKEW_UNKNOWN, frame_source
    anchors: list[float] = []
    worst: float | None = None
    for item in ends:
        segment = item.get("segment")
        if not isinstance(segment, Mapping):
            return None, ENDS_MISSING, SKEW_NOT_APPLICABLE, frame_source
        skew = _perpendicular_skew(segment, orientation)
        if skew is not None and (worst is None or skew > worst):
            worst = skew
        anchor = _segment_anchor(segment, orientation)
        if anchor is None:
            return None, ENDS_NOT_PERPENDICULAR, skew_bucket(worst), frame_source
        anchors.append(anchor)
    low, high = sorted(anchors)
    if high - low <= 0.0:
        return None, ENDS_ZERO_SPAN, skew_bucket(worst), frame_source
    return (low, high), ENDS_AVAILABLE, SKEW_NOT_APPLICABLE, frame_source


def ends_extent_with_reason(
    row: Mapping[str, Any],
) -> tuple[tuple[float, float] | None, str]:
    """The extent carried by the persisted termination geometry, with a reason."""

    extent, reason, _skew, _frame = ends_extent_detail(row)
    return extent, reason


def ends_extent(row: Mapping[str, Any]) -> tuple[float, float] | None:
    extent, _reason = ends_extent_with_reason(row)
    return extent


def diff_bucket(delta: float) -> str:
    size = abs(delta)
    if size <= ENDS_MATCH_TOLERANCE_PT:
        return DIFF_EQUAL
    return ev2c.shift_bucket(size)


def reading_with_ends(
    reading: ev2a.Reading,
    row: Mapping[str, Any] | None,
) -> tuple[ev2a.Reading, str]:
    """Apply ``ends_extent`` uniformly; fall back to the selected boundaries.

    The span is re-derived from the applied extent, because the classifer's
    geometric length must describe the same anchor set as the boundaries.
    """

    if row is None:
        return reading, ANCHOR_SELECTED
    extent = ends_extent(row)
    if extent is None:
        return reading, ANCHOR_SELECTED
    return (
        replace(
            reading,
            low=extent[0],
            high=extent[1],
            span_pt=float(extent[1] - extent[0]),
        ),
        ANCHOR_ENDS,
    )


def ends_readings(
    readings: Sequence[ev2a.Reading],
    row_by_key: Mapping[str, Mapping[str, Any]],
) -> tuple[list[ev2a.Reading], Counter]:
    """Every reading with its uniform ``ends_extent`` anchor (never conditional)."""

    out: list[ev2a.Reading] = []
    stats: Counter = Counter()
    for reading in readings:
        applied, anchor = reading_with_ends(reading, row_by_key.get(reading.annotation_key))
        out.append(applied)
        stats[anchor] += 1
    return out, stats


# ---------------------------------------------------------------------------
# Reconstruction with the uniform ends anchor
# ---------------------------------------------------------------------------


@dataclass
class EndsReconstruction:
    base_chains: list[ev2a.GeometricChain]
    ends_chains: list[ev2a.GeometricChain]
    base_refused: Counter
    ends_refused: Counter
    anchor_stats: Counter


def reconstruct_ends(
    readings: Sequence[ev2a.Reading],
    row_by_key: Mapping[str, Mapping[str, Any]],
) -> EndsReconstruction:
    base_chains, base_refused = ev2a.build_chains(readings)
    anchored, stats = ends_readings(readings, row_by_key)
    ends_chains, ends_refused = ev2a.build_chains(anchored)
    return EndsReconstruction(
        base_chains=base_chains,
        ends_chains=ends_chains,
        base_refused=base_refused,
        ends_refused=ends_refused,
        anchor_stats=stats,
    )


def chain_by_member_keys(
    chains: Sequence[ev2a.GeometricChain],
) -> dict[tuple[str, ...], ev2a.GeometricChain]:
    """Index chains by the member annotation keys (identity by membership)."""

    out: dict[tuple[str, ...], ev2a.GeometricChain] = {}
    for chain in chains:
        key = tuple(sorted(segment.annotation_key for segment in chain.segments))
        out.setdefault(key, chain)
    return out


def chain_containing(
    chains: Sequence[ev2a.GeometricChain], annotation_key: str
) -> ev2a.GeometricChain | None:
    return ev2c._chain_containing(chains, annotation_key)


def chain_class(chain: ev2a.GeometricChain | None) -> str:
    if chain is None:
        return "not_in_chain"
    return str(ev2a.classify_chain(chain)["chain_class"])


def signature_table(chains: Sequence[ev2a.GeometricChain]) -> dict[str, Any]:
    return ev2c._signature_table(chains)


def chain_class_transitions(
    base_chains: Sequence[ev2a.GeometricChain],
    ends_chains: Sequence[ev2a.GeometricChain],
) -> dict[str, int]:
    """Matched-by-membership chain class transitions (``before->after``)."""

    base_by_members = chain_by_member_keys(base_chains)
    ends_by_members = chain_by_member_keys(ends_chains)
    transitions: Counter = Counter()
    for key, base_chain in base_by_members.items():
        ends_chain = ends_by_members.get(key)
        if ends_chain is None:
            transitions[f"{chain_class(base_chain)}->chain_disappeared"] += 1
        else:
            transitions[f"{chain_class(base_chain)}->{chain_class(ends_chain)}"] += 1
    for key, ends_chain in ends_by_members.items():
        if key not in base_by_members:
            transitions[f"chain_appeared->{chain_class(ends_chain)}"] += 1
    return {key: int(value) for key, value in sorted(transitions.items())}


def contradicted_row_transitions(
    base_chains: Sequence[ev2a.GeometricChain],
    ends_chains: Sequence[ev2a.GeometricChain],
) -> dict[str, int]:
    """Class of every contradicted member before vs after the anchor change."""

    transitions: Counter = Counter()
    for base_chain in base_chains:
        before = chain_class(base_chain)
        for segment in base_chain.segments:
            if segment.corroboration != "contradicted":
                continue
            ends_chain = chain_containing(ends_chains, segment.annotation_key)
            transitions[f"{before}->{chain_class(ends_chain)}"] += 1
    return {key: int(value) for key, value in sorted(transitions.items())}


# ---------------------------------------------------------------------------
# Database reads
# ---------------------------------------------------------------------------


def read_run(data_root: Path) -> dict[str, Any]:
    return ev2c.read_run(data_root)


def readings_of(payload: Mapping[str, Any]) -> tuple[list[ev2a.Reading], dict[str, Mapping[str, Any]]]:
    return ev2c._readings(payload["rows"])


def inventory_entries(path: Path) -> dict[str, dict[str, Any]]:
    return ev2c._inventory_entries(path)


def native_entries(
    inventory: Mapping[str, Mapping[str, Any]],
) -> list[tuple[str, dict[str, Any]]]:
    return ev2c._native_entries(inventory)


def plants_of(path: Path) -> list[dict[str, Any]]:
    return ev2c._plants(path)


# ---------------------------------------------------------------------------
# Step 2 - faithfulness of the ends anchor
# ---------------------------------------------------------------------------


def faithfulness_counts(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Rows, keyed by ``boundary_basis``, where the ends extent is usable.

    EV-2D-F adds the frame scope (``row.orientation`` versus the stored
    ``termination_json.coordinate_orientation``) and the skew bucket of every
    pair the perpendicular rule refuses.
    """

    totals: Counter = Counter()
    by_basis: dict[str, Counter] = defaultdict(Counter)
    for row in rows:
        term = _object(row.get("termination_json"))
        basis = str(term.get("boundary_basis") or "none")
        totals["rows"] += 1
        by_basis[basis]["rows"] += 1
        stored = str(term.get("coordinate_orientation") or "")
        display = str(row.get("orientation") or "")
        mismatch = (
            stored in ("H", "V")
            and display in ("H", "V")
            and display != stored
        )
        if stored not in ("H", "V"):
            totals["frame_not_recorded"] += 1
            by_basis[basis]["frame_not_recorded"] += 1
        elif mismatch:
            totals["frame_mismatch"] += 1
            by_basis[basis]["frame_mismatch"] += 1
        else:
            totals["frame_same"] += 1
            by_basis[basis]["frame_same"] += 1
        extent, reason, skew, _frame = ends_extent_detail(row)
        if extent is None:
            totals[f"ends_{reason}"] += 1
            by_basis[basis][f"ends_{reason}"] += 1
            if mismatch:
                totals[f"frame_mismatch_{reason}"] += 1
                by_basis[basis][f"frame_mismatch_{reason}"] += 1
            if reason == ENDS_NOT_PERPENDICULAR:
                totals[f"skew_{skew}"] += 1
                by_basis[basis][f"skew_{skew}"] += 1
            continue
        totals["ends_available"] += 1
        by_basis[basis]["ends_available"] += 1
        if mismatch:
            totals["frame_mismatch_usable"] += 1
            by_basis[basis]["frame_mismatch_usable"] += 1
        selected = ev2c.selected_extent(row)
        if selected is None:
            totals["selected_missing"] += 1
            by_basis[basis]["selected_missing"] += 1
            continue
        left = diff_bucket(extent[0] - selected[0])
        right = diff_bucket(extent[1] - selected[1])
        span = diff_bucket((extent[1] - extent[0]) - (selected[1] - selected[0]))
        if left == DIFF_EQUAL and right == DIFF_EQUAL:
            totals["ends_equal_selected"] += 1
            by_basis[basis]["ends_equal_selected"] += 1
        else:
            totals["ends_differ"] += 1
            by_basis[basis]["ends_differ"] += 1
        totals[f"left_{left}"] += 1
        totals[f"right_{right}"] += 1
        totals[f"span_{span}"] += 1
    return {
        "totals": {key: int(value) for key, value in sorted(totals.items())},
        "by_basis": {
            basis: {key: int(value) for key, value in sorted(counter.items())}
            for basis, counter in sorted(by_basis.items())
        },
    }


def plant_anchor_identity(
    identity_row: Mapping[str, Any] | None,
    mutated_row: Mapping[str, Any] | None,
) -> str:
    """Do the identity and mutated rows carry the same ends coordinates?"""

    before = ends_extent(identity_row) if identity_row is not None else None
    after = ends_extent(mutated_row) if mutated_row is not None else None
    if before is None and after is None:
        return "both_unavailable"
    if before is None:
        return "identity_unavailable"
    if after is None:
        return "mutated_unavailable"
    if (
        abs(before[0] - after[0]) <= ENDS_MATCH_TOLERANCE_PT
        and abs(before[1] - after[1]) <= ENDS_MATCH_TOLERANCE_PT
    ):
        return "same"
    return "different"


def anchor_faithfulness(
    inventory_path: Path,
    ledger_paths: Mapping[str, Path],
    work_roots: Mapping[str, Path],
) -> dict[str, Any]:
    inventory = inventory_entries(inventory_path)
    families: dict[str, Any] = {}
    totals: Counter = Counter()
    for family, entry in native_entries(inventory):
        payload = read_run(Path(str(entry["data_root"])))
        if not payload.get("available"):
            continue
        block = faithfulness_counts(payload["rows"])
        families[family] = {
            "pages": int(payload["pages"]),
            "annotations": len(payload["rows"]),
            **block,
        }
        for key, value in block["totals"].items():
            totals[f"{key}"] += int(value)
        totals["families"] += 1
    plant_counts: Counter = Counter()
    plant_rows: list[dict[str, Any]] = []
    for phase in ("ev2a", "ev2b"):
        ledger_path = ledger_paths.get(phase)
        work_root = work_roots.get(phase)
        if ledger_path is None or work_root is None:
            continue
        contexts: dict[tuple[str, str], dict[str, Any]] = {}
        for position, plan in enumerate(plants_of(ledger_path)):
            family = str(plan["family"])
            key = (phase, family)
            if key not in contexts:
                contexts[key] = ev2c._batch_context(
                    Path(work_root) / family / "batch-00", phase
                )
            context = contexts[key]
            plant_counts["plants"] += 1
            entry: dict[str, Any] = {
                "phase": phase,
                "family": family,
                "position": position,
                "plan_class": str(plan.get("plan_class") or plan.get("magnitude") or ""),
            }
            if not context.get("available"):
                plant_counts["batch_unavailable"] += 1
                entry["anchor_identity"] = "batch_unavailable"
                plant_rows.append(entry)
                continue
            identity_annotation, mutated_annotation = ev2c._locate_annotations(plan, context)
            identity_row = ev2c._row_for(identity_annotation, context["identity"])
            mutated_row = ev2c._row_for(mutated_annotation, context["mutated"])
            anchor_identity = plant_anchor_identity(identity_row, mutated_row)
            plant_counts[anchor_identity] += 1
            entry["anchor_identity"] = anchor_identity
            if identity_row is not None and mutated_row is not None:
                entry["drift"] = str(
                    ev2b.classify_drift(
                        identity_row,
                        mutated_row,
                        str(plan.get("old_text") or ""),
                        str(plan.get("new_text") or ""),
                    )["drift"]
                )
            plant_rows.append(entry)
    return {
        "step": "2_ends_anchor_faithfulness",
        "families": families,
        "totals": {key: int(value) for key, value in sorted(totals.items())},
        "plant_identity_vs_mutated_ends": {
            key: int(value) for key, value in sorted(plant_counts.items())
        },
        "plant_rows": plant_rows,
        "statement": (
            "ends_extent is a copy of persisted native termination geometry: it "
            "never reads the printed value, and on every plant whose anchor set "
            "exists on both rows the identity and mutated rows carry the same "
            "two coordinates"
        ),
    }


# ---------------------------------------------------------------------------
# Step 4a - planted recall with the uniform ends anchor
# ---------------------------------------------------------------------------


def _plant_reasons(chain: ev2a.GeometricChain | None) -> list[str]:
    if chain is None:
        return ["not_in_chain"]
    block = ev2a.classify_chain(chain)
    return list(block["reasons"]) or [str(block["chain_class"])]


def planted_ends(
    ledger_paths: Mapping[str, Path],
    work_roots: Mapping[str, Path],
) -> dict[str, Any]:
    per_plant: list[dict[str, Any]] = []
    totals: Counter = Counter()
    by_family: dict[str, Counter] = defaultdict(Counter)
    by_drift: dict[str, Counter] = defaultdict(Counter)
    for phase in ("ev2a", "ev2b"):
        ledger_path = ledger_paths.get(phase)
        work_root = work_roots.get(phase)
        if ledger_path is None or work_root is None:
            continue
        contexts: dict[tuple[str, str], dict[str, Any]] = {}
        for position, plan in enumerate(plants_of(ledger_path)):
            family = str(plan["family"])
            key = (phase, family)
            if key not in contexts:
                contexts[key] = ev2c._batch_context(
                    Path(work_root) / family / "batch-00", phase
                )
            context = contexts[key]
            entry: dict[str, Any] = {
                "phase": phase,
                "family": family,
                "position": position,
                "plan_class": str(plan.get("plan_class") or plan.get("magnitude") or ""),
            }
            totals["plants"] += 1
            by_family[family]["plants"] += 1
            if not context.get("available"):
                entry["status"] = "batch_unavailable"
                per_plant.append(entry)
                totals["batch_unavailable"] += 1
                continue
            identity_annotation, mutated_annotation = ev2c._locate_annotations(plan, context)
            identity_row = ev2c._row_for(identity_annotation, context["identity"])
            mutated_row = ev2c._row_for(mutated_annotation, context["mutated"])
            if identity_row is None or mutated_row is None:
                entry["status"] = "row_missing"
                per_plant.append(entry)
                totals["row_missing"] += 1
                continue
            drift = ev2b.classify_drift(
                identity_row,
                mutated_row,
                str(plan.get("old_text") or ""),
                str(plan.get("new_text") or ""),
            )
            entry["drift"] = str(drift["drift"])
            entry["ends_identity_vs_mutated"] = plant_anchor_identity(
                identity_row, mutated_row
            )
            identity_extent, identity_reason, identity_skew, identity_frame = (
                ends_extent_detail(identity_row)
            )
            mutated_extent, mutated_reason, mutated_skew, mutated_frame = (
                ends_extent_detail(mutated_row)
            )
            entry["identity_ends_reason"] = identity_reason
            entry["mutated_ends_reason"] = mutated_reason
            entry["identity_frame_source"] = identity_frame
            entry["mutated_frame_source"] = mutated_frame
            if identity_reason == ENDS_NOT_PERPENDICULAR:
                entry["identity_skew"] = identity_skew
            if mutated_reason == ENDS_NOT_PERPENDICULAR:
                entry["mutated_skew"] = mutated_skew
            excluded: Counter = Counter()
            entry["mutated_reading_present"] = (
                ev2a.reading_from_row(mutated_row, excluded) is not None
            )
            entry["mutated_reading_excluded"] = (
                sorted(excluded)[0] if excluded else None
            )
            identity_chain = context["identity"]["chain_by_key"].get(
                str(identity_annotation["annotation_key"])
            )
            identity_class = chain_class(identity_chain)
            entry["identity_class"] = identity_class
            eligible = identity_class == ev2a.CHAIN_ALL_MEMBERS_AGREE
            entry["eligible"] = bool(eligible)
            if eligible:
                totals["eligible"] += 1
                by_family[family]["eligible"] += 1

            payload = context["mutated"]
            readings = payload["readings"]
            row_by_key = payload["row_by_key"]
            reconstruction = reconstruct_ends(readings, row_by_key)
            mutated_key = str(mutated_annotation["annotation_key"])
            base_chain = chain_containing(reconstruction.base_chains, mutated_key)
            ends_chain = chain_containing(reconstruction.ends_chains, mutated_key)
            base_class = chain_class(base_chain)
            ends_class = chain_class(ends_chain)
            entry["base_chain_class"] = base_class
            entry["ends_chain_class"] = ends_class
            entry["base_signature"] = base_class == ev2a.CHAIN_SIGNATURE
            entry["ends_signature"] = ends_class == ev2a.CHAIN_SIGNATURE
            entry["ends_reasons"] = _plant_reasons(ends_chain)
            entry["mutated_row_has_ends"] = mutated_extent is not None
            entry["identity_row_has_ends"] = identity_extent is not None
            totals["base_signature_all"] += int(entry["base_signature"])
            totals["ends_signature_all"] += int(entry["ends_signature"])
            by_family[family]["base_signature_all"] += int(entry["base_signature"])
            by_family[family]["ends_signature_all"] += int(entry["ends_signature"])
            by_drift[entry["drift"]]["plants"] += 1
            by_drift[entry["drift"]]["base_signature"] += int(entry["base_signature"])
            by_drift[entry["drift"]]["ends_signature"] += int(entry["ends_signature"])
            if not entry["ends_signature"]:
                by_drift[entry["drift"]]["ends_miss"] += 1
            if eligible:
                totals["eligible_base_signature"] += int(entry["base_signature"])
                totals["eligible_ends_signature"] += int(entry["ends_signature"])
                by_family[family]["eligible_base_signature"] += int(entry["base_signature"])
                by_family[family]["eligible_ends_signature"] += int(entry["ends_signature"])
                if not entry["ends_signature"]:
                    by_family[family]["eligible_ends_miss"] += 1
                    if mutated_extent is None:
                        miss = f"member_ends_{mutated_reason}"
                        if mutated_reason == ENDS_NOT_PERPENDICULAR:
                            miss = f"{miss}_{mutated_skew}"
                    else:
                        miss = f"chain_class_{ends_class}"
                    totals[f"eligible_miss_{miss}"] += 1
                    by_family[family][f"eligible_miss_{miss}"] += 1
                row = row_by_key.get(mutated_key)
                for gate in ev2c.GATES:
                    require_plausible, require_stable = ev2c.gate_flags(gate)
                    passed = ev2c.gate_passes(
                        row,
                        require_plausible_one=require_plausible,
                        require_stable=require_stable,
                    )
                    if passed:
                        totals[f"eligible_gate_pass_{gate}"] += 1
                    if passed and entry["ends_signature"]:
                        totals[f"eligible_ends_signature_with_gate_{gate}"] += 1
            per_plant.append(entry)
    return {
        "step": "4a_planted_recall_ends_anchor",
        "totals": {key: int(value) for key, value in sorted(totals.items())},
        "by_family": {
            family: {key: int(value) for key, value in sorted(counter.items())}
            for family, counter in sorted(by_family.items())
        },
        "by_drift": {
            drift: {key: int(value) for key, value in sorted(counter.items())}
            for drift, counter in sorted(by_drift.items())
        },
        "plants": per_plant,
    }


# ---------------------------------------------------------------------------
# Step 4b/4c - untouched noise, class transitions, targetable population
# ---------------------------------------------------------------------------


def targetable_census(
    chains: Sequence[ev2a.GeometricChain],
    row_by_key: Mapping[str, Mapping[str, Any]],
    reading_by_key: Mapping[str, ev2a.Reading],
) -> Counter:
    stats: Counter = Counter()
    for chain in chains:
        if not ev2b.chain_is_targetable(chain):
            continue
        stats["agree_chains"] += 1
        members = ev2b.targetable_members(chain, row_by_key, reading_by_key)
        if members:
            stats["chains_with_targetable_member"] += 1
            stats["targetable_members"] += len(members)
        stats["agree_chain_members"] += len(chain.segments)
    return stats


def unmutated_ends(inventory_path: Path) -> dict[str, Any]:
    inventory = inventory_entries(inventory_path)
    families: list[dict[str, Any]] = []
    totals: Counter = Counter()
    gate_totals: dict[str, Counter] = {gate: Counter() for gate in ev2c.GATES}
    transitions: dict[str, Counter] = defaultdict(Counter)
    row_transitions: Counter = Counter()
    set_b_signatures: dict[str, Any] = {}
    for family, entry in native_entries(inventory):
        payload = read_run(Path(str(entry["data_root"])))
        if not payload.get("available"):
            continue
        readings, row_by_key = readings_of(payload)
        reconstruction = reconstruct_ends(readings, row_by_key)
        base = signature_table(reconstruction.base_chains)
        ends = signature_table(reconstruction.ends_chains)
        ends_applied_readings, _stats = ends_readings(readings, row_by_key)
        ends_reading_by_key = {item.annotation_key: item for item in ends_applied_readings}
        targetable_base = targetable_census(
            reconstruction.base_chains, row_by_key, {r.annotation_key: r for r in readings}
        )
        targetable_ends = targetable_census(
            reconstruction.ends_chains, row_by_key, ends_reading_by_key
        )
        gate_block: dict[str, Any] = {}
        for gate in ev2c.GATES:
            require_plausible, require_stable = ev2c.gate_flags(gate)
            base_gate = ev2c.gate_summary(
                reconstruction.base_chains,
                row_by_key,
                require_plausible_one=require_plausible,
                require_stable=require_stable,
            )
            ends_gate = ev2c.gate_summary(
                reconstruction.ends_chains,
                row_by_key,
                require_plausible_one=require_plausible,
                require_stable=require_stable,
            )
            gate_block[gate] = {
                "base_signature": base_gate["signature"],
                "base_surviving": base_gate["surviving"],
                "ends_signature": ends_gate["signature"],
                "ends_surviving": ends_gate["surviving"],
            }
            gate_totals[gate]["base_signature"] += base_gate["signature"]
            gate_totals[gate]["base_surviving"] += base_gate["surviving"]
            gate_totals[gate]["ends_signature"] += ends_gate["signature"]
            gate_totals[gate]["ends_surviving"] += ends_gate["surviving"]
        chain_pairs = chain_class_transitions(
            reconstruction.base_chains, reconstruction.ends_chains
        )
        row_pairs = contradicted_row_transitions(
            reconstruction.base_chains, reconstruction.ends_chains
        )
        for key, value in chain_pairs.items():
            transitions[family][key] += value
        for key, value in row_pairs.items():
            row_transitions[key] += value
        pages = int(payload["pages"])
        block = {
            "family": family,
            "pages": pages,
            "annotations": len(payload["rows"]),
            "readings_included": len(readings),
            "anchor_application": {
                key: int(value)
                for key, value in sorted(reconstruction.anchor_stats.items())
            },
            "reconstructed_chains_base": len(reconstruction.base_chains),
            "reconstructed_chains_ends": len(reconstruction.ends_chains),
            "base": base,
            "ends": ends,
            "ends_duplicate_of_base": ends["by_class"] == base["by_class"],
            "base_signature_per_100_sheets": (
                round(base["signature"] / pages * 100.0, 3) if pages else None
            ),
            "ends_signature_per_100_sheets": (
                round(ends["signature"] / pages * 100.0, 3) if pages else None
            ),
            "chain_class_transitions": chain_pairs,
            "contradicted_row_class_transitions": row_pairs,
            "targetable": {
                "base": {key: int(value) for key, value in sorted(targetable_base.items())},
                "ends": {key: int(value) for key, value in sorted(targetable_ends.items())},
            },
            "gates": gate_block,
            "base_refused": {
                key: int(value) for key, value in sorted(reconstruction.base_refused.items())
            },
            "ends_refused": {
                key: int(value) for key, value in sorted(reconstruction.ends_refused.items())
            },
        }
        families.append(block)
        totals["families"] += 1
        totals["pages"] += pages
        totals["annotations"] += len(payload["rows"])
        totals["readings_included"] += len(readings)
        totals["base_signature"] += base["signature"]
        totals["ends_signature"] += ends["signature"]
        totals["base_chains"] += len(reconstruction.base_chains)
        totals["ends_chains"] += len(reconstruction.ends_chains)
        totals["ends_anchor_applied"] += int(
            reconstruction.anchor_stats.get(ANCHOR_ENDS, 0)
        )
        totals["selected_fallback"] += int(
            reconstruction.anchor_stats.get(ANCHOR_SELECTED, 0)
        )
        totals["targetable_base_members"] += int(targetable_base["targetable_members"])
        totals["targetable_ends_members"] += int(targetable_ends["targetable_members"])
        totals["targetable_base_chains"] += int(targetable_base["chains_with_targetable_member"])
        totals["targetable_ends_chains"] += int(targetable_ends["chains_with_targetable_member"])
        if family == "set-b":
            set_b_signatures = {
                "base_signature": base["signature"],
                "ends_signature": ends["signature"],
                "gates": {
                    gate: {
                        "base_surviving": gate_block[gate]["base_surviving"],
                        "ends_surviving": gate_block[gate]["ends_surviving"],
                    }
                    for gate in ev2c.GATES
                },
            }
    return {
        "step": "4b_unmutated_noise_ends_anchor",
        "families": families,
        "totals": {
            "families": int(totals["families"]),
            "pages": int(totals["pages"]),
            "annotations": int(totals["annotations"]),
            "readings_included": int(totals["readings_included"]),
            "base_signature": int(totals["base_signature"]),
            "ends_signature": int(totals["ends_signature"]),
            "base_chains": int(totals["base_chains"]),
            "ends_chains": int(totals["ends_chains"]),
            "ends_anchor_applied": int(totals["ends_anchor_applied"]),
            "selected_fallback": int(totals["selected_fallback"]),
            "targetable_base_members": int(totals["targetable_base_members"]),
            "targetable_ends_members": int(totals["targetable_ends_members"]),
            "targetable_base_chains": int(totals["targetable_base_chains"]),
            "targetable_ends_chains": int(totals["targetable_ends_chains"]),
            "base_signature_per_100_sheets": (
                round(totals["base_signature"] / totals["pages"] * 100.0, 3)
                if totals["pages"]
                else None
            ),
            "ends_signature_per_100_sheets": (
                round(totals["ends_signature"] / totals["pages"] * 100.0, 3)
                if totals["pages"]
                else None
            ),
        },
        "gates": {
            gate: {key: int(value) for key, value in sorted(counter.items())}
            for gate, counter in gate_totals.items()
        },
        "chain_class_transitions": {
            family: {key: int(value) for key, value in sorted(counter.items())}
            for family, counter in sorted(transitions.items())
        },
        "contradicted_row_class_transitions": {
            key: int(value) for key, value in sorted(row_transitions.items())
        },
        "set_b_signatures": set_b_signatures,
    }


# ---------------------------------------------------------------------------
# Owner-requested verdict on the two untouched set-b signatures
# ---------------------------------------------------------------------------


def _agreement_bucket(lhs: float, rhs: float, *, reference: float) -> str:
    if reference <= 0:
        return "na"
    ratio = abs(lhs - rhs) / reference
    if ratio <= 0.005:
        return "le_0_5pct"
    if ratio <= 0.01:
        return "le_1pct"
    if ratio <= 0.02:
        return "le_2pct"
    if ratio <= 0.05:
        return "le_5pct"
    return "over_5pct"


def _plausible_class(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, int):
        return "not_recorded"
    if value <= 0:
        return "none"
    if value == 1:
        return "one"
    return "two_or_more"


def _row_class(row: Mapping[str, Any]) -> dict[str, Any]:
    evidence = _object(row.get("evidence_json"))
    selection = _object(evidence.get("candidate_selection"))
    corroboration = _object(evidence.get("measurement_corroboration"))
    term = _object(row.get("termination_json"))
    relative = _as_float(corroboration.get("relative_error_ratio"))
    extent, reason, skew, frame_source = ends_extent_detail(row)
    block: dict[str, Any] = {
        "status": str(row.get("status") or ""),
        "corroboration": str(corroboration.get("status") or "absent"),
        "boundary_basis": str(term.get("boundary_basis") or "none"),
        "plausible_geometry_class": _plausible_class(
            selection.get("plausible_geometry_count")
        ),
        "geometry_stable": selection.get("geometry_stable"),
        "ends_extent_available": extent is not None,
        "ends_reason": reason,
        "frame_source": frame_source,
    }
    if reason == ENDS_NOT_PERPENDICULAR:
        block["ends_skew"] = skew
    if relative is not None:
        block["relative_error_bucket"] = _agreement_bucket(
            0.0, abs(relative), reference=1.0
        )
    return block


def _first_chain(
    chains: Sequence[ev2a.GeometricChain], keys: Sequence[str]
) -> ev2a.GeometricChain | None:
    for key in keys:
        if not key:
            continue
        chain = chain_containing(chains, key)
        if chain is not None:
            return chain
    return None


def _signature_survives(
    chain: ev2a.GeometricChain | None,
    row_by_key: Mapping[str, Mapping[str, Any]],
    *,
    require_plausible_one: bool,
    require_stable: bool,
) -> bool:
    if chain is None or chain_class(chain) != ev2a.CHAIN_SIGNATURE:
        return False
    contradicted = [
        segment for segment in chain.segments if segment.corroboration == "contradicted"
    ]
    if len(contradicted) != 1:
        return False
    return ev2c.gate_passes(
        row_by_key.get(contradicted[0].annotation_key),
        require_plausible_one=require_plausible_one,
        require_stable=require_stable,
    )


def untouched_verdict(
    signatures_path: Path,
    data_root: Path,
) -> dict[str, Any]:
    """Read-only, counts/booleans-only verdict on the untouched signatures."""

    payload = json.loads(Path(signatures_path).read_text(encoding="utf-8"))
    run = read_run(data_root)
    if not run.get("available"):
        return {"available": False}
    rows = {str(row["annotation_key"]): row for row in run["rows"]}
    import sqlite3  # local, read-only

    conn = sqlite3.connect(f"file:{data_root / ev2a.DB_FILENAME}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        page_map = harness._page_map(conn, str(run["run_id"]))
    finally:
        conn.close()
    chains: list[dict[str, Any]] = []
    for index, record in enumerate(payload.get("chains") or []):
        page_uid = page_map.get(
            (str(record.get("rel_path")), int(record.get("page_index", -1)))
        )
        member_rows = [
            rows.get(str(member["annotation_key"]))
            for member in record.get("members") or []
        ]
        overall_row = rows.get(str((record.get("overall") or {}).get("annotation_key")))
        entry: dict[str, Any] = {
            "chain": index,
            "family": str(record.get("family")),
            "page_located": page_uid is not None,
            "members_present": sum(1 for row in member_rows if row is not None),
            "members_declared": len(member_rows),
            "overall_present": overall_row is not None,
        }
        if overall_row is not None:
            entry["overall"] = _row_class(overall_row)
        entry["members"] = [
            _row_class(row) if row is not None else {"status": "absent"}
            for row in member_rows
        ]
        extents = []
        for row in member_rows:
            if row is None:
                continue
            extent = ends_extent(row)
            extents.append(
                extent
                if extent is not None
                else tuple(sorted((float(row["boundary0"]), float(row["boundary1"]))))
            )
        overall_extent = None
        if overall_row is not None:
            overall_extent = ends_extent(overall_row)
            if overall_extent is None:
                overall_extent = tuple(
                    sorted((float(overall_row["boundary0"]), float(overall_row["boundary1"])))
                )
        ordered = sorted(extents)
        entry["extents_contiguous_after_anchor"] = bool(
            len(ordered) >= 2
            and all(
                abs(ordered[i + 1][0] - ordered[i][1]) <= 0.15
                for i in range(len(ordered) - 1)
            )
        )
        entry["extents_match_overall_after_anchor"] = bool(
            overall_extent is not None
            and ordered
            and abs(ordered[0][0] - overall_extent[0]) <= 0.25
            and abs(ordered[-1][1] - overall_extent[1]) <= 0.25
        )
        complete = (
            all(row is not None for row in member_rows)
            and overall_row is not None
            and all(
                _as_float(row.get("declared_scale_denominator")) for row in member_rows
            )
        )
        if complete:
            scale = int(_as_float(member_rows[0].get("declared_scale_denominator")) or 0)
            mm_per_pt = 25.4 / 72.0 * scale if scale else None
            values = [float(row["printed_value"]) for row in member_rows]
            overall_value = float(overall_row["printed_value"])
            entry["printed_member_sum_vs_overall"] = _agreement_bucket(
                sum(values), overall_value, reference=overall_value
            )
            if mm_per_pt:
                geom_values = [extent[1] - extent[0] for extent in extents]
                entry["ends_geometry_sum_vs_overall"] = _agreement_bucket(
                    sum(g * mm_per_pt for g in geom_values),
                    overall_value,
                    reference=overall_value,
                )
                entry["ends_geometry_each_member_vs_printed"] = [
                    _agreement_bucket(extent[1] - extent[0], value / mm_per_pt, reference=value / mm_per_pt)
                    if value > 0
                    else "na"
                    for extent, value in zip(extents, values)
                ]
        contradicted = [
            block
            for block in entry["members"]
            if block.get("corroboration") == "contradicted"
        ]
        entry["contradicted_member_count"] = len(contradicted)
        printed_consistent = entry.get("printed_member_sum_vs_overall") == "le_0_5pct"
        competing = any(
            block.get("plausible_geometry_class") == "two_or_more"
            or block.get("geometry_stable") is False
            for block in contradicted
        )
        if printed_consistent and competing and len(contradicted) == 1:
            entry["verdict_class"] = "selection_ambiguity_not_printed_inconsistency"
        elif printed_consistent and len(contradicted) == 1:
            entry["verdict_class"] = "printed_values_consistent_geometry_basis_unproven"
        else:
            entry["verdict_class"] = "unresolved"
        chains.append(entry)
    readings, row_by_key = readings_of(run)
    reconstruction = reconstruct_ends(readings, row_by_key)
    signature_totals: Counter = Counter()
    for entry, record in zip(chains, payload.get("chains") or []):
        keys = [str(member.get("annotation_key")) for member in record.get("members") or []]
        base_chain = _first_chain(reconstruction.base_chains, keys)
        ends_chain = _first_chain(reconstruction.ends_chains, keys)
        entry["signature_base"] = chain_class(base_chain) == ev2a.CHAIN_SIGNATURE
        entry["signature_ends"] = chain_class(ends_chain) == ev2a.CHAIN_SIGNATURE
        signature_totals["signature_base"] += int(entry["signature_base"])
        signature_totals["signature_ends"] += int(entry["signature_ends"])
        for gate in ev2c.GATES:
            require_plausible, require_stable = ev2c.gate_flags(gate)
            base_survives = _signature_survives(
                base_chain,
                row_by_key,
                require_plausible_one=require_plausible,
                require_stable=require_stable,
            )
            ends_survives = _signature_survives(
                ends_chain,
                row_by_key,
                require_plausible_one=require_plausible,
                require_stable=require_stable,
            )
            entry[f"signature_base_survives_{gate}"] = base_survives
            entry[f"signature_ends_survives_{gate}"] = ends_survives
            signature_totals[f"base_survives_{gate}"] += int(base_survives)
            signature_totals[f"ends_survives_{gate}"] += int(ends_survives)
    classes = Counter(entry["verdict_class"] for entry in chains)
    return {
        "step": "untouched_signature_verdict",
        "chains": chains,
        "totals": {key: int(value) for key, value in sorted(classes.items())},
        "signature_recheck": {
            key: int(value) for key, value in sorted(signature_totals.items())
        },
    }


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------


def _write(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )


def assemble(
    faithfulness_path: Path,
    planted_path: Path,
    noise_path: Path,
    untouched_path: Path | None,
    out_path: Path,
) -> dict[str, Any]:
    faithfulness = json.loads(Path(faithfulness_path).read_text(encoding="utf-8"))
    planted = json.loads(Path(planted_path).read_text(encoding="utf-8"))
    noise = json.loads(Path(noise_path).read_text(encoding="utf-8"))
    untouched = (
        json.loads(Path(untouched_path).read_text(encoding="utf-8"))
        if untouched_path is not None and Path(untouched_path).exists()
        else {"available": False}
    )
    planted_totals = planted.get("totals") or {}
    noise_totals = noise.get("totals") or {}
    payload: dict[str, Any] = {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts, class names, booleans and buckets only. Plant plans, private "
            "ledgers, the untouched-signature locator and every mutated/identity "
            "root stay under the private temporary root and were not copied here."
        ),
        "method": {
            "ends_extent": (
                "the two coordinates of the persisted termination_json.ends "
                "extension lines along the dimension axis, sorted; a copy of "
                "persisted native geometry, never a function of the printed value"
            ),
            "frame": (
                "the perpendicularity test uses termination_json."
                "coordinate_orientation (the unrotated CropBox frame the segment "
                "coordinates are stored in) and falls back to the row orientation "
                "only when it is absent; production "
                "dimension_annotations._termination_anchor receives the same "
                "stored-frame orientation"
            ),
            "application": (
                "every reconstructed row uses ends_extent when it exists and falls "
                "back to the selected boundaries otherwise; never conditional on "
                "status, basis or the printed value"
            ),
            "reconstruction": (
                "the unchanged EV-2A read-only replay of the production grouping "
                "rules over every persisted status"
            ),
            "gates": (
                "plausible_geometry_count = 1 and geometry_stable = true on the "
                "signature's contradicted member"
            ),
            "buckets": (
                "extent and span differences are published as equal within 0.01 pt, "
                "under 1 pt, 1-5 pt and over 5 pt"
            ),
        },
        "not_established": [
            "sample size is small and the sets are known (non-blind)",
            "no human adjudication of any mutation, chain or untouched signature",
            "the persistence of the ends coordinates is shown; that the selector "
            "chose that termination set without using the printed value is not",
            "a reconstructed chain is not a production detection and not a defect",
            "only rows whose terminators are both extension lines carry ends_extent",
        ],
        "frame_scope": {
            key: int(value)
            for key, value in sorted(
                (faithfulness.get("totals") or {}).items()
            )
            if key.startswith("frame_") or key.startswith("skew_")
        },
        "faithfulness": faithfulness,
        "planted": planted,
        "unmutated": noise,
        "untouched_signature_verdict": untouched,
        "separation": {
            "eligible_plants": int(planted_totals.get("eligible") or 0),
            "base_signature_eligible": int(planted_totals.get("eligible_base_signature") or 0),
            "ends_signature_eligible": int(planted_totals.get("eligible_ends_signature") or 0),
            "base_signature_all_plants": int(planted_totals.get("base_signature_all") or 0),
            "ends_signature_all_plants": int(planted_totals.get("ends_signature_all") or 0),
            "unmutated_pages": int(noise_totals.get("pages") or 0),
            "base_signature_unmutated": int(noise_totals.get("base_signature") or 0),
            "ends_signature_unmutated": int(noise_totals.get("ends_signature") or 0),
            "ends_anchor_applied_unmutated": int(noise_totals.get("ends_anchor_applied") or 0),
            "targetable_base_members": int(noise_totals.get("targetable_base_members") or 0),
            "targetable_ends_members": int(noise_totals.get("targetable_ends_members") or 0),
            "rule": (
                "the ends anchor is separable only if it stays rare on untouched "
                "sheets and fires on the planted typos whose extent it restores"
            ),
        },
        "privacy": {},
    }
    payload["privacy"] = ev2c.published_privacy_scan(payload)
    _write(out_path, payload)
    return payload


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    faithful = sub.add_parser("faithful", help="Step 2 ends-anchor faithfulness.")
    faithful.add_argument("--inventory", required=True)
    faithful.add_argument("--ev2a-ledger", required=True)
    faithful.add_argument("--ev2a-work-root", required=True)
    faithful.add_argument("--ev2b-ledger", required=True)
    faithful.add_argument("--ev2b-work-root", required=True)
    faithful.add_argument("--out", required=True)

    planted = sub.add_parser("planted", help="Step 4a planted recall with ends.")
    planted.add_argument("--ev2a-ledger", required=True)
    planted.add_argument("--ev2a-work-root", required=True)
    planted.add_argument("--ev2b-ledger", required=True)
    planted.add_argument("--ev2b-work-root", required=True)
    planted.add_argument("--out", required=True)

    noise = sub.add_parser("noise", help="Step 4b/4c untouched noise with ends.")
    noise.add_argument("--inventory", required=True)
    noise.add_argument("--out", required=True)

    untouched = sub.add_parser("untouched", help="Verdict on the untouched signatures.")
    untouched.add_argument("--signatures", required=True)
    untouched.add_argument("--data-root", required=True)
    untouched.add_argument("--out", required=True)

    merge = sub.add_parser("assemble", help="Merge the counts-only step files.")
    merge.add_argument("--faithfulness", required=True)
    merge.add_argument("--planted", required=True)
    merge.add_argument("--noise", required=True)
    merge.add_argument("--untouched", required=False)
    merge.add_argument("--out", required=True)

    args = parser.parse_args(argv)

    ledgers = {
        "ev2a": Path(args.ev2a_ledger) if hasattr(args, "ev2a_ledger") else None,
        "ev2b": Path(args.ev2b_ledger) if hasattr(args, "ev2b_ledger") else None,
    }
    work_roots = {
        "ev2a": Path(args.ev2a_work_root) if hasattr(args, "ev2a_work_root") else None,
        "ev2b": Path(args.ev2b_work_root) if hasattr(args, "ev2b_work_root") else None,
    }

    if args.command == "faithful":
        payload = anchor_faithfulness(Path(args.inventory), ledgers, work_roots)
        _write(Path(args.out), payload)
        print(json.dumps(payload["plant_identity_vs_mutated_ends"], sort_keys=True))
        return 0
    if args.command == "planted":
        payload = planted_ends(ledgers, work_roots)
        _write(Path(args.out), payload)
        print(json.dumps(payload["totals"], sort_keys=True))
        return 0
    if args.command == "noise":
        payload = unmutated_ends(Path(args.inventory))
        _write(Path(args.out), payload)
        print(
            json.dumps(
                {
                    key: payload["totals"][key]
                    for key in (
                        "pages",
                        "base_signature",
                        "ends_signature",
                        "base_chains",
                        "ends_chains",
                        "ends_anchor_applied",
                        "selected_fallback",
                        "targetable_base_members",
                        "targetable_ends_members",
                    )
                },
                sort_keys=True,
            )
        )
        return 0
    if args.command == "untouched":
        payload = untouched_verdict(Path(args.signatures), Path(args.data_root))
        _write(Path(args.out), payload)
        print(json.dumps(payload.get("totals", {}), sort_keys=True))
        return 0
    if args.command == "assemble":
        payload = assemble(
            Path(args.faithfulness),
            Path(args.planted),
            Path(args.noise),
            Path(args.untouched) if args.untouched else None,
            Path(args.out),
        )
        print(json.dumps(payload["privacy"], sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
