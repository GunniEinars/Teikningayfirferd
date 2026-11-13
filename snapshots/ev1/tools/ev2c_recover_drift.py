"""EV-2C: can a drifted contradiction be placed back with persisted alternatives?

EV-2A reconstructed the chain-localised contradiction read-only and EV-2B showed
that a planted typo which moves its own measured extent leaves every
reconstructed chain. EV-2C asks, read-only and with counts only, whether the
persisted evidence already contains the alternative extent that would restore
the member, and whether a contiguity-based placement can use it.

What is persisted (read from ``dimension_annotations`` only; no PDF geometry is
re-derived):

``evidence_json.candidate_selection``
    ``plausible_extents`` (up to 8 real line candidates with two terminations:
    ``dimension_line``, ``boundaries``, ``reconstruction``,
    ``reconstruction_stable``), ``plausible_geometry_count``,
    ``geometry_stable``, ``geometry_first_applied``,
    ``subject_geometry_qualified``, ``value_preferred_line/boundaries``,
    ``selected_line/boundaries``, ``candidate_count``.
``alternatives_json``
    up to five non-selected ``_LineCandidate`` records: ``dimension_line``,
    ``boundaries``, ``span_pt``, ``declared_scale``, ``scale_agrees``,
    ``reconstruction``, ``geometry_selection_stable``, ``boundary_basis``,
    ``stroke_span_pt``, ``terminations``, ``line_segments``.
``termination_json``
    the selected line's boundaries, two real terminations, reconstruction and
    boundary basis -- one anchor set, not alternatives.
``evidence_json.line_segments``
    the selected line's drawn segments (one anchor set, not alternatives).

The placement rule (step 3) uses only ``plausible_extents`` for a contradicted
member that is not part of any base chain: an alternative qualifies when its
persisted dimension line is the member's own line (within the production
0.5 pt line tolerance), its persisted extent differs from the selected extent,
and substituting it lets the unchanged production grouping rules form a
contiguous run containing the member with a parallel overall whose endpoints
match that run (0.15 pt contiguity, 0.25 pt overall endpoints). The printed
value is never consulted. Exactly one qualifying alternative is accepted;
none leaves the member out; two or more is ``ambiguous_alternative``.

Subcommands
-----------
census   Step 1: persisted-alternative profiles (unmutated set-a/set-b + plants).
drift    Step 2: per-plant extent drift versus persisted alternatives.
recover  Steps 3/4: placement reconstruction on plants and untouched families.
assemble Merge the counts-only step files into ``results_2c.json``.

Every published number is a count, a class name, a boolean or a bucket. The
plant plans (which carry printed text and bounding boxes), the private ledgers
and every mutated/identity root stay under ``%TEMP%`` and are never copied into
the published file.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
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
import ev1c_diagnose as diagnose  # noqa: E402
import ev2a_chain_contradiction as ev2a  # noqa: E402
import ev2b_targeted_plants as ev2b  # noqa: E402
from bim_engine.dimension_chain import LINE_TOLERANCE_PT  # noqa: E402

DB_FILENAME = ev2a.DB_FILENAME

#: EV-2A's ``read_run`` does not select ``alternatives_json``; EV-2C needs it.
_ANNOTATION_COLUMNS = (
    "annotation_key, page_uid, view_key, orientation, "
    "declared_scale_denominator, printed_text, printed_value, boundary0, "
    "boundary1, dimension_line, span_pt, text_bbox_json, view_scale_status, "
    "view_assignment, unit_status, printed_unit, status, termination_json, "
    "alternatives_json, evidence_json, annotation_kind"
)

#: Two persisted extents are "the same extent" within storage rounding.
EXTENT_MATCH_TOLERANCE_PT = 0.05
#: Published geometry-shift buckets (never the point value).
SHIFT_UNDER_1 = "under_1_pt"
SHIFT_1_5 = "1_5_pt"
SHIFT_OVER_5 = "over_5_pt"
SHIFT_BUCKETS = (SHIFT_UNDER_1, SHIFT_1_5, SHIFT_OVER_5)

#: Direction of a two-sided extent movement.
DIRECTION_OUTWARD_BOTH = "outward_both"
DIRECTION_INWARD_BOTH = "inward_both"
DIRECTION_MIXED = "mixed"
DIRECTIONS = (DIRECTION_OUTWARD_BOTH, DIRECTION_INWARD_BOTH, DIRECTION_MIXED)

#: Placement outcome vocabulary (one contradicted member per trial).
PLACED = "placed"
AMBIGUOUS_ALTERNATIVE = "ambiguous_alternative"
NO_QUALIFYING_ALTERNATIVE = "no_qualifying_alternative"
NO_ALTERNATIVE_PERSISTED = "no_alternative_persisted"
ALTERNATIVE_ON_OTHER_LINE = "alternative_on_other_line"
PLACEMENT_OUTCOMES = (
    PLACED,
    AMBIGUOUS_ALTERNATIVE,
    NO_QUALIFYING_ALTERNATIVE,
    NO_ALTERNATIVE_PERSISTED,
    ALTERNATIVE_ON_OTHER_LINE,
)

#: The two selection gates named by the phase, applied to a signature's
#: contradicted member.
GATE_PLAUSIBLE_ONE = "plausible_geometry_count_eq_1"
GATE_GEOMETRY_STABLE = "geometry_stable_true"
GATE_COMBINED = "plausible_one_and_geometry_stable"
GATES = (GATE_PLAUSIBLE_ONE, GATE_GEOMETRY_STABLE, GATE_COMBINED)


def gate_flags(gate: str) -> tuple[bool, bool]:
    """``(require_plausible_one, require_stable)`` for a named gate."""

    return (
        gate in (GATE_PLAUSIBLE_ONE, GATE_COMBINED),
        gate in (GATE_GEOMETRY_STABLE, GATE_COMBINED),
    )

PHASE = "EV-2C"


# ---------------------------------------------------------------------------
# Persisted extent reading (pure; unit-tested)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PersistedExtent:
    """One persisted extent/anchor candidate for a single annotation row."""

    source: str  # "selected" | "plausible" | "alternative"
    line: float | None
    low: float
    high: float
    span_pt: float | None
    stable: bool | None


def _sorted_extent(low: Any, high: Any) -> tuple[float, float] | None:
    try:
        a = float(low)
        b = float(high)
    except (TypeError, ValueError):
        return None
    if a != a or b != b:
        return None
    return (min(a, b), max(a, b))


def selected_extent(row: Mapping[str, Any]) -> tuple[float, float] | None:
    return _sorted_extent(row.get("boundary0"), row.get("boundary1"))


def _selection(row: Mapping[str, Any]) -> Mapping[str, Any]:
    return ev2a._object(
        ev2a._object(row.get("evidence_json")).get("candidate_selection")
    )


def persisted_extents(row: Mapping[str, Any]) -> list[PersistedExtent]:
    """Every persisted extent/anchor candidate on one annotation row."""

    out: list[PersistedExtent] = []
    selected = selected_extent(row)
    line = ev2a._as_float(row.get("dimension_line"))
    if selected is not None:
        out.append(
            PersistedExtent(
                source="selected",
                line=line,
                low=selected[0],
                high=selected[1],
                span_pt=ev2a._as_float(row.get("span_pt")),
                stable=None,
            )
        )
    for item in ev2a._json(row.get("alternatives_json")) or []:
        if not isinstance(item, Mapping):
            continue
        boundaries = item.get("boundaries")
        if not isinstance(boundaries, (list, tuple)) or len(boundaries) != 2:
            continue
        extent = _sorted_extent(boundaries[0], boundaries[1])
        if extent is None:
            continue
        out.append(
            PersistedExtent(
                source="alternative",
                line=ev2a._as_float(item.get("dimension_line")),
                low=extent[0],
                high=extent[1],
                span_pt=ev2a._as_float(item.get("span_pt")),
                stable=(
                    item.get("geometry_selection_stable")
                    if isinstance(item.get("geometry_selection_stable"), bool)
                    else None
                ),
            )
        )
    for item in _selection(row).get("plausible_extents") or []:
        if not isinstance(item, Mapping):
            continue
        boundaries = item.get("boundaries")
        if not isinstance(boundaries, (list, tuple)) or len(boundaries) != 2:
            continue
        extent = _sorted_extent(boundaries[0], boundaries[1])
        if extent is None:
            continue
        out.append(
            PersistedExtent(
                source="plausible",
                line=ev2a._as_float(item.get("dimension_line")),
                low=extent[0],
                high=extent[1],
                span_pt=None,
                stable=(
                    item.get("reconstruction_stable")
                    if isinstance(item.get("reconstruction_stable"), bool)
                    else None
                ),
            )
        )
    return out


def _extent_key(extent: PersistedExtent) -> tuple[float, float]:
    return (round(extent.low, 2), round(extent.high, 2))


def _anchor_key(extent: PersistedExtent) -> tuple[Any, float, float]:
    return (
        round(extent.line, 2) if extent.line is not None else None,
        round(extent.low, 2),
        round(extent.high, 2),
    )


def extent_profile(row: Mapping[str, Any]) -> dict[str, Any]:
    """Counts of distinct persisted extents and anchor sets on one row."""

    candidates = persisted_extents(row)
    extents = {_extent_key(item) for item in candidates}
    anchors = {
        _anchor_key(item) for item in candidates if item.line is not None
    }
    selection = _selection(row)
    plausible = selection.get("plausible_extents")
    plausible_count = len(plausible) if isinstance(plausible, list) else 0
    alternatives = ev2a._json(row.get("alternatives_json"))
    alternatives_count = len(alternatives) if isinstance(alternatives, list) else 0
    return {
        "status": str(row.get("status") or ""),
        "distinct_extents": len(extents),
        "distinct_anchor_sets": len(anchors),
        "multiple_extents": len(extents) >= 2,
        "multiple_anchor_sets": len(anchors) >= 2,
        "plausible_extents": plausible_count,
        "alternatives": alternatives_count,
        "selection_present": bool(selection),
    }


def aggregate_extent_census(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate the persisted-alternative profile across rows."""

    totals: Counter = Counter()
    by_status: dict[str, Counter] = defaultdict(Counter)
    for row in rows:
        profile = extent_profile(row)
        status = profile["status"] or "unknown"
        totals["rows"] += 1
        by_status[status]["rows"] += 1
        for name in (
            "multiple_extents",
            "multiple_anchor_sets",
        ):
            if profile[name]:
                totals[name] += 1
                by_status[status][name] += 1
        if profile["alternatives"]:
            totals["rows_with_alternatives_json"] += 1
            by_status[status]["rows_with_alternatives_json"] += 1
        if profile["plausible_extents"] >= 2:
            totals["rows_with_two_or_more_plausible_extents"] += 1
            by_status[status]["rows_with_two_or_more_plausible_extents"] += 1
        if not profile["selection_present"]:
            totals["rows_without_candidate_selection"] += 1
        if profile["distinct_extents"] >= 2 and profile["plausible_extents"] >= 2:
            totals["multiple_extents_and_multiple_plausible"] += 1
    return {
        "totals": {key: int(value) for key, value in sorted(totals.items())},
        "by_status": {
            status: {key: int(value) for key, value in sorted(counter.items())}
            for status, counter in sorted(by_status.items())
        },
    }


