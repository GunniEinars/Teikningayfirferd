"""Canonical native/OCR text-evidence fusion (Stage 3).

The module joins the two observation sources *before* the existing Stage 2
parsers run. It does not create a second title-block parser, a second identity
model, a second reference extractor or a second relationship graph. It projects
OCR observations onto the same :class:`~bim_engine.textgroups.SpanRef` /
:class:`~bim_engine.textgroups.TextRun` contract that native extraction already
uses, and then hands the combined runs to the exact same code path.

Fusion rules
------------
* A native observation is authoritative when both sources agree.
* An OCR observation in a region with no native text is exposed to the shared
  parsers with OCR provenance intact.
* A native/OCR disagreement retains both observations. Native text is never
  silently replaced by OCR.
* The same text from overlapping OCR tiles is suppressed once, but repeated
  text at genuinely different positions is preserved.
* OCR confidence is not an engineering fact. It is recorded, and it never
  bypasses the existing contextual admission rules.

All identities and references produced from the fused runs still pass through
the existing deterministic parsers. This module performs no persistence and no
provider call.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace
from typing import Iterable, Mapping, Sequence

from .ocr_evidence import OcrObservation
from .ocr_policy import (
    ambiguity_classes,
    ambiguity_variants,
    identifier_like_text,
    normalize_observation_text,
)
from .profiles import (
    CollectionIdentityHints,
    ExtractionProfile,
    find_identifier_candidates,
    get_profile,
)
from .textgroups import (
    SpanRef,
    TextRun,
    group_text_runs,
    orientation_key,
    reading_direction,
)

FUSION_VERSION = "1.0.0"

# OCR spans get synthetic addresses above any realistic native block number. The
# prefix is part of the evidence contract: an anchor with this block range is an
# OCR observation, and its exact line still lives in the isolated ``ocr_lines``
# table with full engine/model/render provenance.
OCR_BLOCK_BASE = 1_000_000

NATIVE_ONLY = "native_only"
OCR_ONLY = "ocr_only"
AGREEMENT = "agreement"
CONFLICT = "conflict"

_AGREEMENT_STRIP_RE = re.compile(r"[\s\u00ad\u2010-\u2015\u2212]+")


def _canonical_text(text: str) -> str:
    return _AGREEMENT_STRIP_RE.sub("", normalize_observation_text(text)).casefold()


def _bbox_area(box: Sequence[float]) -> float:
    return max(0.0, float(box[2]) - float(box[0])) * max(
        0.0, float(box[3]) - float(box[1])
    )


def bbox_iou(
    a: Sequence[float], b: Sequence[float]
) -> float:
    ix = max(0.0, min(float(a[2]), float(b[2])) - max(float(a[0]), float(b[0])))
    iy = max(0.0, min(float(a[3]), float(b[3])) - max(float(a[1]), float(b[1])))
    inter = ix * iy
    if inter <= 0.0:
        return 0.0
    union = _bbox_area(a) + _bbox_area(b) - inter
    return inter / union if union > 0 else 0.0


def _center(box: Sequence[float]) -> tuple[float, float]:
    return ((float(box[0]) + float(box[2])) / 2.0, (float(box[1]) + float(box[3])) / 2.0)


def _proximity(a: Sequence[float], b: Sequence[float]) -> bool:
    ax, ay = _center(a)
    bx, by = _center(b)
    distance = math.hypot(ax - bx, ay - by)
    # Repeated tiles/crops of the same visual text can shift the box slightly.
    # The tolerance is still bounded by the text box itself, so genuinely
    # separate occurrences of the same note are preserved.
    scale = max(
        8.0,
        0.75 * max(float(a[2]) - float(a[0]), float(a[3]) - float(a[1])),
        0.75 * max(float(b[2]) - float(b[0]), float(b[3]) - float(b[1])),
    )
    return distance <= scale


def _line_overlap(a: Sequence[float], b: Sequence[float]) -> bool:
    ay0, ay1 = float(a[1]), float(a[3])
    by0, by1 = float(b[1]), float(b[3])
    overlap = max(0.0, min(ay1, by1) - max(ay0, by0))
    return overlap / max(min(ay1 - ay0, by1 - by0), 1.0) >= 0.50


def _horizontal_overlap_or_touch(a: Sequence[float], b: Sequence[float]) -> bool:
    gap = max(float(b[0]) - float(a[2]), float(a[0]) - float(b[2]))
    return gap <= 8.0


def _truncated_pair(
    first: OcrObservation, second: OcrObservation
) -> tuple[OcrObservation, OcrObservation] | None:
    """Return ``(shorter, longer)`` observations when one is a line fragment."""

    a = _canonical_text(first.raw_text)
    b = _canonical_text(second.raw_text)
    if len(a) < 3 or len(b) < 3 or len(a) == len(b):
        return None
    shorter, longer = (first, second) if len(a) < len(b) else (second, first)
    short_key, long_key = (a, b) if len(a) < len(b) else (b, a)
    if long_key.startswith(short_key) or long_key.endswith(short_key):
        return shorter, longer
    return None


def _spatially_matches(a: Sequence[float], b: Sequence[float], *, iou_threshold: float) -> bool:
    if bbox_iou(a, b) >= iou_threshold:
        return True
    # A smaller box wholly inside a larger one is the same visual text even when
    # the larger run also contains a label or a trailing note.
    for inner, outer in ((a, b), (b, a)):
        cx, cy = _center(inner)
        if (
            float(outer[0]) - 2.0 <= cx <= float(outer[2]) + 2.0
            and float(outer[1]) - 2.0 <= cy <= float(outer[3]) + 2.0
        ):
            return True
    return _proximity(a, b)


def _estimated_text_size(
    bbox: Sequence[float], direction: tuple[float, float]
) -> float:
    width = max(1.0, float(bbox[2]) - float(bbox[0]))
    height = max(1.0, float(bbox[3]) - float(bbox[1]))
    # For horizontal text the line height is the visual size; for quarter-turn
    # text the cross-axis (unrotated width) is the line height.
    if abs(direction[0]) >= abs(direction[1]):
        return round(height, 1)
    return round(width, 1)


def stored_text_direction(
    observation: OcrObservation,
) -> tuple[float, float]:
    """Return the OCR line's reading direction in the *stored* page frame.

    ``OcrObservation.orientation`` records the quarter-turn that was applied to
    the rendered crop before inference. It is provenance, not the reading
    direction: a rotation-tolerant recogniser can read upright text after a
    quarter-turn, and the stored-space polygon then remains horizontal even
    though the applied rotation was 90/270. Using the applied rotation as the
    reading direction mis-sizes every such span (it measures the long edge as
    the text height) and can drop legitimate advisory values during admission.

    The stored polygon is authoritative. Its longest edge gives the text axis;
    the applied rotation is used only to disambiguate a near-square glyph whose
    axis is not observable from the box.
    """

    fallback = reading_direction(int(observation.orientation) % 360)
    polygon = tuple(observation.polygon or ())
    if len(polygon) >= 2:
        best_length = -1.0
        best_edge = (0.0, 0.0)
        for index in range(len(polygon)):
            x0, y0 = polygon[index]
            x1, y1 = polygon[(index + 1) % len(polygon)]
            dx, dy = float(x1) - float(x0), float(y1) - float(y0)
            length = math.hypot(dx, dy)
            if length > best_length:
                best_length = length
                best_edge = (dx, dy)
        dx, dy = best_edge
        # Require a real, clearly dominant axis. A near-square single glyph has
        # no reliable long edge and falls back to the box geometry below.
        if best_length > 0.5 and max(abs(dx), abs(dy)) >= 0.25 * best_length:
            if abs(dx) >= abs(dy):
                # A horizontal applied rotation carries a meaningful sign;
                # keep it. A vertical applied rotation says nothing about the
                # horizontal axis, so the stored polygon decides the sign.
                sign = (1.0 if dx >= 0 else -1.0) if fallback[0] == 0 else (
                    1.0 if fallback[0] > 0 else -1.0
                )
                return (sign, 0.0)
            sign = (1.0 if dy >= 0 else -1.0) if fallback[1] == 0 else (
                1.0 if fallback[1] > 0 else -1.0
            )
            return (0.0, sign)


    width = float(observation.bbox[2]) - float(observation.bbox[0])
    height = float(observation.bbox[3]) - float(observation.bbox[1])
    if width > height:
        return (1.0 if fallback[0] >= 0 else -1.0, 0.0)
    if height > width:
        return (0.0, 1.0 if fallback[1] >= 0 else -1.0)
    return fallback


def _applied_direction_contradicts_box(
    observation: OcrObservation,
    applied: tuple[float, float],
    stored: tuple[float, float],
) -> bool:
    """True when a long text line's stored box is perpendicular to its claimed direction."""

    # Only a claimed-horizontal line whose stored box is strongly vertical. A line
    # applied at 90/270 with a horizontal stored box is the established
    # applied-rotation projection and stays exactly as it was.
    if abs(applied[0]) < abs(applied[1]) or abs(stored[1]) <= abs(stored[0]):
        return False
    width = max(1.0, float(observation.bbox[2]) - float(observation.bbox[0]))
    height = max(1.0, float(observation.bbox[3]) - float(observation.bbox[1]))
    long_edge, short_edge = max(width, height), min(width, height)
    if len(str(observation.raw_text or "").strip()) < 3 or long_edge < 2.0 * short_edge:
        return False
    return height > width


