"""EV-6B: private annotated crops so the reviewer can judge three populations.

This phase only PRODUCES evidence. It does not judge, does not classify the
images and does not change any production code, schema, rule or user-visible
output. Three deterministic stratified samples are drawn from the EV-6A funnel:

* A: ``no_usable_extension_line_pair.arrow_only_no_extension_line`` -- are the
  persisted selected boundaries the real extension lines?
* B: ``not_corroborated`` readings whose persisted status is ``contradicted`` --
  real drafting mismatch, wrong extent, wrong scale attribution or not a
  dimension?
* C: ``not_a_linear_dimension.unclassified_numeric_annotation`` -- are they
  really not dimensions?

One PNG per sample is rendered with PyMuPDF at 160 dpi around the annotation
text box, with the persisted selected boundaries, the persisted dimension line
and (group B) the measured extension span overlaid in distinct colours. A
required frame guard extracts the native text inside the persisted text box
with the same frame; a group whose guard fails for more than 5 % of its samples
is stopped and only the failure class is reported.

**Privacy.** Images and the private index go ONLY under ``%TEMP%\\kilo\\ev6b\\``.
Standard output and ``results_6b.json`` carry counts, family codes, stage names
and buckets only: never drawing text, printed values, titles, file names,
identifiers or coordinates. The session never opens the images.

Data: the EV-0A disposable roots named by ``snapshots/ev0/inventory.json``;
every SQLite connection is ``mode=ro``. The source PDFs are opened read-only via
the run's persisted ``source_root`` (the inventory copy is stale for some
families). Nothing is written to any database or PDF.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import fitz  # PyMuPDF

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
import ev4b_scale_attribution as ev4b  # noqa: E402
import ev6a_checkability_funnel as ev6a  # noqa: E402
from bim_engine.extraction import PageCoordinateFrame  # noqa: E402

PHASE = "EV-6B"

GROUP_A = "A"
GROUP_B = "B"
GROUP_C = "C"
GROUPS = (GROUP_A, GROUP_B, GROUP_C)
SAMPLE_COUNTS = {GROUP_A: 24, GROUP_B: 40, GROUP_C: 20}
GROUP_STAGE = {
    GROUP_A: ev6a.STAGE_NO_ENDS,
    GROUP_B: ev6a.STAGE_NOT_CORROBORATED,
    GROUP_C: ev6a.STAGE_NOT_LINEAR,
}
GROUP_SUB_REASON = {
    GROUP_A: ev6a.SUB_ARROW_ONLY,
    GROUP_B: "contradicted",
    GROUP_C: ev6a.SUB_UNCLASSIFIED,
}

#: Fixed selection seed; the order inside a stratum is a SHA-256 of it.
SELECTION_SEED = "ev6b-2026-11-13"
#: No group is rendered if more than this share of its samples fails the guard.
FRAME_FAILURE_LIMIT = 0.05

#: Render resolution (160 dpi) and crop rules from the phase.
RENDER_DPI = 160
ZOOM = float(RENDER_DPI) / 72.0
MIN_CROP_PT = 250.0
MAX_CROP_PT = 700.0
CROP_MARGIN_PT = 24.0

#: C-bucket threshold (the phase's "more than 10 annotations").
VIEW_COUNT_SPLIT = 10

FRAME_OK = "frame_ok"
FRAME_FAILED = "frame_failed"
FAIL_ROTATION_FRAME = "frame_mismatch_rotation"
FAIL_CROPBOX_OFFSET = "cropbox_offset_frame"
FAIL_NO_TEXT = "no_text_in_box"
FAIL_NO_DIGITS = "no_digits_to_verify"
FAIL_RENDER_BLANK = "render_blank_frame"

#: Colours for the overlay (RGB, 0..1).
COLOUR_TEXT_BOX = (1.0, 0.0, 0.0)
COLOUR_BOUNDARY = (0.0, 0.2, 1.0)
COLOUR_DIMENSION_LINE = (0.0, 0.65, 0.0)
COLOUR_MEASURED_SPAN = (0.75, 0.0, 0.75)


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested)
# ---------------------------------------------------------------------------


def digits_of(row: Mapping[str, Any]) -> str:
    """The digits of the printed annotation, never printed by this module."""

    text = str(row.get("printed_text") or "")
    digits = re.sub(r"\D", "", text)
    if digits:
        return digits
    value = ev2a._as_float(row.get("printed_value"))
    if value is None:
        return ""
    return re.sub(r"\D", "", f"{value:.4f}".rstrip("0").rstrip("."))


def text_contains_digits(words: Iterable[Sequence[Any]], box: Sequence[float], digits: str) -> bool:
    """True when the words intersecting ``box`` contain the printed digits.

    The comparison is digits-only (and order-preserving), because one persisted
    annotation can carry several groups of digits with separators (for example
    a sum or a repeated value). Punctuation and whitespace are not evidence.
    """

    inside: list[str] = []
    for word in words:
        if len(word) < 5:
            continue
        x0, y0, x1, y1 = (float(word[0]), float(word[1]), float(word[2]), float(word[3]))
        if x1 < float(box[0]) or x0 > float(box[2]):
            continue
        if y1 < float(box[1]) or y0 > float(box[3]):
            continue
        inside.append(str(word[4] or ""))
    if not inside or not digits:
        return False
    compact = re.sub(r"\D", "", " ".join(inside))
    return digits in compact


def _display_words(
    words: Sequence[Sequence[Any]], frame: PageCoordinateFrame
) -> list[tuple[float, float, float, float, str]]:
    """The same native words expressed in the displayed page frame."""

    out: list[tuple[float, float, float, float, str]] = []
    for word in words:
        if len(word) < 5:
            continue
        box = frame.to_display_box(
            (float(word[0]), float(word[1]), float(word[2]), float(word[3]))
        )
        out.append((box[0], box[1], box[2], box[3], str(word[4] or "")))
    return out


def frame_guard(
    words: Sequence[Sequence[Any]],
    box: Sequence[float],
    digits: str,
    frame: PageCoordinateFrame,
    crop_origin: tuple[float, float] = (0.0, 0.0),
) -> tuple[str, str | None]:
    """``(status, failure_class)`` for the persisted text box.

    The authoritative frame is the unrotated CropBox frame that
    ``page.get_text`` reports (the same frame the engine persisted). If the box
    does not yield the digits there, the two known frame mistakes are tested so
    the failure is reported as a class instead of guessed: a display-frame box
    (page rotation) or a raw CropBox-offset box.
    """

    if not digits:
        return FRAME_FAILED, FAIL_NO_DIGITS
    if text_contains_digits(words, box, digits):
        return FRAME_OK, None
    if frame.rotation and text_contains_digits(
        _display_words(words, frame), box, digits
    ):
        return FRAME_FAILED, FAIL_ROTATION_FRAME
    if crop_origin != (0.0, 0.0):
        shifted = (
            float(box[0]) + crop_origin[0],
            float(box[1]) + crop_origin[1],
            float(box[2]) + crop_origin[0],
            float(box[3]) + crop_origin[1],
        )
        if text_contains_digits(words, shifted, digits):
            return FRAME_FAILED, FAIL_CROPBOX_OFFSET
    return FRAME_FAILED, FAIL_NO_TEXT


def selection_hash(seed: str, family: str, annotation_key: str) -> str:
    return hashlib.sha256(f"{seed}|{family}|{annotation_key}".encode("utf-8")).hexdigest()


def select_stratified(
    candidates: Sequence["Candidate"],
    limit: int,
    used_views: set[tuple[str, str]],
    used_pages: set[str],
    seed: str = SELECTION_SEED,
) -> list["Candidate"]:
    """Deterministic round-robin over sorted strata, one sample per view.

    Strata are visited in sorted order, so every stratum is covered before a
    second sample is taken from any of them. A candidate whose page has not
    been used yet is preferred, so the sample spreads over distinct pages; a
    page may be reused only through a different view, never twice for one view.
    """

    ordered = sorted(candidates, key=lambda item: item.sort_key())
    groups: dict[str, list[Candidate]] = defaultdict(list)
    for item in ordered:
        groups[item.stratum].append(item)
    for stratum in groups:
        groups[stratum].sort(key=lambda item: selection_hash(seed, item.family, item.annotation_key))
    selected: list[Candidate] = []
    strata = sorted(groups)
    while len(selected) < limit:
        progressed = False
        for stratum in strata:
            pool = groups[stratum]
            picked: Candidate | None = None
            fallback: Candidate | None = None
            keep: list[Candidate] = []
            for candidate in pool:
                if (candidate.page_uid, candidate.view_key) in used_views:
                    continue
                if candidate.page_uid not in used_pages and picked is None:
                    picked = candidate
                elif fallback is None:
                    fallback = candidate
                keep.append(candidate)
            candidate = picked or fallback
            if candidate is not None:
                keep = [item for item in keep if item is not candidate]
                used_views.add((candidate.page_uid, candidate.view_key))
                used_pages.add(candidate.page_uid)
                selected.append(candidate)
                progressed = True
            groups[stratum] = keep
            if len(selected) >= limit:
                break
        if not progressed:
            break
    return selected


def _fit_axis(low: float, high: float, limit: float, size: float) -> tuple[float, float]:
    """Shrink to ``limit`` around the centre, then clamp into ``[0, size]``."""

    if high - low > limit:
        centre = (low + high) / 2.0
        low = centre - limit / 2.0
        high = centre + limit / 2.0
    if low < 0.0:
        high = min(size, high - low)
        low = 0.0
    if high > size:
        low = max(0.0, low - (high - size))
        high = size
    return low, high


def crop_box(
    text_box: Sequence[float],
    points: Sequence[tuple[float, float]] = (),
    page_width: float = 0.0,
    page_height: float = 0.0,
) -> tuple[float, float, float, float]:
    """A ~250 pt square around the text box, enlarged to the included points.

    Each side is capped at 700 pt; the result is clamped to the stored page
    frame. The text box is always inside the returned box.
    """

    x0, y0, x1, y1 = (float(value) for value in text_box)
    centre_x = (x0 + x1) / 2.0
    centre_y = (y0 + y1) / 2.0
    width = max(x1 - x0, MIN_CROP_PT)
    height = max(y1 - y0, MIN_CROP_PT)
    left, right = centre_x - width / 2.0, centre_x + width / 2.0
    top, bottom = centre_y - height / 2.0, centre_y + height / 2.0
    for px, py in points:
        left = min(left, float(px) - CROP_MARGIN_PT)
        right = max(right, float(px) + CROP_MARGIN_PT)
        top = min(top, float(py) - CROP_MARGIN_PT)
        bottom = max(bottom, float(py) + CROP_MARGIN_PT)
    if page_width <= 0.0:
        page_width = max(right, x1) + 1.0
    if page_height <= 0.0:
        page_height = max(bottom, y1) + 1.0
    left, right = _fit_axis(left, right, MAX_CROP_PT, float(page_width))
    top, bottom = _fit_axis(top, bottom, MAX_CROP_PT, float(page_height))
    return (left, top, right, bottom)


def terminator_class(row: Mapping[str, Any]) -> str:
    """A private class name for the persisted terminators (no geometry)."""

    term = ev2a._object(row.get("termination_json"))
    ends = term.get("ends")
    if not isinstance(ends, list) or not ends:
        return "none"
    kinds = [
        str(item.get("kind") or "unclassified")
        for item in ends
        if isinstance(item, Mapping)
    ]
    if not kinds:
        return "none"
    if len(kinds) == 1:
        return kinds[0]
    return "_".join(sorted(kinds))


def implied_denominator(row: Mapping[str, Any], extent: tuple[float, float] | None) -> float | None:
    if extent is None:
        return None
    printed = ev2a._as_float(row.get("printed_value"))
    if printed is None:
        return None
    return ev4b.implied_reading_denominator(printed, float(extent[1]) - float(extent[0]))


def ratio_bucket(ratio: float | None) -> str:
    """A coarse private bucket; the exact ratio stays in the private index."""

    if ratio is None:
        return "unknown"
    value = abs(ratio)
    if value <= 1e-9:
        return "zero"
    if value < 0.5:
        return "below_half"
    if value < 0.9:
        return "half_to_ninety_percent"
    if value <= 1.1:
        return "near_one"
    if value <= 1.5:
        return "one_to_one_and_half"
    if value <= 2.0:
        return "one_and_half_to_two"
    return "above_two"


def overlay_lines(
    orientation: str,
    boundaries: tuple[float, float],
    dimension_line: float,
    crop: Sequence[float],
    measured: tuple[float, float] | None = None,
) -> dict[str, tuple[tuple[float, float], tuple[float, float]]]:
    """Overlay segments in the stored frame (before the display transform)."""

    left, top, right, bottom = (float(value) for value in crop)
    low, high = boundaries
    out: dict[str, tuple[tuple[float, float], tuple[float, float]]] = {}
    if orientation == "H":
        out["boundary_low"] = ((low, top), (low, bottom))
        out["boundary_high"] = ((high, top), (high, bottom))
        out["dimension_line"] = ((left, dimension_line), (right, dimension_line))
        if measured is not None:
            out["measured_span"] = ((measured[0], dimension_line), (measured[1], dimension_line))
    else:
        out["boundary_low"] = ((left, low), (right, low))
        out["boundary_high"] = ((left, high), (right, high))
        out["dimension_line"] = ((dimension_line, top), (dimension_line, bottom))
        if measured is not None:
            out["measured_span"] = ((dimension_line, measured[0]), (dimension_line, measured[1]))
    return out


def ink_fraction(pixmap: "fitz.Pixmap", step: int = 7) -> float:
    """A cheap non-white share of the rendered crop (blank-crop guard)."""

    samples = pixmap.samples
    if not samples:
        return 0.0
    stride = 3 * max(1, int(step))
    total = 0
    inked = 0
    for index in range(0, len(samples) - 2, stride):
        total += 1
        red, green, blue = samples[index], samples[index + 1], samples[index + 2]
        if red < 245 or green < 245 or blue < 245:
            inked += 1
    if total == 0:
        return 0.0
    return float(inked) / float(total)


# ---------------------------------------------------------------------------
# Persisted-row reading (read-only)
# ---------------------------------------------------------------------------


@dataclass
class FamilyData:
    family: str
    available: bool
    rows: list[dict[str, Any]] | None = None
    declarations: dict[str, list[ev4b.Declaration]] | None = None
    page_locations: dict[str, tuple[str, int]] | None = None
    view_totals: dict[tuple[str, str], int] | None = None
    source_root: Path | None = None
    page_frames: dict[str, tuple[int, tuple[float, float, float, float]]] | None = None


@dataclass
class Candidate:
    group: str
    family: str
    stratum: str
    page_uid: str
    view_key: str
    annotation_key: str
    row: Mapping[str, Any]
    view_count: int
    sample_id: str = ""
    frame_status: str = ""
    frame_failure: str | None = None
    image: str = ""

    def sort_key(self) -> tuple[Any, ...]:
        return (self.group, self.stratum, self.family, self.annotation_key)


def load_family(family: str, entry: Mapping[str, Any]) -> FamilyData:
    root = ev4b.load_family(Path(str(entry["data_root"])))
    if not root.available or root.rows is None:
        return FamilyData(family=family, available=False)
    conn = ev2a._open_ro(Path(str(entry["data_root"])))
    try:
        run_row = conn.execute(
            "SELECT run_id, source_root FROM runs WHERE run_id = ?",
            (root.run_id,),
        ).fetchone()
        page_rows = conn.execute(
            "SELECT rp.page_uid, p.rotation, p.crop_x0, p.crop_y0, p.crop_x1, p.crop_y1 "
            "FROM run_pages rp JOIN pages p ON p.page_uid = rp.page_uid "
            "WHERE rp.run_id = ?",
            (root.run_id,),
        ).fetchall()
    finally:
        conn.close()
    source_root = (
        Path(str(run_row["source_root"]))
        if run_row is not None and run_row["source_root"]
        else None
    )
    page_frames: dict[str, tuple[int, tuple[float, float, float, float]]] = {}
    for row in page_rows:
        try:
            frame = (
                float(row["crop_x0"]),
                float(row["crop_y0"]),
                float(row["crop_x1"]),
                float(row["crop_y1"]),
            )
        except (TypeError, ValueError):
            continue
        page_frames[str(row["page_uid"])] = (int(row["rotation"] or 0), frame)
    view_totals: Counter = Counter()
    for row in root.rows:
        page = str(row.get("page_uid") or "")
        view_key = str(row.get("view_key") or "")
        if view_key:
            view_totals[(page, view_key)] += 1
    return FamilyData(
        family=family,
        available=True,
        rows=root.rows,
        declarations=root.declarations or {},
        page_locations=root.page_locations or {},
        view_totals=dict(view_totals),
        source_root=source_root,
        page_frames=page_frames,
    )


def group_candidates(data: FamilyData) -> dict[str, list[Candidate]]:
    """The three EV-6A populations, in the phase's selection terms."""

    out: dict[str, list[Candidate]] = {group: [] for group in GROUPS}
    if not data.available or data.rows is None:
        return out
    rows = data.rows
    view_agreement = ev6a._view_agreement(rows)
    resolved = ev6a.resolve_funnel(rows, data.declarations or {}, view_agreement)
    row_by_key = {str(row.get("annotation_key") or ""): row for row in rows}
    excluded_no_view = 0
    for key in sorted(resolved.results):
        stage, sub = resolved.results[key]
        row = row_by_key[key]
        page_uid = str(row.get("page_uid") or "")
        view_key = str(row.get("view_key") or "")
        if stage == ev6a.STAGE_NO_ENDS and sub == ev6a.SUB_ARROW_ONLY:
            out[GROUP_A].append(
                Candidate(
                    group=GROUP_A,
                    family=data.family,
                    stratum=data.family,
                    page_uid=page_uid,
                    view_key=view_key,
                    annotation_key=key,
                    row=row,
                    view_count=0,
                )
            )
        elif stage == ev6a.STAGE_NOT_CORROBORATED:
            status = str(
                ev2a._object(
                    ev2a._object(row.get("evidence_json")).get("measurement_corroboration")
                ).get("status")
                or ""
            )
            if status != "contradicted":
                continue
            out[GROUP_B].append(
                Candidate(
                    group=GROUP_B,
                    family=data.family,
                    stratum=f"{data.family}|{sub}",
                    page_uid=page_uid,
                    view_key=view_key,
                    annotation_key=key,
                    row=row,
                    view_count=0,
                )
            )
        elif stage == ev6a.STAGE_NOT_LINEAR and sub == ev6a.SUB_UNCLASSIFIED:
            if not view_key:
                excluded_no_view += 1
                continue
            count = int((data.view_totals or {}).get((page_uid, view_key), 0))
            bucket = "over_10" if count > VIEW_COUNT_SPLIT else "ten_or_fewer"
            out[GROUP_C].append(
                Candidate(
                    group=GROUP_C,
                    family=data.family,
                    stratum=f"{data.family}|{bucket}",
                    page_uid=page_uid,
                    view_key=view_key,
                    annotation_key=key,
                    row=row,
                    view_count=count,
                )
            )
    return out


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _stored_box(row: Mapping[str, Any]) -> tuple[float, float, float, float] | None:
    return ev2a._bbox(row.get("text_bbox_json"))


