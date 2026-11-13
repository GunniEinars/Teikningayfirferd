"""EV-4B: how much engineering coverage does wrong view-to-scale attribution cost?

EV-4A found 8 views whose own dimensions agree on one ratio that is not 1.
The reviewer opened the seven standard-implied candidates in the real PDFs and
found that every one of those pages also prints the implied scale as a second
declaration, with exact ratios (1.9999, 0.5000, 0.4000). They are engine
view-to-scale attribution mistakes on multi-scale sheets, not drafting errors.
This phase measures the *yield* of the mistake, read-only and counts only:

* which candidate views have an alternative declaration persisted for the same
  page, so a re-attribution could exist at all;
* how the readings of the mostly-agree and mixed views split between the
  declared scale, another declaration on the page and neither (cross-view
  bleed);
* whether the alternative declaration is spatially nearer the view's dimension
  cluster than the declaration the engine assigned, and whether both belong to
  one drawing segment (value-free discriminants only);
* how many currently uncorroborated readings would be corroborated at the
  alternative declaration, and of those how many would sit in a reconstructed
  R-J1 chain or join an R-I1 duplicate-extent group;
* how many currently corroborated readings would lose that status if a whole
  view were re-attributed.

The definition of the reading and of the view ratio is EV-4A's: native
millimetre linear dimensions, explicit view scale, a resolved view assignment and
a usable stored-frame extension-line pair (``ev2d.ends_extent``); the extent is
read from persisted ``termination_json.ends`` and never selected by the printed
value. No production code, schema, flag, rule or user-visible output changes.

Privacy: stdout prints counts and class names only. The private locator (page
file names, identifiers and boxes) is written under ``%TEMP%\\kilo\\ev4b\\``
and is not read back. The published JSON carries counts and bucket names only.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import ev2a_chain_contradiction as ev2a  # noqa: E402
import ev2c_recover_drift as ev2c  # noqa: E402
import ev2d_termination_extent as ev2d  # noqa: E402
import ev4a_view_scale as ev4a  # noqa: E402
from bim_engine.duplicate_dimension import (  # noqa: E402
    BOUNDARY_TOLERANCE_PT,
    _association_footprint,
)

PHASE = "EV-4B"
MM_PER_PT = ev4a.MM_PER_PT

#: The phase's agreement tolerances (EV-4A's own constants are reused).
AGREEMENT_TOLERANCE = ev4a.AGREEMENT_TOLERANCE  # 2 %
DECLARATION_TOLERANCE = ev4a.STANDARD_SCALE_TOLERANCE  # 3 %
#: A "different" declaration must differ materially from the declared scale, not
#: by one integer denominator that is within the tolerance (e.g. 49 versus 50).
DECLARATION_MATERIAL = DECLARATION_TOLERANCE

#: Step 1 classes among the candidate views.
ELSEWHERE_CONSISTENT = "elsewhere_consistent"
ELSEWHERE_STANDARD_ONLY = "elsewhere_standard_only"
NO_ALTERNATIVE = "no_alternative"
ALTERNATIVE_CLASSES = (
    ELSEWHERE_CONSISTENT,
    ELSEWHERE_STANDARD_ONLY,
    NO_ALTERNATIVE,
)

#: Step 2 reading buckets (disjoint).
READING_BOTH = "both"
READING_DECLARED_ONLY = "declared_only"
READING_ALTERNATIVE_ONLY = "alternative_only"
READING_NEITHER = "neither"
READING_BUCKETS = (
    READING_BOTH,
    READING_DECLARED_ONLY,
    READING_ALTERNATIVE_ONLY,
    READING_NEITHER,
)

#: Step 3 spatial outcomes.
NEARER_ALTERNATIVE = "alternative_nearer"
NEARER_ASSIGNED = "assigned_nearer"
NEARER_TIE = "tie"
NEARER_UNKNOWN = "unknown"
NEARER_CLASSES = (NEARER_ALTERNATIVE, NEARER_ASSIGNED, NEARER_TIE, NEARER_UNKNOWN)
SEGMENT_SAME_VIEW = "same_view"
SEGMENT_SAME_CLUSTER = "same_cluster"
SEGMENT_DIFFERENT = "different_segment"
SEGMENT_UNKNOWN = "unknown_segment"
SEGMENT_CLASSES = (
    SEGMENT_SAME_VIEW,
    SEGMENT_SAME_CLUSTER,
    SEGMENT_DIFFERENT,
    SEGMENT_UNKNOWN,
)

#: Step 4 R-I1 join outcomes.
RI1_JOINABLE = "joinable"
RI1_NO_FOOTPRINT = "duplicate_extent_without_footprint"
RI1_NOT_DUPLICATED = "extent_not_duplicated"
RI1_CLASSES = (RI1_JOINABLE, RI1_NO_FOOTPRINT, RI1_NOT_DUPLICATED)

#: Two declarations are spatially tied when their distances differ by <= 1 pt.
DISTANCE_TIE_PT = 1.0


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Declaration:
    """One persisted scale declaration and the view that carries it."""

    denominator: int
    kind: str
    owner_view_key: str
    owner_scope: str
    cluster_id: str | None
    bbox: tuple[float, float, float, float] | None

    def sort_key(self) -> tuple[Any, ...]:
        return (
            self.denominator,
            self.kind,
            self.owner_view_key,
            self.bbox or (0.0, 0.0, 0.0, 0.0),
        )


def declaration_is_material(different: int, declared: int) -> bool:
    """``different`` is a materially different scale, not a near-duplicate."""

    if declared <= 0 or different <= 0:
        return False
    return different != declared and abs(different - declared) > (
        DECLARATION_MATERIAL * declared
    )


def alternative_matches(
    declarations: Sequence[Declaration],
    declared: int,
    implied: float,
) -> list[Declaration]:
    """Declarations of the same page whose scale is the implied one (3 %)."""

    if implied <= 0:
        return []
    out = [
        item
        for item in declarations
        if declaration_is_material(item.denominator, declared)
        and abs(float(item.denominator) - float(implied))
        <= DECLARATION_TOLERANCE * float(implied)
    ]
    return sorted(out, key=lambda item: item.sort_key())


def class_of_candidate(
    cluster_result: Mapping[str, Any],
    declarations: Sequence[Declaration],
    declared: int,
) -> tuple[str, list[Declaration]]:
    """Step 1: elsewhere-consistent, standard-only or no alternative."""

    if cluster_result.get("category") != ev4a.VIEW_CANDIDATE:
        return "", []
    ratio = cluster_result.get("best_ratio")
    if ratio is None:
        return "", []
    implied = float(declared) * float(ratio)
    matches = alternative_matches(declarations, declared, implied)
    if matches:
        return ELSEWHERE_CONSISTENT, matches
    if bool(cluster_result.get("standard_match")):
        return ELSEWHERE_STANDARD_ONLY, []
    return NO_ALTERNATIVE, []


def implied_reading_denominator(printed_value: float, span_pt: float) -> float | None:
    """The denominator the drawn span and printed value imply (no label used)."""

    if span_pt <= 0 or printed_value <= 0:
        return None
    return float(printed_value) / (float(span_pt) * MM_PER_PT)


def agrees_at_denominator(
    implied: float | None,
    denominator: int,
    tolerance: float = AGREEMENT_TOLERANCE,
) -> bool:
    if implied is None or denominator <= 0:
        return False
    return abs(float(implied) - float(denominator)) <= tolerance * float(denominator)


def reading_bucket(
    implied: float | None,
    declared: int,
    declarations: Sequence[Declaration],
) -> str:
    """Step 2: declared only, an alternative only, both or neither."""

    declared_ok = agrees_at_denominator(implied, declared)
    alternative_ok = any(
        item.denominator != declared
        and agrees_at_denominator(implied, item.denominator)
        for item in declarations
    )
    if declared_ok and alternative_ok:
        return READING_BOTH
    if declared_ok:
        return READING_DECLARED_ONLY
    if alternative_ok:
        return READING_ALTERNATIVE_ONLY
    return READING_NEITHER


def chosen_alternative(
    matches: Sequence[Declaration],
    cluster_box: tuple[float, float, float, float] | None,
) -> Declaration | None:
    """The nearest matching declaration to the dimension cluster.

    A spatial re-attribution could only ever select the nearest matching
    declaration, so that is the fairest candidate. When the cluster box is
    unavailable the deterministic declaration order is used.
    """

    if not matches:
        return None
    if cluster_box is None:
        return sorted(matches, key=lambda item: item.sort_key())[0]
    ranked = sorted(
        matches,
        key=lambda item: (
            _bbox_distance(item.bbox, cluster_box)
            if item.bbox is not None
            else math.inf,
            item.sort_key(),
        ),
    )
    return ranked[0]


def _bbox_distance(
    a: Sequence[float] | None,
    b: Sequence[float] | None,
) -> float:
    if a is None or b is None:
        return math.inf
    dx = max(0.0, max(float(a[0]), float(b[0])) - min(float(a[2]), float(b[2])))
    dy = max(0.0, max(float(a[1]), float(b[1])) - min(float(a[3]), float(b[3])))
    return math.hypot(dx, dy)


def nearer_class(
    assigned: Declaration | None,
    alternative: Declaration | None,
    cluster_box: tuple[float, float, float, float] | None,
) -> str:
    if assigned is None or alternative is None or cluster_box is None:
        return NEARER_UNKNOWN
    if assigned.bbox is None or alternative.bbox is None:
        return NEARER_UNKNOWN
    assigned_distance = _bbox_distance(assigned.bbox, cluster_box)
    alternative_distance = _bbox_distance(alternative.bbox, cluster_box)
    if abs(assigned_distance - alternative_distance) <= DISTANCE_TIE_PT:
        return NEARER_TIE
    if alternative_distance < assigned_distance:
        return NEARER_ALTERNATIVE
    return NEARER_ASSIGNED


#: Published distance-ratio buckets between the alternative and assigned boxes.
DISTANCE_ASSIGNED_CONTAINS = "assigned_contains_cluster"
DISTANCE_ALTERNATIVE_NOT_FARTHER = "alternative_not_farther"
DISTANCE_1_TO_2 = "1_to_2"
DISTANCE_2_TO_5 = "2_to_5"
DISTANCE_OVER_5 = "over_5"
DISTANCE_UNKNOWN = "unknown"
DISTANCE_BUCKETS = (
    DISTANCE_ASSIGNED_CONTAINS,
    DISTANCE_ALTERNATIVE_NOT_FARTHER,
    DISTANCE_1_TO_2,
    DISTANCE_2_TO_5,
    DISTANCE_OVER_5,
    DISTANCE_UNKNOWN,
)


def distance_ratio_bucket(
    assigned_distance: float | None,
    alternative_distance: float | None,
) -> str:
    """How much farther the alternative declaration is (counts only, no points)."""

    if assigned_distance is None or alternative_distance is None:
        return DISTANCE_UNKNOWN
    if assigned_distance <= 0.0:
        return DISTANCE_ASSIGNED_CONTAINS
    ratio = float(alternative_distance) / float(assigned_distance)
    if ratio <= 1.0:
        return DISTANCE_ALTERNATIVE_NOT_FARTHER
    if ratio <= 2.0:
        return DISTANCE_1_TO_2
    if ratio <= 5.0:
        return DISTANCE_2_TO_5
    return DISTANCE_OVER_5


def segment_class(
    assigned: Declaration | None,
    alternative: Declaration | None,
) -> str:
    """Whether the two declarations belong to one persisted drawing segment."""

    if assigned is None or alternative is None:
        return SEGMENT_UNKNOWN
    if assigned.owner_view_key and assigned.owner_view_key == alternative.owner_view_key:
        return SEGMENT_SAME_VIEW
    if assigned.cluster_id and alternative.cluster_id:
        if assigned.cluster_id == alternative.cluster_id:
            return SEGMENT_SAME_CLUSTER
        return SEGMENT_DIFFERENT
    return SEGMENT_UNKNOWN


def assigned_declaration(
    declarations: Sequence[Declaration],
    view_key: str,
    declared: int,
) -> Declaration | None:
    """The persisted declaration the engine assigned to this view."""

    same_view = [
        item
        for item in declarations
        if item.owner_view_key == view_key and item.denominator == declared
    ]
    if same_view:
        same_view.sort(
            key=lambda item: (
                0 if item.kind == "view_declaration" else 1,
                item.sort_key(),
            )
        )
        return same_view[0]
    page_level = [
        item
        for item in declarations
        if item.owner_scope == "page" and item.denominator == declared
    ]
    if page_level:
        return sorted(page_level, key=lambda item: item.sort_key())[0]
    anywhere = [item for item in declarations if item.denominator == declared]
    if anywhere:
        return sorted(anywhere, key=lambda item: item.sort_key())[0]
    return None


def union_box(
    boxes: Iterable[Sequence[float] | None],
) -> tuple[float, float, float, float] | None:
    kept = [tuple(float(v) for v in box) for box in boxes if box is not None]
    if not kept:
        return None
    return (
        min(box[0] for box in kept),
        min(box[1] for box in kept),
        max(box[2] for box in kept),
        max(box[3] for box in kept),
    )


def same_extent(
    left: tuple[float, float],
    right: tuple[float, float],
    tolerance: float = BOUNDARY_TOLERANCE_PT,
) -> bool:
    return (
        abs(float(left[0]) - float(right[0])) <= tolerance
        and abs(float(left[1]) - float(right[1])) <= tolerance
    )


@dataclass(frozen=True)
class ExtentPeer:
    annotation_key: str
    boundaries: tuple[float, float]
    has_footprint: bool
    status: str


def r_i1_join_class(
    target_key: str,
    target_boundaries: tuple[float, float],
    peers: Sequence[ExtentPeer],
) -> str:
    """Would the reading join an R-I1 duplicate-extent group after a correction?

    R-I1 anchors a group on a closed-footprint extent and attaches a second
    annotation over exactly the same extent in the same page, view and
    orientation. After a scale correction the rescued reading and its peers all
    carry the alternative scale, so scale equality is satisfied. Only geometry
    and the persisted footprint are used here.
    """

    duplicate = [
        peer
        for peer in peers
        if peer.annotation_key != target_key
        and same_extent(target_boundaries, peer.boundaries)
    ]
    if not duplicate:
        return RI1_NOT_DUPLICATED
    if any(peer.has_footprint for peer in duplicate):
        return RI1_JOINABLE
    return RI1_NO_FOOTPRINT


def after_correction_corroborated(
    reading: ev2a.Reading,
    alternatives: Mapping[tuple[str, str], int],
    currently_corroborated: bool,
) -> bool:
    """Counterfactual corroboration after a whole-view re-attribution.

    A view with an alternative declaration is re-attributed in full; readings of
    every other view keep their persisted status. A reading agrees after the
    correction only when the drawn span and printed value imply the alternative
    denominator.
    """

    key = (reading.page_uid, reading.view_key)
    alternative = alternatives.get(key)
    if alternative is None:
        return currently_corroborated
    implied = implied_reading_denominator(reading.printed_value, reading.span_pt)
    return agrees_at_denominator(implied, alternative)


def chain_complete_after_correction(
    chain: ev2a.GeometricChain,
    corroborated: Mapping[str, bool],
) -> bool:
    """A complete chain needs every member and the overall corroborated."""

    members = list(chain.segments) + [chain.overall]
    return all(bool(corroborated.get(item.annotation_key)) for item in members)


# ---------------------------------------------------------------------------
# Persisted-row reading (read-only)
# ---------------------------------------------------------------------------


_ANNOTATION_COLUMNS = (
    ev2c._ANNOTATION_COLUMNS + ", association_json, scale_agreement"
)


def _open_ro(data_root: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(
        f"file:{Path(data_root) / ev2a.DB_FILENAME}?mode=ro", uri=True
    )
    conn.row_factory = sqlite3.Row
    return conn


@dataclass
class FamilyRoot:
    available: bool
    run_id: str = ""
    pages: int = 0
    rows: list[dict[str, Any]] | None = None
    page_locations: dict[str, tuple[str, int]] | None = None
    declarations: dict[str, list[Declaration]] | None = None


def _declaration_records(
    row: Mapping[str, Any],
) -> list[Declaration]:
    parsed = ev4a._json(row.get("scale_declarations_json"))
    evidence = ev4a._object(row.get("evidence_json"))
    cluster_id = evidence.get("cluster_id")
    cluster = str(cluster_id) if cluster_id else None
    out: list[Declaration] = []
    items: list[tuple[Any, bool]] = []
    if isinstance(parsed, list):
        items.extend((item, False) for item in parsed)
    excluded = evidence.get("excluded_declarations")
    if isinstance(excluded, list):
        # Title-block and scale-bar declarations are persisted but deliberately
        # not used for view attribution. A human re-attribution on a multi-scale
        # sheet could still come from the title block, so they are kept as a
        # separate, explicitly marked alternative source.
        items.extend((item, True) for item in excluded)
    for item, is_excluded in items:
        if not isinstance(item, Mapping):
            continue
        try:
            denominator = int(item.get("denominator") or 0)
        except (TypeError, ValueError):
            continue
        if denominator <= 0:
            continue
        bbox = ev4a._bbox(item.get("bbox"))
        kind = str(item.get("kind") or "")
        out.append(
            Declaration(
                denominator=denominator,
                kind=kind,
                owner_view_key="" if is_excluded else str(row.get("view_key") or ""),
                owner_scope="excluded" if is_excluded else str(row.get("scope") or ""),
                cluster_id=None if is_excluded else cluster,
                bbox=bbox,
            )
        )
    return out


def load_family(data_root: Path) -> FamilyRoot:
    conn = _open_ro(Path(data_root))
    try:
        run_id = ev2a._latest_run(conn)
        if run_id is None:
            return FamilyRoot(available=False)
        annotation_rows = conn.execute(
            f"SELECT {_ANNOTATION_COLUMNS} FROM dimension_annotations "
            "WHERE run_id = ?",
            (run_id,),
        ).fetchall()
        view_rows = conn.execute(
            "SELECT page_uid, view_key, scope, scale_declarations_json, "
            "evidence_json FROM drawing_views WHERE run_id = ?",
            (run_id,),
        ).fetchall()
        page_rows = conn.execute(
            "SELECT rp.page_uid, rp.page_index, rf.rel_path "
            "FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
            "WHERE rp.run_id = ?",
            (run_id,),
        ).fetchall()
        pages = ev2a._page_count(conn, run_id)
    finally:
        conn.close()
    declarations: dict[str, list[Declaration]] = defaultdict(list)
    for row in view_rows:
        page_uid = str(row["page_uid"])
        declarations[page_uid].extend(_declaration_records(dict(row)))
    deduped: dict[str, list[Declaration]] = {}
    for page_uid, items in declarations.items():
        seen: set[tuple[Any, ...]] = set()
        kept: list[Declaration] = []
        for item in items:
            key = (
                item.denominator,
                item.kind,
                item.owner_view_key,
                item.bbox,
            )
            if key in seen:
                continue
            seen.add(key)
            kept.append(item)
        deduped[page_uid] = sorted(kept, key=lambda item: item.sort_key())
    page_locations = {
        str(row["page_uid"]): (str(row["rel_path"]), int(row["page_index"]))
        for row in page_rows
    }
    return FamilyRoot(
        available=True,
        run_id=run_id,
        pages=pages,
        rows=[dict(row) for row in annotation_rows],
        page_locations=page_locations,
        declarations=deduped,
    )


# ---------------------------------------------------------------------------
# Census (steps 1-5)
# ---------------------------------------------------------------------------


def _cluster_box(readings: Sequence[ev4a.ViewReading]) -> tuple[float, float, float, float] | None:
    return union_box(reading.text_bbox for reading in readings)


def _extent_peers(
    rows: Sequence[Mapping[str, Any]],
) -> dict[tuple[str, str, str], list[ExtentPeer]]:
    groups: dict[tuple[str, str, str], list[ExtentPeer]] = defaultdict(list)
    for row in rows:
        try:
            low_value = float(row.get("boundary0"))
            high_value = float(row.get("boundary1"))
        except (TypeError, ValueError):
            continue
        if high_value <= low_value:
            continue
        page_uid = str(row.get("page_uid") or "")
        view_key = str(row.get("view_key") or "")
        orientation = str(row.get("orientation") or "")
        if not page_uid or not view_key or orientation not in ("H", "V"):
            continue
        groups[(page_uid, view_key, orientation)].append(
            ExtentPeer(
                annotation_key=str(row.get("annotation_key") or ""),
                boundaries=(low_value, high_value),
                has_footprint=_association_footprint(row.get("association_json"))
                is not None,
                status=str(row.get("status") or ""),
            )
        )
    return groups


def census_family(
    family: str,
    entry: Mapping[str, Any],
    locator_out: list[dict[str, Any]],
) -> dict[str, Any]:
    root = load_family(Path(str(entry["data_root"])))
    block: dict[str, Any] = {"family": family, "available": bool(root.available)}
    if not root.available or root.rows is None:
        return block

    excluded: Counter = Counter()
    groups, examined = ev4a._group_readings(root.rows, excluded)
    row_by_key = {str(row.get("annotation_key")): row for row in root.rows}
    peers_by_group = _extent_peers(root.rows)

    # End-anchored readings and the reconstructed chain population (EV-2D-F).
    readings, _row_map = ev2c._readings(root.rows)
    anchored, _anchor_stats = ev2d.ends_readings(readings, row_by_key)
    chains, chain_refusals = ev2a.build_chains(anchored)
    chain_by_key: dict[str, ev2a.GeometricChain] = {}
    for chain in chains:
        for member in list(chain.segments) + [chain.overall]:
            chain_by_key.setdefault(member.annotation_key, chain)
    base_chains, base_refusals = ev2a.build_chains(readings)
    base_chain_by_key: dict[str, ev2a.GeometricChain] = {}
    for chain in base_chains:
        for member in list(chain.segments) + [chain.overall]:
            base_chain_by_key.setdefault(member.annotation_key, chain)

    # Step 1/2: classify every view that has at least three usable readings.
    view_categories: Counter = Counter()
    alternative_classes: Counter = Counter()
    alternative_kinds: Counter = Counter()
    step2 = {
        category: {bucket: 0 for bucket in READING_BUCKETS}
        for category in (
            ev4a.VIEW_ALL_AGREE,
            ev4a.VIEW_MOSTLY_AGREE,
            ev4a.VIEW_MIXED,
            ev4a.VIEW_CANDIDATE,
        )
    }
    step2_views = {category: 0 for category in step2}
    step2_readings = {category: 0 for category in step2}
    step2_view_flags = {
        category: {"views_with_alternative": 0, "views_with_neither": 0}
        for category in step2
    }

    nearer: Counter = Counter()
    segment: Counter = Counter()
    spatial = Counter()
    alternative_chosen_kinds: Counter = Counter()
    distance_ratio: Counter = Counter()
    yield_counts: Counter = Counter()
    risk: Counter = Counter()
    alternatives_by_view: dict[tuple[str, str], int] = {}

    candidates: list[tuple[tuple[str, str, int], list[ev4a.ViewReading], Mapping[str, Any], str, list[Declaration]]] = []

    for key, view_readings in sorted(groups.items(), key=lambda pair: repr(pair[0])):
        page_uid, view_key, scale = key
        if len(view_readings) < ev4a.CANDIDATE_MIN_READINGS:
            continue
        page_declarations = (root.declarations or {}).get(page_uid, [])
        result = ev4a.classify_ratios(
            [reading.ratio for reading in view_readings], scale
        )
        category = str(result["category"])
        view_categories[category] += 1
        step2_views[category] += 1
        step2_readings[category] += len(view_readings)
        view_buckets: Counter = Counter()
        for reading in view_readings:
            implied = implied_reading_denominator(
                reading.printed_value, reading.extent[1] - reading.extent[0]
            )
            bucket = reading_bucket(implied, scale, page_declarations)
            view_buckets[bucket] += 1
            step2[category][bucket] += 1
        if view_buckets[READING_ALTERNATIVE_ONLY] or view_buckets[READING_BOTH]:
            step2_view_flags[category]["views_with_alternative"] += 1
        if view_buckets[READING_NEITHER]:
            step2_view_flags[category]["views_with_neither"] += 1
        cls, matches = class_of_candidate(result, page_declarations, scale)
        if not cls:
            continue
        alternative_classes[cls] += 1
        for item in matches:
            alternative_kinds[item.kind] += 1
        if cls != ELSEWHERE_CONSISTENT:
            continue
        cluster_box = _cluster_box(view_readings)
        alternative = chosen_alternative(matches, cluster_box)
        if alternative is None:
            continue
        alternatives_by_view[(page_uid, view_key)] = alternative.denominator
        assigned = assigned_declaration(page_declarations, view_key, scale)
        nearer_class_value = nearer_class(assigned, alternative, cluster_box)
        nearer[nearer_class_value] += 1
        segment_class_value = segment_class(assigned, alternative)
        segment[segment_class_value] += 1
        spatial["alternative_declarations"] += len(matches)
        spatial["multiple_alternatives"] += 1 if len(matches) > 1 else 0
        spatial["assigned_bbox_present"] += 1 if assigned and assigned.bbox else 0
        spatial["alternative_bbox_present"] += 1 if alternative.bbox else 0
        spatial["assigned_cluster_present"] += (
            1 if assigned and assigned.cluster_id else 0
        )
        spatial["alternative_cluster_present"] += (
            1 if alternative.cluster_id else 0
        )
        spatial["chosen_same_view"] += (
            1 if alternative.owner_view_key == view_key else 0
        )
        alternative_chosen_kinds[alternative.kind] += 1
        assigned_distance = (
            _bbox_distance(assigned.bbox, cluster_box)
            if assigned is not None and assigned.bbox is not None and cluster_box
            else None
        )
        alternative_distance = (
            _bbox_distance(alternative.bbox, cluster_box)
            if alternative.bbox is not None and cluster_box
            else None
        )
        distance_ratio[
            distance_ratio_bucket(assigned_distance, alternative_distance)
        ] += 1
        candidates.append((key, view_readings, alternative, cls, matches))

        # Step 4: rescued readings and their downstream yield.
        rescued_here = 0
        for reading in view_readings:
            row = row_by_key.get(reading.annotation_key)
            corroborated = False
            if row is not None:
                evidence = ev4a._object(row.get("evidence_json"))
                corroboration = ev4a._object(
                    evidence.get("measurement_corroboration")
                )
                corroborated = str(corroboration.get("status") or "") == "corroborated"
            implied = implied_reading_denominator(
                reading.printed_value, reading.extent[1] - reading.extent[0]
            )
            would_corroborate = agrees_at_denominator(
                implied, alternative.denominator
            )
            if corroborated:
                risk["corroborated_in_elsewhere_views"] += 1
                if not would_corroborate:
                    risk["demoted_by_reattribution"] += 1
                else:
                    risk["corroborated_at_both"] += 1
                continue
            if not would_corroborate:
                risk["not_corroborated_stays"] += 1
                continue
            rescued_here += 1
            yield_counts["rescued_readings"] += 1
            chain = chain_by_key.get(reading.annotation_key)
            if chain is not None:
                yield_counts["rescued_in_reconstructed_chain"] += 1
            if reading.annotation_key in base_chain_by_key:
                yield_counts["rescued_in_selected_boundary_chain"] += 1
            peer_group = peers_by_group.get((page_uid, view_key, reading.orientation), [])
            join = r_i1_join_class(
                reading.annotation_key, reading.extent, peer_group
            )
            yield_counts[f"r_i1_{join}"] += 1

        # Private locator: only names and boxes, never published.
        location = (root.page_locations or {}).get(page_uid)
        locator_out.append(
            {
                "family": family,
                "rel_path": location[0] if location else None,
                "page_index": location[1] if location else None,
                "page_uid": page_uid,
                "view_key": view_key,
                "declared_scale": scale,
                "implied_denominator": round(float(result["implied_denominator"]), 3),
                "alternative_denominator": alternative.denominator,
                "alternative_kind": alternative.kind,
                "alternative_views": len(matches),
                "readings": len(view_readings),
                "rescued": rescued_here,
                "nearer": nearer_class_value,
                "segment": segment_class_value,
                "cluster_bbox": (
                    [round(float(v), 3) for v in cluster_box] if cluster_box else None
                ),
                "assigned_bbox": (
                    [round(float(v), 3) for v in assigned.bbox]
                    if assigned and assigned.bbox
                    else None
                ),
                "alternative_bbox": (
                    [round(float(v), 3) for v in alternative.bbox]
                    if alternative.bbox
                    else None
                ),
            }
        )

    # Second pass: complete chains after the whole-view correction map exists.
    corroborated_after: dict[str, bool] = {}
    corroborated_before: dict[str, bool] = {}
    for reading in anchored:
        before = str(reading.corroboration) == "corroborated"
        corroborated_before[reading.annotation_key] = before
        corroborated_after[reading.annotation_key] = after_correction_corroborated(
            reading, alternatives_by_view, before
        )
    rescued_keys = {
        reading.annotation_key
        for _key, view_readings, _alt, _cls, _matches in candidates
        for reading in view_readings
        if not corroborated_before.get(reading.annotation_key, False)
        and agrees_at_denominator(
            implied_reading_denominator(
                reading.printed_value, reading.extent[1] - reading.extent[0]
            ),
            _alt.denominator,
        )
    }
    for key in rescued_keys:
        chain = chain_by_key.get(key)
        if chain is not None and chain_complete_after_correction(
            chain, corroborated_after
        ):
            yield_counts["rescued_chain_complete_after_correction"] += 1
    for reading in anchored:
        if reading.annotation_key in rescued_keys:
            continue
        if not corroborated_before.get(reading.annotation_key, False) and (
            corroborated_after.get(reading.annotation_key, False)
        ):
            yield_counts["other_readings_gained"] += 1

    block.update(
        {
            "pages": root.pages,
            "annotations": len(root.rows),
            "included_readings": sum(
                1 for row in root.rows if ev2a.reading_from_row(row) is not None
            ),
            "ends_readings": sum(len(items) for items in groups.values()),
            "views_examined": len(examined),
            "views_with_ends": len(groups),
            "views_ge3": sum(
                1 for items in groups.values() if len(items) >= ev4a.CANDIDATE_MIN_READINGS
            ),
            "view_categories": {
                category: int(view_categories.get(category, 0))
                for category in (
                    ev4a.VIEW_ALL_AGREE,
                    ev4a.VIEW_MOSTLY_AGREE,
                    ev4a.VIEW_MIXED,
                    ev4a.VIEW_CANDIDATE,
                )
            },
            "alternative_classes": {
                cls: int(alternative_classes.get(cls, 0))
                for cls in ALTERNATIVE_CLASSES
            },
            "alternative_declaration_kinds": {
                key: int(value)
                for key, value in sorted(alternative_kinds.items())
            },
            "step2": {
                category: {
                    "views": int(step2_views[category]),
                    "readings": int(step2_readings[category]),
                    "views_with_alternative": int(
                        step2_view_flags[category]["views_with_alternative"]
                    ),
                    "views_with_neither": int(
                        step2_view_flags[category]["views_with_neither"]
                    ),
                    **{
                        bucket: int(step2[category].get(bucket, 0))
                        for bucket in READING_BUCKETS
                    },
                }
                for category in step2
            },
            "step3": {
                "views": sum(nearer.values()),
                "nearer": {
                    cls: int(nearer.get(cls, 0)) for cls in NEARER_CLASSES
                },
                "segment": {
                    cls: int(segment.get(cls, 0)) for cls in SEGMENT_CLASSES
                },
                "chosen_kind": {
                    key: int(value)
                    for key, value in sorted(alternative_chosen_kinds.items())
                },
                "distance_ratio": {
                    cls: int(distance_ratio.get(cls, 0)) for cls in DISTANCE_BUCKETS
                },
                "evidence": {
                    key: int(value) for key, value in sorted(spatial.items())
                },
            },
            "yield": {
                "views": len(candidates),
                "rescued_readings": int(yield_counts.get("rescued_readings", 0)),
                "rescued_in_reconstructed_chain": int(
                    yield_counts.get("rescued_in_reconstructed_chain", 0)
                ),
                "rescued_chain_complete_after_correction": int(
                    yield_counts.get("rescued_chain_complete_after_correction", 0)
                ),
                "rescued_in_selected_boundary_chain": int(
                    yield_counts.get("rescued_in_selected_boundary_chain", 0)
                ),
                "r_i1": {
                    cls: int(yield_counts.get(f"r_i1_{cls}", 0))
                    for cls in RI1_CLASSES
                },
                "other_readings_gained": int(
                    yield_counts.get("other_readings_gained", 0)
                ),
            },
            "risk": {
                "corroborated_in_elsewhere_views": int(
                    risk.get("corroborated_in_elsewhere_views", 0)
                ),
                "corroborated_at_both": int(risk.get("corroborated_at_both", 0)),
                "demoted_by_reattribution": int(
                    risk.get("demoted_by_reattribution", 0)
                ),
                "not_corroborated_stays": int(
                    risk.get("not_corroborated_stays", 0)
                ),
            },
            "excluded": {key: int(value) for key, value in sorted(excluded.items())},
            "chain_refusals": {
                "ends": {str(key): int(value) for key, value in sorted(chain_refusals.items())},
                "selected_boundaries": {
                    str(key): int(value) for key, value in sorted(base_refusals.items())
                },
            },
        }
    )
    return block


def census(inventory_path: Path, locator_path: Path, out_path: Path) -> dict[str, Any]:
    inventory = ev2d.inventory_entries(Path(inventory_path))
    entries = ev2d.native_entries(inventory)
    locator: list[dict[str, Any]] = []
    families: dict[str, Any] = {}
    total_counters: dict[str, Counter] = defaultdict(Counter)

    for family, entry in entries:
        block = census_family(family, entry, locator)
        families[family] = block
        if not block.get("available"):
            continue
        for key in (
            "pages",
            "annotations",
            "included_readings",
            "ends_readings",
            "views_examined",
            "views_with_ends",
            "views_ge3",
        ):
            total_counters["scalars"][key] += int(block.get(key) or 0)
        for category, count in (block.get("view_categories") or {}).items():
            total_counters["view_categories"][category] += int(count)
        for cls, count in (block.get("alternative_classes") or {}).items():
            total_counters["alternative_classes"][cls] += int(count)
        for kind, count in (block.get("alternative_declaration_kinds") or {}).items():
            total_counters["alternative_kinds"][kind] += int(count)
        for category, values in (block.get("step2") or {}).items():
            for field, count in values.items():
                total_counters["step2"][f"{category}.{field}"] += int(count)
        for field, count in ((block.get("step3") or {}).get("nearer") or {}).items():
            total_counters["nearer"][field] += int(count)
        for field, count in ((block.get("step3") or {}).get("segment") or {}).items():
            total_counters["segment"][field] += int(count)
        for field, count in ((block.get("step3") or {}).get("chosen_kind") or {}).items():
            total_counters["chosen_kind"][field] += int(count)
        for field, count in ((block.get("step3") or {}).get("distance_ratio") or {}).items():
            total_counters["distance_ratio"][field] += int(count)
        for field, count in ((block.get("step3") or {}).get("evidence") or {}).items():
            total_counters["spatial"][field] += int(count)
        for field, count in (block.get("yield") or {}).items():
            if isinstance(count, Mapping):
                for nested, value in count.items():
                    total_counters["yield"][f"{field}.{nested}"] += int(value)
            else:
                total_counters["yield"][field] += int(count)
        for field, count in ((block.get("risk") or {}) or {}).items():
            total_counters["risk"][field] += int(count)

    totals = {
        "scalars": {key: int(value) for key, value in sorted(total_counters["scalars"].items())},
        "view_categories": {
            key: int(value) for key, value in sorted(total_counters["view_categories"].items())
        },
        "alternative_classes": {
            key: int(value) for key, value in sorted(total_counters["alternative_classes"].items())
        },
        "alternative_declaration_kinds": {
            key: int(value)
            for key, value in sorted(total_counters["alternative_kinds"].items())
        },
        "step2": {
            key: int(value) for key, value in sorted(total_counters["step2"].items())
        },
        "step3": {
            "nearer": {
                key: int(value) for key, value in sorted(total_counters["nearer"].items())
            },
            "segment": {
                key: int(value) for key, value in sorted(total_counters["segment"].items())
            },
            "chosen_kind": {
                key: int(value)
                for key, value in sorted(total_counters["chosen_kind"].items())
            },
            "distance_ratio": {
                key: int(value)
                for key, value in sorted(total_counters["distance_ratio"].items())
            },
            "evidence": {
                key: int(value) for key, value in sorted(total_counters["spatial"].items())
            },
        },
        "yield": {
            key: int(value) for key, value in sorted(total_counters["yield"].items())
        },
        "risk": {key: int(value) for key, value in sorted(total_counters["risk"].items())},
    }

    payload = {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts, class names and buckets only. The private locator (page file "
            "names, identifiers and boxes) stays under the temporary root and was "
            "not copied here."
        ),
        "method": {
            "reading": (
                "native millimetre linear dimension, explicit view scale, resolved "
                "view assignment, two persisted extension-line terminations"
            ),
            "extent": (
                "ev2d.ends_extent: persisted termination_json.ends extension-line "
                "coordinates in the stored frame, never selected by the printed value"
            ),
            "view_ratio": (
                "printed_value / (extension span pt * 25.4/72 * declared scale); "
                "1.0 means the drawn geometry matches the label"
            ),
            "implied_scale": "declared denominator * ratio",
            "elsewhere_consistent": (
                "candidate view (at least 3 readings, at least 60 percent on one "
                "ratio within 2 percent) whose implied denominator is within 3 "
                "percent of a materially different scale declaration persisted for "
                "the same page"
            ),
            "elsewhere_standard_only": (
                "candidate view whose implied scale is standard but which no other "
                "declaration on the page carries"
            ),
            "no_alternative": (
                "candidate view whose implied scale is neither carried by another "
                "declaration nor standard"
            ),
            "reading_bucket": (
                "agreement within 2 percent at the declared denominator and at any "
                "other persisted declaration of the page"
            ),
            "spatial": (
                "bbox distance from the persisted declaration boxes to the union of "
                "the view's dimension text boxes; nearer/tie/unknown; segment from "
                "the owning persisted view and its segmentation cluster id when "
                "persisted"
            ),
            "yield_chain": (
                "reconstructed chain membership over the end-anchored readings "
                "(ev2a.build_chains, the same geometry the R-J1 chain gate needs); "
                "complete after correction means every member and the overall are "
                "corroborated at the alternative declaration"
            ),
            "yield_r_i1": (
                "after correction the rescued reading shares the alternative scale "
                "with its view; joinable when another annotation on the same page, "
                "view and orientation spans the same extent within 0.5 pt and at "
                "least one of them carries a closed-footprint association"
            ),
        },
        "not_established": [
            "the alternative declaration is not shown to be the view's true scale",
            "a spatial nearest-declaration rule is a hypothesis, not a validated "
            "re-attribution algorithm",
            "the chain and duplicate yields are geometry counterfactuals, not a "
            "re-run of the production pipeline",
            "no candidate view has been adjudicated by a human",
            "readings whose scale is not explicit, whose unit is not millimetre or "
            "whose terminators are not two extension lines are outside the population",
        ],
        "families": families,
        "totals": totals,
        "privacy": {},
    }
    payload["privacy"] = ev2c.published_privacy_scan(payload)
    _write(out_path, payload)
    locator_path.parent.mkdir(parents=True, exist_ok=True)
    locator_path.write_text(
        json.dumps(
            {
                "phase": PHASE,
                "generated_at": payload["generated_at"],
                "views": locator,
            },
            indent=1,
            ensure_ascii=False,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return payload


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


def _write(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    census_parser = sub.add_parser("census")
    census_parser.add_argument("--inventory", required=True)
    census_parser.add_argument("--locator", required=True)
    census_parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.command == "census":
        payload = census(
            Path(args.inventory), Path(args.locator), Path(args.out)
        )
        print(
            json.dumps(
                {
                    "totals": payload["totals"]["scalars"],
                    "alternative_classes": payload["totals"]["alternative_classes"],
                    "yield": payload["totals"]["yield"],
                    "risk": payload["totals"]["risk"],
                    "privacy": payload["privacy"],
                },
                sort_keys=True,
            )
        )
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