def _box_axis_is_ambiguous(observation: OcrObservation) -> bool:
    width = max(1.0, float(observation.bbox[2]) - float(observation.bbox[0]))
    height = max(1.0, float(observation.bbox[3]) - float(observation.bbox[1]))
    return len(str(observation.raw_text or "").strip()) < 3 or max(width, height) < 2.0 * min(width, height)


def _vertical_context_direction(
    observations: Sequence[OcrObservation], vertical_sign: int | None
) -> dict[str, tuple[float, float]]:
    """``observation_id -> direction`` for short tokens whose nearest long line reads sideways.

    A region qualifies only when at least two of its long lines, and a majority of them, are strongly
    vertical under a horizontal claim (EV-15B-8E F6: a minority of vertical dimension strings must not
    turn an upright block sideways). EV-15B-8A F2: inside a qualifying region a
    short token (a revision letter, a scale) takes the vertical direction only when
    its NEAREST long line in the same region is one of those contradicted lines, so
    an upright title block that shares a crop with a majority of vertical
    dimension strings keeps its own short tokens upright.
    """

    long_lines: dict[str, list[tuple[float, float, bool, float]]] = {}
    for observation in observations:
        width = float(observation.bbox[2]) - float(observation.bbox[0])
        height = float(observation.bbox[3]) - float(observation.bbox[1])
        text = str(observation.raw_text or "").strip()
        if len(text) < 3 or max(abs(width), abs(height)) < 2.0 * max(1.0, min(abs(width), abs(height))):
            continue
        contradicted = has_axis_contradiction(observation)
        sign = stored_text_direction(observation)[1] if contradicted else 0.0
        long_lines.setdefault(str(observation.region_id), []).append(
            (
                (float(observation.bbox[0]) + float(observation.bbox[2])) / 2.0,
                (float(observation.bbox[1]) + float(observation.bbox[3])) / 2.0,
                contradicted,
                sign,
            )
        )
    qualifying = {
        key: lines
        for key, lines in long_lines.items()
        if sum(1 for line in lines if line[2]) >= 2
        and 2 * sum(1 for line in lines if line[2]) > len(lines)
    }
    result: dict[str, tuple[float, float]] = {}
    for observation in observations:
        lines = qualifying.get(str(observation.region_id))
        if not lines or not _box_axis_is_ambiguous(observation):
            continue
        cx = (float(observation.bbox[0]) + float(observation.bbox[2])) / 2.0
        cy = (float(observation.bbox[1]) + float(observation.bbox[3])) / 2.0
        nearest = min(lines, key=lambda line: (line[0] - cx) ** 2 + (line[1] - cy) ** 2)
        if not nearest[2]:
            continue
        if vertical_sign in (1, -1):
            result[str(observation.observation_id)] = (0.0, float(vertical_sign))
        else:
            signs = sum(line[3] for line in lines if line[2])
            result[str(observation.observation_id)] = (0.0, 1.0 if signs >= 0 else -1.0)
    return result