# ---------------------------------------------------------------------------
# Contiguity placement (pure; unit-tested)
# ---------------------------------------------------------------------------


def _group_readings(
    readings: Sequence[ev2a.Reading],
) -> dict[tuple[Any, ...], list[ev2a.Reading]]:
    groups: dict[tuple[Any, ...], list[ev2a.Reading]] = defaultdict(list)
    for reading in readings:
        groups[
            (reading.page_uid, reading.view_key, reading.orientation, reading.scale)
        ].append(reading)
    return dict(groups)


def placement_candidates(row: Mapping[str, Any]) -> tuple[list[PersistedExtent], bool]:
    """Plausible persisted extents that differ from the selected extent.

    Returns ``(candidates, other_line_only)``. Only ``plausible_extents`` entries
    are used: those are the candidates the production code required to carry two
    real terminations. An entry on another dimension line than the member's own
    line is reported separately and never used, because the chain is line-local
    and moving a member to another line is not a contiguity placement.
    """

    selected = selected_extent(row)
    member_line = ev2a._as_float(row.get("dimension_line"))
    candidates: list[PersistedExtent] = []
    other_line = False
    seen: set[tuple[Any, float, float]] = set()
    for item in persisted_extents(row):
        if item.source != "plausible":
            continue
        if selected is not None and (
            abs(item.low - selected[0]) <= EXTENT_MATCH_TOLERANCE_PT
            and abs(item.high - selected[1]) <= EXTENT_MATCH_TOLERANCE_PT
        ):
            continue
        if (
            item.line is not None
            and member_line is not None
            and abs(item.line - member_line) > LINE_TOLERANCE_PT
        ):
            other_line = True
            continue
        key = _anchor_key(item)
        if key in seen:
            continue
        seen.add(key)
        candidates.append(item)
    candidates.sort(key=lambda item: (round(item.low, 2), round(item.high, 2)))
    return candidates, other_line