def _boundaries(row: Mapping[str, Any]) -> tuple[float, float] | None:
    low = ev2a._as_float(row.get("boundary0"))
    high = ev2a._as_float(row.get("boundary1"))
    if low is None or high is None:
        return None
    return (min(low, high), max(low, high))


def _drawn_line(target: "fitz.Page", colour: tuple[float, float, float],
                start: tuple[float, float], end: tuple[float, float],
                origin: tuple[float, float], width: float = 1.2) -> None:
    target.draw_line(
        fitz.Point((start[0] - origin[0]) * ZOOM, (start[1] - origin[1]) * ZOOM),
        fitz.Point((end[0] - origin[0]) * ZOOM, (end[1] - origin[1]) * ZOOM),
        color=colour,
        width=width,
    )


def _legend(target: "fitz.Page", lines: Sequence[str]) -> None:
    if not lines:
        return
    height = 12.0 * len(lines) + 6.0
    target.draw_rect(
        fitz.Rect(2.0, 2.0, 260.0, height),
        color=None,
        fill=(1.0, 1.0, 1.0),
        fill_opacity=0.85,
        width=0,
    )
    for index, text in enumerate(lines):
        target.insert_text(
            fitz.Point(6.0, 12.0 + 12.0 * index),
            text,
            fontname="helv",
            fontsize=8,
            color=(0.0, 0.0, 0.0),
        )