def has_axis_contradiction(observation: OcrObservation) -> bool:
    """Whether the stored box contradicts the applied-rotation reading direction."""

    return _applied_direction_contradicts_box(
        observation,
        reading_direction(int(observation.orientation) % 360),
        stored_text_direction(observation),
    )


def observation_to_span(
    observation: OcrObservation,
    index: int,
    *,
    stored_direction: bool = False,
    vertical_sign: int | None = None,
    context_direction: tuple[float, float] | None = None,
) -> SpanRef:
    """Project one OCR observation onto the native span contract.

    ``OcrObservation.bbox``/``polygon`` are already in stored PDF points because
    the engine maps the rendered crop back through the exact render transform.
    This function therefore performs no second coordinate conversion.

    ``stored_direction`` is used by the engineering-evidence layer, where the
    stored polygon is the authoritative text axis. Identity/title-block fusion
    keeps its established applied-rotation projection so this engineering
    retention correction cannot change drawing-identity parsing.
    """

    if stored_direction:
        direction = stored_text_direction(observation)
    else:
        direction = reading_direction(int(observation.orientation) % 360)
        stored = stored_text_direction(observation)
        if _applied_direction_contradicts_box(observation, direction, stored):
            # EV-15B-7: a rotation-tolerant recogniser can read quarter-turn text
            # at applied rotation 0, so the claimed horizontal direction sits on a
            # strongly vertical stored box (or the reverse). Label-to-value slot
            # search in the wrong frame silently loses the identity of a rotated
            # scan, so only that clear contradiction takes the stored axis.
            direction = stored
            if vertical_sign in (1, -1) and abs(stored[1]) > abs(stored[0]):
                # The box fixes the axis but not which way the text reads; the
                # caller resolves the sign from the title-block layout.
                direction = (0.0, float(vertical_sign))
        elif context_direction is not None and _box_axis_is_ambiguous(observation):
            # A short or near-square token (a revision letter, a scale) has no
            # reliable box axis; it reads the way the long lines around it read.
            direction = context_direction
    return SpanRef(
        block_no=OCR_BLOCK_BASE + int(index),
        line_no=0,
        span_no=0,
        text=observation.raw_text,
        x0=float(observation.bbox[0]),
        y0=float(observation.bbox[1]),
        x1=float(observation.bbox[2]),
        y1=float(observation.bbox[3]),
        font="ocr",
        size=_estimated_text_size(observation.bbox, direction),
        direction_x=direction[0],
        direction_y=direction[1],
        evidence_origin="ocr",
        confidence=float(observation.confidence),
        observation_id=observation.observation_id,
    )


def _is_redundant(
    ocr_text: str,
    native_text: str,
    profile: ExtractionProfile,
) -> bool:
    if not ocr_text or not native_text:
        return False
    if _canonical_text(ocr_text) == _canonical_text(native_text):
        return True
    # A label and its value can be one OCR line while native extraction keeps
    # them as separate spans. If the same identifier is already present in the
    # overlapping native text, the OCR line is redundant evidence, not a new
    # identifier.
    ocr_ids = {
        candidate.normalized
        for candidate in find_identifier_candidates(profile, ocr_text)
    }
    native_ids = {
        candidate.normalized
        for candidate in find_identifier_candidates(profile, native_text)
    }
    # Only a fully covered identifier set is redundant. If the OCR line also
    # carries an identifier absent from the matching native run, keep it so the
    # reference/identity parsers can review the additional evidence.
    return bool(ocr_ids) and ocr_ids <= native_ids


