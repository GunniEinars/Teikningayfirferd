"""EV-13B — DEV-only attribution of empty title-block OCR prior regions.

Read-only diagnosis. The tool rebuilds the same eleven synthetic fixtures as
EV-13A, runs the ordinary indexing pipeline on disposable ``%TEMP%`` data, and
measures, per case:

* the printed title-block rectangle from the fixture builder's own geometry,
* each fixed title-block prior rectangle and how much of the block it covers,
* the persisted region status, inspection metrics and crop size,
* the body tile that read the same rows, for comparison,
* a closed-list cause class for a prior that produced no text.

It can also prepare a disposable copy of ``bim_engine`` with the prior's left
edge retargeted (0.52, the pre-GENERALIZATION-3F value, or 0.0, full width) and
run the same fixtures against that copy. The repository file is never edited:
the counterfactual child process is given ``BIM_ENGINE_ROOT`` pointing at the
copy and the repository root stays second on ``sys.path``.

Outputs contain counts, booleans, fractions and closed-list classes only. No
recognised text, identifier, title, project or file name is printed or
persisted. Imported by no ``bim_engine`` module.

Usage (from ``bim_review_engine``)::

    ..\\.venv-ocr\\Scripts\\python.exe tools\\ocr_prior_attribution.py ^
        --mode baseline --output-dir "%TEMP%\\kilo\\EV-13B\\run1"

    python tools\\ocr_prior_attribution.py --mode prepare --prior-left 0.52 ^
        --tag cf052 --copy-root "%TEMP%\\kilo\\EV-13B"

    set BIM_ENGINE_ROOT=%TEMP%\\kilo\\EV-13B\\cf052
    ..\\.venv-ocr\\Scripts\\python.exe tools\\ocr_prior_attribution.py ^
        --mode counterfactual --prior-left 0.52 ^
        --output-dir "%TEMP%\\kilo\\EV-13B\\cf052-run"
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

TOOL_VERSION = "1.0.0"
REPO_ROOT = Path(__file__).resolve().parents[2]
ENGINE_ROOT = REPO_ROOT / "bim_review_engine"

# The frozen production prior (GENERALIZATION-3F, d4ef32b) and the pre-3F value.
PRIOR_LEFT_CURRENT = 0.65
PRIOR_LEFT_PRE_3F = 0.52
PRIOR_TOP_FRACTION = 0.48
PRIOR_TOP_HEIGHT_FRACTION = 0.52

# Closed-list cause vocabulary from the phase file.
CAUSE_CLASSES: tuple[str, ...] = (
    "block_outside_prior",
    "block_clipped_partially",
    "crop_inspected_as_no_text",
    "ocr_returned_nothing_on_inspected_text",
    "rotation_attempts_exhausted",
    "other",
)

# Layout thresholds (fraction of the block's area covered by the best prior).
OUTSIDE_MAX_AREA_FRACTION = 0.01
MOSTLY_INSIDE_MIN_AREA_FRACTION = 0.90

BLANK_INK_FRACTION = 0.0002
BLANK_EDGE_FRACTION = 0.0005
BLANK_MAX_STD = 12.0

# Only these fields may reach the committed snapshot. Fractions and classes,
# never text, identifiers, titles or file names.
BASELINE_PUBLIC_FIELDS: tuple[str, ...] = (
    "case_id",
    "test_ids",
    "builder",
    "page_class",
    "page_frame",
    "block_fraction",
    "prior_fractions",
    "prior_layout",
    "prior_count",
    "prior_left_fractions",
    "region_status_counts",
    "prior_inspection_classes",
    "prior_crop_pixels",
    "prior_rotations_tried",
    "prior_inference_attempts",
    "titleblock_regions",
    "titleblock_regions_total",
    "cause_class",
    "cause_detail",
    "body_reader_status",
    "body_reader_inspection_class",
    "body_reader_area_fraction",
    "body_reader_crop_pixels",
    "body_reader_inspection_metrics",
    "overlap_area_fraction_max",
    "overlap_width_fraction_max",
    "zero_text_priors",
    "identity_present",
    "identity_matches_printed",
    "identity_authority",
    "qualification_status",
    "identity_runs",
    "title_block_observations",
    "body_observations",
    "regions_total",
    "plan_mode",
    "inferences",
    "rotations_attempted",
    "deskew_attempts",
    "renders",
    "cache_hits",
    "errors_count",
    "tool_version",
    "prior_left_expected",
)

COUNTERFACTUAL_PUBLIC_FIELDS: tuple[str, ...] = (
    "case_id",
    "test_ids",
    "builder",
    "prior_left",
    "prior_left_fractions",
    "prior_layout",
    "prior_count",
    "prior_dpi_min",
    "prior_dpi_max",
    "prior_inspection_classes",
    "prior_rotations_tried",
    "prior_inference_attempts",
    "region_status_counts",
    "overlap_area_fraction_max",
    "identity_present",
    "identity_matches_printed",
    "identity_authority",
    "qualification_status",
    "regions_total",
    "prior_count",
    "plan_mode",
    "inferences",
    "rotations_attempted",
    "deskew_attempts",
    "renders",
    "errors_count",
    "tool_version",
)


# ---------------------------------------------------------------------------
# Import path handling
# ---------------------------------------------------------------------------


def _engine_root() -> Path:
    override = os.environ.get("BIM_ENGINE_ROOT")
    return Path(override) if override else ENGINE_ROOT


def install_paths() -> Path:
    """Put the engine root (override copy first) and the repo root on sys.path.

    In a counterfactual child ``BIM_ENGINE_ROOT`` names the disposable package
    copy, so ``import bim_engine`` resolves there. The repository engine root is
    appended (never prepended) so the synthetic ``tests`` fixtures still resolve
    and the copy always wins.
    """

    root = _engine_root()
    if str(ENGINE_ROOT) not in sys.path:
        sys.path.append(str(ENGINE_ROOT))
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return root


install_paths()


def cases() -> tuple[Mapping[str, Any], ...]:
    """The eleven EV-13A case records, by import from the frozen probe."""

    import ocr_identity_probe  # noqa: PLC0415 - after path setup

    return tuple(ocr_identity_probe.CASES)


# ---------------------------------------------------------------------------
# Pure geometry helpers
# ---------------------------------------------------------------------------


def overlap_fractions(
    block: Sequence[float],
    region: Sequence[float],
) -> tuple[float, float]:
    """Return ``(width_fraction, area_fraction)`` of *block* inside *region*."""

    bx0, by0, bx1, by1 = (float(v) for v in block)
    rx0, ry0, rx1, ry1 = (float(v) for v in region)
    block_w = max(0.0, bx1 - bx0)
    block_h = max(0.0, by1 - by0)
    if block_w <= 0.0 or block_h <= 0.0:
        return 0.0, 0.0
    inter_w = max(0.0, min(bx1, rx1) - max(bx0, rx0))
    inter_h = max(0.0, min(by1, ry1) - max(by0, ry0))
    return (
        round(inter_w / block_w, 4),
        round((inter_w * inter_h) / (block_w * block_h), 4),
    )


def layout_for(area_fraction: float) -> str:
    if area_fraction <= OUTSIDE_MAX_AREA_FRACTION:
        return "outside"
    if area_fraction < MOSTLY_INSIDE_MIN_AREA_FRACTION:
        return "partly_inside"
    return "mostly_inside"


def classify_zero_cause(
    *,
    prior_rows: Sequence[Mapping[str, Any]],
    best_area_fraction: float,
    any_text_produced: bool,
    rotations_attempted: int,
    planned_rotations: int,
) -> dict[str, str]:
    """Map the measured prior geometry and status to one closed-list class.

    ``prior_rows`` are the measured prior records: ``status`` (persisted region
    status), ``inspection_class`` (blank/...), ``area_fraction``.
    """

    layout = layout_for(best_area_fraction)
    overlapping = [row for row in prior_rows if float(row.get("area_fraction") or 0.0) > 0.0]
    if not prior_rows:
        return {"cause_class": "other", "cause_detail": "no_prior_region"}
    if layout == "outside":
        return {"cause_class": "block_outside_prior", "cause_detail": layout}
    if layout == "partly_inside":
        blank = bool(overlapping) and all(
            str(row.get("inspection_class") or "") == "blank" for row in overlapping
        )
        return {
            "cause_class": "block_clipped_partially",
            "cause_detail": (
                "clipped_and_inspection_blank"
                if blank
                else ("clipped_and_text_fragmentary" if any_text_produced else "clipped")
            ),
        }
    if any_text_produced:
        return {"cause_class": "other", "cause_detail": "prior_produced_text"}
    inspected_blank = bool(overlapping) and all(
        str(row.get("status") or "") in ("inspected_no_text",)
        or str(row.get("inspection_class") or "") == "blank"
        for row in overlapping
    )
    if inspected_blank:
        return {
            "cause_class": "crop_inspected_as_no_text",
            "cause_detail": "precheck_blank",
        }
    if rotations_attempted >= planned_rotations > 0:
        return {
            "cause_class": "rotation_attempts_exhausted",
            "cause_detail": f"attempted_{rotations_attempted}_of_{planned_rotations}",
        }
    return {
        "cause_class": "ocr_returned_nothing_on_inspected_text",
        "cause_detail": f"attempted_{rotations_attempted}_of_{planned_rotations}",
    }


# ---------------------------------------------------------------------------
# Printed-title-block rectangle from the fixture builder's geometry
# ---------------------------------------------------------------------------


def _modules():
    from PIL import Image, ImageDraw  # noqa: PLC0415

    import tests._stage3_real_fixtures as fixtures  # noqa: PLC0415

    return Image, ImageDraw, fixtures


def _union(boxes: Sequence[Sequence[float]]) -> tuple[float, float, float, float]:
    return (
        min(float(box[0]) for box in boxes),
        min(float(box[1]) for box in boxes),
        max(float(box[2]) for box in boxes),
        max(float(box[3]) for box in boxes),
    )


def _raster_text_block_rect(case: Mapping[str, Any]) -> tuple[float, float, float, float]:
    Image, ImageDraw, fixtures = _modules()
    args = dict(case["builder_args"])
    page_w = float(args.get("page_w_pt", 842.0))
    page_h = float(args.get("page_h_pt", 1191.0))
    dpi = int(args.get("dpi", 200))
    width = int(round(page_w / 72.0 * dpi))
    height = int(round(page_h / 72.0 * dpi))
    x = int(width * 0.62)
    y = int(height * 0.70)
    number = "A-1O1" if args.get("ambiguous") else str(args.get("number", "A-101"))
    rows = (
        (str(args.get("label_number", "DRAWING NO.")), 14.0, int(y)),
        (number, 22.0, int(y) + 45),
        (str(args.get("label_revision", "REVISION")), 14.0, int(y) + 110),
        (str(args.get("revision", "C")), 22.0, int(y) + 155),
        (str(args.get("label_scale", "SCALE")), 14.0, int(y) + 220),
        (str(args.get("scale", "1:50")), 22.0, int(y) + 265),
    )
    draw = ImageDraw.Draw(Image.new("RGB", (16, 16), "white"))
    boxes = []
    for text, size_pt, top in rows:
        font = fixtures._font(size_pt, dpi)
        boxes.append(draw.textbbox((x, top), text, font=font))
    box = _union(boxes)
    scale = 72.0 / dpi
    return tuple(round(float(v) * scale, 3) for v in box)  # type: ignore[return-value]


_ROTATION_ROWS = (
    ("DRAWING NO.", 26, 0),
    ("NUMBER", 42, 44),
    ("REVISION", 26, 110),
    ("C", 42, 150),
    ("SCALE", 26, 216),
    ("1:50", 42, 256),
)


def _rotation_block_rect(
    *,
    width: int,
    height: int,
    origin: tuple[int, int],
    degrees: float,
    number: str,
    dest: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    from PIL import Image, ImageDraw  # noqa: PLC0415

    import tests._stage3_real_fixtures as fixtures  # noqa: PLC0415

    draw = ImageDraw.Draw(Image.new("RGB", (16, 16), "white"))
    corners: list[tuple[float, float]] = []
    for template, size, offset in _ROTATION_ROWS:
        text = number if template == "NUMBER" else template
        font = fixtures._rotation_font(size)
        x0, y0, x1, y1 = draw.textbbox(
            (origin[0], origin[1] + offset), text, font=font
        )
        for px, py in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            rx, ry = fixtures._forward_rotate_point(
                float(px), float(py), float(degrees), width, height
            )
            corners.append((rx, ry))
    out_w, out_h = fixtures._rotated_size(width, height, float(degrees))
    dx0, dy0, dx1, dy1 = dest
    mapped = [
        (dx0 + rx / out_w * (dx1 - dx0), dy0 + ry / out_h * (dy1 - dy0))
        for rx, ry in corners
    ]
    return (
        round(min(p[0] for p in mapped), 3),
        round(min(p[1] for p in mapped), 3),
        round(max(p[0] for p in mapped), 3),
        round(max(p[1] for p in mapped), 3),
    )


def block_rect(case: Mapping[str, Any]) -> tuple[float, float, float, float]:
    builder = case["builder"]
    args = dict(case["builder_args"])
    if builder == "raster_text":
        return _raster_text_block_rect(case)
    if builder in ("rotated", "skewed"):
        degrees = float(args.get("rotation", args.get("degrees", 90.0)))
        return _rotation_block_rect(
            width=1200,
            height=1600,
            origin=(96, 800),
            degrees=degrees,
            number=str(args.get("number", "A-101")),
            dest=(0.0, 0.0, float(case["page_w"]), float(case["page_h"])),
        )
    if builder == "mixed_rotated":
        degrees = float(args.get("rotation", 90.0))
        return _rotation_block_rect(
            width=700,
            height=500,
            origin=(40, 60),
            degrees=degrees,
            number=str(args.get("number", "A-101")),
            dest=(
                float(case["page_w"]) * 0.48,
                float(case["page_h"]) * 0.62,
                float(case["page_w"]) * 0.98,
                float(case["page_h"]) * 0.98,
            ),
        )
    if builder == "deskew":
        degrees = float(args.get("degrees", 5.0))
        return _deskew_block_rect(degrees, str(args.get("number", "A-101")))
    if builder == "verkis":
        return _verkis_block_rect()
    raise ValueError(f"unknown fixture builder: {builder}")


def _deskew_block_rect(
    degrees: float, number: str
) -> tuple[float, float, float, float]:
    from PIL import Image, ImageDraw, ImageFont  # noqa: PLC0415

    import tests._stage3_real_fixtures as fixtures  # noqa: PLC0415

    image_w, image_h = 1200, 900
    origin = (100, 400)
    rows = (
        ("DRAWING NO.", 12, 0),
        (number, 44, 30),
        ("REVISION", 12, 110),
        ("C", 12, 140),
        ("SCALE", 12, 200),
        ("1:50", 12, 230),
    )
    draw = ImageDraw.Draw(Image.new("RGB", (16, 16), "white"))
    corners: list[tuple[float, float]] = []
    for text, size, offset in rows:
        font = ImageFont.truetype(str(fixtures.ARIAL), int(size))
        x0, y0, x1, y1 = draw.textbbox(
            (origin[0], origin[1] + offset), text, font=font
        )
        for px, py in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            corners.append(
                fixtures._forward_rotate_point(
                    float(px), float(py), float(degrees), image_w, image_h
                )
            )
    out_w, out_h = fixtures._rotated_size(image_w, image_h, float(degrees))
    page_w = 842.0
    page_h = 1191.0
    mapped = [
        (rx / out_w * page_w, ry / out_h * page_h) for rx, ry in corners
    ]
    return (
        round(min(p[0] for p in mapped), 3),
        round(min(p[1] for p in mapped), 3),
        round(max(p[0] for p in mapped), 3),
        round(max(p[1] for p in mapped), 3),
    )


def _verkis_block_rect() -> tuple[float, float, float, float]:
    import ocr_identity_probe  # noqa: PLC0415

    spans = ocr_identity_probe._verkis_spans()
    return _union([(s.x0, s.y0, s.x1, s.y1) for s in spans])


# ---------------------------------------------------------------------------
# Measurement
# ---------------------------------------------------------------------------


def _frame(page_row: Mapping[str, Any]) -> tuple[float, float]:
    from bim_engine.extraction import page_frame_size  # noqa: PLC0415

    return page_frame_size(dict(page_row))


def _fraction_rect(
    rect: Sequence[float], frame: tuple[float, float]
) -> list[float]:
    width, height = frame
    if width <= 0.0 or height <= 0.0:
        return [0.0, 0.0, 0.0, 0.0]
    return [
        round(float(rect[0]) / width, 4),
        round(float(rect[1]) / height, 4),
        round(float(rect[2]) / width, 4),
        round(float(rect[3]) / height, 4),
    ]


def _crop_pixels(bbox: Sequence[float], dpi: float) -> tuple[int, int]:
    return (
        int(round(max(0.0, float(bbox[2]) - float(bbox[0])) / 72.0 * float(dpi))),
        int(round(max(0.0, float(bbox[3]) - float(bbox[1])) / 72.0 * float(dpi))),
    )


def _inspection(row: Mapping[str, Any]) -> dict[str, Any]:
    try:
        data = json.loads(str(row.get("inspection_json") or "{}"))
    except (TypeError, ValueError):
        data = {}
    return {
        "classification": str(data.get("classification") or ""),
        "ink_fraction": data.get("ink_fraction"),
        "edge_fraction": data.get("edge_fraction"),
        "std": data.get("std"),
    }


def _region_records(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for raw in rows:
        row = dict(raw)
        key = str(row["region_key"]).split("#", 1)[0]
        try:
            bbox = json.loads(str(row["bbox_json"] or "[]"))
        except (TypeError, ValueError):
            bbox = []
        inspection = _inspection(row)
        records.append(
            {
                "region_key_class": (
                    "prior"
                    if key.startswith("titleblock-prior")
                    else ("tile" if key.startswith("tile-") else key.split("-")[0])
                ),
                "region_key": key,
                "suffix": (
                    "top"
                    if key.endswith("-top")
                    else ("bottom" if key.startswith("titleblock-prior") else "")
                ),
                "role": str(row["role"]),
                "bbox": tuple(float(v) for v in bbox) if len(bbox) == 4 else (),
                "status": str(row["status"]),
                "attempts": int(row["attempts"] or 0),
                "region_id": str(row["region_id"]),
                "error_class": _error_class(row.get("error")),
                "inspection_status": str(row.get("inspection_status") or ""),
                "inspection_class": inspection["classification"],
                "inspection_metrics": inspection,
                "dpi": float(row["dpi"] or 0.0),
                "crop_pixels": _crop_pixels(bbox, float(row["dpi"] or 0.0))
                if len(bbox) == 4
                else (0, 0),
                "rotation": int(row["rotation"] or 0),
            }
        )
    return records


def _error_class(error: Any) -> str:
    text = str(error or "").strip()
    if not text:
        return ""
    if "no text" in text.lower():
        return "no_text"
    return text.split(":", 1)[0][:48]


def _identity_row(db: Any, run_id: str) -> Mapping[str, Any] | None:
    return db.conn.execute(
        "SELECT full_identifier, titleblock_identifier, evidence_json "
        "FROM drawing_identities WHERE run_id = ?",
        (run_id,),
    ).fetchone()


def _page_row(db: Any, page_uid: str) -> Mapping[str, Any] | None:
    return db.conn.execute(
        "SELECT width_pt, height_pt, rotation, crop_x0, crop_y0, crop_x1, crop_y1 "
        "FROM pages WHERE page_uid = ?",
        (page_uid,),
    ).fetchone()


def _analyse_case(
    case: Mapping[str, Any],
    *,
    page_frame: tuple[float, float],
    block: Sequence[float],
    region_rows: Sequence[Mapping[str, Any]],
    identity: Mapping[str, Any] | None,
    evidence: Mapping[str, Any],
    outcome: Any,
    plan_mode: str,
    errors_count: int,
    printed_identifier: str,
    prior_left_expected: float,
    rotation_calls: Mapping[str, Sequence[int]] | None = None,
) -> dict[str, Any]:
    records = _region_records(region_rows)
    priors = [r for r in records if r["region_key_class"] == "prior"]
    titleblock_regions = [
        r
        for r in records
        if r["region_key_class"] != "prior" and r["role"] == "title_block"
    ]
    measure = []
    for prior in priors:
        width_fraction, area_fraction = (
            overlap_fractions(block, prior["bbox"]) if prior["bbox"] else (0.0, 0.0)
        )
        tried_all = [
            int(value) for value in (rotation_calls or {}).get(prior["region_id"], ())
        ]
        tried = sorted(set(tried_all))
        measure.append(
            {
                "suffix": prior["suffix"],
                "status": prior["status"],
                "inspection_class": prior["inspection_class"],
                "inspection_metrics": prior["inspection_metrics"],
                "crop_pixels": prior["crop_pixels"],
                "dpi": prior["dpi"],
                "attempts": prior["attempts"],
                "error_class": prior["error_class"],
                "rotation": prior["rotation"],
                "rotations_tried": tried,
                "inference_attempts": len(tried_all),
                "width_fraction": width_fraction,
                "area_fraction": area_fraction,
                "x0_fraction": _fraction_rect(prior["bbox"], page_frame)[0]
                if prior["bbox"]
                else None,
            }
        )
    best_width = max((m["width_fraction"] for m in measure), default=0.0)
    best_area = max((m["area_fraction"] for m in measure), default=0.0)
    any_text = any(m["status"] in ("completed", "unread") for m in measure)
    zero_text_priors = sum(1 for m in measure if m["status"] in ("no_text", "inspected_no_text", "failed"))
    rotations_attempted = int(getattr(outcome, "rotations_attempted", 0) or 0)
    best_prior = max(measure, key=lambda m: m["area_fraction"]) if measure else None
    best_prior_tried = len(best_prior["rotations_tried"]) if best_prior else 0
    planned_rotations = 4 if priors else 0
    cause = classify_zero_cause(
        prior_rows=[
            {
                "status": m["status"],
                "inspection_class": m["inspection_class"],
                "area_fraction": m["area_fraction"],
            }
            for m in measure
        ],
        best_area_fraction=best_area,
        any_text_produced=any_text,
        rotations_attempted=best_prior_tried,
        planned_rotations=planned_rotations,
    )

    body_rows = [r for r in records if r["role"] == "body" and r["bbox"]]
    # Prefer a body tile that did read text over an equally overlapping blank
    # tile: a small block can straddle a tile boundary (the deskew fixture does).
    read_body = [r for r in body_rows if r["status"] in ("completed", "unread")]
    body_reader = None
    body_reader_area = 0.0
    for row in read_body or body_rows:
        _w, area = overlap_fractions(block, row["bbox"])
        if body_reader is None or area > body_reader_area:
            body_reader_area = area
            body_reader = row

    frame_w, frame_h = page_frame
    full_identifier = str((identity or {}).get("full_identifier") or "")
    target = printed_identifier
    matches = bool(full_identifier) and "".join(
        ch for ch in full_identifier.upper() if ch.isalnum()
    ) == "".join(ch for ch in target.upper() if ch.isalnum())

    status_counts: dict[str, int] = {}
    for row in records:
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1

    return {
        "case_id": case["case_id"],
        "test_ids": list(case["test_ids"]),
        "builder": case["builder"],
        "page_class": (
            "synthetic_spans"
            if not case["dpi"]
            else (
                "mixed_native_scanned"
                if case["fixture"] == "mixed_native_plus_rotated_scan"
                else "raster_only"
            )
        ),
        "page_frame": [round(frame_w, 1), round(frame_h, 1)],
        "block_fraction": _fraction_rect(block, page_frame),
        "prior_fractions": [
            {
                "suffix": m["suffix"],
                "x0_fraction": m["x0_fraction"],
                "width_fraction": m["width_fraction"],
                "area_fraction": m["area_fraction"],
            }
            for m in measure
        ],
        "prior_layout": layout_for(best_area),
        "prior_count": len(priors),
        "prior_left_fractions": sorted(
            {m["x0_fraction"] for m in measure if m["x0_fraction"] is not None}
        ),
        "region_status_counts": dict(sorted(status_counts.items())),
        "prior_inspection_classes": sorted(
            {m["inspection_class"] for m in measure if m["inspection_class"]}
        ),
        "prior_crop_pixels": [m["crop_pixels"] for m in measure],
        "prior_dpi_min": min((m["dpi"] for m in measure), default=None),
        "prior_dpi_max": max((m["dpi"] for m in measure), default=None),
        "prior_rotations_tried": [m["rotations_tried"] for m in measure],
        "prior_inference_attempts": [m["inference_attempts"] for m in measure],
        "titleblock_regions": [
            {
                "region_key_class": r["region_key_class"],
                "role": r["role"],
                "status": r["status"],
                "inspection_class": r["inspection_class"],
                "area_fraction": (
                    overlap_fractions(block, r["bbox"])[1] if r["bbox"] else 0.0
                ),
                "x0_fraction": (
                    _fraction_rect(r["bbox"], page_frame)[0] if r["bbox"] else None
                ),
            }
            for r in titleblock_regions
        ],
        "titleblock_regions_total": len(titleblock_regions),
        "cause_class": cause["cause_class"],
        "cause_detail": cause["cause_detail"],
        "body_reader_status": body_reader["status"] if body_reader else "",
        "body_reader_inspection_class": (
            body_reader["inspection_class"] if body_reader else ""
        ),
        "body_reader_area_fraction": round(body_reader_area, 4),
        "body_reader_crop_pixels": (
            list(body_reader["crop_pixels"]) if body_reader else []
        ),
        "body_reader_inspection_metrics": (
            body_reader["inspection_metrics"] if body_reader else {}
        ),
        "overlap_area_fraction_max": best_area,
        "overlap_width_fraction_max": best_width,
        "zero_text_priors": zero_text_priors,
        "identity_present": bool(full_identifier),
        "identity_matches_printed": matches,
        "identity_authority": str(
            evidence.get("identifier_authority") or ""
        ),
        "qualification_status": str(
            (evidence.get("ocr_identity_qualification") or {}).get("status") or ""
        ),
        "identity_runs": len(getattr(outcome, "identity_runs", ()) or ()),
        "title_block_observations": sum(
            1
            for obs in (getattr(outcome, "observations", ()) or ())
            if str(getattr(obs, "role", "")) == "title_block"
        ),
        "body_observations": sum(
            1
            for obs in (getattr(outcome, "observations", ()) or ())
            if str(getattr(obs, "role", "")) == "body"
        ),
        "regions_total": len(records),
        "plan_mode": plan_mode,
        "inferences": int(getattr(outcome, "inferences", 0) or 0),
        "rotations_attempted": rotations_attempted,
        "deskew_attempts": int(getattr(outcome, "deskew_attempts", 0) or 0),
        "renders": int(getattr(outcome, "renders", 0) or 0),
        "cache_hits": int(getattr(outcome, "cache_hits", 0) or 0),
        "errors_count": errors_count,
        "tool_version": TOOL_VERSION,
        "prior_left_expected": prior_left_expected,
    }


def _run_ocr_case(
    case: Mapping[str, Any], workdir: Path, *, prior_left_expected: float
) -> dict[str, Any]:
    import ocr_identity_probe  # noqa: PLC0415

    from bim_engine.config import Config  # noqa: PLC0415
    from bim_engine.indexing import IndexingController  # noqa: PLC0415
    from bim_engine.storage import Database  # noqa: PLC0415
    from tests._ocr_network import block_python_network  # noqa: PLC0415
    from tests._stage3_fixtures import seed_pdf_run  # noqa: PLC0415

    workdir.mkdir(parents=True, exist_ok=True)
    pdf, _truth = ocr_identity_probe._build_fixture(case, workdir)
    data_dir = workdir / "data"
    cfg = Config(
        data_dir=data_dir,
        ocr_experimental_enabled=True,
        ocr_fusion_enabled=True,
        ocr_num_threads=4,
        ocr_inter_op_threads=1,
        ocr_max_image_pixels=16_000_000,
        ocr_region_dpi=int(case["dpi"]),
    )
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    run_id, page_uid = seed_pdf_run(db, pdf)
    controller = IndexingController(db, cfg)
    # Observation-only instrumentation: count the quarter turns each region
    # actually attempted. The persisted region row keeps only the selected
    # rotation, so the attempted set is otherwise unrecoverable.
    rotation_calls: dict[str, list[int]] | None = {}
    try:
        from bim_engine.ocr_integration import build_ocr_runtime  # noqa: PLC0415

        runtime = build_ocr_runtime(db, cfg, analysis_run_id=run_id)
        original_recognize = runtime.engine.recognize

        def _counting_recognize(request: Any) -> Any:
            rotation_calls.setdefault(str(request.region_id), []).append(
                int(getattr(request, "pre_rotation_degrees", 0) or 0)
            )
            return original_recognize(request)

        runtime.engine.recognize = _counting_recognize
        controller._ocr_runtime = runtime
    except Exception:  # pragma: no cover - instrumentation must never break the run
        rotation_calls = None
    with block_python_network():
        controller.index_run(run_id)
    outcome = controller._last_ocr_outcome
    identity_row = _identity_row(db, run_id)
    identity = dict(identity_row) if identity_row is not None else None
    evidence: dict[str, Any] = {}
    if identity is not None and identity["evidence_json"]:
        try:
            evidence = json.loads(str(identity["evidence_json"]))
        except (TypeError, ValueError):
            evidence = {}
    page = _page_row(db, page_uid)
    frame = _frame(page) if page is not None else (
        float(case["page_w"]),
        float(case["page_h"]),
    )
    region_rows = db.conn.execute(
        "SELECT region_id, region_key, role, bbox_json, status, attempts, error, dpi, "
        "rotation, inspection_status, inspection_json FROM ocr_regions "
        "WHERE page_uid = ? ORDER BY region_key",
        (page_uid,),
    ).fetchall()
    plan = getattr(outcome, "plan", None)
    plan_mode = str(getattr(getattr(plan, "mode", None), "value", None) or getattr(plan, "mode", "") or "")
    block = block_rect(case)
    return _analyse_case(
        case,
        page_frame=frame,
        block=block,
        region_rows=region_rows,
        identity=identity,
        evidence=evidence,
        outcome=outcome,
        plan_mode=plan_mode,
        errors_count=len(getattr(outcome, "errors", ()) or ()),
        printed_identifier=str(case["printed_identifier"]),
        prior_left_expected=prior_left_expected,
        rotation_calls=rotation_calls,
    )


def _run_verkis_case(case: Mapping[str, Any], *, prior_left_expected: float) -> dict[str, Any]:
    import ocr_identity_probe  # noqa: PLC0415

    record = ocr_identity_probe._run_verkis_case(case)
    block = _verkis_block_rect()
    frame = (float(case["page_w"]), float(case["page_h"]))
    return {
        "case_id": case["case_id"],
        "test_ids": list(case["test_ids"]),
        "builder": case["builder"],
        "page_class": "synthetic_spans",
        "page_frame": [round(frame[0], 1), round(frame[1], 1)],
        "block_fraction": _fraction_rect(block, frame),
        "prior_fractions": [],
        "prior_layout": "outside",
        "prior_count": 0,
        "prior_left_fractions": [],
        "region_status_counts": {},
        "prior_inspection_classes": [],
        "prior_crop_pixels": [],
        "prior_dpi_min": None,
        "prior_dpi_max": None,
        "prior_rotations_tried": [],
        "prior_inference_attempts": [],
        "titleblock_regions": [],
        "titleblock_regions_total": 0,
        "cause_class": "other",
        "cause_detail": "synthetic_spans_no_raster_prior",
        "body_reader_status": "",
        "body_reader_inspection_class": "",
        "body_reader_area_fraction": 0.0,
        "body_reader_crop_pixels": [],
        "body_reader_inspection_metrics": {},
        "overlap_area_fraction_max": 0.0,
        "overlap_width_fraction_max": 0.0,
        "zero_text_priors": 0,
        "identity_present": bool(record.get("identity_present")),
        "identity_matches_printed": bool(record.get("identity_present")),
        "identity_authority": str(record.get("identifier_authority") or ""),
        "qualification_status": str(record.get("qualification_status") or ""),
        "identity_runs": int(record.get("identity_runs") or 0),
        "title_block_observations": 0,
        "body_observations": 0,
        "regions_total": 0,
        "plan_mode": "none",
        "inferences": 0,
        "rotations_attempted": 0,
        "deskew_attempts": 0,
        "renders": 0,
        "cache_hits": 0,
        "errors_count": 0,
        "tool_version": TOOL_VERSION,
        "prior_left_expected": prior_left_expected,
    }


def collect(
    selected: Sequence[Mapping[str, Any]],
    workdir: Path,
    *,
    prior_left_expected: float = PRIOR_LEFT_CURRENT,
) -> list[dict[str, Any]]:
    workdir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for case in selected:
        case_dir = workdir / str(case["case_id"])
        if case_dir.exists():
            shutil.rmtree(case_dir)
        case_dir.mkdir(parents=True, exist_ok=True)
        if case["builder"] == "verkis":
            records.append(
                _run_verkis_case(case, prior_left_expected=prior_left_expected)
            )
        else:
            records.append(
                _run_ocr_case(
                    case, case_dir, prior_left_expected=prior_left_expected
                )
            )
    return records


# ---------------------------------------------------------------------------
# Counterfactual package copy
# ---------------------------------------------------------------------------


def retarget_prior_text(text: str, prior_left: float) -> tuple[str, int]:
    """Replace only the fixed prior's left-edge literal; return ``(new, count)``."""

    needle = "width * 0.65"
    count = text.count(needle)
    if count != 2:
        raise ValueError(
            f"expected exactly two prior literals {needle!r}, found {count}"
        )
    replacement = f"width * {float(prior_left):.2f}"
    return text.replace(needle, replacement), count