def _with_extent(reading: ev2a.Reading, extent: PersistedExtent) -> ev2a.Reading:
    span = (
        extent.span_pt
        if extent.span_pt is not None
        else abs(extent.high - extent.low)
    )
    return replace(reading, low=extent.low, high=extent.high, span_pt=float(span))


def _chain_containing(
    chains: Sequence[ev2a.GeometricChain], annotation_key: str
) -> ev2a.GeometricChain | None:
    for chain in chains:
        if any(segment.annotation_key == annotation_key for segment in chain.segments):
            return chain
    return None


def _trial_chain(
    group: Sequence[ev2a.Reading],
    target: ev2a.Reading,
    extent: PersistedExtent,
) -> ev2a.GeometricChain | None:
    trial = [
        _with_extent(reading, extent) if reading.annotation_key == target.annotation_key
        else reading
        for reading in group
    ]
    chains, _refused = ev2a.build_chains(trial)
    return _chain_containing(chains, target.annotation_key)


def placement_outcome(
    group: Sequence[ev2a.Reading],
    base_chain_keys: set[str],
    row_by_key: Mapping[str, Mapping[str, Any]],
    target: ev2a.Reading,
) -> tuple[str, PersistedExtent | None]:
    """The phase's per-member placement outcome (no printed value is read)."""

    if target.annotation_key in base_chain_keys:
        return "in_base_chain", None
    if target.corroboration != "contradicted":
        return "not_contradicted", None
    row = row_by_key.get(target.annotation_key)
    if row is None:
        return NO_ALTERNATIVE_PERSISTED, None
    candidates, other_line = placement_candidates(row)
    if not candidates:
        return (
            (ALTERNATIVE_ON_OTHER_LINE if other_line else NO_ALTERNATIVE_PERSISTED),
            None,
        )
    qualifying = [
        extent for extent in candidates if _trial_chain(group, target, extent) is not None
    ]
    if len(qualifying) == 1:
        return PLACED, qualifying[0]
    if len(qualifying) > 1:
        return AMBIGUOUS_ALTERNATIVE, None
    return NO_QUALIFYING_ALTERNATIVE, None


def place_group(
    group: Sequence[ev2a.Reading],
    base_chain_keys: set[str],
    row_by_key: Mapping[str, Mapping[str, Any]],
) -> tuple[dict[str, PersistedExtent], Counter]:
    """Place every unplaced contradicted member that has one contiguous extent.

    Only a contradicted member outside every base chain is considered. Each
    persisted plausible alternative with a different extent on the member's own
    line is substituted in isolation; the alternative qualifies when the
    unchanged production grouping forms a chain that contains the member (which
    already requires contiguity and an overall whose endpoints match the run).
    Exactly one qualifying alternative is accepted. The printed value is never
    read here.
    """

    placements: dict[str, PersistedExtent] = {}
    stats: Counter = Counter()
    for reading in group:
        if reading.annotation_key in base_chain_keys:
            if reading.corroboration == "contradicted":
                stats["in_base_chain"] += 1
            continue
        if reading.corroboration != "contradicted":
            continue
        outcome, extent = placement_outcome(
            group, base_chain_keys, row_by_key, reading
        )
        stats[outcome] += 1
        if extent is not None:
            placements[reading.annotation_key] = extent
    return placements, stats


@dataclass
class Reconstruction:
    """One run reconstructed with and without contiguity placement."""

    base_chains: list[ev2a.GeometricChain]
    placed_chains: list[ev2a.GeometricChain]
    base_refused: Counter
    placed_refused: Counter
    placements: dict[str, PersistedExtent]
    placement_stats: Counter
    dropped_on_rebuild: int
    row_by_key: dict[str, Mapping[str, Any]]


def reconstruct(
    readings: Sequence[ev2a.Reading],
    row_by_key: Mapping[str, Mapping[str, Any]],
) -> Reconstruction:
    base_chains, base_refused = ev2a.build_chains(readings)
    base_keys = {
        segment.annotation_key for chain in base_chains for segment in chain.segments
    }
    placements: dict[str, PersistedExtent] = {}
    placement_stats: Counter = Counter()
    for group in _group_readings(readings).values():
        group_placements, group_stats = place_group(group, base_keys, row_by_key)
        placements.update(group_placements)
        placement_stats.update(group_stats)
    trial_readings = [
        _with_extent(reading, placements[reading.annotation_key])
        if reading.annotation_key in placements
        else reading
        for reading in readings
    ]
    placed_chains, placed_refused = ev2a.build_chains(trial_readings)
    surviving = {
        segment.annotation_key
        for chain in placed_chains
        for segment in chain.segments
    }
    dropped = sum(1 for key in placements if key not in surviving)
    return Reconstruction(
        base_chains=base_chains,
        placed_chains=placed_chains,
        base_refused=base_refused,
        placed_refused=placed_refused,
        placements=placements,
        placement_stats=placement_stats,
        dropped_on_rebuild=dropped,
        row_by_key=dict(row_by_key),
    )


def gate_passes(
    row: Mapping[str, Any] | None, *, require_plausible_one: bool, require_stable: bool
) -> bool:
    """The phase's extra selection gate on a signature's contradicted member."""

    if row is None:
        return False
    selection = _selection(row)
    if require_plausible_one:
        if selection.get("plausible_geometry_count") != 1:
            return False
    if require_stable:
        if selection.get("geometry_stable") is not True:
            return False
    return True


def signature_rows(
    chains: Sequence[ev2a.GeometricChain],
) -> list[tuple[ev2a.GeometricChain, ev2a.Reading]]:
    """Every chain classified as the signature and its contradicted member."""

    out: list[tuple[ev2a.GeometricChain, ev2a.Reading]] = []
    for chain in chains:
        block = ev2a.classify_chain(chain)
        if not block["signature"]:
            continue
        contradicted = [
            segment
            for segment in chain.segments
            if segment.corroboration == "contradicted"
        ]
        if len(contradicted) == 1:
            out.append((chain, contradicted[0]))
    return out


def gate_summary(
    chains: Sequence[ev2a.GeometricChain],
    row_by_key: Mapping[str, Mapping[str, Any]],
    *,
    require_plausible_one: bool,
    require_stable: bool,
) -> dict[str, Any]:
    """Signature count per gate plus the two untouched set-b survivors."""

    total = 0
    surviving = 0
    for chain, member in signature_rows(chains):
        total += 1
        row = row_by_key.get(member.annotation_key)
        if gate_passes(
            row,
            require_plausible_one=require_plausible_one,
            require_stable=require_stable,
        ):
            surviving += 1
    return {"signature": total, "surviving": surviving, "removed": total - surviving}