@dataclass(frozen=True)
class FusionLink:
    """Why one canonical run exists and which raw observations it represents."""

    run_id: int
    status: str
    text: str
    native_addresses: tuple[tuple[int, int, int], ...] = ()
    ocr_observation_ids: tuple[str, ...] = ()
    native_bboxes: tuple[tuple[float, float, float, float], ...] = ()
    ocr_bboxes: tuple[tuple[float, float, float, float], ...] = ()
    ocr_confidence: float | None = None
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "status": self.status,
            "text": self.text,
            "native_addresses": [list(a) for a in self.native_addresses],
            "ocr_observation_ids": list(self.ocr_observation_ids),
            "native_bboxes": [list(b) for b in self.native_bboxes],
            "ocr_bboxes": [list(b) for b in self.ocr_bboxes],
            "ocr_confidence": self.ocr_confidence,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class FusionResult:
    runs: tuple[TextRun, ...]
    links: tuple[FusionLink, ...]
    duplicates: tuple[dict, ...] = ()
    ambiguity_hypotheses: tuple[dict, ...] = ()
    fusion_version: str = FUSION_VERSION

    @property
    def agreements(self) -> tuple[FusionLink, ...]:
        return tuple(link for link in self.links if link.status == AGREEMENT)

    @property
    def conflicts(self) -> tuple[FusionLink, ...]:
        return tuple(link for link in self.links if link.status == CONFLICT)

    @property
    def ocr_only(self) -> tuple[FusionLink, ...]:
        return tuple(link for link in self.links if link.status == OCR_ONLY)

    @property
    def has_ocr(self) -> bool:
        return any(link.ocr_observation_ids for link in self.links)

    def summary(self) -> dict:
        origin_counts: dict[str, int] = {}
        for run in self.runs:
            origin_counts[run.evidence_origin] = origin_counts.get(run.evidence_origin, 0) + 1
        confidences = [
            run.ocr_confidence for run in self.runs if run.ocr_confidence is not None
        ]
        return {
            "fusion_version": self.fusion_version,
            "runs": len(self.runs),
            "origin_counts": dict(sorted(origin_counts.items())),
            "agreements": len(self.agreements),
            "conflicts": len(self.conflicts),
            "ocr_only": len(self.ocr_only),
            "duplicate_ocr_observations": len(self.duplicates),
            "ambiguity_hypotheses": len(self.ambiguity_hypotheses),
            "mean_ocr_confidence": (
                round(sum(confidences) / len(confidences), 4) if confidences else None
            ),
            # The complete raw evidence lives in the ocr_* tables. Keep the
            # identity evidence JSON bounded on dense pages.
            "links": [link.to_dict() for link in self.links[:200]],
            "links_truncated": len(self.links) > 200,
            "duplicates": list(self.duplicates[:100]),
            "duplicates_truncated": len(self.duplicates) > 100,
            "ambiguity": list(self.ambiguity_hypotheses[:100]),
            "ambiguity_truncated": len(self.ambiguity_hypotheses) > 100,
        }


def _observation_cells(
    bbox: tuple[float, float, float, float], cell: float, margin: float
) -> tuple[int, int, int, int]:
    x0, x1 = sorted((float(bbox[0]), float(bbox[2])))
    y0, y1 = sorted((float(bbox[1]), float(bbox[3])))
    return (
        int(math.floor((x0 - margin) / cell)),
        int(math.floor((x1 + margin) / cell)),
        int(math.floor((y0 - margin) / cell)),
        int(math.floor((y1 + margin) / cell)),
    )


class _ObservationDedupeIndex:
    """Spatial index for OCR duplicate/truncation checks.

    Duplicate text is detected by canonical text and location; truncated-fragment
    replacement additionally requires the same reading orientation. Indexing kept
    observations by bbox cell keeps the check local even when a page carries
    thousands of OCR lines.
    """

    CELL = 128.0

    def __init__(self) -> None:
        self.buckets: dict[tuple[int, int], list[int]] = {}
        self.oversized: list[int] = []

    def add(self, index: int, observation: OcrObservation) -> None:
        cx0, cx1, cy0, cy1 = _observation_cells(
            observation.bbox, self.CELL, 0.0
        )
        if (cx1 - cx0 + 1) * (cy1 - cy0 + 1) > 64:
            self.oversized.append(index)
            return
        for cx in range(cx0, cx1 + 1):
            for cy in range(cy0, cy1 + 1):
                self.buckets.setdefault((cx, cy), []).append(index)

    def candidates(self, observation: OcrObservation) -> list[int]:
        cx0, cx1, cy0, cy1 = _observation_cells(
            observation.bbox, self.CELL, self.CELL * 2.0
        )
        found: set[int] = set()
        for cx in range(cx0, cx1 + 1):
            for cy in range(cy0, cy1 + 1):
                found.update(self.buckets.get((cx, cy), ()))
        found.update(self.oversized)
        return sorted(found)


