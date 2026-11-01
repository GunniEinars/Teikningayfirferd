"""CORE-Q2: render local evidence crops for sampled subject-association rows.

Read-only over the reference collection. Writes PNG crops plus a machine-readable
manifest. The crops are rendered from confidential client drawings: they are kept
local and excluded from version control by ``crops/.gitignore``; the manifest
carries only coordinates, decisions and page prefixes.

Coordinate convention
---------------------
Every stored PDF coordinate in this pipeline is in the *unrotated CropBox frame*
(``COORD_FRAME_CROPBOX_UNROTATED``). ``Page.get_pixmap(clip=...)`` takes the clip
in the same unrotated frame and renders the page with its ``/Rotate`` applied, so
overlay points are mapped through ``page.rotation_matrix`` before scaling.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bim_review_engine"))

import fitz  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from bim_engine.dimension_annotations import (  # noqa: E402
    _ELEMENT_MARK_RE,
    _REBAR_COMPOSITE_RE,
    _in_titleblock,
    _inside_footprint,
    _mark_context,
    _mark_is_profile,
    _mark_labels,
    _text_span,
)
from bim_engine.extraction import page_frame_size, try_page_frame  # noqa: E402

ZOOM = 2.6
PAD_PT = 46.0
COLOR_FOOTPRINT = (0, 102, 255)
COLOR_DIMENSION = (220, 30, 30)
COLOR_TEXT = (255, 140, 0)
COLOR_ELIGIBLE = (0, 160, 0)
COLOR_INELIGIBLE = (140, 140, 140)


def _union(boxes):
    boxes = [b for b in boxes if b]
    if not boxes:
        return None
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def _expand(box, pad):
    return (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad)


def _to_pixels(page, origin, point):
    """Map an unrotated CropBox point to pixels in the rendered crop.

    ``Page.get_pixmap(clip=...)`` intersects the clip with the *display* page
    rectangle, so a clip in the stored CropBox frame fails on /Rotate 90/270
    pages. The whole display page is therefore rendered once and the requested
    region is mapped through ``page.rotation_matrix`` and cropped with Pillow.
    """
    rotated = fitz.Point(point) * page.rotation_matrix
    return (
        rotated.x * ZOOM - origin[0],
        rotated.y * ZOOM - origin[1],
    )


def _draw_rect(draw, page, origin, box, color, width=2):
    x0, y0 = _to_pixels(page, origin, (box[0], box[1]))
    x1, y1 = _to_pixels(page, origin, (box[2], box[3]))
    draw.rectangle([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], outline=color, width=width)


def _render_region(page, union):
    """Render one unrotated CropBox region and return (image, pixel origin)."""
    full = page.get_pixmap(matrix=fitz.Matrix(ZOOM, ZOOM), alpha=False)
    image = Image.frombytes("RGB", (full.width, full.height), full.samples)
    corners = [
        fitz.Point(union[0], union[1]) * page.rotation_matrix,
        fitz.Point(union[2], union[1]) * page.rotation_matrix,
        fitz.Point(union[0], union[3]) * page.rotation_matrix,
        fitz.Point(union[2], union[3]) * page.rotation_matrix,
    ]
    x0 = max(0.0, min(point.x for point in corners) * ZOOM)
    y0 = max(0.0, min(point.y for point in corners) * ZOOM)
    x1 = min(float(image.width), max(point.x for point in corners) * ZOOM)
    y1 = min(float(image.height), max(point.y for point in corners) * ZOOM)
    if x1 - x0 < 4.0 or y1 - y0 < 4.0:
        raise SystemExit(f"degenerate render region: {union} -> {(x0, y0, x1, y1)}")
    crop = image.crop((int(x0), int(y0), int(x1), int(y1)))
    return crop, (int(x0), int(y0))


def _load_geometry(db, page_uid):
    return db.get_page_geometry(page_uid)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--funnel", required=True)
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--sample", required=True, help="sampling plan JSON")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--manifest", required=True)
    args = parser.parse_args(argv)

    from bim_engine.storage import Database

    db = Database(args.db)
    funnel = json.loads(Path(args.funnel).read_text(encoding="utf-8"))
    plan = json.loads(Path(args.sample).read_text(encoding="utf-8"))
    by_key = {
        (row["page"], row["annotation_key"]): row for row in funnel["rows"]
    }
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    source_root = Path(args.source_root)
    cache: dict[str, dict] = {}
    for selection in plan["rows"]:
        key = (selection["page"], selection["annotation_key"])
        funnel_row = by_key.get(key)
        if funnel_row is None and not selection.get("category", "").startswith("positive"):
            raise SystemExit(f"sample row not in funnel: {key}")
        page_row = db.conn.execute(
            "SELECT * FROM pages WHERE page_uid LIKE ?", (selection["page"] + "%",)
        ).fetchone()
        if page_row is None:
            raise SystemExit(f"page not found: {selection['page']}")
        page_uid = str(page_row["page_uid"])
        if page_uid not in cache:
            input_row = db.conn.execute(
                "SELECT run_inputs.abs_path, run_inputs.rel_path FROM run_input_pages "
                "JOIN run_inputs ON run_inputs.input_id = run_input_pages.input_id "
                "WHERE run_input_pages.page_uid = ?",
                (page_uid,),
            ).fetchone()
            spans_raw = db.get_spans(page_uid)
            normalised = [
                s for s in (_text_span(item) for item in spans_raw) if s is not None
            ]
            page_w, page_h = page_frame_size(page_row)
            frame = try_page_frame(page_w, page_h, int(page_row["rotation"] or 0))
            labels = _mark_labels(
                normalised, page_width=page_w, page_height=page_h, frame=frame
            )
            tokens = []
            composite = set()
            for span in normalised:
                for token in _REBAR_COMPOSITE_RE.findall(span.text or ""):
                    inner = __import__("re").search(r"[A-Za-z]{1,3}\s*[- ]?\s*\d{1,3}", token)
                    if inner:
                        composite.add(
                            __import__("re").sub(r"[^A-Za-z0-9]", "", inner.group(0)).upper()
                        )
            for span in normalised:
                text = (span.text or "").strip().upper()
                if not _ELEMENT_MARK_RE.fullmatch(text):
                    continue
                tokens.append(
                    {
                        "text": text,
                        "bbox": [float(v) for v in span.bbox],
                        "size": float(span.size),
                        "orientation": span.orientation,
                        "eligible": any(
                            abs(span.x0 - lab.x0) < 1e-6
                            and abs(span.y0 - lab.y0) < 1e-6
                            for lab in labels
                        ),
                        "context": _mark_context(span, normalised),
                        "profile": _mark_is_profile(text),
                        "composite": __import__("re")
                        .sub(r"[^A-Za-z0-9]", "", text)
                        .upper()
                        in composite,
                        "titleblock": _in_titleblock(span, page_w, page_h, frame),
                    }
                )
            cache[page_uid] = {
                "spans": normalised,
                "labels": labels,
                "tokens": tokens,
                "page_w": page_w,
                "page_h": page_h,
                "rel_path": input_row["rel_path"] if input_row is not None else None,
            }
        ctx = cache[page_uid]
        annotation = db.conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? AND page_uid = ? "
            "AND annotation_key LIKE ?",
            (args.run_id, page_uid, selection["annotation_key"] + "%"),
        ).fetchone()
        text_bbox = [float(v) for v in json.loads(annotation["text_bbox_json"])]
        if funnel_row is not None:
            footprint = funnel_row["detail"].get("footprint")
        else:
            association = json.loads(annotation["association_json"] or "null")
            footprint = (association or {}).get("footprint")
        boxes = [text_bbox]
        if footprint:
            boxes.append(footprint)
        line = annotation["dimension_line"]
        b0 = annotation["boundary0"]
        b1 = annotation["boundary1"]
        term = json.loads(annotation["termination_json"] or "{}")
        orientation = term.get("coordinate_orientation") or annotation["orientation"]
        if line is not None and b0 is not None and b1 is not None:
            if orientation == "H":
                boxes.append((min(b0, b1), line, max(b0, b1), line))
            else:
                boxes.append((line, min(b0, b1), line, max(b0, b1)))
        near_tokens = []
        for token in ctx["tokens"]:
            tb = token["bbox"]
            distance = 1e9
            if footprint:
                dx = max(0.0, max(tb[0], footprint[0]) - min(tb[2], footprint[2]))
                dy = max(0.0, max(tb[1], footprint[1]) - min(tb[3], footprint[3]))
                distance = math.hypot(dx, dy)
            token["distance_to_footprint_pt"] = round(distance, 3)
            cx = (tb[0] + tb[2]) / 2.0
            cy = (tb[1] + tb[3]) / 2.0
            token["inside_footprint"] = bool(
                footprint and _inside_footprint(cx, cy, footprint)
            )
            if footprint and distance <= 120.0:
                boxes.append(tb)
                near_tokens.append(token["text"])
        union = _expand(_union(boxes), PAD_PT)
        union = (
            max(0.0, union[0]),
            max(0.0, union[1]),
            min(ctx["page_w"], union[2]),
            min(ctx["page_h"], union[3]),
        )
        rel_path = ctx["rel_path"]
        pdf_path = source_root / rel_path if rel_path else None
        document = fitz.open(str(pdf_path))
        page = document[0]
        image, origin = _render_region(page, union)
        draw = ImageDraw.Draw(image)
        for token in ctx["tokens"]:
            if token["inside_footprint"] or token["distance_to_footprint_pt"] <= 120.0:
                _draw_rect(
                    draw,
                    page,
                    origin,
                    token["bbox"],
                    COLOR_ELIGIBLE if token["eligible"] else COLOR_INELIGIBLE,
                    width=2,
                )
        if footprint:
            _draw_rect(draw, page, origin, footprint, COLOR_FOOTPRINT, width=3)
        _draw_rect(draw, page, origin, text_bbox, COLOR_TEXT, width=2)
        if line is not None and b0 is not None and b1 is not None:
            a = (min(b0, b1), line)
            b = (max(b0, b1), line)
            if orientation == "V":
                a, b = (line, min(b0, b1)), (line, max(b0, b1))
            pa = _to_pixels(page, origin, a)
            pb = _to_pixels(page, origin, b)
            draw.line([pa, pb], fill=COLOR_DIMENSION, width=2)
        category = funnel_row["category"] if funnel_row is not None else selection["category"]
        name = f"{selection['page']}__{selection['annotation_key']}__{category}.png"
        image.save(out_dir / name)
        manifest.append(
            {
                "crop": name,
                "page": selection["page"],
                "page_uid_prefix": page_uid[:12],
                # The source file name is deliberately not recorded: the drawing
                # identifier is project metadata. The page prefix is the stable
                # content-derived link; the local run database holds the path.
                "source_linked_by": "page_uid_prefix",
                "annotation_key": annotation["annotation_key"],
                "printed_value": annotation["printed_value"],
                "category": category,
                "declared_scale": annotation["declared_scale_denominator"],
                "orientation": annotation["orientation"],
                "coordinate_orientation": orientation,
                "text_bbox": [round(v, 3) for v in text_bbox],
                "dimension_line": line,
                "boundaries": [b0, b1],
                "footprint": footprint,
                "clip_pt": [round(v, 3) for v in union],
                "zoom": ZOOM,
                "mark_tokens_near": near_tokens,
                "tokens": [
                    token
                    for token in ctx["tokens"]
                    if token["inside_footprint"]
                    or token["distance_to_footprint_pt"] <= 120.0
                ],
                "selection_reason": selection.get("reason"),
                "page_rotation": int(page_row["rotation"] or 0),
                "pixel_size": [image.width, image.height],
            }
        )
        document.close()
    Path(args.manifest).write_text(
        json.dumps({"crops": manifest}, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({"crops": len(manifest)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