# ---------------------------------------------------------------------------
# Database reads and row identity
# ---------------------------------------------------------------------------


def _inventory_entries(path: Path) -> dict[str, dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return {str(entry.get("family")): dict(entry) for entry in payload.get("families", [])}


def read_run(data_root: Path) -> dict[str, Any]:
    """EV-2A's read plus ``alternatives_json`` (read-only, same rows)."""

    conn = ev2a._open_ro(data_root)
    try:
        run_id = ev2a._latest_run(conn)
        if run_id is None:
            return {"available": False}
        rows = conn.execute(
            f"SELECT {_ANNOTATION_COLUMNS} FROM dimension_annotations WHERE run_id = ?",
            (run_id,),
        ).fetchall()
        pages = ev2a._page_count(conn, run_id)
    finally:
        conn.close()
    return {
        "available": True,
        "run_id": run_id,
        "pages": pages,
        "rows": [dict(row) for row in rows],
    }


def _native_entries(
    inventory: Mapping[str, Mapping[str, Any]],
    families: Sequence[str] | None = None,
) -> list[tuple[str, dict[str, Any]]]:
    entries: list[tuple[str, dict[str, Any]]] = []
    for family, entry in sorted(inventory.items()):
        if families is not None and family not in families:
            continue
        if not entry.get("indexed") or not entry.get("data_root"):
            continue
        if int((entry.get("pdf") or {}).get("native_pages") or 0) <= 0:
            continue
        root = Path(str(entry["data_root"]))
        if not (root / DB_FILENAME).exists():
            continue
        entries.append((family, dict(entry)))
    return entries


def _readings(
    rows: Sequence[Mapping[str, Any]],
) -> tuple[list[ev2a.Reading], dict[str, Mapping[str, Any]]]:
    readings: list[ev2a.Reading] = []
    for row in rows:
        reading = ev2a.reading_from_row(row)
        if reading is not None:
            readings.append(reading)
    return readings, {str(row["annotation_key"]): row for row in rows}


def _plants(ledger_path: Path) -> list[dict[str, Any]]:
    payload = json.loads(Path(ledger_path).read_text(encoding="utf-8"))
    out: list[dict[str, Any]] = []
    for block in payload.get("families", []):
        family = str(block.get("family"))
        for plan in block.get("plans", []):
            item = dict(plan)
            item["family"] = family
            out.append(item)
    return out


def _batch_context(
    batch_root: Path,
    phase: str,
) -> dict[str, Any]:
    """Load one mutated/identity batch once and index everything the phases need."""

    identity = read_run(batch_root / "identity_data")
    mutated = read_run(batch_root / "mutated_data")
    context: dict[str, Any] = {"available": bool(identity.get("available") and mutated.get("available"))}
    if not context["available"]:
        return context
    for name, payload, root in (
        ("identity", identity, batch_root / "identity_data"),
        ("mutated", mutated, batch_root / "mutated_data"),
    ):
        conn = ev2a._open_ro(root)
        try:
            page_map = harness._page_map(conn, str(payload["run_id"]))
            near = diagnose._annotations(conn, str(payload["run_id"]))
        finally:
            conn.close()
        readings, row_by_key = _readings(payload["rows"])
        chains, _refused = ev2a.build_chains(readings)
        chain_by_key: dict[str, ev2a.GeometricChain] = {}
        for chain in chains:
            for segment in chain.segments:
                chain_by_key.setdefault(segment.annotation_key, chain)
        context[name] = {
            "payload": payload,
            "page_map": page_map,
            "near": near,
            "readings": readings,
            "row_by_key": row_by_key,
            "chains": chains,
            "chain_by_key": chain_by_key,
        }
    return context


def _locate_annotations(
    plan: Mapping[str, Any],
    context: Mapping[str, Any],
) -> tuple[Mapping[str, Any] | None, Mapping[str, Any] | None]:
    out: list[Mapping[str, Any] | None] = []
    for name, text_key in (("identity", "old_text"), ("mutated", "new_text")):
        block = context[name]
        page = block["page_map"].get((str(plan.get("rel_path")), int(plan.get("page_index", -1))))
        annotation = (
            diagnose._near_annotation(
                block["near"], page, str(plan.get(text_key) or ""), plan.get("bbox") or []
            )
            if page
            else None
        )
        out.append(annotation)
    return out[0], out[1]


def _row_for(
    annotation: Mapping[str, Any] | None,
    context_block: Mapping[str, Any],
) -> Mapping[str, Any] | None:
    if annotation is None:
        return None
    return context_block["row_by_key"].get(str(annotation["annotation_key"]))


# ---------------------------------------------------------------------------
# Step 1 - persisted alternative census
# ---------------------------------------------------------------------------


def census_counts(
    inventory_path: Path,
    ledger_paths: Mapping[str, Path],
    work_roots: Mapping[str, Path],
) -> dict[str, Any]:
    inventory = _inventory_entries(inventory_path)
    unmutated: dict[str, Any] = {}
    for family in ("set-a", "set-b"):
        entry = inventory.get(family)
        if not entry or not entry.get("data_root"):
            unmutated[family] = {"available": False}
            continue
        payload = read_run(Path(str(entry["data_root"])))
        if not payload.get("available"):
            unmutated[family] = {"available": False}
            continue
        unmutated[family] = {
            "available": True,
            "pages": int(payload["pages"]),
            "annotations": len(payload["rows"]),
            **aggregate_extent_census(payload["rows"]),
        }

    plant_census: dict[str, Any] = {
        "identity": Counter(),
        "mutated": Counter(),
        "plants": 0,
        "by_family": {},
    }
    for phase in ("ev2a", "ev2b"):
        ledger_path = ledger_paths.get(phase)
        work_root = work_roots.get(phase)
        if ledger_path is None or work_root is None:
            continue
        plants = _plants(ledger_path)
        contexts: dict[tuple[str, str], dict[str, Any]] = {}
        for plan in plants:
            family = str(plan["family"])
            key = (phase, family)
            if key not in contexts:
                contexts[key] = _batch_context(Path(work_root) / family / "batch-00", phase)
            context = contexts[key]
            if not context.get("available"):
                plant_census["identity"]["batch_unavailable"] += 1
                plant_census["mutated"]["batch_unavailable"] += 1
                continue
            identity_annotation, mutated_annotation = _locate_annotations(plan, context)
            identity_row = _row_for(identity_annotation, context["identity"])
            mutated_row = _row_for(mutated_annotation, context["mutated"])
            plant_census["plants"] += 1
            for name, row in (("identity", identity_row), ("mutated", mutated_row)):
                if row is None:
                    plant_census[name]["row_missing"] += 1
                    continue
                profile = extent_profile(row)
                plant_census[name]["rows"] += 1
                family_block = plant_census["by_family"].setdefault(
                    family, {"identity": Counter(), "mutated": Counter()}
                )[name]
                family_block["rows"] += 1
                if profile["multiple_extents"]:
                    plant_census[name]["multiple_extents"] += 1
                    family_block["multiple_extents"] += 1
                if profile["multiple_anchor_sets"]:
                    plant_census[name]["multiple_anchor_sets"] += 1
                    family_block["multiple_anchor_sets"] += 1
                if profile["alternatives"]:
                    plant_census[name]["rows_with_alternatives_json"] += 1
                    family_block["rows_with_alternatives_json"] += 1
                if profile["plausible_extents"] >= 2:
                    plant_census[name]["rows_with_two_or_more_plausible_extents"] += 1
                    family_block["rows_with_two_or_more_plausible_extents"] += 1
    return {
        "step": "1_persisted_alternatives",
        "fields": {
            "candidate_selection.plausible_extents": (
                "up to 8 real line candidates with two terminations, each with "
                "dimension_line, boundaries, reconstruction and reconstruction_stable"
            ),
            "candidate_selection.value_preferred_boundaries": (
                "the boundaries of the candidate that best reproduces the printed value"
            ),
            "candidate_selection.selected_boundaries": "the chosen candidate's boundaries",
            "alternatives_json": (
                "up to five non-selected line candidates with dimension_line, "
                "boundaries, span_pt, declared_scale, scale_agrees, reconstruction, "
                "geometry_selection_stable, boundary_basis, stroke_span_pt, "
                "terminations and line_segments"
            ),
            "termination_json": (
                "the selected line's boundaries, two terminations, reconstruction and "
                "boundary basis (one anchor set, not alternatives)"
            ),
        },
        "unmutated": unmutated,
        "plants": {
            "plants": int(plant_census["plants"]),
            "identity": {key: int(value) for key, value in sorted(plant_census["identity"].items())},
            "mutated": {key: int(value) for key, value in sorted(plant_census["mutated"].items())},
            "by_family": {
                family: {
                    name: {key: int(value) for key, value in sorted(counter.items())}
                    for name, counter in sorted(blocks.items())
                }
                for family, blocks in sorted(plant_census["by_family"].items())
            },
        },
    }


# ---------------------------------------------------------------------------
# Step 2 - per-plant drift versus persisted alternatives
# ---------------------------------------------------------------------------


def shift_bucket(delta: float) -> str:
    size = abs(delta)
    if size < 1.0:
        return SHIFT_UNDER_1
    if size <= 5.0:
        return SHIFT_1_5
    return SHIFT_OVER_5


def shift_direction(left_delta: float, right_delta: float) -> str:
    if left_delta < 0.0 and right_delta > 0.0:
        return DIRECTION_OUTWARD_BOTH
    if left_delta > 0.0 and right_delta < 0.0:
        return DIRECTION_INWARD_BOTH
    return DIRECTION_MIXED


def identity_extent_in_mutated_alternatives(
    identity_row: Mapping[str, Any],
    mutated_row: Mapping[str, Any],
) -> dict[str, Any]:
    """Does the identity row's selected extent appear among the mutated alternatives?"""

    identity = selected_extent(identity_row)
    if identity is None:
        return {"available": False, "present": False, "matches": 0}
    matches = 0
    for item in persisted_extents(mutated_row):
        if (
            abs(item.low - identity[0]) <= EXTENT_MATCH_TOLERANCE_PT
            and abs(item.high - identity[1]) <= EXTENT_MATCH_TOLERANCE_PT
        ):
            matches += 1
    return {"available": True, "present": matches > 0, "matches": matches}


def drift_counts(
    ledger_paths: Mapping[str, Path],
    work_roots: Mapping[str, Path],
) -> dict[str, Any]:
    per_plant: list[dict[str, Any]] = []
    totals: Counter = Counter()
    by_family: dict[str, Counter] = defaultdict(Counter)
    for phase in ("ev2a", "ev2b"):
        ledger_path = ledger_paths.get(phase)
        work_root = work_roots.get(phase)
        if ledger_path is None or work_root is None:
            continue
        plants = _plants(ledger_path)
        contexts: dict[tuple[str, str], dict[str, Any]] = {}
        for position, plan in enumerate(plants):
            family = str(plan["family"])
            key = (phase, family)
            if key not in contexts:
                contexts[key] = _batch_context(Path(work_root) / family / "batch-00", phase)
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
                totals["row_missing"] += 1
                continue
            identity_annotation, mutated_annotation = _locate_annotations(plan, context)
            identity_row = _row_for(identity_annotation, context["identity"])
            mutated_row = _row_for(mutated_annotation, context["mutated"])
            if identity_row is None or mutated_row is None:
                entry["status"] = "row_missing"
                per_plant.append(entry)
                totals["row_missing"] += 1
                continue
            chain = context["identity"]["chain_by_key"].get(
                str(identity_annotation["annotation_key"])
            )
            identity_class = (
                str(ev2a.classify_chain(chain)["chain_class"]) if chain else "not_in_chain"
            )
            entry["identity_class"] = identity_class
            if identity_class == ev2a.CHAIN_ALL_MEMBERS_AGREE:
                totals["identity_all_members_agree"] += 1
                by_family[family]["identity_all_members_agree"] += 1
            drift = ev2b.classify_drift(
                identity_row,
                mutated_row,
                str(plan.get("old_text") or ""),
                str(plan.get("new_text") or ""),
            )
            entry["drift"] = str(drift["drift"])
            totals[f"drift_{drift['drift']}"] += 1
            by_family[family][f"drift_{drift['drift']}"] += 1
            entry["text_length_preserved"] = bool(drift["text_length_preserved"])
            entry["dimension_line_shifted"] = bool(drift["dimension_line_shifted"])
            entry["qualification_reasons"] = list(drift["qualification_reasons"])
            before = selected_extent(identity_row)
            after = selected_extent(mutated_row)
            alternative_match = identity_extent_in_mutated_alternatives(identity_row, mutated_row)
            entry["identity_extent_in_mutated_alternatives"] = bool(alternative_match["present"])
            entry["identity_extent_alternative_matches"] = int(alternative_match["matches"])
            profile = extent_profile(mutated_row)
            entry["mutated_distinct_extents"] = int(profile["distinct_extents"])
            entry["mutated_plausible_extents"] = int(profile["plausible_extents"])
            entry["mutated_alternatives"] = int(profile["alternatives"])
            if before is not None and after is not None:
                left_delta = after[0] - before[0]
                right_delta = after[1] - before[1]
                shifted = (
                    abs(left_delta) > 0.01 or abs(right_delta) > 0.01
                )
                entry["extent_shifted"] = bool(shifted)
                if shifted:
                    direction = shift_direction(left_delta, right_delta)
                    entry["shift_direction"] = direction
                    entry["left_shift_bucket"] = shift_bucket(left_delta)
                    entry["right_shift_bucket"] = shift_bucket(right_delta)
                    entry["same_both_sides"] = bool(
                        entry["left_shift_bucket"] == entry["right_shift_bucket"]
                        and abs(abs(left_delta) - abs(right_delta)) <= 1.0
                    )
                    totals["extent_shifted"] += 1
                    totals[f"direction_{direction}"] += 1
                    totals[
                        "same_both_sides" if entry["same_both_sides"] else "different_both_sides"
                    ] += 1
                    totals[
                        "identity_extent_present" if entry["identity_extent_in_mutated_alternatives"]
                        else "identity_extent_absent"
                    ] += 1
                    by_family[family]["extent_shifted"] += 1
                else:
                    entry["extent_shifted"] = False
            else:
                entry["extent_shifted"] = False
            per_plant.append(entry)
    return {
        "step": "2_drift_versus_alternatives",
        "totals": {key: int(value) for key, value in sorted(totals.items())},
        "by_family": {
            family: {key: int(value) for key, value in sorted(counter.items())}
            for family, counter in sorted(by_family.items())
        },
        "plants": per_plant,
    }


# ---------------------------------------------------------------------------
# Steps 3/4 - placement reconstruction and re-measurement
# ---------------------------------------------------------------------------


def _signature_table(chains: Sequence[ev2a.GeometricChain]) -> dict[str, Any]:
    classes = Counter(
        str(ev2a.classify_chain(chain)["chain_class"]) for chain in chains
    )
    return {
        "signature": int(classes.get(ev2a.CHAIN_SIGNATURE, 0)),
        "by_class": {name: int(classes.get(name, 0)) for name in ev2a.CHAIN_CLASSES},
    }


def _placed_row_class(
    reconstruction: Reconstruction,
) -> dict[str, Any]:
    """Chain class of every newly placed contradicted row (counts by class)."""

    chain_by_key: dict[str, ev2a.GeometricChain] = {}
    for chain in reconstruction.placed_chains:
        for segment in chain.segments:
            chain_by_key.setdefault(segment.annotation_key, chain)
    classes = Counter()
    placed = 0
    for key in reconstruction.placements:
        chain = chain_by_key.get(key)
        if chain is None:
            classes["dropped_on_rebuild"] += 1
            continue
        placed += 1
        classes[str(ev2a.classify_chain(chain)["chain_class"])] += 1
    return {
        "placed": placed,
        "by_chain_class": {key: int(value) for key, value in sorted(classes.items())},
    }


def unmutated_recovery(
    inventory_path: Path,
) -> dict[str, Any]:
    inventory = _inventory_entries(inventory_path)
    families: list[dict[str, Any]] = []
    totals: Counter = Counter()
    gate_totals: dict[str, Counter] = {gate: Counter() for gate in GATES}
    set_b_survivors: dict[str, Any] = {}
    for family, entry in _native_entries(inventory):
        payload = read_run(Path(str(entry["data_root"])))
        if not payload.get("available"):
            continue
        readings, row_by_key = _readings(payload["rows"])
        reconstruction = reconstruct(readings, row_by_key)
        base = _signature_table(reconstruction.base_chains)
        placed = _signature_table(reconstruction.placed_chains)
        gate_block: dict[str, Any] = {}
        for gate in GATES:
            require_plausible, require_stable = gate_flags(gate)
            base_gate = gate_summary(
                reconstruction.base_chains,
                row_by_key,
                require_plausible_one=require_plausible,
                require_stable=require_stable,
            )
            placed_gate = gate_summary(
                reconstruction.placed_chains,
                row_by_key,
                require_plausible_one=require_plausible,
                require_stable=require_stable,
            )
            gate_block[gate] = {
                "base_signature": base_gate["signature"],
                "base_surviving": base_gate["surviving"],
                "placed_signature": placed_gate["signature"],
                "placed_surviving": placed_gate["surviving"],
            }
            gate_totals[gate]["base_signature"] += base_gate["signature"]
            gate_totals[gate]["base_surviving"] += base_gate["surviving"]
            gate_totals[gate]["placed_signature"] += placed_gate["signature"]
            gate_totals[gate]["placed_surviving"] += placed_gate["surviving"]
        newly_placed = _placed_row_class(reconstruction)
        pages = int(payload["pages"])
        block = {
            "family": family,
            "pages": pages,
            "annotations": len(payload["rows"]),
            "readings_included": len(readings),
            "reconstructed_chains": len(reconstruction.base_chains),
            "base": base,
            "placed": placed,
            "base_signature_per_100_sheets": (
                round(base["signature"] / pages * 100.0, 3) if pages else None
            ),
            "placed_signature_per_100_sheets": (
                round(placed["signature"] / pages * 100.0, 3) if pages else None
            ),
            "placement_outcomes": {
                key: int(value) for key, value in sorted(reconstruction.placement_stats.items())
            },
            "placements": len(reconstruction.placements),
            "placed_rows": newly_placed,
            "dropped_on_rebuild": int(reconstruction.dropped_on_rebuild),
            "gates": gate_block,
            "base_refused": {
                key: int(value) for key, value in sorted(reconstruction.base_refused.items())
            },
            "placed_refused": {
                key: int(value) for key, value in sorted(reconstruction.placed_refused.items())
            },
        }
        families.append(block)
        totals["families"] += 1
        totals["pages"] += pages
        totals["annotations"] += len(payload["rows"])
        totals["readings_included"] += len(readings)
        totals["base_signature"] += base["signature"]
        totals["placed_signature"] += placed["signature"]
        totals["placements"] += len(reconstruction.placements)
        totals["placed_rows_in_chain"] += newly_placed["placed"]
        totals["placed_rows_dropped"] += newly_placed["by_chain_class"].get(
            "dropped_on_rebuild", 0
        )
        for name, value in reconstruction.placement_stats.items():
            totals[f"outcome_{name}"] += int(value)
        if family == "set-b":
            set_b_survivors = {
                "base_signature": base["signature"],
                "placed_signature": placed["signature"],
                "gates": {
                    gate: {
                        "base_surviving": gate_block[gate]["base_surviving"],
                        "placed_surviving": gate_block[gate]["placed_surviving"],
                    }
                    for gate in GATES
                },
            }
    return {
        "step": "4b_unmutated_noise",
        "families": families,
        "totals": {
            "families": int(totals["families"]),
            "pages": int(totals["pages"]),
            "annotations": int(totals["annotations"]),
            "readings_included": int(totals["readings_included"]),
            "base_signature": int(totals["base_signature"]),
            "placed_signature": int(totals["placed_signature"]),
            "base_signature_per_100_sheets": (
                round(totals["base_signature"] / totals["pages"] * 100.0, 3)
                if totals["pages"]
                else None
            ),
            "placed_signature_per_100_sheets": (
                round(totals["placed_signature"] / totals["pages"] * 100.0, 3)
                if totals["pages"]
                else None
            ),
            "placements": int(totals["placements"]),
            "placed_rows_in_chain": int(totals["placed_rows_in_chain"]),
            "placed_rows_dropped": int(totals["placed_rows_dropped"]),
            "placement_outcomes": {
                key[len("outcome_") :]: int(value)
                for key, value in sorted(totals.items())
                if key.startswith("outcome_")
            },
        },
        "gates": {
            gate: {key: int(value) for key, value in sorted(counter.items())}
            for gate, counter in gate_totals.items()
        },
        "set_b_signatures": set_b_survivors,
    }


def planted_recovery(
    ledger_paths: Mapping[str, Path],
    work_roots: Mapping[str, Path],
) -> dict[str, Any]:
    per_plant: list[dict[str, Any]] = []
    totals: Counter = Counter()
    by_family: dict[str, Counter] = defaultdict(Counter)
    for phase in ("ev2a", "ev2b"):
        ledger_path = ledger_paths.get(phase)
        work_root = work_roots.get(phase)
        if ledger_path is None or work_root is None:
            continue
        plants = _plants(ledger_path)
        contexts: dict[tuple[str, str], dict[str, Any]] = {}
        for position, plan in enumerate(plants):
            family = str(plan["family"])
            key = (phase, family)
            if key not in contexts:
                contexts[key] = _batch_context(Path(work_root) / family / "batch-00", phase)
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
                continue
            identity_annotation, mutated_annotation = _locate_annotations(plan, context)
            identity_row = _row_for(identity_annotation, context["identity"])
            mutated_row = _row_for(mutated_annotation, context["mutated"])
            if identity_row is None or mutated_row is None:
                entry["status"] = "row_missing"
                per_plant.append(entry)
                totals["row_missing"] += 1
                continue
            identity_chain = context["identity"]["chain_by_key"].get(
                str(identity_annotation["annotation_key"])
            )
            identity_class = (
                str(ev2a.classify_chain(identity_chain)["chain_class"])
                if identity_chain
                else "not_in_chain"
            )
            entry["identity_class"] = identity_class
            eligible = identity_class == ev2a.CHAIN_ALL_MEMBERS_AGREE
            entry["eligible"] = bool(eligible)
            if eligible:
                totals["eligible"] += 1
                by_family[family]["eligible"] += 1
            readings = context["mutated"]["readings"]
            row_by_key = context["mutated"]["row_by_key"]
            reconstruction = reconstruct(readings, row_by_key)
            mutated_key = str(mutated_annotation["annotation_key"])
            base_chain = context["mutated"]["chain_by_key"].get(mutated_key)
            base_class = (
                str(ev2a.classify_chain(base_chain)["chain_class"]) if base_chain else "not_in_chain"
            )
            placed_chain = _chain_containing(reconstruction.placed_chains, mutated_key)
            placed_class = (
                str(ev2a.classify_chain(placed_chain)["chain_class"])
                if placed_chain
                else "not_in_chain"
            )
            entry["base_chain_class"] = base_class
            entry["placed_chain_class"] = placed_class
            entry["base_signature"] = base_class == ev2a.CHAIN_SIGNATURE
            entry["placed_signature"] = placed_class == ev2a.CHAIN_SIGNATURE
            base_keys = {
                segment.annotation_key
                for chain in reconstruction.base_chains
                for segment in chain.segments
            }
            group_by_key = {
                reading.annotation_key: group
                for group in _group_readings(readings).values()
                for reading in group
            }
            target_group = group_by_key.get(mutated_key)
            target = (
                next(
                    (
                        reading
                        for reading in target_group
                        if reading.annotation_key == mutated_key
                    ),
                    None,
                )
                if target_group
                else None
            )
            if target is not None:
                outcome, _extent = placement_outcome(
                    target_group, base_keys, row_by_key, target
                )
                entry["placement"] = outcome
                if outcome == PLACED:
                    totals["placed_members"] += 1
            else:
                entry["placement"] = "outside_reconstruction"
            entry["identity_extent_in_mutated_alternatives"] = bool(
                identity_extent_in_mutated_alternatives(identity_row, mutated_row)["present"]
            )
            if eligible:
                totals["eligible_base_signature"] += int(entry["base_signature"])
                totals["eligible_placed_signature"] += int(entry["placed_signature"])
                by_family[family]["base_signature"] += int(entry["base_signature"])
                by_family[family]["placed_signature"] += int(entry["placed_signature"])
                row = row_by_key.get(mutated_key)
                for gate in GATES:
                    require_plausible, require_stable = gate_flags(gate)
                    passed = gate_passes(
                        row,
                        require_plausible_one=require_plausible,
                        require_stable=require_stable,
                    )
                    if passed:
                        totals[f"eligible_gate_pass_{gate}"] += 1
                        by_family[family][f"gate_pass_{gate}"] += 1
                    if passed and entry["base_signature"]:
                        totals[f"eligible_signature_with_gate_{gate}"] += 1
                        by_family[family][f"signature_with_gate_{gate}"] += 1
            per_plant.append(entry)
    totals["base_signature_all"] = sum(
        1 for item in per_plant if item.get("base_signature")
    )
    totals["placed_signature_all"] = sum(
        1 for item in per_plant if item.get("placed_signature")
    )
    return {
        "step": "4a_planted_recall",
        "totals": {key: int(value) for key, value in sorted(totals.items())},
        "by_family": {
            family: {key: int(value) for key, value in sorted(counter.items())}
            for family, counter in sorted(by_family.items())
        },
        "plants": per_plant,
    }


# ---------------------------------------------------------------------------
# Assembly and privacy
# ---------------------------------------------------------------------------


def published_strings(payload: Any) -> list[str]:
    strings: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, str):
            strings.append(value)
        elif isinstance(value, Mapping):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(payload)
    return strings