def dedupe_ocr_observations(
    observations: Iterable[OcrObservation],
    *,
    iou_threshold: float = 0.25,
) -> tuple[tuple[OcrObservation, ...], tuple[dict, ...]]:
    """Suppress the same OCR line seen twice, preserving distinct occurrences.

    Overlapping tiles and repeated region passes can produce the same visual
    text twice. Only a same-text observation at the same location is treated as
    a duplicate. The same text at a different position (for example a repeated
    note) is real evidence and is kept.

    Candidate duplicate/truncation checks are restricted to same-orientation
    observations in nearby bbox cells. This preserves precision while avoiding
    the previous unbounded all-kept scan on pages with many OCR lines.
    """

    ordered = sorted(
        observations,
        key=lambda obs: (
            obs.page_uid,
            obs.region_key,
            int(obs.line_index),
            round(obs.bbox[0], 2),
            round(obs.bbox[1], 2),
            -float(obs.confidence),
            obs.observation_id,
        ),
    )
    kept: list[OcrObservation] = []
    canonical: list[str] = []
    duplicates: list[dict] = []
    index = _ObservationDedupeIndex()

    for observation in ordered:
        candidates = index.candidates(observation)
        # Tiling can split one long line into a complete crop plus a truncated
        # fragment at a tile boundary. The complete line supersedes the fragment;
        # otherwise the shorter prefix can win an identity tie on a different
        # region even though both describe the same visual text.
        truncated_handled = False
        for existing_index in candidates:
            existing = kept[existing_index]
            if int(existing.orientation) != int(observation.orientation):
                continue
            if not _line_overlap(existing.bbox, observation.bbox):
                continue
            if not _horizontal_overlap_or_touch(existing.bbox, observation.bbox):
                continue
            pair = _truncated_pair(existing, observation)
            if pair is None:
                continue
            # Truncation is normally a cross-region/tile artifact. Inside one
            # region a prefix/suffix can be a real separate value, so require
            # the two boxes to describe the same visual token (high overlap)
            # before treating one as a fragment. This closes the case where
            # overlapping tiles are attributed to the same planned region and
            # an OCR line is stored twice, once with its leading digit lost.
            if (
                existing.region_id == observation.region_id
                and bbox_iou(existing.bbox, observation.bbox) < 0.50
            ):
                continue
            shorter, longer = pair
            if shorter is observation:
                duplicates.append(
                    {
                        "reason": "truncated OCR fragment replaced by the complete line",
                        "dropped_observation_id": observation.observation_id,
                        "dropped_region_id": observation.region_id,
                        "kept_observation_id": existing.observation_id,
                        "text": existing.raw_text,
                        "bbox": [round(float(v), 2) for v in existing.bbox],
                    }
                )
            else:
                duplicates.append(
                    {
                        "reason": "truncated OCR fragment replaced by the complete line",
                        "dropped_observation_id": existing.observation_id,
                        "dropped_region_id": existing.region_id,
                        "kept_observation_id": observation.observation_id,
                        "text": observation.raw_text,
                        "bbox": [round(float(v), 2) for v in observation.bbox],
                    }
                )
                kept[existing_index] = observation
                canonical[existing_index] = _canonical_text(observation.raw_text)
                index.add(existing_index, observation)
            truncated_handled = True
            break
        if truncated_handled:
            continue

        canonical_text = _canonical_text(observation.raw_text)
        duplicate_index: int | None = None
        for existing_index in candidates:
            if canonical[existing_index] != canonical_text:
                continue
            existing = kept[existing_index]
            if not _spatially_matches(
                existing.bbox, observation.bbox, iou_threshold=iou_threshold
            ):
                continue
            duplicate_index = existing_index
            break
        if duplicate_index is None:
            kept_index = len(kept)
            kept.append(observation)
            canonical.append(canonical_text)
            index.add(kept_index, observation)
            continue
        existing = kept[duplicate_index]
        dropped, winner = (
            (observation, existing)
            if float(existing.confidence) >= float(observation.confidence)
            else (existing, observation)
        )
        duplicates.append(
            {
                "reason": "same OCR text at the same location",
                "dropped_observation_id": dropped.observation_id,
                "dropped_region_id": dropped.region_id,
                "kept_observation_id": winner.observation_id,
                "text": winner.raw_text,
                "bbox": [round(float(v), 2) for v in winner.bbox],
            }
        )
        if winner is observation:
            kept[duplicate_index] = observation
            canonical[duplicate_index] = canonical_text
            index.add(duplicate_index, observation)
    return tuple(kept), tuple(duplicates)


