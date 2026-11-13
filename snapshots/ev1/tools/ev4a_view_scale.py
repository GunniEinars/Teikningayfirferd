"""EV-4A: does a view's declared scale contradict its own dimensions? (read-only).

The reviewer counted 7 views (6 in set-a) whose printed values and stored-frame
extension-line spans carry one consistent ratio that is not 1, with a standard
implied scale in 6 of the 7. That is the signature of a wrong scale label (or a
scale assigned from another view): several independent dimensions agree with each
other and disagree with the declared scale by the same factor. This phase
measures the population and plants scale-label changes; it builds nothing.

Definition (step 1, value-free structure first):

* a view is ``(page_uid, view_key, declared_scale_denominator)``;
* only native millimetre linear dimensions that have a usable stored-frame
  extension-line pair (``ev2d.ends_extent``, EV-2D-F) are readings;
* ``ratio = printed_value / (extension_span_pt * 25.4/72 * declared_scale)``,
  i.e. 1.0 for a view whose drawn geometry matches its label; the extension
  lines are read from persisted ``termination_json.ends`` and never selected by
  the printed value;
* a candidate view has at least 3 readings, at least 60 % of them agree on one
  ratio within 2 %, and that ratio differs from 1 by more than 5 %;
* the implied scale is ``declared_scale * ratio`` (in fractional terms
  ``declared_fraction / ratio``, the phase's wording) and is "standard" when it
  is within 3 % of 1:1, 1:2, 1:5, 1:10, 1:20, 1:25, 1:50, 1:75, 1:100, 1:125,
  1:150, 1:200, 1:250 or 1:500.

Privacy: stdout prints counts, class names and booleans only. The candidate
locator (page file name and boxes) is written under ``%TEMP%\\kilo\\ev4a\\``
and is never read back here. The published JSON carries counts and buckets only.
No production file, schema, flag or engine behaviour is changed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import ev1b_classifier as classifier  # noqa: E402
import ev1b_harness as harness  # noqa: E402
import ev2a_chain_contradiction as ev2a  # noqa: E402
import ev2c_recover_drift as ev2c  # noqa: E402
import ev2d_termination_extent as ev2d  # noqa: E402
from mutate_pdf import replace_native_text  # noqa: E402

PHASE = "EV-4A"
MM_PER_PT = 25.4 / 72.0

#: The phase's agreement and separation tolerances.
AGREEMENT_TOLERANCE = 0.02
STANDARD_SCALE_TOLERANCE = 0.03
CANDIDATE_MIN_READINGS = 3
CANDIDATE_MIN_SHARE = 0.60
CANDIDATE_MIN_DEVIATION = 0.05

STANDARD_SCALES = (1, 2, 5, 10, 20, 25, 50, 75, 100, 125, 150, 200, 250, 500)

#: View categories (disjoint).
VIEW_FEWER_THAN_THREE = "fewer_than_three"
VIEW_ALL_AGREE = "all_agree"
VIEW_MOSTLY_AGREE = "mostly_agree"
VIEW_CANDIDATE = "candidate"
VIEW_MIXED = "mixed"
VIEW_CATEGORIES = (
    VIEW_FEWER_THAN_THREE,
    VIEW_ALL_AGREE,
    VIEW_MOSTLY_AGREE,
    VIEW_CANDIDATE,
    VIEW_MIXED,
)

#: Ratio buckets (never a point value in the published payload).
RATIO_UNDER_0_5 = "under_0_5"
RATIO_0_5_TO_0_8 = "0_5_to_0_8"
RATIO_0_8_TO_0_95 = "0_8_to_0_95"
RATIO_0_95_TO_1_05 = "0_95_to_1_05"
RATIO_1_05_TO_1_25 = "1_05_to_1_25"
RATIO_1_25_TO_2_0 = "1_25_to_2_0"
RATIO_OVER_2_0 = "over_2_0"
RATIO_BUCKETS = (
    RATIO_UNDER_0_5,
    RATIO_0_5_TO_0_8,
    RATIO_0_8_TO_0_95,
    RATIO_0_95_TO_1_05,
    RATIO_1_05_TO_1_25,
    RATIO_1_25_TO_2_0,
    RATIO_OVER_2_0,
)

READING_COUNT_3 = "3"
READING_COUNT_4_5 = "4_5"
READING_COUNT_6_10 = "6_10"
READING_COUNT_OVER_10 = "over_10"
READING_COUNT_BUCKETS = (
    READING_COUNT_3,
    READING_COUNT_4_5,
    READING_COUNT_6_10,
    READING_COUNT_OVER_10,
)

ASSIGNMENT_PAGE_SCOPE = "page_scope"
ASSIGNMENT_LOCAL = "local_declaration"
ASSIGNMENT_OTHER = "other"
ASSIGNMENT_CLASSES = (ASSIGNMENT_PAGE_SCOPE, ASSIGNMENT_LOCAL, ASSIGNMENT_OTHER)

SIMPLE_SCALE_TEXT = re.compile(r"^\s*1\s*[:/]\s*\d{1,3}\s*$")
SCALE_TEXT_PARTS = re.compile(
    r"^(?P<pre>\s*1\s*[:/]\s*)(?P<denominator>\d{1,3})(?P<post>\s*)$"
)


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested)
# ---------------------------------------------------------------------------


def ratio_for_extent(
    printed_value: float,
    extent: tuple[float, float],
    declared_scale: int,
) -> float | None:
    """``printed / (drawn span x scale)``; the extent is persisted geometry only."""

    span_pt = float(extent[1]) - float(extent[0])
    if span_pt <= 0 or declared_scale <= 0:
        return None
    drawn_mm = span_pt * MM_PER_PT * float(declared_scale)
    if drawn_mm <= 0:
        return None
    return float(printed_value) / drawn_mm


def standard_scale_match(implied_denominator: float) -> tuple[int | None, float | None]:
    """The nearest standard denominator within 3 %, and its relative error."""

    if implied_denominator <= 0:
        return None, None
    best: tuple[float, int] | None = None
    for standard in STANDARD_SCALES:
        error = abs(implied_denominator - standard) / float(standard)
        if error <= STANDARD_SCALE_TOLERANCE and (best is None or error < best[0]):
            best = (error, standard)
    if best is None:
        return None, None
    return best[1], best[0]


def _best_cluster(ratios: Sequence[float]) -> tuple[float, int]:
    """Largest set of ratios within 2 % (relative) of one of the ratios.

    Deterministic: the largest set wins; ties prefer the cluster closer to 1
    and then the lower ratio.
    """

    best_center = float(ratios[0])
    best_count = 0
    best_key: tuple[float, float, float] | None = None
    for center in ratios:
        members = [
            value
            for value in ratios
            if abs(value - center) <= AGREEMENT_TOLERANCE * center
        ]
        key = (float(len(members)), -abs(center - 1.0), -center)
        if best_key is None or key > best_key:
            best_key = key
            best_center = float(center)
            best_count = len(members)
    return best_center, best_count


def classify_ratios(ratios: Sequence[float], declared_scale: int) -> dict[str, Any]:
    """Classify one view's readings by the phase's candidate definition."""

    values = [float(value) for value in ratios if value == value and value > 0]
    count = len(values)
    if count < CANDIDATE_MIN_READINGS:
        return {
            "category": VIEW_FEWER_THAN_THREE,
            "readings": count,
            "best_ratio": None,
            "best_count": count,
            "implied_denominator": None,
            "standard_denominator": None,
            "standard_match": False,
            "standard_error": None,
        }
    all_agree = all(abs(value - 1.0) <= AGREEMENT_TOLERANCE for value in values)
    near_one = sum(
        1 for value in values if abs(value - 1.0) <= AGREEMENT_TOLERANCE
    )
    best_ratio, best_count = _best_cluster(values)
    candidate = (
        best_count >= CANDIDATE_MIN_READINGS
        and best_count / count >= CANDIDATE_MIN_SHARE
        and abs(best_ratio - 1.0) > CANDIDATE_MIN_DEVIATION
    )
    mostly_agree = (
        not all_agree
        and not candidate
        and near_one >= CANDIDATE_MIN_READINGS
        and near_one / count >= CANDIDATE_MIN_SHARE
    )
    if all_agree:
        category = VIEW_ALL_AGREE
    elif candidate:
        category = VIEW_CANDIDATE
    elif mostly_agree:
        category = VIEW_MOSTLY_AGREE
    else:
        category = VIEW_MIXED
    implied = float(declared_scale) * best_ratio if best_ratio else None
    standard, error = standard_scale_match(implied) if implied else (None, None)
    return {
        "category": category,
        "readings": count,
        "best_ratio": best_ratio if candidate else None,
        "best_count": best_count,
        "implied_denominator": implied if candidate else None,
        "standard_denominator": standard if candidate else None,
        "standard_match": bool(candidate and standard is not None),
        "standard_error": error,
    }


def ratio_bucket(value: float | None) -> str:
    if value is None:
        return RATIO_0_95_TO_1_05
    if value < 0.5:
        return RATIO_UNDER_0_5
    if value < 0.8:
        return RATIO_0_5_TO_0_8
    if value < 0.95:
        return RATIO_0_8_TO_0_95
    if value <= 1.05:
        return RATIO_0_95_TO_1_05
    if value <= 1.25:
        return RATIO_1_05_TO_1_25
    if value <= 2.0:
        return RATIO_1_25_TO_2_0
    return RATIO_OVER_2_0


def reading_count_bucket(count: int) -> str:
    if count <= 3:
        return READING_COUNT_3
    if count <= 5:
        return READING_COUNT_4_5
    if count <= 10:
        return READING_COUNT_6_10
    return READING_COUNT_OVER_10


def assignment_class(value: str) -> str:
    if value == "page_scope":
        return ASSIGNMENT_PAGE_SCOPE
    if value in ("local_declaration", "local_scale_agreement"):
        return ASSIGNMENT_LOCAL
    return ASSIGNMENT_OTHER


def _simple_scale(text: str) -> re.Match[str] | None:
    return SCALE_TEXT_PARTS.fullmatch(text or "")


# ---------------------------------------------------------------------------
# Persisted-row reading
# ---------------------------------------------------------------------------


def _json(value: Any) -> Any:
    return ev2a._json(value)


def _object(value: Any) -> Mapping[str, Any]:
    return ev2a._object(value)


def _bbox(value: Any) -> tuple[float, float, float, float] | None:
    return ev2a._bbox(value)


@dataclass(frozen=True)
class ViewReading:
    annotation_key: str
    page_uid: str
    view_key: str
    scale: int
    printed_value: float
    orientation: str
    extent: tuple[float, float]
    ratio: float
    view_assignment: str
    scale_authority: str
    text_bbox: tuple[float, float, float, float] | None


def reading_from_row(row: Mapping[str, Any]) -> ViewReading | None:
    """One value-free view reading: native mm, explicit scale, usable ends pair."""

    reading = ev2a.reading_from_row(row)
    if reading is None:
        return None
    extent = ev2d.ends_extent(row)
    if extent is None:
        return None
    ratio = ratio_for_extent(reading.printed_value, extent, reading.scale)
    if ratio is None or ratio <= 0:
        return None
    return ViewReading(
        annotation_key=reading.annotation_key,
        page_uid=reading.page_uid,
        view_key=reading.view_key,
        scale=reading.scale,
        printed_value=reading.printed_value,
        orientation=reading.orientation,
        extent=extent,
        ratio=ratio,
        view_assignment=str(row.get("view_assignment") or ""),
        scale_authority=str(row.get("scale_authority") or ""),
        text_bbox=reading.text_bbox,
    )


def view_key_of(reading: ViewReading) -> tuple[str, str, int]:
    return (reading.page_uid, reading.view_key, reading.scale)


# ---------------------------------------------------------------------------
# Data-root reading (read-only)
# ---------------------------------------------------------------------------


@dataclass
class RootData:
    available: bool
    run_id: str = ""
    source_root: Path | None = None
    pages: int = 0
    rows: list[dict[str, Any]] | None = None
    page_locations: dict[str, tuple[str, int]] | None = None
    view_declarations: dict[tuple[str, str], list[dict[str, Any]]] | None = None
    views_per_page: Counter | None = None
    page_declared_scales: dict[str, set[int]] | None = None


def load_root(data_root: Path) -> RootData:
    payload = ev2c.read_run(Path(data_root))
    if not payload.get("available"):
        return RootData(available=False)
    run_id = str(payload["run_id"])
    conn = ev2a._open_ro(Path(data_root))
    try:
        run_row = conn.execute(
            "SELECT source_root FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        source_root = (
            Path(str(run_row["source_root"]))
            if run_row is not None and run_row["source_root"]
            else None
        )
        page_rows = conn.execute(
            "SELECT rp.page_uid, rp.page_index, rf.rel_path "
            "FROM run_pages rp JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
            "WHERE rp.run_id = ?",
            (run_id,),
        ).fetchall()
        view_rows = conn.execute(
            "SELECT page_uid, view_key, scale_declarations_json "
            "FROM drawing_views WHERE run_id = ?",
            (run_id,),
        ).fetchall()
        authority_rows = conn.execute(
            "SELECT annotation_key, scale_authority "
            "FROM dimension_annotations WHERE run_id = ?",
            (run_id,),
        ).fetchall()
    finally:
        conn.close()
    authority = {
        str(row["annotation_key"]): str(row["scale_authority"] or "")
        for row in authority_rows
    }
    rows = [dict(row) for row in payload.get("rows") or []]
    for row in rows:
        row["scale_authority"] = authority.get(str(row.get("annotation_key")), "")
    page_locations = {
        str(row["page_uid"]): (str(row["rel_path"]), int(row["page_index"]))
        for row in page_rows
    }
    declarations: dict[tuple[str, str], list[dict[str, Any]]] = {}
    views_per_page: Counter = Counter()
    page_declared_scales: dict[str, set[int]] = defaultdict(set)
    for row in view_rows:
        page_uid = str(row["page_uid"])
        key = (page_uid, str(row["view_key"]))
        views_per_page[page_uid] += 1
        parsed = _json(row["scale_declarations_json"])
        items = [
            dict(item) for item in parsed if isinstance(item, Mapping)
        ] if isinstance(parsed, list) else []
        declarations[key] = items
        for item in items:
            denominator = int(item.get("denominator") or 0)
            if denominator > 0:
                page_declared_scales[page_uid].add(denominator)
    return RootData(
        available=True,
        run_id=run_id,
        source_root=source_root,
        pages=int(payload.get("pages") or 0),
        rows=rows,
        page_locations=page_locations,
        view_declarations=declarations,
        views_per_page=views_per_page,
        page_declared_scales=dict(page_declared_scales),
    )


def _group_readings(rows: Sequence[Mapping[str, Any]], excluded: Counter) -> tuple[
    dict[tuple[str, str, int], list[ViewReading]], set[tuple[str, str, int]]
]:
    groups: dict[tuple[str, str, int], list[ViewReading]] = defaultdict(list)
    examined: set[tuple[str, str, int]] = set()
    for row in rows:
        reading = ev2a.reading_from_row(row, excluded)
        if reading is None:
            continue
        examined.add((reading.page_uid, reading.view_key, reading.scale))
        view_reading = reading_from_row(row)
        if view_reading is None:
            excluded["ends_unavailable"] += 1
            continue
        groups[view_key_of(view_reading)].append(view_reading)
    return groups, examined


def _page_scales(
    examined: set[tuple[str, str, int]],
) -> dict[str, set[int]]:
    scales: dict[str, set[int]] = defaultdict(set)
    for page_uid, _view_key, scale in examined:
        scales[page_uid].add(scale)
    return scales


def _declaration_for(
    root: RootData,
    page_uid: str,
    view_key: str,
    scale: int,
) -> dict[str, Any] | None:
    options = [
        dict(item)
        for item in (root.view_declarations or {}).get((page_uid, view_key), [])
        if int(item.get("denominator") or 0) == int(scale)
        and str(item.get("kind") or "") == "view_declaration"
    ]
    if not options:
        return None
    options.sort(key=lambda item: _bbox(item.get("bbox")) or (0.0, 0.0, 0.0, 0.0))
    return options[0]


def _union_box(
    boxes: Sequence[tuple[float, float, float, float] | None],
) -> list[float] | None:
    kept = [box for box in boxes if box is not None]
    if not kept:
        return None
    return [
        round(min(box[0] for box in kept), 3),
        round(min(box[1] for box in kept), 3),
        round(max(box[2] for box in kept), 3),
        round(max(box[3] for box in kept), 3),
    ]


# ---------------------------------------------------------------------------
# Census (step 1/2)
# ---------------------------------------------------------------------------


def census_family(
    family: str,
    entry: Mapping[str, Any],
    locator_out: list[dict[str, Any]],
) -> dict[str, Any]:
    root = load_root(Path(str(entry["data_root"])))
    block: dict[str, Any] = {"family": family, "available": bool(root.available)}
    if not root.available or root.rows is None:
        return block
    excluded: Counter = Counter()
    groups, examined = _group_readings(root.rows, excluded)
    page_scales = _page_scales(examined)
    assignments: Counter = Counter()
    categories: Counter = Counter()
    candidate_details: list[dict[str, Any]] = []
    candidate_counts: Counter = Counter()
    candidate_ratio_buckets: Counter = Counter()
    candidate_reading_buckets: Counter = Counter()
    candidate_standard = Counter()
    candidate_assignment = Counter()
    candidate_authority = Counter()
    candidate_page_scope_multiscale = 0
    candidate_page_scope_single = 0
    candidate_page_scope_multiscale_examined = 0
    candidate_page_scope_single_examined = 0
    candidate_authority_page_multiscale = 0
    candidate_authority_page_single = 0

    for key, readings in sorted(groups.items(), key=lambda pair: repr(pair[0])):
        page_uid, view_key, scale = key
        assignment = Counter(reading.view_assignment for reading in readings)
        authority = Counter(reading.scale_authority for reading in readings)
        assignments[assignment.most_common(1)[0][0]] += 1
        result = classify_ratios([reading.ratio for reading in readings], scale)
        categories[result["category"]] += 1
        if result["category"] != VIEW_CANDIDATE:
            continue
        dominant_assignment = assignment.most_common(1)[0][0]
        dominant_authority = authority.most_common(1)[0][0]
        cls = assignment_class(dominant_assignment)
        candidate_counts["candidates"] += 1
        candidate_ratio_buckets[ratio_bucket(result["best_ratio"])] += 1
        candidate_reading_buckets[reading_count_bucket(len(readings))] += 1
        candidate_standard[
            "standard" if result["standard_match"] else "non_standard"
        ] += 1
        candidate_assignment[cls] += 1
        candidate_authority[dominant_authority] += 1
        multi_scale_page = (
            len((root.page_declared_scales or {}).get(page_uid, set())) > 1
        )
        multi_scale_examined = len(page_scales.get(page_uid, set())) > 1
        if cls == ASSIGNMENT_PAGE_SCOPE:
            if multi_scale_page:
                candidate_page_scope_multiscale += 1
            else:
                candidate_page_scope_single += 1
            if multi_scale_examined:
                candidate_page_scope_multiscale_examined += 1
            else:
                candidate_page_scope_single_examined += 1
        if dominant_authority == "page_declaration":
            if multi_scale_page:
                candidate_authority_page_multiscale += 1
            else:
                candidate_authority_page_single += 1
        declaration = _declaration_for(root, page_uid, view_key, scale)
        location = (root.page_locations or {}).get(page_uid)
        candidate_details.append(
            {
                "family": family,
                "rel_path": location[0] if location else None,
                "page_index": location[1] if location else None,
                "page_uid": page_uid,
                "view_key": view_key,
                "declared_scale": scale,
                "view_assignment": dominant_assignment,
                "scale_authority": dominant_authority,
                "readings": len(readings),
                "best_ratio": round(float(result["best_ratio"]), 6),
                "implied_denominator": (
                    round(float(result["implied_denominator"]), 3)
                    if result["implied_denominator"] is not None
                    else None
                ),
                "standard_denominator": result["standard_denominator"],
                "standard_match": bool(result["standard_match"]),
                "text_bbox": _union_box(
                    [reading.text_bbox for reading in readings]
                ),
                "extent_bbox": _union_box(
                    [
                        (reading.extent[0], 0.0, reading.extent[1], 0.0)
                        for reading in readings
                    ]
                ),
                "declaration_text_present": bool(declaration),
            }
        )
    locator_out.extend(candidate_details)
    views_with_ends = len(groups)
    block.update(
        {
            "pages": root.pages,
            "annotations": len(root.rows),
            "included_readings": sum(
                1 for row in root.rows if ev2a.reading_from_row(row) is not None
            ),
            "ends_readings": sum(len(items) for items in groups.values()),
            "views_examined": len(examined),
            "views_with_ends": views_with_ends,
            "views_ge3": sum(
                1 for items in groups.values() if len(items) >= CANDIDATE_MIN_READINGS
            ),
            "all_agree": categories[VIEW_ALL_AGREE],
            "mostly_agree": categories[VIEW_MOSTLY_AGREE],
            "candidates": candidate_counts["candidates"],
            "candidates_standard_implied": candidate_standard["standard"],
            "candidates_non_standard_implied": candidate_standard["non_standard"],
            "mixed": categories[VIEW_MIXED],
            "candidates_page_scope": candidate_assignment[ASSIGNMENT_PAGE_SCOPE],
            "candidates_local_declaration": candidate_assignment[ASSIGNMENT_LOCAL],
            "candidates_other_assignment": candidate_assignment[ASSIGNMENT_OTHER],
            "candidates_page_scope_multiscale_page": candidate_page_scope_multiscale,
            "candidates_page_scope_single_scale_page": candidate_page_scope_single,
            "candidates_page_scope_multiscale_examined_page": (
                candidate_page_scope_multiscale_examined
            ),
            "candidates_page_scope_single_scale_examined_page": (
                candidate_page_scope_single_examined
            ),
            "candidates_page_declaration_multiscale_page": candidate_authority_page_multiscale,
            "candidates_page_declaration_single_scale_page": candidate_authority_page_single,
            "candidate_scale_authority": {
                key: int(value) for key, value in sorted(candidate_authority.items())
            },
            "candidate_ratio_buckets": {
                key: int(candidate_ratio_buckets.get(key, 0))
                for key in RATIO_BUCKETS
            },
            "candidate_reading_buckets": {
                key: int(candidate_reading_buckets.get(key, 0))
                for key in READING_COUNT_BUCKETS
            },
            "excluded": {key: int(value) for key, value in sorted(excluded.items())},
        }
    )
    return block


def census(inventory_path: Path, locator_path: Path, out_path: Path) -> dict[str, Any]:
    inventory = ev2d.inventory_entries(Path(inventory_path))
    entries = ev2d.native_entries(inventory)
    locator: list[dict[str, Any]] = []
    families: dict[str, Any] = {}
    totals: Counter = Counter()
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
            "all_agree",
            "mostly_agree",
            "candidates",
            "candidates_standard_implied",
            "candidates_non_standard_implied",
            "mixed",
            "candidates_page_scope",
            "candidates_local_declaration",
            "candidates_other_assignment",
            "candidates_page_scope_multiscale_page",
            "candidates_page_scope_single_scale_page",
            "candidates_page_scope_multiscale_examined_page",
            "candidates_page_scope_single_scale_examined_page",
            "candidates_page_declaration_multiscale_page",
            "candidates_page_declaration_single_scale_page",
        ):
            totals[key] += int(block.get(key) or 0)
        for key in RATIO_BUCKETS:
            totals[f"ratio_{key}"] += int(
                (block.get("candidate_ratio_buckets") or {}).get(key) or 0
            )
        for key in READING_COUNT_BUCKETS:
            totals[f"readings_{key}"] += int(
                (block.get("candidate_reading_buckets") or {}).get(key) or 0
            )
    payload = {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts, class names and buckets only. The candidate locator (page "
            "file names and boxes) stays under the private temporary root and "
            "was not copied here."
        ),
        "method": {
            "reading": (
                "native millimetre linear dimension, explicit view scale, "
                "resolved view assignment, two extension-line terminations"
            ),
            "extent": (
                "ev2d.ends_extent: the two persisted termination_json.ends "
                "extension-line coordinates along the dimension axis, sorted, "
                "read from stored-frame geometry and never selected by the "
                "printed value"
            ),
            "ratio": (
                "printed_value / (extension span pt * 25.4/72 * declared scale "
                "denominator); 1.0 means the drawn geometry matches the label"
            ),
            "candidate": (
                "at least 3 readings, at least 60 percent agreeing on one ratio "
                "within 2 percent, and that ratio differs from 1 by more than "
                "5 percent"
            ),
            "implied_scale": (
                "declared denominator * ratio (the phase's declared scale / "
                "ratio in fractional form); standard when within 3 percent of "
                "1:1, 1:2, 1:5, 1:10, 1:20, 1:25, 1:50, 1:75, 1:100, 1:125, "
                "1:150, 1:200, 1:250 or 1:500"
            ),
            "assignment": (
                "view_assignment page_scope versus local_declaration / "
                "local_scale_agreement; scale_authority page_declaration is "
                "reported separately"
            ),
            "multi_scale_page": (
                "a page whose stored view declarations carry more than one "
                "distinct declared scale; the examined-view variant is reported "
                "separately"
            ),
        },
        "not_established": [
            "a candidate is a structural signature, not a confirmed drafting error",
            "the persisted termination set is the one the selector chose; that "
            "the selector ignored the printed value is not shown",
            "no drawView or page has been adjudicated by a human",
            "views whose scale is not explicit, whose unit is not millimetre or "
            "whose terminators are not two extension lines are outside the population",
        ],
        "families": families,
        "totals": {key: int(value) for key, value in sorted(totals.items())},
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
                "candidates": locator,
            },
            indent=1,
            ensure_ascii=False,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return payload


# ---------------------------------------------------------------------------
# Plant test (step 3)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PlantCandidate:
    family: str
    source_root: Path
    rel_path: str
    page_index: int
    page_uid: str
    view_key: str
    scale: int
    new_scale: int
    old_text: str
    new_text: str
    bbox: tuple[float, float, float, float]
    readings: tuple[ViewReading, ...]


def _next_standard_scale(scale: int) -> int | None:
    if scale not in STANDARD_SCALES:
        return None
    index = STANDARD_SCALES.index(scale)
    if index + 1 < len(STANDARD_SCALES):
        return STANDARD_SCALES[index + 1]
    if index > 0:
        return STANDARD_SCALES[index - 1]
    return None


def collect_plant_candidates(
    inventory_path: Path,
) -> list[PlantCandidate]:
    inventory = ev2d.inventory_entries(Path(inventory_path))
    out: list[PlantCandidate] = []
    for family, entry in ev2d.native_entries(inventory):
        root = load_root(Path(str(entry["data_root"])))
        if not root.available or root.rows is None or root.source_root is None:
            continue
        excluded: Counter = Counter()
        groups, _examined = _group_readings(root.rows, excluded)
        for key, readings in sorted(groups.items(), key=lambda pair: repr(pair[0])):
            page_uid, view_key, scale = key
            result = classify_ratios([reading.ratio for reading in readings], scale)
            if result["category"] != VIEW_ALL_AGREE:
                continue
            if len(readings) < 4:
                continue
            new_scale = _next_standard_scale(scale)
            if new_scale is None:
                continue
            declaration = _declaration_for(root, page_uid, view_key, scale)
            if declaration is None:
                continue
            text = str(declaration.get("text") or "")
            parts = _simple_scale(text)
            if parts is None:
                continue
            if int((root.views_per_page or Counter()).get(page_uid, 0)) != 1:
                continue
            if len((root.view_declarations or {}).get((page_uid, view_key), [])) != 1:
                continue
            bbox = _bbox(declaration.get("bbox"))
            location = (root.page_locations or {}).get(page_uid)
            if bbox is None or location is None:
                continue
            out.append(
                PlantCandidate(
                    family=family,
                    source_root=root.source_root,
                    rel_path=location[0],
                    page_index=location[1],
                    page_uid=page_uid,
                    view_key=view_key,
                    scale=scale,
                    new_scale=new_scale,
                    old_text=text,
                    new_text=f"{parts.group('pre')}{new_scale}{parts.group('post')}",
                    bbox=bbox,
                    readings=tuple(readings),
                )
            )
    return out


def _select_plants(
    candidates: Sequence[PlantCandidate], limit: int
) -> list[PlantCandidate]:
    """Deterministic spread: one per family in turn, then the next round."""

    by_family: dict[str, list[PlantCandidate]] = defaultdict(list)
    for candidate in candidates:
        by_family[candidate.family].append(candidate)
    for family in by_family:
        by_family[family].sort(
            key=lambda item: (
                item.rel_path,
                item.page_index,
                item.view_key,
                item.scale,
            )
        )
    selected: list[PlantCandidate] = []
    families = sorted(by_family)
    round_index = 0
    while len(selected) < limit:
        added = False
        for family in families:
            if round_index < len(by_family[family]):
                selected.append(by_family[family][round_index])
                added = True
                if len(selected) >= limit:
                    break
        if not added:
            break
        round_index += 1
    return selected


def _copy_pdf(source_root: Path, rel_path: str, target_root: Path) -> Path | None:
    source = source_root / rel_path
    if not source.exists():
        return None
    target = target_root / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)
    return target


def _find_payload_root(data_root: Path) -> RootData:
    return load_root(data_root)


def _match_readings(
    original: Sequence[ViewReading],
    observed: Sequence[ViewReading],
) -> list[tuple[ViewReading, ViewReading | None]]:
    """Match by orientation and the persisted extent (0.05 pt), then value."""

    pairs: list[tuple[ViewReading, ViewReading | None]] = []
    used: set[str] = set()
    for reading in original:
        found: ViewReading | None = None
        for candidate in observed:
            if candidate.annotation_key in used:
                continue
            if candidate.orientation != reading.orientation:
                continue
            if (
                abs(candidate.extent[0] - reading.extent[0]) <= 0.05
                and abs(candidate.extent[1] - reading.extent[1]) <= 0.05
            ):
                found = candidate
                break
        if found is None:
            for candidate in observed:
                if candidate.annotation_key in used:
                    continue
                if candidate.orientation != reading.orientation:
                    continue
                if abs(candidate.printed_value - reading.printed_value) <= 0.01:
                    if (
                        reading.text_bbox is not None
                        and candidate.text_bbox is not None
                        and abs(candidate.text_bbox[0] - reading.text_bbox[0]) <= 2.0
                        and abs(candidate.text_bbox[1] - reading.text_bbox[1]) <= 2.0
                    ):
                        found = candidate
                        break
        if found is not None:
            used.add(found.annotation_key)
        pairs.append((reading, found))
    return pairs


def _page_view_declarations(root: RootData, page_uid: str) -> list[dict[str, Any]]:
    declarations: list[dict[str, Any]] = []
    for (page, _view_key), items in (root.view_declarations or {}).items():
        if page != page_uid:
            continue
        declarations.extend(dict(item) for item in items)
    return declarations


def _engine_counts(data_root: Path) -> dict[str, Any]:
    conn = ev2a._open_ro(data_root)
    try:
        run_id = ev2a._latest_run(conn)
        if run_id is None:
            return {"available": False}
        page_uids = harness._page_uids(conn, run_id)
        findings = classifier.current_findings(conn, run_id, page_uids)
        comparisons = classifier.current_comparisons(conn, run_id, page_uids)
        annotations = conn.execute(
            "SELECT status, COUNT(*) AS n FROM dimension_annotations "
            "WHERE run_id = ? GROUP BY status",
            (run_id,),
        ).fetchall()
    finally:
        conn.close()
    return {
        "available": True,
        "findings": len(findings),
        "comparisons": len(comparisons),
        "annotation_status": {
            str(row["status"] or ""): int(row["n"]) for row in annotations
        },
    }


def _classify_target(
    root: RootData,
    matches: Sequence[tuple[ViewReading, ViewReading | None]],
    new_scale: int,
    page_uid: str,
) -> dict[str, Any]:
    observed = [right for _left, right in matches if right is not None]
    keys = Counter(view_key_of(item) for item in observed)
    if not keys:
        return {
            "category": "no_reading_after_edit",
            "readings": 0,
            "view_key": None,
            "scale": None,
            "new_scale_view_present": None,
        }
    target_key = keys.most_common(1)[0][0]
    declarations = _page_view_declarations(root, page_uid)
    denominators = Counter(int(item.get("denominator") or 0) for item in declarations)
    excluded: Counter = Counter()
    groups, _examined = _group_readings(root.rows or [], excluded)
    readings = groups.get(target_key) or []
    result = classify_ratios([reading.ratio for reading in readings], target_key[2])
    return {
        "category": result["category"],
        "readings": len(readings),
        "view_key": target_key[1],
        "scale": target_key[2],
        "new_scale_view_present": new_scale in denominators,
        "declared_denominators": sorted(denominators),
        "reading_status_scale": [
            int(reading.scale) for reading in readings
        ],
    }


def plant_one(
    candidate: PlantCandidate,
    work_root: Path,
    index: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    run_dir = work_root / f"plant_{index:02d}_{int(time.time() * 1000)}"
    identity_src = run_dir / "identity_src"
    mutated_src = run_dir / "mutated_src"
    identity_data = run_dir / "identity_data"
    mutated_data = run_dir / "mutated_data"
    identity_pdf = _copy_pdf(candidate.source_root, candidate.rel_path, identity_src)
    mutated_pdf = _copy_pdf(candidate.source_root, candidate.rel_path, mutated_src)
    private: dict[str, Any] = {
        "plant": index,
        "family": candidate.family,
        "rel_path": candidate.rel_path,
        "page_index": candidate.page_index,
        "old_scale": candidate.scale,
        "new_scale": candidate.new_scale,
        "old_text": candidate.old_text,
        "new_text": candidate.new_text,
        "readings": len(candidate.readings),
    }
    public: dict[str, Any] = {
        "plant": index,
        "family": candidate.family,
        "old_scale": candidate.scale,
        "new_scale": candidate.new_scale,
        "readings": len(candidate.readings),
        "edit": {},
        "realised": {},
        "identity": {},
        "engine_output": {},
    }
    if identity_pdf is None or mutated_pdf is None:
        public["failure"] = "source_missing"
        return public, private
    font_dir = run_dir / "fonts"
    identity_edit = replace_native_text(
        identity_pdf,
        run_dir / "identity_tmp.pdf",
        candidate.page_index,
        candidate.bbox,
        candidate.old_text,
        candidate.old_text,
        font_dir=font_dir,
    )
    if identity_edit.edit_saved and identity_edit.engine_text_found:
        os.replace(run_dir / "identity_tmp.pdf", identity_pdf)
    mutated_edit = replace_native_text(
        mutated_pdf,
        run_dir / "mutated_tmp.pdf",
        candidate.page_index,
        candidate.bbox,
        candidate.old_text,
        candidate.new_text,
        font_dir=font_dir,
    )
    if mutated_edit.edit_saved and mutated_edit.engine_text_found:
        os.replace(run_dir / "mutated_tmp.pdf", mutated_pdf)
    public["edit"] = {
        "edit_saved": bool(mutated_edit.edit_saved),
        "engine_text_found": bool(mutated_edit.engine_text_found),
        "bbox_close": bool(mutated_edit.bbox_close),
        "pixels_only_in_region": mutated_edit.pixels_only_in_region,
        "identity_edit_saved": bool(identity_edit.edit_saved),
        "identity_engine_text_found": bool(identity_edit.engine_text_found),
        "failure": mutated_edit.failure_reason,
    }
    if not (mutated_edit.edit_saved and mutated_edit.engine_text_found):
        public["failure"] = "mutation_not_applied"
        return public, private
    identity_run, identity_error = harness.run_production(
        identity_src, identity_data, timeout=600
    )
    mutated_run, mutated_error = harness.run_production(
        mutated_src, mutated_data, timeout=600
    )
    public["runs"] = {
        "identity": "ok" if identity_run else identity_error,
        "mutated": "ok" if mutated_run else mutated_error,
    }
    if not identity_run or not mutated_run:
        public["failure"] = "pipeline_failed"
        return public, private
    identity_root = _find_payload_root(identity_data)
    mutated_root = _find_payload_root(mutated_data)
    # Page UIDs are run-scoped: find the page by its stable location instead.
    identity_page = next(
        (
            page_uid
            for page_uid, location in (identity_root.page_locations or {}).items()
            if location == (candidate.rel_path, candidate.page_index)
        ),
        None,
    )
    mutated_page = next(
        (
            page_uid
            for page_uid, location in (mutated_root.page_locations or {}).items()
            if location == (candidate.rel_path, candidate.page_index)
        ),
        None,
    )
    if identity_page is None or mutated_page is None:
        public["failure"] = "target_page_missing_after_pipeline"
        return public, private
    excluded_identity: Counter = Counter()
    groups_identity, _ = _group_readings(identity_root.rows or [], excluded_identity)
    identity_observed = [
        reading
        for (_page, _view, _scale), items in groups_identity.items()
        for reading in items
        if reading.page_uid == identity_page
    ]
    excluded_mutated: Counter = Counter()
    groups_mutated, _ = _group_readings(mutated_root.rows or [], excluded_mutated)
    mutated_observed = [
        reading
        for (_page, _view, _scale), items in groups_mutated.items()
        for reading in items
        if reading.page_uid == mutated_page
    ]
    identity_matches = _match_readings(candidate.readings, identity_observed)
    mutated_matches = _match_readings(candidate.readings, mutated_observed)
    identity_result = _classify_target(
        identity_root,
        identity_matches,
        candidate.scale,
        identity_page,
    )
    mutated_result = _classify_target(
        mutated_root,
        mutated_matches,
        candidate.new_scale,
        mutated_page,
    )
    matched_mutated = [right for _left, right in mutated_matches if right is not None]
    mutated_denominators = mutated_result.get("declared_denominators") or []
    realised = (
        bool(mutated_result.get("new_scale_view_present") is True)
        and candidate.scale not in mutated_denominators
        and len(matched_mutated) > 0
        and all(reading.scale == candidate.new_scale for reading in matched_mutated)
    )
    public["realised"] = {
        "matched_readings": len(matched_mutated),
        "expected_readings": len(candidate.readings),
        "old_scale_absent_from_page": candidate.scale not in mutated_denominators,
        "new_scale_present_on_page": mutated_result.get("new_scale_view_present"),
        "all_matched_scales_new": all(
            reading.scale == candidate.new_scale for reading in matched_mutated
        )
        if matched_mutated
        else False,
        "realised_change": bool(realised),
    }
    public["candidate"] = {
        "after": mutated_result.get("category"),
        "candidate_after": mutated_result.get("category") == VIEW_CANDIDATE,
        "readings_after": mutated_result.get("readings"),
        "scale_after": mutated_result.get("scale"),
    }
    public["identity"] = {
        "matched_readings": sum(
            1 for _left, right in identity_matches if right is not None
        ),
        "category": identity_result.get("category"),
        "candidate_identity": identity_result.get("category") == VIEW_CANDIDATE,
        "readings": identity_result.get("readings"),
        "scale": identity_result.get("scale"),
    }
    public["excluded_mutated"] = {
        key: int(value) for key, value in sorted(excluded_mutated.items())
    }
    public["engine_output"] = {
        "identity": _engine_counts(identity_data),
        "mutated": _engine_counts(mutated_data),
    }
    private["identity_page"] = identity_page
    private["mutated_page"] = mutated_page
    return public, private


def plant(
    inventory_path: Path,
    work_root: Path,
    limit: int,
    out_path: Path,
) -> dict[str, Any]:
    candidates = collect_plant_candidates(Path(inventory_path))
    selected = _select_plants(candidates, limit)
    work_root.mkdir(parents=True, exist_ok=True)
    private_plants: list[dict[str, Any]] = []
    public_plants: list[dict[str, Any]] = []
    totals: Counter = Counter()
    for index, candidate in enumerate(selected, start=1):
        public, private = plant_one(candidate, work_root, index)
        public_plants.append(public)
        private_plants.append(private)
        totals["selected"] += 1
        totals["edit_saved"] += int(
            bool((public.get("edit") or {}).get("edit_saved"))
        )
        totals["realised_change"] += int(
            bool((public.get("realised") or {}).get("realised_change"))
        )
        totals["candidate_after"] += int(
            bool((public.get("candidate") or {}).get("candidate_after"))
        )
        totals["identity_candidate"] += int(
            bool((public.get("identity") or {}).get("candidate_identity"))
        )
        totals["identity_all_agree"] += int(
            (public.get("identity") or {}).get("category") == VIEW_ALL_AGREE
        )
        if public.get("failure"):
            totals[f"failure_{public['failure']}"] += 1
        totals[f"readings_{reading_count_bucket(len(candidate.readings))}"] += 1
    payload = {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts, class names and booleans only. The planted text, file names, "
            "pages and private roots stay under the private temporary root."
        ),
        "selection": {
            "eligible_candidates": len(candidates),
            "selected": len(selected),
            "eligible_scale_histogram": {
                f"1:{scale}": int(count)
                for scale, count in sorted(
                    Counter(candidate.scale for candidate in candidates).items()
                )
            },
            "selected_scale_histogram": {
                f"1:{scale}": int(count)
                for scale, count in sorted(
                    Counter(candidate.scale for candidate in selected).items()
                )
            },
            "rule": (
                "all-agree views with at least 4 usable readings and one standard "
                "scale step, one editable view declaration on a single-view page; "
                "deterministic round-robin across families"
            ),
        },
        "plants": public_plants,
        "totals": {key: int(value) for key, value in sorted(totals.items())},
        "privacy": {},
    }
    payload["privacy"] = ev2c.published_privacy_scan(payload)
    _write(out_path, payload)
    (work_root / "plant_ledger.json").write_text(
        json.dumps(
            {
                "phase": PHASE,
                "generated_at": payload["generated_at"],
                "plants": private_plants,
            },
            indent=1,
            ensure_ascii=False,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return payload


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
    census_path: Path,
    plant_path: Path,
    out_path: Path,
) -> dict[str, Any]:
    census_payload = json.loads(Path(census_path).read_text(encoding="utf-8"))
    plant_payload = json.loads(Path(plant_path).read_text(encoding="utf-8"))
    totals = dict(census_payload.get("totals") or {})
    plant_totals = dict(plant_payload.get("totals") or {})
    pages = int(totals.get("pages") or 0)
    candidates = int(totals.get("candidates") or 0)
    payload: dict[str, Any] = {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts, class names and buckets only. The candidate locator and "
            "the plant ledger (file names, pages, boxes, planted text) stay "
            "under the private temporary root and were not copied here."
        ),
        "method": census_payload.get("method"),
        "not_established": census_payload.get("not_established", [])
        + [
            "the planted scale change is one standard step on a selected view; "
            "it is not a sample of real drafting mistakes",
            "the identity control is a same-text edit through the same pipeline, "
            "not the unedited family root",
        ],
        "census": {
            "families": census_payload.get("families"),
            "totals": totals,
        },
        "plants": {
            "selection": plant_payload.get("selection"),
            "plants": plant_payload.get("plants"),
            "totals": plant_totals,
        },
        "separation": {
            "pages": pages,
            "candidates": candidates,
            "candidates_per_100_sheets_numerator": candidates,
            "candidates_per_100_sheets_denominator": pages,
            "planted_selected": int(plant_totals.get("selected") or 0),
            "planted_realised_change": int(
                plant_totals.get("realised_change") or 0
            ),
            "planted_candidate_appeared": int(
                plant_totals.get("candidate_after") or 0
            ),
            "identity_candidate": int(
                plant_totals.get("identity_candidate") or 0
            ),
            "rule": (
                "the signature is separable only if the planted label change "
                "produces the candidate while the identity edit does not, and "
                "the untouched background is small"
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

    census_parser = sub.add_parser("census", help="Steps 1/2: population and noise.")
    census_parser.add_argument("--inventory", required=True)
    census_parser.add_argument("--locator", required=True)
    census_parser.add_argument("--out", required=True)

    plant_parser = sub.add_parser("plant", help="Step 3: planted scale changes.")
    plant_parser.add_argument("--inventory", required=True)
    plant_parser.add_argument("--work-root", required=True)
    plant_parser.add_argument("--limit", type=int, default=6)
    plant_parser.add_argument("--out", required=True)

    merge = sub.add_parser("assemble", help="Merge the counts-only step files.")
    merge.add_argument("--census", required=True)
    merge.add_argument("--plants", required=True)
    merge.add_argument("--out", required=True)

    args = parser.parse_args(argv)

    if args.command == "census":
        payload = census(
            Path(args.inventory), Path(args.locator), Path(args.out)
        )
        print(
            json.dumps(
                {
                    key: payload["totals"].get(key, 0)
                    for key in (
                        "pages",
                        "views_examined",
                        "views_with_ends",
                        "views_ge3",
                        "all_agree",
                        "mostly_agree",
                        "candidates",
                        "candidates_standard_implied",
                        "mixed",
                    )
                },
                sort_keys=True,
            )
        )
        print(json.dumps(payload["privacy"], sort_keys=True))
        return 0
    if args.command == "plant":
        payload = plant(
            Path(args.inventory),
            Path(args.work_root),
            int(args.limit),
            Path(args.out),
        )
        print(
            json.dumps(
                {
                    key: payload["totals"].get(key, 0)
                    for key in (
                        "selected",
                        "edit_saved",
                        "realised_change",
                        "candidate_after",
                        "identity_candidate",
                        "identity_all_agree",
                    )
                },
                sort_keys=True,
            )
        )
        print(json.dumps(payload["privacy"], sort_keys=True))
        return 0
    if args.command == "assemble":
        payload = assemble(
            Path(args.census), Path(args.plants), Path(args.out)
        )
        print(json.dumps(payload["separation"], sort_keys=True))
        print(json.dumps(payload["privacy"], sort_keys=True))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