def render_sample(
    page: "fitz.Page",
    frame: PageCoordinateFrame,
    candidate: Candidate,
    image_path: Path,
) -> tuple[bool, str]:
    """Render one annotated PNG. Returns ``(rendered, failure_class)``.

    Group C (``unclassified_numeric_annotation``) has no persisted geometry, so
    only the annotation text box is required; boundaries and the dimension line
    are drawn when they are persisted (they always are for groups A and B).
    """

    row = candidate.row
    text_box = _stored_box(row)
    if text_box is None:
        return False, "missing_text_box"
    boundaries = _boundaries(row)
    dimension_line = ev2a._as_float(row.get("dimension_line"))
    orientation = str(row.get("orientation") or "")
    measured = ev2d.ends_extent(row) if candidate.group == GROUP_B else None
    points: list[tuple[float, float]] = []
    if boundaries is not None and dimension_line is not None:
        points = [
            (boundaries[0], dimension_line),
            (boundaries[1], dimension_line),
        ]
        if measured is not None:
            points.extend(
                [(measured[0], dimension_line), (measured[1], dimension_line)]
            )
    crop = crop_box(text_box, points, frame.width, frame.height)
    display = frame.to_display_box(crop)
    clip = fitz.Rect(display)
    pixmap = page.get_pixmap(matrix=fitz.Matrix(ZOOM, ZOOM), clip=clip, alpha=False)
    if ink_fraction(pixmap) <= 0.0005:
        return False, FAIL_RENDER_BLANK

    out_doc = fitz.open()
    try:
        out_page = out_doc.new_page(width=float(pixmap.width), height=float(pixmap.height))
        out_page.insert_image(out_page.rect, stream=pixmap.tobytes("png"))
        origin = (display[0], display[1])
        if (
            boundaries is not None
            and dimension_line is not None
            and orientation in ("H", "V")
        ):
            geometry = overlay_lines(
                orientation, boundaries, dimension_line, crop, measured
            )

            def draw(
                name: str, colour: tuple[float, float, float], width: float = 1.2
            ) -> None:
                segment = geometry.get(name)
                if segment is None:
                    return
                start = frame.to_display_point(*segment[0])
                end = frame.to_display_point(*segment[1])
                _drawn_line(out_page, colour, start, end, origin, width)

            draw("boundary_low", COLOUR_BOUNDARY)
            draw("boundary_high", COLOUR_BOUNDARY)
            draw("dimension_line", COLOUR_DIMENSION_LINE, width=1.0)
            if candidate.group == GROUP_B and measured is not None:
                draw("measured_span", COLOUR_MEASURED_SPAN, width=2.2)

        box_display = frame.to_display_box(text_box)
        out_page.draw_rect(
            fitz.Rect(
                (box_display[0] - origin[0]) * ZOOM,
                (box_display[1] - origin[1]) * ZOOM,
                (box_display[2] - origin[0]) * ZOOM,
                (box_display[3] - origin[1]) * ZOOM,
            ),
            color=COLOUR_TEXT_BOX,
            width=1.0,
        )

        legend = [f"{candidate.sample_id}  group {candidate.group}"]
        if candidate.group == GROUP_B:
            declared = ev2a._as_float(row.get("declared_scale_denominator"))
            implied = implied_denominator(row, measured)
            if declared is not None and implied is not None:
                legend.append(f"declared {int(round(declared))}  implied {implied:.1f}")
        _legend(out_page, legend)

        image_path.parent.mkdir(parents=True, exist_ok=True)
        out_page.get_pixmap(alpha=False).save(str(image_path))
    finally:
        out_doc.close()
    return True, ""