class _NativeRunBuckets:
    """Orientation-aware bbox grid for native runs.

    Every native run is registered in every cell its bbox overlaps (bounded by
    ``MAX_CELLS_PER_RUN``); an OCR run queries the cells its own bbox overlaps,
    expanded by a two-cell proximity margin. This cannot miss a genuinely
    overlapping candidate at a cell boundary and removes the previous global
    same-orientation fallback, which restored O(n*m) work on dense pages.

    A malformed run that would span an unreasonable number of cells is kept in
    a small always-considered list instead of exploding the index.
    """

    MAX_CELLS_PER_RUN = 64

    def __init__(
        self,
        runs: Sequence[TextRun],
        *,
        page_width: float = 0.0,
        page_height: float = 0.0,
    ) -> None:
        longest = max(float(page_width), float(page_height), 0.0)
        self.cell = 256.0 if longest <= 0 else max(128.0, min(512.0, longest / 8.0))
        self.margin = self.cell * 2.0
        self.buckets: dict[tuple[int, int, int], list[tuple[int, TextRun]]] = {}
        self.oversized: list[tuple[int, TextRun]] = []
        for index, run in enumerate(runs):
            orientation = orientation_key(run.direction_x, run.direction_y)
            x0, x1 = sorted((float(run.x0), float(run.x1)))
            y0, y1 = sorted((float(run.y0), float(run.y1)))
            cx0, cx1 = self._range(x0, x1)
            cy0, cy1 = self._range(y0, y1)
            if (cx1 - cx0 + 1) * (cy1 - cy0 + 1) > self.MAX_CELLS_PER_RUN:
                self.oversized.append((index, run))
                continue
            for cx in range(cx0, cx1 + 1):
                for cy in range(cy0, cy1 + 1):
                    self.buckets.setdefault((orientation, cx, cy), []).append((index, run))

    def _range(self, lo: float, hi: float) -> tuple[int, int]:
        return (int(math.floor(lo / self.cell)), int(math.floor(hi / self.cell)))

    def candidates(self, run: TextRun) -> list[tuple[int, TextRun]]:
        orientation = orientation_key(run.direction_x, run.direction_y)
        x0, x1 = sorted((float(run.x0), float(run.x1)))
        y0, y1 = sorted((float(run.y0), float(run.y1)))
        cx0, cx1 = self._range(x0 - self.margin, x1 + self.margin)
        cy0, cy1 = self._range(y0 - self.margin, y1 + self.margin)
        found: dict[int, TextRun] = {}
        for cx in range(cx0, cx1 + 1):
            for cy in range(cy0, cy1 + 1):
                for index, native_run in self.buckets.get((orientation, cx, cy), ()):
                    found[index] = native_run
        for index, native_run in self.oversized:
            if orientation_key(native_run.direction_x, native_run.direction_y) == orientation:
                found[index] = native_run
        return sorted(found.items(), key=lambda item: item[0])


def _ambiguity_hypotheses(
    observations: Sequence[OcrObservation],
    *,
    collection_hints: CollectionIdentityHints | None,
    max_variants: int,
) -> tuple[dict, ...]:
    out: list[dict] = []
    for observation in observations:
        text = observation.normalized_text or observation.raw_text
        # Only an identifier-like observation can be an ambiguous identifier.
        # Generating variants for "SCALE"/"REVISION"/"NOTES" polluted the
        # ambiguity record with ordinary unrelated words.
        if not identifier_like_text(text):
            continue
        if not ambiguity_classes(text):
            continue
        variants = ambiguity_variants(text, max_variants=max_variants)
        matches = [
            variant
            for variant in variants
            if collection_hints is not None and collection_hints.supports(variant)
        ]
        out.append(
            {
                "observation_id": observation.observation_id,
                "region_id": observation.region_id,
                "raw_text": observation.raw_text,
                "normalized_text": text,
                "bbox": [round(float(v), 2) for v in observation.bbox],
                "confidence": round(float(observation.confidence), 4),
                "variants": list(variants),
                "collection_matches": matches,
                "status": "candidate",
                "reason": "confusable identifier characters",
            }
        )
    return tuple(out)