def prepare_copy(
    *,
    source_engine: Path,
    copy_root: Path,
    tag: str,
    prior_left: float,
) -> Path:
    """Copy ``bim_engine`` into a disposable root and retarget the prior there."""

    if not (source_engine / "ocr_integration.py").is_file():
        raise FileNotFoundError(f"no ocr_integration.py under {source_engine}")
    destination = copy_root / tag
    engine_copy = destination / "bim_engine"
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        source_engine,
        engine_copy,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    target = engine_copy / "ocr_integration.py"
    original = target.read_text(encoding="utf-8")
    updated, count = retarget_prior_text(original, prior_left)
    target.write_text(updated, encoding="utf-8")
    marker = {
        "tag": tag,
        "prior_left": float(prior_left),
        "literals_replaced": count,
        "source_sha256": hashlib.sha256(
            (source_engine / "ocr_integration.py").read_bytes()
        ).hexdigest().upper(),
        "copy_sha256": hashlib.sha256(
            (engine_copy / "ocr_integration.py").read_bytes()
        ).hexdigest().upper(),
        "tool_version": TOOL_VERSION,
    }
    (destination / "counterfactual.json").write_text(
        json.dumps(marker, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return destination


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


def public_record(
    record: Mapping[str, Any], fields: Sequence[str]
) -> dict[str, Any]:
    return {
        key: record[key]
        for key in fields
        if key in record and not isinstance(record[key], (bytes, bytearray))
    }


def summarise(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    def counter(key: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for record in records:
            value = str(record.get(key) or "")
            counts[value] = counts.get(value, 0) + 1
        return dict(sorted(counts.items()))

    prior_cases = [r for r in records if int(r.get("prior_count") or 0) > 0]
    return {
        "tool_version": TOOL_VERSION,
        "cases_total": len(records),
        "cases_with_prior": len(prior_cases),
        "identity_present": sum(1 for r in records if r.get("identity_present")),
        "identity_matches_printed": sum(
            1 for r in records if r.get("identity_matches_printed")
        ),
        "layout_counts": counter("prior_layout"),
        "cause_class_counts": counter("cause_class"),
        "authority_counts": counter("identity_authority"),
        "qualification_counts": counter("qualification_status"),
        "cases_prior_fully_outside": sum(
            1
            for r in prior_cases
            if float(r.get("overlap_area_fraction_max") or 0.0)
            <= OUTSIDE_MAX_AREA_FRACTION
        ),
        "cases_prior_clipped": sum(
            1
            for r in prior_cases
            if OUTSIDE_MAX_AREA_FRACTION
            < float(r.get("overlap_area_fraction_max") or 0.0)
            < MOSTLY_INSIDE_MIN_AREA_FRACTION
        ),
        "cases_prior_mostly_inside": sum(
            1
            for r in prior_cases
            if float(r.get("overlap_area_fraction_max") or 0.0)
            >= MOSTLY_INSIDE_MIN_AREA_FRACTION
        ),
        "total_inferences": sum(int(r.get("inferences") or 0) for r in records),
        "total_rotations_attempted": sum(
            int(r.get("rotations_attempted") or 0) for r in records
        ),
        "total_regions": sum(int(r.get("regions_total") or 0) for r in records),
    }


def write_baseline(records: Sequence[Mapping[str, Any]], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "phase": "EV-13B",
        "tool": "ocr_prior_attribution",
        "mode": "baseline",
        "prior_left_expected": PRIOR_LEFT_CURRENT,
        "summary": summarise(records),
        "cases": [public_record(r, BASELINE_PUBLIC_FIELDS) for r in records],
    }
    path = output_dir / "results_13b_baseline.json"
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def write_counterfactual(
    records: Sequence[Mapping[str, Any]], output_dir: Path, prior_left: float
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "phase": "EV-13B",
        "tool": "ocr_prior_attribution",
        "mode": "counterfactual",
        "prior_left": float(prior_left),
        "summary": summarise(records),
        "cases": [public_record(r, COUNTERFACTUAL_PUBLIC_FIELDS) for r in records],
    }
    path = output_dir / "results_13b_counterfactual.json"
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def write_aggregate(
    *,
    baseline_path: Path,
    counterfactual_paths: Sequence[Path],
    output_path: Path,
    history: Mapping[str, Any] | None,
    dev: Mapping[str, Any] | None,
) -> Path:
    payload: dict[str, Any] = {
        "phase": "EV-13B",
        "tool": "ocr_prior_attribution",
        "tool_version": TOOL_VERSION,
        "baseline": json.loads(baseline_path.read_text(encoding="utf-8")),
        "counterfactual": {
            f"prior_left_{float(data.get('prior_left')):.2f}": data
            for data in (
                json.loads(path.read_text(encoding="utf-8"))
                for path in counterfactual_paths
            )
        },
        "history": dict(history or {}),
        "dev_relevance": dict(dev or {}),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return output_path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _selected_cases(case_ids: Sequence[str] | None) -> list[Mapping[str, Any]]:
    available = cases()
    if not case_ids:
        return list(available)
    selected = [case for case in available if case["case_id"] in case_ids]
    if not selected:
        raise SystemExit("no known case ids selected")
    return selected


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        required=True,
        choices=("baseline", "counterfactual", "prepare", "aggregate"),
    )
    parser.add_argument("--output-dir")
    parser.add_argument("--cases", nargs="*", default=None)
    parser.add_argument("--prior-left", type=float)
    parser.add_argument("--tag")
    parser.add_argument("--copy-root")
    parser.add_argument("--baseline")
    parser.add_argument("--counterfactual", nargs="*", default=None)
    parser.add_argument("--history-file")
    parser.add_argument("--dev-file")
    args = parser.parse_args(argv)

    if args.mode == "prepare":
        if args.prior_left is None or not args.tag or not args.copy_root:
            parser.error("prepare needs --prior-left, --tag and --copy-root")
        destination = prepare_copy(
            source_engine=ENGINE_ROOT / "bim_engine",
            copy_root=Path(args.copy_root),
            tag=str(args.tag),
            prior_left=float(args.prior_left),
        )
        print(f"prepared {args.tag}: prior left {float(args.prior_left):.2f}")
        print(str(destination))
        return 0

    if args.mode == "aggregate":
        if not args.baseline or not args.counterfactual or not args.output_dir:
            parser.error("aggregate needs --baseline, --counterfactual and --output-dir")
        history = (
            json.loads(Path(args.history_file).read_text(encoding="utf-8"))
            if args.history_file
            else None
        )
        dev = (
            json.loads(Path(args.dev_file).read_text(encoding="utf-8"))
            if args.dev_file
            else None
        )
        path = write_aggregate(
            baseline_path=Path(args.baseline),
            counterfactual_paths=[Path(p) for p in args.counterfactual],
            output_path=Path(args.output_dir),
            history=history,
            dev=dev,
        )
        print(f"wrote {path}")
        return 0

    if not args.output_dir:
        parser.error("--output-dir is required")
    if args.mode == "baseline" and os.environ.get("BIM_ENGINE_ROOT"):
        parser.error(
            "baseline must run against the repository engine; unset BIM_ENGINE_ROOT "
            "(it is only for --mode counterfactual)"
        )
    selected = _selected_cases(args.cases)
    if args.mode == "baseline":
        records = collect(
            selected,
            Path(args.output_dir) / "cases",
            prior_left_expected=PRIOR_LEFT_CURRENT,
        )
        path = write_baseline(records, Path(args.output_dir))
    else:
        if args.prior_left is None:
            parser.error("counterfactual needs --prior-left")
        if not os.environ.get("BIM_ENGINE_ROOT"):
            parser.error(
                "counterfactual must run with BIM_ENGINE_ROOT pointing at a "
                "disposable package copy (see --mode prepare)"
            )
        records = collect(
            selected,
            Path(args.output_dir) / "cases",
            prior_left_expected=float(args.prior_left),
        )
        path = write_counterfactual(
            records, Path(args.output_dir), float(args.prior_left)
        )
    summary = summarise(records)
    print(
        f"EV-13B {args.mode}: {summary['cases_total']} cases, "
        f"identity {summary['identity_present']}, "
        f"layout={summary['layout_counts']}, "
        f"cause={summary['cause_class_counts']}, "
        f"inferences={summary['total_inferences']}"
    )
    print(f"wrote {path.name}")
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI entry
    raise SystemExit(main())
