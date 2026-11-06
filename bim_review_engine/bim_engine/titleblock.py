"""Spatial title-block discovery shared by native and (future) OCR evidence.

Stage 2 generalises Phase 2's label-only title-block gate. It does four things:

1. Recognises a multilingual label lexicon (Icelandic/English/generic) as
   *clues*, never as a mandatory template.
2. Discovers candidate title-block regions from page structure, with the
   right-hand side as a prior rather than a hard requirement.
3. Returns multiple ranked hypotheses when the page supports more than one
   plausible region.
4. Exposes direction-aware geometry helpers so rotated text is grouped in its
   own reading frame.

The module deliberately contains no persistence and no model/provider calls. It
operates on :class:`~bim_engine.textgroups.TextRun` objects, which means Stage 3
OCR evidence can be projected onto the same runs and interpreted by the exact
same code path.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Sequence

from .profiles import (
    ExtractionProfile,
    find_identifier_candidates,
    norm_label,
)
from .textgroups import (
    TextRun,
    oriented_bounds,
    orientation_key,
    reading_direction,
    row_direction,
)

# Regions are described in page fractions so the same logic works on A0..A4 and
# non-ISO sizes. They are search priors, not constraints.
_SPATIAL_SEEDS: tuple[tuple[str, tuple[float, float, float, float]], ...] = (
    ("right_margin", (0.70, 0.30, 1.0, 0.88)),
    ("right_lower", (0.58, 0.52, 1.0, 1.0)),
    ("bottom_band", (0.0, 0.76, 1.0, 1.0)),
    ("bottom_right", (0.52, 0.62, 1.0, 1.0)),
)

_TITLEBLOCK_MIN_RUNS = 3
_TITLEBLOCK_MIN_SCORE = 0.55


@dataclass(frozen=True)
class RegionHypothesis:
    """A candidate title-block region with its discovery evidence."""

    region: tuple[float, float, float, float]
    kind: str  # ``labeled`` | ``spatial`` | ``fallback``
    score: float
    label_keys: tuple[str, ...] = ()
    identifier_candidates: tuple[str, ...] = ()
    reason: str = ""
    run_addresses: tuple[tuple[int, int, int], ...] = ()

    def to_dict(self) -> dict:
        return {
            "region": [round(v, 2) for v in self.region],
            "kind": self.kind,
            "score": round(self.score, 3),
            "label_keys": list(self.label_keys),
            "identifier_candidates": list(self.identifier_candidates),
            "reason": self.reason,
            "run_addresses": [list(a) for a in self.run_addresses],
        }


def region_contains(
    region: tuple[float, float, float, float], x: float, y: float
) -> bool:
    return region[0] <= x <= region[2] and region[1] <= y <= region[3]


def _union(
    boxes: Iterable[tuple[float, float, float, float]],
    page_width: float,
    page_height: float,
    margin: float = 12.0,
) -> tuple[float, float, float, float]:
    boxes = list(boxes)
    if not boxes:
        return (0.0, 0.0, page_width, page_height)
    return (
        max(0.0, min(b[0] for b in boxes) - margin),
        max(0.0, min(b[1] for b in boxes) - margin),
        min(page_width, max(b[2] for b in boxes) + margin),
        min(page_height, max(b[3] for b in boxes) + margin),
    )


def _ocr_label_pattern(text: str) -> str | None:
    """Build a bounded wildcard pattern for an OCR-damaged label.

    Local OCR commonly loses one accented character (``N�MER TEIKNINGAR``) or
    replaces it with ``?``. The replacement character is not evidence about
    *which* letter was lost, so it is treated as a one-character wildcard for
    label lookup only. At least four label characters and at most three
    wildcards are required; values are never matched this way.
    """

    if "\ufffd" not in text and "?" not in text:
        return None
    chars: list[str] = []
    wildcards = 0
    for character in text.strip():
        if character in ("\ufffd", "?"):
            wildcards += 1
            chars.append(".")
        elif character.isalnum():
            chars.append(re.escape(character.upper()))
    if len(chars) < 4 or wildcards == 0 or wildcards > 3:
        return None
    return "".join(chars)


def label_key(text: str, lookup: dict[str, str]) -> str | None:
    """Return the canonical field key when *all* of ``text`` is a known label.

    Exact normalized lookup is tried first. A damaged OCR label containing
    ``U+FFFD``/``?`` falls back to a length-preserving wildcard match against the
    existing label lexicon; this cannot turn arbitrary text into a label because
    every other character and the total length must agree.
    """

    if not text or len(text) > 80:
        return None
    exact = lookup.get(norm_label(text))
    if exact is not None:
        return exact
    pattern = _ocr_label_pattern(text)
    if pattern is None:
        return None
    try:
        regex = re.compile(f"^{pattern}$")
    except re.error:
        return None
    for key, value in lookup.items():
        if len(key) == len(pattern) and regex.match(key):
            return value
    return None


def label_runs(
    runs: Sequence[TextRun], lookup: dict[str, str]
) -> list[tuple[TextRun, str]]:
    out: list[tuple[TextRun, str]] = []
    for run in runs:
        key = label_key(run.text.strip(), lookup)
        if key:
            out.append((run, key))
    return out


def _row_column_count(runs: Sequence[TextRun]) -> tuple[int, int]:
    if not runs:
        return (0, 0)
    orientations: dict[int, int] = {}
    for run in runs:
        key = orientation_key(run.direction_x, run.direction_y)
        orientations[key] = orientations.get(key, 0) + 1
    orientation = max(orientations, key=lambda k: (orientations[k], -k))
    rows: list[float] = []
    cols: list[float] = []
    for run in runs:
        if orientation_key(run.direction_x, run.direction_y) != orientation:
            continue
        u0, u1, d0, d1 = oriented_bounds(
            (run.x0, run.y0, run.x1, run.y1), orientation
        )
        uc = (u0 + u1) / 2.0
        dc = (d0 + d1) / 2.0
        if not any(abs(dc - value) <= 4.0 for value in rows):
            rows.append(dc)
        if not any(abs(uc - value) <= 4.0 for value in cols):
            cols.append(uc)
    return (len(rows), len(cols))


def _runs_with_identifiers(
    runs: Sequence[TextRun], profile: ExtractionProfile
) -> list[TextRun]:
    out: list[TextRun] = []
    for run in runs:
        if find_identifier_candidates(profile, run.text):
            out.append(run)
    return out


def _spatial_hypotheses(
    runs: Sequence[TextRun],
    page_width: float,
    page_height: float,
    profile: ExtractionProfile,
) -> list[RegionHypothesis]:
    hypotheses: list[RegionHypothesis] = []
    candidate_runs = _runs_with_identifiers(runs, profile)
    for seed_name, (fx0, fy0, fx1, fy1) in _SPATIAL_SEEDS:
        seed = (
            page_width * fx0,
            page_height * fy0,
            page_width * fx1,
            page_height * fy1,
        )
        subset = [
            run
            for run in runs
            if region_contains(seed, run.cx, run.cy)
        ]
        if len(subset) < _TITLEBLOCK_MIN_RUNS:
            continue
        cell_w = max(page_width * 0.10, 24.0)
        cell_h = max(page_height * 0.08, 24.0)
        cells: dict[tuple[int, int], list[TextRun]] = {}
        for run in subset:
            key = (
                int((run.cx - seed[0]) // cell_w),
                int((run.cy - seed[1]) // cell_h),
            )
            cells.setdefault(key, []).append(run)
        best_members: list[TextRun] = []
        best_score = -1.0
        for (cx, cy) in sorted(cells):
            window = (
                seed[0] + (cx - 1) * cell_w,
                seed[1] + (cy - 1) * cell_h,
                seed[0] + (cx + 2) * cell_w,
                seed[1] + (cy + 2) * cell_h,
            )
            members = [
                run for run in subset if region_contains(window, run.cx, run.cy)
            ]
            if len(members) < _TITLEBLOCK_MIN_RUNS:
                continue
            rows, cols = _row_column_count(members)
            identifiers = _runs_with_identifiers(members, profile)
            score = 0.0
            score += min(len(members), 20) * 0.02
            score += min(rows, 8) * 0.035
            score += min(cols, 6) * 0.03
            score += min(len(identifiers), 3) * 0.18
            if rows >= 2 and cols >= 2:
                score += 0.10
            # Right/bottom prior: proximity to the page edge, not a requirement.
            bx0 = min(run.x0 for run in members)
            by0 = min(run.y0 for run in members)
            bx1 = max(run.x1 for run in members)
            by1 = max(run.y1 for run in members)
            score += 0.12 * (bx1 / max(page_width, 1.0))
            score += 0.08 * (by1 / max(page_height, 1.0))
            if identifier_runs_at_edge(identifiers, page_width, page_height):
                score += 0.08
            if score > best_score:
                best_score = score
                best_members = members
        if not best_members or best_score <= 0.0:
            continue
        region = _union(
            [(run.x0, run.y0, run.x1, run.y1) for run in best_members],
            page_width,
            page_height,
            margin=10.0,
        )
        ids = tuple(
            sorted(
                {
                    candidate.value
                    for run in _runs_with_identifiers(best_members, profile)
                    for candidate in find_identifier_candidates(profile, run.text)
                }
            )
        )
        rows, cols = _row_column_count(best_members)
        hypotheses.append(
            RegionHypothesis(
                region=region,
                kind="spatial",
                score=round(min(best_score, 0.95), 3),
                identifier_candidates=ids,
                reason=(
                    f"{seed_name}: {len(best_members)} runs, {rows} rows, "
                    f"{cols} columns"
                ),
                run_addresses=tuple(run.members[0].address for run in best_members if run.members),
            )
        )
    return hypotheses


def identifier_runs_at_edge(
    runs: Sequence[TextRun], page_width: float, page_height: float
) -> bool:
    """True when an identifier observation is in the right/bottom page third."""
    for run in runs:
        if run.x0 >= page_width * 0.62 or run.y0 >= page_height * 0.70:
            return True
    return False


def _dedupe(
    hypotheses: Sequence[RegionHypothesis],
) -> list[RegionHypothesis]:
    out: list[RegionHypothesis] = []
    kind_rank = {"labeled": 0, "spatial": 1, "fallback": 2}
    # Label evidence outranks a producer prior even when the prior has a higher
    # numeric score: the labelled region is the authoritative title block.
    for hypothesis in sorted(
        hypotheses, key=lambda h: (kind_rank.get(h.kind, 3), -h.score, h.kind)
    ):
        duplicate = False
        for existing in out:
            a = hypothesis.region
            b = existing.region
            ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
            iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
            inter = ix * iy
            area_a = max((a[2] - a[0]) * (a[3] - a[1]), 1.0)
            area_b = max((b[2] - b[0]) * (b[3] - b[1]), 1.0)
            if inter / min(area_a, area_b) >= 0.85:
                duplicate = True
                break
        if not duplicate:
            out.append(hypothesis)
    return out


def _cluster_label_boxes(
    boxes: Sequence[tuple[float, float, float, float]],
    page_width: float,
    page_height: float,
) -> list[tuple[float, float, float, float]]:
    """Return the densest spatial cluster of label boxes.

    A label word can also occur in the drawing body (for example a ``SKÝRINGAR``
    notes heading). Unioning every observation balloons the title-block region
    across the sheet and admits body identifiers as competing sheet numbers.
    Only structured (profile-declared) layouts use this filter; the historical
    union-all behaviour is unchanged for general-purpose pages.
    """
    if not boxes:
        return []
    span = 360.0
    parent = list(range(len(boxes)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, a in enumerate(boxes):
        for j in range(i + 1, len(boxes)):
            b = boxes[j]
            if (
                abs((a[0] + a[2]) / 2.0 - (b[0] + b[2]) / 2.0) <= span
                and abs((a[1] + a[3]) / 2.0 - (b[1] + b[3]) / 2.0) <= span
            ):
                parent[find(j)] = find(i)
    groups: dict[int, list[int]] = {}
    for i in range(len(boxes)):
        groups.setdefault(find(i), []).append(i)
    if len(groups) == 1:
        return list(boxes)

    def priority(indices: list[int]) -> tuple:
        members = [boxes[i] for i in indices]
        right = max(b[2] for b in members) / max(page_width, 1.0)
        bottom = max(b[3] for b in members) / max(page_height, 1.0)
        return (len(indices), right + bottom)

    best = max(groups.values(), key=priority)
    return [boxes[i] for i in best]


def discover_titleblock_hypotheses(
    runs: Sequence[TextRun],
    page_width: float,
    page_height: float,
    profile: ExtractionProfile,
    lookup: dict[str, str],
) -> list[RegionHypothesis]:
    """Return ranked title-block region hypotheses.

    A labeled region is emitted when label evidence exists. Spatial hypotheses
    are always considered so an unlabeled structured block remains eligible and
    so ambiguity is visible rather than hidden. A conservative right/bottom
    fallback is the last entry.
    """
    hypotheses: list[RegionHypothesis] = []
    labels = label_runs(runs, lookup)
    if labels:
        boxes = [(run.x0, run.y0, run.x1, run.y1) for run, _key in labels]
        if profile.titleblock_layout:
            boxes = _cluster_label_boxes(boxes, page_width, page_height)
        x0 = max(0.0, min(b[0] for b in boxes) - 16.0)
        y0 = max(0.0, min(b[1] for b in boxes) - 16.0)
        max_x1 = max(b[2] for b in boxes)
        max_y1 = max(b[3] for b in boxes)
        right_prior = max_x1 >= page_width * 0.55
        bottom_prior = max_y1 >= page_height * 0.55
        x1 = page_width if right_prior else min(page_width, max_x1 + profile.label_value_dx)
        y1 = page_height if bottom_prior else min(page_height, max_y1 + profile.label_value_dy)
        keys = tuple(sorted({key for _run, key in labels}))
        region = (x0, y0, x1, y1)
        score = 0.62 + min(len(labels), 6) * 0.04
        hypotheses.append(
            RegionHypothesis(
                region=region,
                kind="labeled",
                score=round(min(score, 0.99), 3),
                label_keys=keys,
                identifier_candidates=tuple(
                    sorted(
                        {
                            candidate.value
                            for run, _key in labels
                            for candidate in find_identifier_candidates(profile, run.text)
                        }
                    )
                ),
                reason=f"{len(labels)} recognised label run(s)",
                run_addresses=tuple(run.members[0].address for run, _k in labels if run.members),
            )
        )
    hypotheses.extend(_spatial_hypotheses(runs, page_width, page_height, profile))
    if profile.titleblock_layout:
        # Producer-specific structured layouts (Verkis) place the title block
        # in the bottom-right corner even when OCR merges adjacent labels and
        # no label run is recognised. The strip is narrow enough to exclude
        # body references above the block, and a labelled region still wins.
        strip = (
            page_width * 0.72,
            page_height * 0.84,
            page_width,
            page_height,
        )
        in_strip = [
            run
            for run in runs
            if run.x1 >= strip[0]
            and run.y1 >= strip[1]
            and run.x0 <= strip[2]
            and run.y0 <= strip[3]
        ]
        if in_strip:
            hypotheses.append(
                RegionHypothesis(
                    region=strip,
                    kind="spatial",
                    score=0.97,
                    reason="structured producer bottom title-block prior",
                    run_addresses=tuple(run.members[0].address for run in in_strip if run.members),
                )
            )
    hypotheses.append(
        RegionHypothesis(
            region=(
                page_width * profile.titleblock_fallback_x_frac,
                page_height * profile.titleblock_fallback_y_frac,
                page_width,
                page_height,
            ),
            kind="fallback",
            score=0.30,
            reason="right/bottom fallback prior",
        )
    )
    return _dedupe(hypotheses)


def select_region(
    hypotheses: Sequence[RegionHypothesis],
    page_width: float,
    page_height: float,
    profile: ExtractionProfile,
) -> RegionHypothesis:
    """Select the region used for field extraction, preserving the others."""
    labeled = [h for h in hypotheses if h.kind == "labeled"]
    if labeled:
        return max(labeled, key=lambda h: h.score)
    spatial = [
        h
        for h in hypotheses
        if h.kind == "spatial" and h.score >= _TITLEBLOCK_MIN_SCORE
    ]
    if spatial:
        return max(spatial, key=lambda h: h.score)
    fallback = [h for h in hypotheses if h.kind == "fallback"]
    if fallback:
        return fallback[0]
    return RegionHypothesis(
        region=(
            page_width * profile.titleblock_fallback_x_frac,
            page_height * profile.titleblock_fallback_y_frac,
            page_width,
            page_height,
        ),
        kind="fallback",
        score=0.30,
        reason="default fallback",
    )


__all__ = [
    "RegionHypothesis",
    "discover_titleblock_hypotheses",
    "identifier_runs_at_edge",
    "label_key",
    "label_runs",
    "oriented_bounds",
    "orientation_key",
    "reading_direction",
    "region_contains",
    "row_direction",
    "run_bounds",
    "select_region",
]