def fuse_native_and_ocr(
    native_spans: Sequence[SpanRef],
    observations: Sequence[OcrObservation],
    *,
    profile: ExtractionProfile | str | None = None,
    page_width: float = 0.0,
    page_height: float = 0.0,
    collection_hints: CollectionIdentityHints | None = None,
    native_runs: Sequence[TextRun] | None = None,
    agreement_iou: float = 0.30,
    ambiguity_max_variants: int = 32,
    vertical_sign: int | None = None,
) -> FusionResult:
    """Project native and OCR observations onto one canonical run list."""

    resolved_profile = (
        profile
        if isinstance(profile, ExtractionProfile)
        else get_profile(profile)
    )
    if native_runs is None:
        native_runs = (
            tuple(group_text_runs(native_spans, resolved_profile))
            if native_spans
            else ()
        )
    native_runs = tuple(native_runs)

    kept_observations, duplicates = dedupe_ocr_observations(observations)
    vertical_context = _vertical_context_direction(kept_observations, vertical_sign)
    ocr_spans = [
        observation_to_span(
            observation,
            index,
            vertical_sign=vertical_sign,
            context_direction=vertical_context.get(str(observation.observation_id)),
        )
        for index, observation in enumerate(kept_observations)
    ]
    ocr_runs = tuple(group_text_runs(ocr_spans, resolved_profile)) if ocr_spans else ()

    # Match each OCR run against the best overlapping native run in the same
    # reading orientation. Agreement suppresses the OCR run; disagreement keeps
    # both so the existing parsers can expose the alternative.
    agreement_links: dict[int, dict] = {}
    conflict_links: list[dict] = []
    ocr_only: list[TextRun] = []
    native_buckets = _NativeRunBuckets(
        native_runs, page_width=page_width, page_height=page_height
    )
    for ocr_run in ocr_runs:
        best_native_index: int | None = None
        best_score = -1.0
        for index, native_run in native_buckets.candidates(ocr_run):
            if orientation_key(
                ocr_run.direction_x, ocr_run.direction_y
            ) != orientation_key(native_run.direction_x, native_run.direction_y):
                continue
            if not _spatially_matches(
                ocr_run_box := (ocr_run.x0, ocr_run.y0, ocr_run.x1, ocr_run.y1),
                (native_run.x0, native_run.y0, native_run.x1, native_run.y1),
                iou_threshold=agreement_iou,
            ):
                continue
            score = bbox_iou(
                ocr_run_box,
                (native_run.x0, native_run.y0, native_run.x1, native_run.y1),
            )
            if score > best_score:
                best_score = score
                best_native_index = index
        if best_native_index is None:
            ocr_only.append(ocr_run)
            continue
        native_run = native_runs[best_native_index]
        rationale = "native and OCR agree" if _is_redundant(
            ocr_run.text, native_run.text, resolved_profile
        ) else "native and OCR conflict"
        if rationale == "native and OCR agree":
            entry = agreement_links.setdefault(
                best_native_index,
                {
                    "native_addresses": [],
                    "ocr_observation_ids": [],
                    "ocr_bboxes": [],
                    "ocr_confidences": [],
                    "ocr_texts": [],
                },
            )
            for member in ocr_run.members:
                if member.observation_id:
                    entry["ocr_observation_ids"].append(member.observation_id)
                entry["ocr_bboxes"].append(tuple(member_bbox(member)))
                entry["ocr_confidences"].append(member.confidence)
                entry["ocr_texts"].append(member.text)
            for member in native_run.members:
                entry["native_addresses"].append(member.address)
        else:
            conflict_links.append(
                {
                    "ocr_run": ocr_run,
                    "native_run": native_run,
                    "ocr_observation_ids": [
                        member.observation_id
                        for member in ocr_run.members
                        if member.observation_id
                    ],
                    "ocr_bboxes": [tuple(member_bbox(member)) for member in ocr_run.members],
                    "ocr_confidences": [member.confidence for member in ocr_run.members],
                }
            )

    combined: list[tuple[TextRun, dict]] = []
    for index, native_run in enumerate(native_runs):
        entry = agreement_links.get(index)
        if entry:
            confidences = [c for c in entry["ocr_confidences"] if c is not None]
            link = {
                "status": AGREEMENT,
                "native_addresses": tuple(dict.fromkeys(entry["native_addresses"])),
                "ocr_observation_ids": tuple(dict.fromkeys(entry["ocr_observation_ids"])),
                "native_bboxes": ((native_run.x0, native_run.y0, native_run.x1, native_run.y1),),
                "ocr_bboxes": tuple(entry["ocr_bboxes"]),
                "ocr_confidence": (
                    sum(confidences) / len(confidences) if confidences else None
                ),
                "reason": "same text in the same location; native coordinates retained",
            }
            combined.append((native_run, link))
        else:
            combined.append(
                (
                    native_run,
                    {
                        "status": NATIVE_ONLY,
                        "native_addresses": tuple(m.address for m in native_run.members),
                        "ocr_observation_ids": (),
                        "native_bboxes": (
                            (native_run.x0, native_run.y0, native_run.x1, native_run.y1),
                        ),
                        "ocr_bboxes": (),
                        "ocr_confidence": None,
                        "reason": "native observation only",
                    },
                )
            )

    for entry in conflict_links:
        ocr_run: TextRun = entry["ocr_run"]
        native_run: TextRun = entry["native_run"]
        confidences = [c for c in entry["ocr_confidences"] if c is not None]
        combined.append(
            (
                ocr_run,
                {
                    "status": CONFLICT,
                    "native_addresses": tuple(m.address for m in native_run.members),
                    "ocr_observation_ids": tuple(entry["ocr_observation_ids"]),
                    "native_bboxes": (
                        (native_run.x0, native_run.y0, native_run.x1, native_run.y1),
                    ),
                    "ocr_bboxes": tuple(entry["ocr_bboxes"]),
                    "ocr_confidence": (
                        sum(confidences) / len(confidences) if confidences else None
                    ),
                    "reason": (
                        "native and OCR disagree; both observations retained, "
                        "native text not replaced"
                    ),
                },
            )
        )

    for ocr_run in ocr_only:
        confidences = [
            member.confidence
            for member in ocr_run.members
            if member.confidence is not None
        ]
        combined.append(
            (
                ocr_run,
                {
                    "status": OCR_ONLY,
                    "native_addresses": (),
                    "ocr_observation_ids": tuple(
                        member.observation_id
                        for member in ocr_run.members
                        if member.observation_id
                    ),
                    "native_bboxes": (),
                    "ocr_bboxes": tuple(
                        (member.x0, member.y0, member.x1, member.y1)
                        for member in ocr_run.members
                    ),
                    "ocr_confidence": (
                        sum(confidences) / len(confidences) if confidences else None
                    ),
                    "reason": "no native text in this region; OCR observation exposed",
                },
            )
        )

    # Deterministic reading order independent of source/tile arrival order.
    combined.sort(
        key=lambda item: (
            orientation_key(item[0].direction_x, item[0].direction_y),
            round(item[0].y0, 2),
            round(item[0].x0, 2),
            item[0].text,
        )
    )
    fused_runs: list[TextRun] = []
    links: list[FusionLink] = []
    for index, (run, link) in enumerate(combined):
        status = link["status"]
        origin = (
            "fused"
            if status == AGREEMENT
            else ("ocr" if status in (OCR_ONLY, CONFLICT) else "native")
        )
        fused_run = replace(
            run,
            run_id=index,
            evidence_origin=origin,
            ocr_confidence=link.get("ocr_confidence"),
            provenance=tuple(
                dict.fromkeys(
                    (
                        *(f"native:{a[0]}:{a[1]}:{a[2]}" for a in link["native_addresses"]),
                        *(f"ocr:{o}" for o in link["ocr_observation_ids"]),
                    )
                )
            ),
        )
        fused_runs.append(fused_run)
        links.append(
            FusionLink(
                run_id=index,
                status=status,
                text=run.text,
                native_addresses=tuple(link["native_addresses"]),
                ocr_observation_ids=tuple(link["ocr_observation_ids"]),
                native_bboxes=tuple(link["native_bboxes"]),
                ocr_bboxes=tuple(link["ocr_bboxes"]),
                ocr_confidence=link.get("ocr_confidence"),
                reason=link["reason"],
            )
        )

    ambiguity = _ambiguity_hypotheses(
        kept_observations,
        collection_hints=collection_hints,
        max_variants=ambiguity_max_variants,
    )
    return FusionResult(
        runs=tuple(fused_runs),
        links=tuple(links),
        duplicates=duplicates,
        ambiguity_hypotheses=ambiguity,
    )


