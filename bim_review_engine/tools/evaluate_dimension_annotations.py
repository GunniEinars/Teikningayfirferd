"""Evaluate general printed-dimension annotation reconstruction on a real run.

This tool is read-only with respect to the source PDFs and the engine database.
It is a development aid, not an acceptance gate:

* it recomputes the annotation evidence from the persisted native text/vector
  rows, or reads the persisted evidence with ``--from-db``;
* it reports aggregate counts and per-page timing (no drawing content);
* with ``--overlay-dir`` it renders selected real pages with source-coordinate
  overlays for manual review. Overlay PNGs contain drawing content and must be
  kept outside Git.

Usage::

    python tools/evaluate_dimension_annotations.py --db <bim_review.sqlite3> \
        --out <summary.json> [--from-db] [--overlay-dir <dir> --page <substring>]
"""

from __future__ import annotations

import argparse
import collections
import json
import sqlite3
import sys
import time
import zlib
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bim_engine.dimension_annotations import detect_dimension_annotations

try:
    import fitz  # type: ignore
except Exception:  # pragma: no cover - tool-only optional dependency
    fitz = None  # type: ignore[assignment]


def _connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _geometry(conn: sqlite3.Connection, page_uid: str) -> list[dict[str, Any]]:
    row = conn.execute(
        "SELECT geometry_blob FROM page_geometry WHERE page_uid = ?", (page_uid,)
    ).fetchone()
    if row is None:
        return []
    return json.loads(zlib.decompress(row["geometry_blob"]))


def _spans(conn: sqlite3.Connection, page_uid: str) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM text_spans WHERE page_uid = ? ORDER BY y0, x0", (page_uid,)
        )
    ]


def _pages(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            """
            SELECT p.page_uid, p.page_index, p.width_pt, p.height_pt,
                   rp.run_id, rf.rel_path
            FROM pages p
            JOIN page_geometry pg ON pg.page_uid = p.page_uid
            JOIN run_pages rp ON rp.page_uid = p.page_uid
            JOIN run_files rf ON rf.run_file_id = rp.run_file_id
            ORDER BY rf.rel_path, p.page_index
            """
        )
    )