def published_privacy_scan(payload: Any, *, max_string: int = 300) -> dict[str, int]:
    """Scan a published payload for drawing text, percentages or file names."""

    strings = published_strings(payload)
    numeric_only = [
        text
        for text in strings
        if text.strip().lstrip("+-").replace(".", "", 1).isdigit()
    ]
    percent_figures = [text for text in strings if "%" in text]
    dimension_like = [
        text
        for text in strings
        if len(text.split()) == 2 and text.split()[1] == "mm"
    ]
    file_like = [
        text
        for text in strings
        if text.lower().endswith((".pdf", ".sqlite3", ".json", ".py"))
    ]
    long_strings = [text for text in strings if len(text) > max_string]
    suspicious = (
        len(numeric_only)
        + len(percent_figures)
        + len(dimension_like)
        + len(file_like)
        + len(long_strings)
    )
    return {
        "string_values": len(strings),
        "numeric_only": len(numeric_only),
        "percent_figures": len(percent_figures),
        "dimension_like": len(dimension_like),
        "file_like": len(file_like),
        "too_long": len(long_strings),
        "suspicious": suspicious,
    }


def assemble(
    census_path: Path,
    drift_path: Path,
    planted_path: Path,
    noise_path: Path,
    out_path: Path,
) -> dict[str, Any]:
    census = json.loads(Path(census_path).read_text(encoding="utf-8"))
    drift = json.loads(Path(drift_path).read_text(encoding="utf-8"))
    planted = json.loads(Path(planted_path).read_text(encoding="utf-8"))
    noise = json.loads(Path(noise_path).read_text(encoding="utf-8"))
    payload: dict[str, Any] = {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts, class names, booleans and buckets only. Plant plans, private "
            "ledgers and every mutated/identity root stay under the private "
            "temporary root and were not copied into this file."
        ),
        "method": {
            "source": (
                "persisted dimension_annotations rows only; no PDF geometry was "
                "re-derived and nothing was written back"
            ),
            "reconstruction": (
                "the EV-2A read-only replay of the production grouping rules over "
                "every persisted status (production R-J1 cannot form a chain "
                "through a contradicted member)"
            ),
            "placement": (
                "an unplaced contradicted member is placed at the one persisted "
                "plausible extent on its own line whose substitution lets the "
                "unchanged grouping form a chain containing it with a matching "
                "parallel overall; the printed value is never read"
            ),
            "gates": (
                "plausible_geometry_count = 1 and geometry_stable = true on the "
                "signature's contradicted member, applied to base and placed chains"
            ),
            "buckets": (
                "geometry shifts are published as under 1 pt, 1-5 pt and over 5 pt; "
                "the two-sided similarity test is a same-bucket test within 1 pt"
            ),
        },
        "not_established": [
            "sample size is small and the sets are known (non-blind)",
            "no human adjudication of any mutation, chain or untouched signature",
            "the planted population is not a statistical sample of real drafting errors",
            "a placed chain is a read-only reconstruction, not a production detection",
            "the identity-run extent is not proof that a real drawing is self-consistent",
        ],
        "persisted_alternatives": census,
        "drift": drift,
        "placement": {
            "planted": planted,
            "unmutated": noise,
        },
        "privacy": {},
    }
    planted_totals = planted.get("totals") or {}
    noise_totals = noise.get("totals") or {}
    payload["separation"] = {
        "eligible_plants": int(planted_totals.get("eligible") or 0),
        "base_signature_eligible": int(planted_totals.get("eligible_base_signature") or 0),
        "placed_signature_eligible": int(
            planted_totals.get("eligible_placed_signature") or 0
        ),
        "unmutated_pages": int(noise_totals.get("pages") or 0),
        "base_signature_unmutated": int(noise_totals.get("base_signature") or 0),
        "placed_signature_unmutated": int(noise_totals.get("placed_signature") or 0),
        "newly_placed_unmutated_rows": int(noise_totals.get("placed_rows_in_chain") or 0),
        "rule": (
            "the signature is separable only if it stays rare on untouched sheets "
            "and fires on every eligible planted typo, with and without placement"
        ),
    }
    payload["privacy"] = published_privacy_scan(payload)
    _write(out_path, payload)
    return payload


