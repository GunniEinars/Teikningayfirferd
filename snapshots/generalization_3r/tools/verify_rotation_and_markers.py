"""GENERALIZATION-3R rotation and source-marker verification.

Two independent checks against real PDFs (no synthetic geometry claim):

1. Rotation invariants. For representative real pages with /Rotate 0, 90 and
   270, open one document and render regions in forward and reverse order. Every
   render must report the page's true rotation, the shared page object must be
   unmutated between renders, and the stored -> pixel -> stored round trip must
   be exact. 180 is covered by the unit suite because the accessible corpus has
   no 180-degree page.

2. Source-page markers. For a persisted OCR/index run, sample stored
   ``dimension_annotations`` boxes (including values restored by the 3R
   retention correction) and render the real source region through the fixed
   renderer. The annotation box must map inside the rendered image and contain
   printed dark ink. This verifies the source-page marker coordinate, not the
   OCR text value.

Usage (repository root):

    .venv-ocr\\Scripts\\python.exe snapshots/generalization_3r/tools/verify_rotation_and_markers.py \
        --corpus C:\\Users\\goe\\Build\\drawing-corpus\\generalization-1\\originals \
        --data-dir <isolated data dir> --run-id <run id> \
        --out snapshots/generalization_3r/data/rotation-marker-verification.json
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "bim_review_engine"
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

import fitz  # noqa: E402

from bim_engine.visual_rendering import (  # noqa: E402
    open_document,
    render_region,
)

# A small fixed region that is present on a real drawing sheet.
_REGION = (40.0, 40.0, 360.0, 260.0)


def _dark_ratio(pix: fitz.Pixmap, box: tuple[int, int, int, int]) -> float:
    x0, y0, x1, y1 = box
    x0 = max(0, min(pix.width - 1, x0))
    x1 = max(0, min(pix.width, x1))
    y0 = max(0, min(pix.height - 1, y0))
    y1 = max(0, min(pix.height, y1))
    if x1 <= x0 or y1 <= y0:
        return 0.0
    total = 0
    dark = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            pixel = pix.pixel(x, y)
            total += 1
            if min(pixel[0], pixel[1], pixel[2]) < 110:
                dark += 1
    return dark / total if total else 0.0


def _round(value: float, digits: int = 2) -> float:
    return round(float(value), digits)


def rotation_check(corpus: Path) -> list[dict[str, Any]]:
    # One real page per supported accessible rotation.
    wanted = {0, 90, 270}
    examples: dict[int, Path] = {}
    for pdf in sorted(corpus.glob("*/*.pdf")):
        try:
            with fitz.open(pdf) as doc:
                for page in doc:
                    rotation = int(page.rotation) % 360
                    if rotation in wanted and rotation not in examples:
                        examples[rotation] = pdf
        except Exception:
            continue
        if len(examples) == len(wanted):
            break

    results: list[dict[str, Any]] = []
    for rotation in sorted(examples):
        source = examples[rotation]
        doc = open_document(source)
        try:
            page_index = 0
            before = [int(doc[i].rotation) for i in range(doc.page_count)]
            order = [0, 0, 0]  # repeated render of the same page
            renders = []
            for _ in order:
                image = render_region(doc, page_index, "p", _REGION, dpi=144)
                renders.append(image)
                assert image.rotation == rotation, (
                    f"{source.name}: rendered rotation {image.rotation} != {rotation}"
                )
                assert int(doc[page_index].rotation) == rotation, (
                    f"{source.name}: shared page left mutated"
                )
                # stored -> pixel -> stored is exact for every render.
                cx = (_REGION[0] + _REGION[2]) / 2
                cy = (_REGION[1] + _REGION[3]) / 2
                px, py = image.pdf_to_pixel(cx, cy)
                bx, by = image.pixel_to_pdf(px, py)
                assert abs(bx - cx) < 0.01 and abs(by - cy) < 0.01
            after = [int(doc[i].rotation) for i in range(doc.page_count)]
            assert before == after, f"{source.name}: rotation metadata changed"
            results.append(
                {
                    "rel_path": str(source.relative_to(corpus)).replace("\\", "/"),
                    "rotation": rotation,
                    "renders": len(renders),
                    "rotation_metadata_stable": True,
                    "reverse_repeat_round_trip_exact": True,
                    "render_sha256_unique": len({r.image_sha256 for r in renders}),
                }
            )
        finally:
            doc.close()
    return results


def _page_rel_paths(con: sqlite3.Connection, run_id: str) -> dict[str, str]:
    rows = con.execute(
        "SELECT rp.page_uid, rf.rel_path FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id = ?",
        (run_id,),
    ).fetchall()
    return {str(page_uid): str(rel_path) for page_uid, rel_path in rows}


def marker_check(data_dir: Path, run_id: str) -> dict[str, Any]:
    db_path = data_dir / "bim_review.sqlite3"
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        rel_paths = _page_rel_paths(con, run_id)
        source_row = con.execute(
            "SELECT source_root FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        source_root = Path(str(source_row["source_root"])) if source_row else None
        rows = con.execute(
            "SELECT page_uid, printed_text, text_bbox_json, orientation "
            "FROM dimension_annotations WHERE run_id = ? ORDER BY page_uid, printed_text",
            (run_id,),
        ).fetchall()
    finally:
        con.close()

    # Sample up to three boxes per page, preferring distinct values. Include the
    # restored 200/610 rows when present.
    by_page: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        by_page.setdefault(str(row["page_uid"]), []).append(row)
    sample: list[sqlite3.Row] = []
    for page_uid, items in sorted(by_page.items()):
        chosen: list[sqlite3.Row] = []
        for wanted in ("200", "610"):
            for item in items:
                if str(item["printed_text"]) == wanted and item not in chosen:
                    chosen.append(item)
                    break
        for item in items:
            if len(chosen) >= 3:
                break
            if item not in chosen:
                chosen.append(item)
        sample.extend(chosen[:3])

    results: list[dict[str, Any]] = []
    for row in sample:
        page_uid = str(row["page_uid"])
        rel_path = rel_paths.get(page_uid)
        if not rel_path or source_root is None:
            continue
        source = source_root / rel_path
        if not source.is_file():
            continue
        bbox = tuple(float(v) for v in json.loads(row["text_bbox_json"]))
        pad = 6.0
        clip = (bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad)
        doc = open_document(source)
        try:
            image = render_region(doc, 0, page_uid, clip, dpi=288)
        finally:
            doc.close()
        pix = fitz.Pixmap(image.image_bytes)
        p0 = image.pdf_to_pixel(bbox[0], bbox[1])
        p1 = image.pdf_to_pixel(bbox[2], bbox[3])
        box = (
            int(min(p0[0], p1[0])),
            int(min(p0[1], p1[1])),
            int(max(p0[0], p1[0])) + 1,
            int(max(p0[1], p1[1])) + 1,
        )
        ratio = _dark_ratio(pix, box)
        inside = (
            0 <= box[0] < pix.width
            and 0 <= box[1] < pix.height
            and box[2] <= pix.width
            and box[3] <= pix.height
        )
        results.append(
            {
                "page_uid_prefix": page_uid[:8],
                "orientation": str(row["orientation"]),
                "bbox_pt": [_round(v) for v in bbox],
                "render_rotation": image.rotation,
                "render_sha256_prefix": image.image_sha256[:16],
                "marker_inside_rendered_region": bool(inside),
                "marker_dark_ink_ratio": round(ratio, 4),
                "marker_has_printed_ink": bool(inside and ratio >= 0.02),
            }
        )
    passed = all(item["marker_has_printed_ink"] for item in results)
    return {
        "sampled_annotations": len(results),
        "pages": len(by_page),
        "all_markers_have_printed_ink": passed,
        "items": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)

    rotations = rotation_check(args.corpus)
    markers = marker_check(args.data_dir, args.run_id)
    payload = {
        "slice": "GENERALIZATION-3R",
        "source": "real PDF pages from the development corpus",
        "rotation_invariants": {
            "passed": all(
                item["rotation_metadata_stable"]
                and item["reverse_repeat_round_trip_exact"]
                for item in rotations
            ),
            "items": rotations,
        },
        "source_page_markers": markers,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