def _persisted(conn: sqlite3.Connection, run_id: str) -> list[dict[str, Any]]:
    try:
        rows = conn.execute(
            "SELECT * FROM dimension_annotations WHERE run_id = ? ORDER BY page_uid, annotation_key",
            (run_id,),
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    out = []
    for row in rows:
        item = dict(row)
        for key in (
            "termination_json",
            "alternatives_json",
            "association_json",
            "note_binding_json",
            "linkage_json",
            "evidence_json",
        ):
            raw = item.pop(key, None)
            try:
                item[key.replace("_json", "")] = json.loads(raw) if raw else None
            except (TypeError, ValueError, json.JSONDecodeError):
                item[key.replace("_json", "")] = None
        out.append(item)
    return out


def _summary(
    conn: sqlite3.Connection,
    *,
    from_db: bool,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    pages = _pages(conn)
    if not pages:
        return {"pages": 0, "reason": "no geometry/page rows"}, []
    run_id = str(pages[0]["run_id"])
    status_counts: collections.Counter[str] = collections.Counter()
    stage_counts: collections.Counter[str] = collections.Counter()
    note_counts: collections.Counter[str] = collections.Counter()
    association_counts: collections.Counter[str] = collections.Counter()
    printed_values = 0
    with_line = 0
    without_line = 0
    per_page: list[dict[str, Any]] = []
    started = time.perf_counter()
    if from_db:
        for item in _persisted(conn, run_id):
            status_counts[str(item["status"])] += 1
            stage_counts[str(item["stage"])] += 1
            if item.get("note_binding"):
                note_counts[str(item["note_binding"].get("note_text"))] += 1
            if item.get("association"):
                association_counts[str(item["association"].get("status"))] += 1
        elapsed = time.perf_counter() - started
        return (
            {
                "pages": len(pages),
                "run_id": run_id,
                "source": "persisted",
                "annotation_count": sum(status_counts.values()),
                "status_counts": dict(status_counts),
                "stage_counts": dict(stage_counts),
                "association_counts": dict(association_counts),
                "note_bound_annotations": sum(note_counts.values()),
                "note_count": len(note_counts),
                "note_counts": dict(note_counts),
                "elapsed_s": round(elapsed, 4),
            },
            per_page,
        )

    for page in pages:
        uid = str(page["page_uid"])
        spans = _spans(conn, uid)
        geometry = _geometry(conn, uid)
        t0 = time.perf_counter()
        detection = detect_dimension_annotations(
            page_uid=uid,
            spans=spans,
            geometry=geometry,
            page_width=float(page["width_pt"]),
            page_height=float(page["height_pt"]),
        )
        dt = time.perf_counter() - t0
        printed_values += detection.printed_values
        with_line += detection.values_with_plausible_line
        without_line += detection.values_without_line
        for annotation in detection.annotations:
            status_counts[annotation.status] += 1
            stage_counts[annotation.stage] += 1
            if annotation.note_binding:
                note_counts[str(annotation.note_binding.get("note_text"))] += 1
            if annotation.association:
                association_counts[str(annotation.association.get("status"))] += 1
        per_page.append(
            {
                "page_uid": uid,
                "page_index": int(page["page_index"]),
                "rel_path": str(page["rel_path"]),
                "ms": round(dt * 1000.0, 3),
                "annotations": len(detection.annotations),
            }
        )
    elapsed = time.perf_counter() - started
    return (
        {
            "pages": len(pages),
            "run_id": run_id,
            "source": "recomputed",
            "printed_values": printed_values,
            "values_with_plausible_line": with_line,
            "values_without_line": without_line,
            "annotation_count": sum(status_counts.values()),
            "status_counts": dict(status_counts),
            "stage_counts": dict(stage_counts),
            "association_counts": dict(association_counts),
            "note_bound_annotations": sum(note_counts.values()),
            "note_count": len(note_counts),
            "note_counts": dict(note_counts),
            "elapsed_s": round(elapsed, 4),
            "mean_page_ms": round(1000.0 * elapsed / len(pages), 3),
        },
        per_page,
    )


def _render_overlay(
    pdf_path: Path,
    *,
    page_index: int,
    annotations: list[Any],
    out_path: Path,
) -> None:
    if fitz is None:  # pragma: no cover
        raise SystemExit("PyMuPDF is required for overlay rendering")
    doc = fitz.open(str(pdf_path))
    try:
        page = doc.load_page(page_index)
        xs: list[float] = []
        ys: list[float] = []
        for annotation in annotations:
            xs.extend([annotation.text_bbox[0], annotation.text_bbox[2]])
            ys.extend([annotation.text_bbox[1], annotation.text_bbox[3]])
            if annotation.boundaries and annotation.dimension_line is not None:
                if annotation.orientation == "H":
                    xs.extend(annotation.boundaries)
                    ys.extend([annotation.dimension_line, annotation.dimension_line])
                else:
                    ys.extend(annotation.boundaries)
                    xs.extend([annotation.dimension_line, annotation.dimension_line])
            if annotation.association and annotation.association.get("footprint"):
                f = annotation.association["footprint"]
                xs.extend([f[0], f[2]])
                ys.extend([f[1], f[3]])
            if annotation.note_binding and annotation.note_binding.get("note_bbox"):
                n = annotation.note_binding["note_bbox"]
                xs.extend([n[0], n[2]])
                ys.extend([n[1], n[3]])
        if not xs or not ys:
            return
        clip = fitz.Rect(min(xs) - 25, min(ys) - 25, max(xs) + 25, max(ys) + 25)
        for annotation in annotations:
            tb = annotation.text_bbox
            page.draw_rect(fitz.Rect(*tb), color=(0.1, 0.35, 0.9), width=0.7)
            if annotation.boundaries and annotation.dimension_line is not None:
                b0, b1 = annotation.boundaries
                line = annotation.dimension_line
                if annotation.orientation == "H":
                    page.draw_line((b0, line), (b1, line), color=(0.85, 0.1, 0.1), width=0.8)
                    page.draw_line((b0, line - 2), (b0, line + 2), color=(0.0, 0.55, 0.0), width=0.8)
                    page.draw_line((b1, line - 2), (b1, line + 2), color=(0.0, 0.55, 0.0), width=0.8)
                else:
                    page.draw_line((line, b0), (line, b1), color=(0.85, 0.1, 0.1), width=0.8)
                    page.draw_line((line - 2, b0), (line + 2, b0), color=(0.0, 0.55, 0.0), width=0.8)
                    page.draw_line((line - 2, b1), (line + 2, b1), color=(0.0, 0.55, 0.0), width=0.8)
            if annotation.association and annotation.association.get("footprint"):
                f = annotation.association["footprint"]
                page.draw_rect(
                    fitz.Rect(f[0], f[1], f[2], f[3]),
                    color=(0.9, 0.45, 0.0),
                    width=0.8,
                )
            if annotation.note_binding and annotation.note_binding.get("note_bbox"):
                n = annotation.note_binding["note_bbox"]
                page.draw_rect(
                    fitz.Rect(n[0], n[1], n[2], n[3]),
                    color=(0.55, 0.1, 0.65),
                    width=0.8,
                )
            page.insert_text(
                (tb[0], max(0.0, tb[1] - 2.0)),
                f"{annotation.printed_text} {annotation.orientation} {annotation.status}",
                fontsize=max(4.0, min(8.0, (tb[3] - tb[1]) * 0.8)),
                color=(0.05, 0.05, 0.05),
            )
        matrix = fitz.Matrix(3.0, 3.0)
        pix = page.get_pixmap(matrix=matrix, clip=clip, alpha=False)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        pix.save(str(out_path))
    finally:
        doc.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, help="bim_review.sqlite3 (read-only)")
    parser.add_argument("--out", default=None, help="summary JSON path (default stdout)")
    parser.add_argument("--from-db", action="store_true", help="read persisted annotations")
    parser.add_argument("--overlay-dir", default=None, help="directory for real-page overlay PNGs")
    parser.add_argument(
        "--page",
        action="append",
        default=[],
        help="render pages whose rel_path contains this substring (repeatable)",
    )
    parser.add_argument("--limit-pages", type=int, default=4, help="max overlay pages")
    parser.add_argument("--all", action="store_true", help="include per-page timing rows in output")
    args = parser.parse_args(argv)

    db_path = Path(args.db).expanduser().resolve()
    if not db_path.exists():
        raise SystemExit(f"database not found: {db_path}")
    conn = _connect(db_path)
    try:
        summary, per_page = _summary(conn, from_db=args.from_db)
        if args.all:
            summary["per_page"] = per_page
        text = json.dumps(summary, indent=2, sort_keys=True)
        if args.out:
            Path(args.out).expanduser().resolve().write_text(text + "\n", encoding="utf-8")
        else:
            print(text)

        if args.overlay_dir:
            selected = []
            wanted = [item.lower() for item in args.page]
            for page in _pages(conn):
                rel = str(page["rel_path"]).lower()
                if wanted and not any(token in rel for token in wanted):
                    continue
                selected.append(page)
                if len(selected) >= max(1, args.limit_pages):
                    break
            source_row = conn.execute(
                "SELECT source_root FROM runs WHERE run_id = ?", (summary["run_id"],)
            ).fetchone()
            root = Path(source_row["source_root"]) if source_row else None
            if root is None:
                raise SystemExit("run source_root is unavailable; cannot render overlays")
            for page in selected:
                uid = str(page["page_uid"])
                spans = _spans(conn, uid)
                geometry = _geometry(conn, uid)
                detection = detect_dimension_annotations(
                    page_uid=uid,
                    spans=spans,
                    geometry=geometry,
                    page_width=float(page["width_pt"]),
                    page_height=float(page["height_pt"]),
                )
                out_path = Path(args.overlay_dir) / f"{page['rel_path']}.png"
                _render_overlay(
                    root / str(page["rel_path"]),
                    page_index=int(page["page_index"]),
                    annotations=list(detection.annotations),
                    out_path=out_path,
                )
                print(f"overlay: {out_path}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