# ---------------------------------------------------------------------------
# Sample production
# ---------------------------------------------------------------------------


def _write(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )


def _value_free_row(candidate: Candidate, extent: tuple[float, float] | None) -> dict[str, Any]:
    """The private reviewer facts; never written to the published file."""

    row = candidate.row
    implied = implied_denominator(row, extent)
    declared = ev2a._as_float(row.get("declared_scale_denominator"))
    ratio = (
        float(implied) / float(declared)
        if implied is not None and declared not in (None, 0)
        else None
    )
    if candidate.group == GROUP_A:
        sub_bucket = ev6a.SUB_ARROW_ONLY
    elif "|" in candidate.stratum:
        sub_bucket = candidate.stratum.split("|", 1)[1]
    else:
        sub_bucket = candidate.group
    return {
        "sample_id": candidate.sample_id,
        "group": candidate.group,
        "family": candidate.family,
        "sub_bucket": sub_bucket,
        "image": candidate.image,
        "frame_status": candidate.frame_status,
        "frame_failure": candidate.frame_failure,
        "annotation_key": candidate.annotation_key,
        "page_uid": candidate.page_uid,
        "view_key": candidate.view_key,
        "rel_path": None,  # filled by the caller, which owns the location map
        "page_index": None,
        "text_bbox": list(ev2a._bbox(row.get("text_bbox_json")) or []),
        "orientation": str(row.get("orientation") or ""),
        "terminator_class": terminator_class(row),
        "declared_denominator": int(declared) if declared else None,
        "implied_denominator": round(float(implied), 4) if implied is not None else None,
        "ratio": round(float(ratio), 6) if ratio is not None else None,
        "ratio_bucket": ratio_bucket(ratio),
        "corroboration_status": str(
            ev2a._object(
                ev2a._object(row.get("evidence_json")).get("measurement_corroboration")
            ).get("status")
            or ""
        ),
        "view_annotation_count": int(candidate.view_count),
    }


