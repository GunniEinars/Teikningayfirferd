"""Benchmark the native-vector and spatial association path on real sheets.

This tool is read-only with respect to the PDFs and the installed database. It
measures, separately:

* ``get_drawings()`` vs ``get_cdrawings()`` raw vector extraction;
* the old O(n²) dashed-rectangle search vs the STRtree-indexed rectangle search;
* chain detection and the complete deterministic evidence pass;
* peak Python memory.

It is a measurement tool, not an acceptance gate. The real acceptance gate is the
full 116-PDF disposable comparison run recorded in the delivery evidence.

Usage::

    python tools/benchmark_spatial_engine.py --corpus <pdf dir> --out <json>
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import fitz

from bim_engine.extraction import _extract_vector_geometry
from bim_engine.spatial_geometry import SpatialIndex, shapely_version
from bim_engine.tagged_dimensions import detect_tagged_dimension_evidence

DEFAULT_SHEETS = (
    "21031-TC-902-20000-1-00-A41",
    "21031-TC-902-20000-1-00-A43",
    "21031-TC-902-20000-1-00-B41",
    "21031-TC-902-20000-3-ZZ-009",
    "21031-TC-902-20100-3-20-007",
    "21031-TC-902-20100-3-20-005",
    "21031-TC-902-20100-3-40-005",
)
SCALE_RE = __import__("re").compile(r"1\s*:\s*(\d+)")


def _raw_old_filter(page, drawings) -> list[dict[str, Any]]:
    """The pre-spatial subset: dashed strokes and short extension ticks."""
    out: list[dict[str, Any]] = []
    seen: set[tuple] = set()

    def add(kind: str, a, b) -> None:
        x0, y0, x1, y1 = float(a.x), float(a.y), float(b.x), float(b.y)
        key = (kind, round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2))
        if key in seen:
            return
        seen.add(key)
        out.append({"k": kind, "x0": x0, "y0": y0, "x1": x1, "y1": y1})

    for path in drawings:
        dashed = path.get("dashes") not in (None, "", "[] 0")
        for item in path.get("items", ()):
            if item[0] == "re" and dashed:
                rect = item[1]
                corners = (
                    (fitz.Point(rect.x0, rect.y0), fitz.Point(rect.x1, rect.y0)),
                    (fitz.Point(rect.x1, rect.y0), fitz.Point(rect.x1, rect.y1)),
                    (fitz.Point(rect.x1, rect.y1), fitz.Point(rect.x0, rect.y1)),
                    (fitz.Point(rect.x0, rect.y1), fitz.Point(rect.x0, rect.y0)),
                )
                for a, b in corners:
                    add("d", a, b)
                continue
            if item[0] != "l":
                continue
            a, b = item[1], item[2]
            dx, dy = b.x - a.x, b.y - a.y
            length = math.hypot(dx, dy)
            if dashed:
                if length >= 8.0:
                    add("d", a, b)
                continue
            if 2.0 <= length <= 12.0 and abs(abs(dx) - abs(dy)) <= 0.9:
                add("t", a, b)
    return out


def _old_rectangles(
    dashed: list[tuple[float, float, float, float]], mm_per_pt: float
) -> list[tuple[float, float, float, float]]:
    """Verbatim pre-spatial rectangle search for a fair timing comparison."""
    horizontal: list[tuple[float, float, float]] = []
    vertical: list[tuple[float, float, float]] = []
    for x0, y0, x1, y1 in dashed:
        if abs(y0 - y1) < 0.6:
            horizontal.append((min(x0, x1), max(x0, x1), y0))
        elif abs(x0 - x1) < 0.6:
            vertical.append((min(y0, y1), max(y0, y1), x0))
    out: set[tuple[float, float, float, float]] = set()
    for hx0, hx1, hy in horizontal:
        for hx0b, hx1b, hyb in horizontal:
            if hyb <= hy + 3.0:
                continue
            if abs(hx0 - hx0b) > 1.5 or abs(hx1 - hx1b) > 1.5:
                continue
            width_mm = (hx1 - hx0) * mm_per_pt
            height_mm = (hyb - hy) * mm_per_pt
            if not (100.0 <= width_mm <= 2000.0 and 100.0 <= height_mm <= 2000.0):
                continue
            left = [v for v in vertical if abs(v[2] - hx0) <= 1.5]
            right = [v for v in vertical if abs(v[2] - hx1) <= 1.5]
            for vx0, vx1, vx in left:
                if not (abs(vx0 - hy) <= 1.5 and abs(vx1 - hyb) <= 1.5):
                    continue
                for wx0, wx1, wx in right:
                    if not (abs(wx0 - hy) <= 1.5 and abs(wx1 - hyb) <= 1.5):
                        continue
                    out.add((round(hx0, 2), round(hy, 2), round(hx1, 2), round(hyb, 2)))
    return sorted(out)


def _median_ms(fn, repeats: int = 3) -> float:
    values = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        values.append((time.perf_counter() - start) * 1000.0)
    return round(statistics.median(values), 3)


def _measure_sheet(pdf: Path, repeats: int) -> dict[str, Any]:
    doc = fitz.open(str(pdf))
    page = doc[0]
    text = page.get_text("text")
    scale_match = SCALE_RE.search(text)
    scale = int(scale_match.group(1)) if scale_match else 50
    mm_per_pt = 25.4 / 72.0 * scale

    d_paths = page.get_drawings()
    c_paths = page.get_cdrawings()
    drawings_ms = _median_ms(lambda: page.get_drawings(), repeats)
    cdrawings_ms = _median_ms(lambda: page.get_cdrawings(), repeats)
    old_geometry = _raw_old_filter(page, d_paths)
    new_geometry = _extract_vector_geometry(page)
    dashed = [
        (g["x0"], g["y0"], g["x1"], g["y1"])
        for g in old_geometry
        if g["k"] == "d"
    ]

    old_ms = _median_ms(lambda: _old_rectangles(dashed, mm_per_pt), repeats)
    old_rects = _old_rectangles(dashed, mm_per_pt)
    new_index = SpatialIndex(new_geometry)
    min_pt, max_pt = 100.0 / mm_per_pt, 2000.0 / mm_per_pt
    new_ms = _median_ms(
        lambda: new_index.closed_rectangles(
            min_size_pt=min_pt, max_size_pt=max_pt, styles=("dashed",), tolerance=1.0
        ),
        repeats,
    )
    dashed_rects = new_index.closed_rectangles(
        min_size_pt=min_pt, max_size_pt=max_pt, styles=("dashed",), tolerance=1.0
    )
    all_rects = new_index.closed_rectangles(
        min_size_pt=min_pt, max_size_pt=max_pt, styles=("dashed", "solid"), tolerance=1.0
    )
    old_keys = {(round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)) for x0, y0, x1, y1 in old_rects}
    new_keys = {(round(r.x0, 2), round(r.y0, 2), round(r.x1, 2), round(r.y1, 2)) for r in dashed_rects}

    def near(a, b, tol: float = 2.0) -> bool:
        return all(abs(a[i] - b[i]) <= tol for i in range(4))

    preserved_within_tolerance = all(
        any(near(old, new) for new in new_keys) for old in old_keys
    )
    unmatched_new = sorted(
        new
        for new in new_keys
        if not any(near(old, new) for old in old_keys)
    )

    spans = []
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            direction = line.get("dir", (1.0, 0.0))
            for span in line.get("spans", []):
                bbox = span.get("bbox", (0, 0, 0, 0))
                spans.append(
                    {
                        "text": span.get("text", ""),
                        "x0": bbox[0],
                        "y0": bbox[1],
                        "x1": bbox[2],
                        "y1": bbox[3],
                        "size": span.get("size"),
                        "direction_x": direction[0],
                        "direction_y": direction[1],
                    }
                )
    t0 = time.perf_counter()
    detection = detect_tagged_dimension_evidence(
        page_uid=pdf.stem,
        spans=spans,
        geometry=new_geometry,
        page_width=page.rect.width,
        page_height=page.rect.height,
        scale=f"1:{scale}",
    )
    detection_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    doc.close()
    return {
        "pdf": pdf.stem,
        "scale": f"1:{scale}",
        "get_drawings_ms": drawings_ms,
        "get_cdrawings_ms": cdrawings_ms,
        "raw_paths": len(d_paths),
        "raw_items": sum(len(p.get("items", ())) for p in d_paths),
        "old_filter_primitives": len(old_geometry),
        "new_filter_primitives": len(new_geometry),
        "old_rectangles": len(old_rects),
        "new_dashed_rectangles": len(dashed_rects),
        "new_all_rectangles": len(all_rects),
        "old_rectangles_ms": old_ms,
        "new_rectangles_ms": new_ms,
        "old_rectangles_preserved": old_keys <= new_keys,
        "old_rectangles_preserved_within_2pt": preserved_within_tolerance,
        "new_unmatched_rectangles": unmatched_new,
        "new_only_rectangles": sorted(new_keys - old_keys),
        "detection_ms": detection_ms,
        "validated_chains": len(detection.chains),
        "candidate_count": len(detection.candidates),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--sheets", default=",".join(DEFAULT_SHEETS))
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args(argv)
    corpus = Path(args.corpus)
    sheets = [s.strip() for s in args.sheets.split(",") if s.strip()]
    tracemalloc.start()
    results = []
    for stem in sheets:
        pdf = corpus / f"{stem}.pdf"
        if not pdf.is_file():
            continue
        results.append(_measure_sheet(pdf, args.repeats))
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    payload = {
        "benchmark": "native vector + spatial association",
        "shapely": shapely_version(),
        "corpus": str(corpus),
        "sheets": results,
        "peak_tracemalloc_bytes": peak,
        "aggregate": {
            "old_filter_primitives": sum(r["old_filter_primitives"] for r in results),
            "new_filter_primitives": sum(r["new_filter_primitives"] for r in results),
            "old_rectangles_ms": round(sum(r["old_rectangles_ms"] for r in results), 3),
            "new_rectangles_ms": round(sum(r["new_rectangles_ms"] for r in results), 3),
            "all_old_rectangles_preserved": all(r["old_rectangles_preserved"] for r in results),
            "all_old_rectangles_preserved_within_2pt": all(
                r["old_rectangles_preserved_within_2pt"] for r in results
            ),
            "new_unmatched_rectangles": sum(
                len(r["new_unmatched_rectangles"]) for r in results
            ),
            "validated_chains": sum(r["validated_chains"] for r in results),
        },
    }
    Path(args.out).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload["aggregate"], indent=2))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