def member_bbox(span: SpanRef) -> tuple[float, float, float, float]:
    return (span.x0, span.y0, span.x1, span.y1)


def _reference_origin(reference) -> str:
    return str(getattr(reference, "evidence_origin", "native") or "native")


def _reference_bbox(reference) -> tuple[float, float, float, float]:
    return (reference.x0, reference.y0, reference.x1, reference.y1)


def dedupe_references(
    references: Sequence,
    *,
    iou_threshold: float = 0.30,
) -> tuple[list, tuple[dict, ...]]:
    """Suppress duplicate native/OCR references for the same target.

    The same normalized identifier at the same location is one reference. Native
    evidence wins over OCR; a genuinely different identifier or a reference at a
    different location is preserved.
    """

    priority = {"native": 0, "fused": 1, "ocr": 2}
    ordered = sorted(
        references,
        key=lambda ref: (
            reference_rank(ref, priority),
            -float(ref.confidence),
            ref.raw_identifier,
        ),
    )
    kept: list = []
    duplicates: list[dict] = []
    # Index kept references by (type, normalized identifier, spatial cell). The
    # previous scan compared every kept reference for every candidate, which is
    # quadratic when one identifier occurs many times on a dense sheet.
    cell = 64.0
    kept_index: dict[tuple[str, str], dict[tuple[int, int], list]] = {}

    def _cells(ref) -> list[tuple[int, int]]:
        x0, y0, x1, y1 = _reference_bbox(ref)
        cx0 = int(math.floor(float(x0) / cell))
        cx1 = int(math.floor(float(x1) / cell))
        cy0 = int(math.floor(float(y0) / cell))
        cy1 = int(math.floor(float(y1) / cell))
        if (cx1 - cx0 + 1) * (cy1 - cy0 + 1) > 64:
            return [(cx0, cy0)]
        return [
            (cx, cy)
            for cx in range(cx0 - 1, cx1 + 2)
            for cy in range(cy0 - 1, cy1 + 2)
        ]

    for reference in ordered:
        key = (str(reference.reference_type), str(reference.normalized_identifier))
        buckets = kept_index.get(key, {})
        duplicate = None
        checked: set[int] = set()
        for cell_key in _cells(reference):
            for existing in buckets.get(cell_key, ()):
                if id(existing) in checked:
                    continue
                checked.add(id(existing))
                if not _spatially_matches(
                    _reference_bbox(existing),
                    _reference_bbox(reference),
                    iou_threshold=iou_threshold,
                ):
                    continue
                duplicate = existing
                break
            if duplicate is not None:
                break
        if duplicate is None:
            kept.append(reference)
            for cell_key in _cells(reference):
                buckets.setdefault(cell_key, []).append(reference)
            kept_index[key] = buckets
            continue
        duplicates.append(
            {
                "reason": "duplicate native/OCR reference",
                "normalized_identifier": reference.normalized_identifier,
                "reference_type": reference.reference_type,
                "dropped_origin": _reference_origin(reference),
                "kept_origin": _reference_origin(duplicate),
                "dropped_bbox": [round(float(v), 2) for v in _reference_bbox(reference)],
                "kept_bbox": [round(float(v), 2) for v in _reference_bbox(duplicate)],
            }
        )
    kept.sort(
        key=lambda ref: (
            round(float(ref.y0), 2),
            round(float(ref.x0), 2),
            ref.normalized_identifier,
        )
    )
    return kept, tuple(duplicates)


def reference_rank(reference, priority: Mapping[str, int] | None = None) -> tuple:
    priority = priority or {"native": 0, "fused": 1, "ocr": 2}
    origin = _reference_origin(reference)
    return (priority.get(origin, 3), origin)


__all__ = [
    "AGREEMENT",
    "CONFLICT",
    "FUSION_VERSION",
    "FusionLink",
    "FusionResult",
    "NATIVE_ONLY",
    "OCR_BLOCK_BASE",
    "OCR_ONLY",
    "bbox_iou",
    "dedupe_ocr_observations",
    "dedupe_references",
    "fuse_native_and_ocr",
    "observation_to_span",
    "has_axis_contradiction",
]