def _write(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    census = sub.add_parser("census", help="Step 1 persisted-alternative census.")
    census.add_argument("--inventory", required=True)
    census.add_argument("--ev2a-ledger", required=True)
    census.add_argument("--ev2a-work-root", required=True)
    census.add_argument("--ev2b-ledger", required=True)
    census.add_argument("--ev2b-work-root", required=True)
    census.add_argument("--out", required=True)

    drift = sub.add_parser("drift", help="Step 2 drift versus persisted alternatives.")
    drift.add_argument("--ev2a-ledger", required=True)
    drift.add_argument("--ev2a-work-root", required=True)
    drift.add_argument("--ev2b-ledger", required=True)
    drift.add_argument("--ev2b-work-root", required=True)
    drift.add_argument("--out", required=True)

    planted = sub.add_parser("planted", help="Step 4a planted recall with placement.")
    planted.add_argument("--ev2a-ledger", required=True)
    planted.add_argument("--ev2a-work-root", required=True)
    planted.add_argument("--ev2b-ledger", required=True)
    planted.add_argument("--ev2b-work-root", required=True)
    planted.add_argument("--out", required=True)

    noise = sub.add_parser("noise", help="Step 4b/4c untouched noise with placement.")
    noise.add_argument("--inventory", required=True)
    noise.add_argument("--out", required=True)

    merge = sub.add_parser("assemble", help="Merge the counts-only step files.")
    merge.add_argument("--census", required=True)
    merge.add_argument("--drift", required=True)
    merge.add_argument("--planted", required=True)
    merge.add_argument("--noise", required=True)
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

    if args.command == "census":
        payload = census_counts(Path(args.inventory), ledgers, work_roots)
        _write(Path(args.out), payload)
        print(json.dumps(payload["plants"], sort_keys=True))
        return 0
    if args.command == "drift":
        payload = drift_counts(ledgers, work_roots)
        _write(Path(args.out), payload)
        print(json.dumps(payload["totals"], sort_keys=True))
        return 0
    if args.command == "planted":
        payload = planted_recovery(ledgers, work_roots)
        _write(Path(args.out), payload)
        print(json.dumps(payload["totals"], sort_keys=True))
        return 0
    if args.command == "noise":
        payload = unmutated_recovery(Path(args.inventory))
        _write(Path(args.out), payload)
        print(
            json.dumps(
                {
                    key: payload["totals"][key]
                    for key in (
                        "pages",
                        "base_signature",
                        "placed_signature",
                        "placements",
                        "placed_rows_in_chain",
                    )
                },
                sort_keys=True,
            )
        )
        return 0
    if args.command == "assemble":
        payload = assemble(
            Path(args.census),
            Path(args.drift),
            Path(args.planted),
            Path(args.noise),
            Path(args.out),
        )
        print(json.dumps(payload["privacy"], sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())