def samples(
    inventory_path: Path,
    temp_root: Path,
    out_path: Path,
) -> dict[str, Any]:
    inventory = ev2d.inventory_entries(Path(inventory_path))
    entries = ev2d.native_entries(inventory)

    families: list[FamilyData] = []
    populations: dict[str, Counter] = {group: Counter() for group in GROUPS}
    candidates: dict[str, list[Candidate]] = {group: [] for group in GROUPS}
    excluded_no_view = 0
    for family, entry in entries:
        data = load_family(family, entry)
        families.append(data)
        if not data.available:
            continue
        grouped = group_candidates(data)
        for group in GROUPS:
            candidates[group].extend(grouped[group])
        # The no-view exclusion is a group-C-only fact; recompute it here.
        excluded_no_view += sum(
            1
            for row in (data.rows or [])
            if str(row.get("annotation_kind") or "") == "unclassified_numeric_annotation"
            and not str(row.get("view_key") or "")
        )
    for group in GROUPS:
        for candidate in candidates[group]:
            populations[group][candidate.stratum] += 1

    selected: dict[str, list[Candidate]] = {}
    for group in GROUPS:
        # Each group's sample is self-contained: no view twice inside a group,
        # with unused pages preferred. A view may recur in another group, which
        # answers a different question about a different annotation.
        used_views: set[tuple[str, str]] = set()
        used_pages: set[str] = set()
        if group == GROUP_C:
            over_10 = [
                candidate
                for candidate in candidates[group]
                if candidate.stratum.endswith("|over_10")
            ]
            ten_or_fewer = [
                candidate
                for candidate in candidates[group]
                if candidate.stratum.endswith("|ten_or_fewer")
            ]
            chosen = select_stratified(
                over_10, SAMPLE_COUNTS[group] // 2, used_views, used_pages
            ) + select_stratified(
                ten_or_fewer, SAMPLE_COUNTS[group] // 2, used_views, used_pages
            )
        else:
            chosen = select_stratified(
                candidates[group], SAMPLE_COUNTS[group], used_views, used_pages
            )
        for index, candidate in enumerate(chosen, start=1):
            candidate.sample_id = f"{group}-{index:02d}"
        selected[group] = chosen

    family_by_name = {data.family: data for data in families}
    index_records: list[dict[str, Any]] = []
    group_frame: dict[str, Counter] = {group: Counter() for group in GROUPS}
    group_images: dict[str, int] = {group: 0 for group in GROUPS}
    images_dir = Path(temp_root) / "images"

    def index_record(
        candidate: Candidate, location: tuple[str, int] | None
    ) -> dict[str, Any]:
        record = _value_free_row(candidate, ev2d.ends_extent(candidate.row))
        if location is not None:
            record["rel_path"] = location[0]
            record["page_index"] = int(location[1])
        return record

    for group in GROUPS:
        chosen = selected[group]
        guards: list[tuple[Candidate, str, str | None]] = []
        for candidate in chosen:
            data = family_by_name.get(candidate.family)
            guard_status, failure = FRAME_FAILED, FAIL_NO_TEXT
            if data is not None and data.source_root is not None:
                location = (data.page_locations or {}).get(candidate.page_uid)
                frame_info = (data.page_frames or {}).get(candidate.page_uid)
                if location is not None and frame_info is not None:
                    source = Path(str(data.source_root)) / location[0]
                    if source.exists():
                        doc = fitz.open(str(source))
                        try:
                            page = doc[int(location[1])]
                            rotation, crop = frame_info
                            frame = PageCoordinateFrame(
                                width=float(crop[2] - crop[0]),
                                height=float(crop[3] - crop[1]),
                                rotation=rotation,
                            )
                            words = page.get_text("words")
                            guard_status, failure = frame_guard(
                                words,
                                _stored_box(candidate.row) or (0.0, 0.0, 0.0, 0.0),
                                digits_of(candidate.row),
                                frame,
                                (float(crop[0]), float(crop[1])),
                            )
                        finally:
                            doc.close()
                    else:
                        failure = "source_pdf_missing"
            candidate.frame_status = guard_status
            candidate.frame_failure = failure
            guards.append((candidate, guard_status, failure))

        failed = sum(1 for _c, status, _f in guards if status != FRAME_OK)
        stopped = failed > int(FRAME_FAILURE_LIMIT * len(chosen))
        for candidate, status, failure in guards:
            group_frame[group][status] += 1
            if status != FRAME_OK and failure:
                group_frame[group][f"class.{failure}"] += 1
        if stopped:
            group_frame[group]["group_stopped"] += 1
            for candidate, _status, _failure in guards:
                data = family_by_name.get(candidate.family)
                location = (
                    (data.page_locations or {}).get(candidate.page_uid)
                    if data is not None
                    else None
                )
                index_records.append(index_record(candidate, location))
            continue

        for candidate, status, failure in guards:
            data = family_by_name.get(candidate.family)
            location = (
                (data.page_locations or {}).get(candidate.page_uid)
                if data is not None
                else None
            )
            if status != FRAME_OK:
                index_records.append(index_record(candidate, location))
                continue
            if data is None or data.source_root is None or location is None:
                candidate.frame_status = FRAME_FAILED
                candidate.frame_failure = "source_pdf_missing"
                group_frame[group][FRAME_OK] -= 1
                group_frame[group][FRAME_FAILED] += 1
                group_frame[group]["class.source_pdf_missing"] += 1
                index_records.append(index_record(candidate, location))
                continue
            frame_info = (data.page_frames or {}).get(candidate.page_uid)
            if frame_info is None:
                candidate.frame_status = FRAME_FAILED
                candidate.frame_failure = "page_location_missing"
                group_frame[group][FRAME_OK] -= 1
                group_frame[group][FRAME_FAILED] += 1
                group_frame[group]["class.page_location_missing"] += 1
                index_records.append(index_record(candidate, location))
                continue
            source = Path(str(data.source_root)) / location[0]
            image_path = images_dir / f"{candidate.sample_id}.png"
            doc = fitz.open(str(source))
            try:
                page = doc[int(location[1])]
                rotation, crop = frame_info
                frame = PageCoordinateFrame(
                    width=float(crop[2] - crop[0]),
                    height=float(crop[3] - crop[1]),
                    rotation=rotation,
                )
                rendered, render_failure = render_sample(
                    page, frame, candidate, image_path
                )
            finally:
                doc.close()
            if rendered:
                candidate.image = str(image_path)
                group_images[group] += 1
            else:
                candidate.frame_status = FRAME_FAILED
                candidate.frame_failure = render_failure
                group_frame[group][FRAME_OK] -= 1
                group_frame[group][FRAME_FAILED] += 1
                group_frame[group][f"class.{render_failure}"] += 1
            index_records.append(index_record(candidate, location))

    # -- public payload (counts, family codes and class names only) --------
    group_payload: dict[str, Any] = {}
    for group in GROUPS:
        chosen = selected[group]
        sampled_strata: Counter = Counter()
        by_family: Counter = Counter()
        for candidate in chosen:
            sampled_strata[candidate.stratum] += 1
            by_family[candidate.family] += 1
        frame = group_frame[group]
        payload: dict[str, Any] = {
            "stage": GROUP_STAGE[group],
            "sub_reason": GROUP_SUB_REASON[group],
            "requested": SAMPLE_COUNTS[group],
            "sampled_total": len(chosen),
            "population": int(sum(populations[group].values())),
            "stratum_sizes": {
                name: int(count) for name, count in sorted(populations[group].items())
            },
            "sampled": {
                name: int(count) for name, count in sorted(sampled_strata.items())
            },
            "by_family": {name: int(count) for name, count in sorted(by_family.items())},
            "frame_ok": int(frame.get(FRAME_OK, 0)),
            "frame_failed": int(frame.get(FRAME_FAILED, 0)),
            "images": int(group_images[group]),
            "group_stopped": bool(frame.get("group_stopped", 0)),
        }
        failure_classes = {
            name.split(".", 1)[1]: int(count)
            for name, count in sorted(frame.items())
            if name.startswith("class.") and count
        }
        if failure_classes:
            payload["frame_failed_classes"] = failure_classes
        if group == GROUP_C:
            payload["excluded_no_view"] = int(excluded_no_view)
        group_payload[group] = payload

    payload = {
        "phase": PHASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "note": (
            "Counts, family codes, stage names and buckets only. The annotated "
            "images and the private index (page locations, boxes, identifiers, "
            "ratios, printed values) stay under the temporary root and were not "
            "copied here."
        ),
        "method": {
            "population": (
                "the EV-6A funnel populations, recomputed read-only from the "
                "persisted dimension_annotations rows of the 10 native families"
            ),
            "sampling": (
                "deterministic round-robin over sorted (family, sub-bucket) "
                "strata; the order inside a stratum is SHA-256 of a fixed seed "
                "and the annotation key; at most one sample per view inside a "
                "group, with unused pages preferred"
            ),
            "group_a": (
                "no_usable_extension_line_pair.arrow_only_no_extension_line: "
                "are the persisted selected boundaries the real extension lines?"
            ),
            "group_b": (
                "not_corroborated readings whose persisted corroboration status "
                "is contradicted, stratified by family and sub-bucket: drafting "
                "mismatch, wrong extent, wrong scale or not a dimension?"
            ),
            "group_c": (
                "unclassified_numeric_annotation, half from views with more than "
                "10 annotations and half from views with 10 or fewer"
            ),
            "rendering": (
                "PyMuPDF 160 dpi, ~250 pt square around the text box enlarged to "
                "the persisted geometry, capped at 700 pt per side, in the "
                "persisted unrotated CropBox frame (page rotation applied only "
                "for the render clip)"
            ),
            "overlay": (
                "annotation text box; persisted selected boundaries as full "
                "lines; persisted dimension line; group B also the measured "
                "extension span and a private declared/implied legend"
            ),
            "frame_guard": (
                "native words inside the persisted text box must contain the "
                "annotation's digits; failures are classified, and a group with "
                "more than 5 percent failures is stopped instead of guessed"
            ),
        },
        "not_established": [
            "no human has opened or adjudicated any image in this session",
            "the images are evidence for the reviewer, not a classification",
            "a frame guard pass is not proof that the selected extent is correct",
            "the samples are small, non-blind and not a statistical sample of the families",
        ],
        "groups": group_payload,
        "totals": {
            "requested": int(sum(SAMPLE_COUNTS.values())),
            "sampled": int(sum(len(selected[group]) for group in GROUPS)),
            "images": int(sum(group_images.values())),
            "frame_ok": int(sum(group_frame[group].get(FRAME_OK, 0) for group in GROUPS)),
            "frame_failed": int(
                sum(group_frame[group].get(FRAME_FAILED, 0) for group in GROUPS)
            ),
        },
        "privacy": {},
    }
    payload["privacy"] = ev2c.published_privacy_scan(payload)
    _write(out_path, payload)

    _write(
        Path(temp_root) / "index.json",
        {
            "phase": PHASE,
            "generated_at": payload["generated_at"],
            "note": (
                "PRIVATE: page locations, boxes, identifiers, ratios and printed "
                "denominators. Never copy into the repository or a report."
            ),
            "samples": index_records,
        },
    )
    return payload


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    parser_samples = sub.add_parser("samples")
    parser_samples.add_argument("--inventory", required=True)
    parser_samples.add_argument("--temp-root", required=True)
    parser_samples.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.command == "samples":
        payload = samples(
            Path(args.inventory), Path(args.temp_root), Path(args.out)
        )
        print(
            json.dumps(
                {
                    "groups": {
                        group: {
                            "population": values["population"],
                            "sampled": values["sampled_total"],
                            "frame_ok": values["frame_ok"],
                            "frame_failed": values["frame_failed"],
                            "images": values["images"],
                            "group_stopped": values["group_stopped"],
                        }
                        for group, values in payload["groups"].items()
                    },
                    "totals": payload["totals"],
                    "privacy": payload["privacy"],
                },
                sort_keys=True,
            )
        )
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
