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


def _pages(conn: sqlite3.Connection, run_id: str) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            """
            SELECT p.page_uid, p.page_index, p.width_pt, p.height_pt,
                   rp.run_id, rf.rel_path
            FROM pages p
            JOIN page_geometry pg ON pg.page_uid = p.page_uid
            JOIN run_pages rp ON rp.page_uid = p.page_uid AND rp.run_id = ?
            JOIN run_files rf ON rf.run_file_id = rp.run_file_id
            ORDER BY rf.rel_path, p.page_index
            """,
            (run_id,),
        )
    )


def _identity_scale(
    conn: sqlite3.Connection, run_id: str, page_uid: str
) -> str | None:
    try:
        row = conn.execute(
            "SELECT scale FROM drawing_identities WHERE run_id = ? AND page_uid = ? "
            "ORDER BY confidence DESC LIMIT 1",
            (run_id, page_uid),
        ).fetchone()
    except sqlite3.OperationalError:
        return None
    return str(row["scale"]) if row and row["scale"] else None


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
            "text_bbox_json",
            "termination_json",
            "alternatives_json",
                "association_json",
                "note_binding_json",
                "linkage_json",
                "evidence_json",
                "applicable_scales_json",
            ):
                raw = item.pop(key, None)
                try:
                    item[key.replace("_json", "")] = json.loads(raw) if raw else None
                except (TypeError, ValueError, json.JSONDecodeError):
                    item[key.replace("_json", "")] = None
        out.append(item)
    return out


def _annotation_key(item: dict[str, Any]) -> tuple[Any, ...]:
    box = item.get("text_bbox") or [0.0, 0.0, 0.0, 0.0]
    return (
        item.get("page_uid"),
        item.get("orientation"),
        item.get("printed_text"),
        round(float(box[0]), 1),
        round(float(box[1]), 1),
    )


def _transitions(
    current: list[dict[str, Any]], baseline: list[dict[str, Any]]
) -> dict[str, Any]:
    base = {_annotation_key(item): item for item in baseline}
    new = {_annotation_key(item): item for item in current}
    common = set(base) & set(new)
    status = collections.Counter(
        (str(base[key].get("status")), str(new[key].get("status"))) for key in common
    )
    scale = collections.Counter(
        (
            base[key].get("declared_scale_denominator"),
            new[key].get("declared_scale_denominator"),
        )
        for key in common
        if base[key].get("declared_scale_denominator")
        != new[key].get("declared_scale_denominator")
    )
    return {
        "baseline_annotations": len(base),
        "current_annotations": len(new),
        "matched": len(common),
        "new_only": len(set(new) - set(base)),
        "dropped": len(set(base) - set(new)),
        "status_transitions": {
            f"{old} -> {new_status}": count
            for (old, new_status), count in sorted(
                status.items(), key=lambda pair: -pair[1]
            )
        },
        "scale_denominator_changes": {
            f"{old} -> {new_value}": count
            for (old, new_value), count in sorted(
                scale.items(), key=lambda pair: -pair[1]
            )
        },
        "changed_scale_rows": sum(scale.values()),
    }


def _view_summary(conn: sqlite3.Connection, run_id: str) -> dict[str, Any]:
    try:
        rows = conn.execute(
            "SELECT * FROM drawing_views WHERE run_id = ? ORDER BY page_uid, view_index",
            (run_id,),
        ).fetchall()
    except sqlite3.OperationalError:
        return {"view_count": 0, "view_pages": 0, "multi_view_pages": 0}
    scope = collections.Counter(str(row["scope"]) for row in rows)
    status = collections.Counter(str(row["scale_status"]) for row in rows)
    kind = collections.Counter(str(row["scope_kind"]) for row in rows)
    per_page = collections.Counter(str(row["page_uid"]) for row in rows)
    return {
        "view_count": len(rows),
        "view_pages": len(per_page),
        "multi_view_pages": sum(1 for count in per_page.values() if count > 1),
        "max_views_on_page": max(per_page.values()) if per_page else 0,
        "view_scope_counts": dict(scope),
        "view_scale_status_counts": dict(status),
        "view_kind_counts": dict(kind),
    }


def _summary(
    conn: sqlite3.Connection,
    *,
    from_db: bool,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    run_row = conn.execute(
        "SELECT run_id FROM runs ORDER BY created_at DESC LIMIT 1"
    ).fetchone()
    if run_row is None:
        return {"pages": 0, "reason": "no run row"}, []
    run_id = str(run_row["run_id"])
    pages = _pages(conn, run_id)
    if not pages:
        return {"pages": 0, "reason": "no geometry/page rows"}, []
    status_counts: collections.Counter[str] = collections.Counter()
    stage_counts: collections.Counter[str] = collections.Counter()
    note_counts: collections.Counter[str] = collections.Counter()
    association_counts: collections.Counter[str] = collections.Counter()
    view_assignment_counts: collections.Counter[str] = collections.Counter()
    scale_authority_counts: collections.Counter[str] = collections.Counter()
    unit_status_counts: collections.Counter[str] = collections.Counter()
    annotation_kind_counts: collections.Counter[str] = collections.Counter()
    scale_denominator_counts: collections.Counter[str] = collections.Counter()
    printed_values = 0
    with_line = 0
    without_line = 0
    per_page: list[dict[str, Any]] = []
    started = time.perf_counter()
    if from_db:
        for item in _persisted(conn, run_id):
            status_counts[str(item["status"])] += 1
            stage_counts[str(item["stage"])] += 1
            view_assignment_counts[str(item.get("view_assignment") or "unknown")] += 1
            scale_authority_counts[str(item.get("scale_authority") or "unresolved")] += 1
            unit_status_counts[str(item.get("unit_status") or "unresolved")] += 1
            annotation_kind_counts[str(item.get("annotation_kind") or "unknown")] += 1
            scale_denominator_counts[
                str(item.get("declared_scale_denominator") or "unresolved")
            ] += 1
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
                "view_assignment_counts": dict(view_assignment_counts),
                "scale_authority_counts": dict(scale_authority_counts),
                "unit_status_counts": dict(unit_status_counts),
                "annotation_kind_counts": dict(annotation_kind_counts),
                "scale_denominator_counts": dict(scale_denominator_counts),
                **_view_summary(conn, run_id),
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
            scale=_identity_scale(conn, run_id, uid),
        )
        dt = time.perf_counter() - t0
        printed_values += detection.printed_values
        with_line += detection.values_with_plausible_line
        without_line += detection.values_without_line
        for annotation in detection.annotations:
            status_counts[annotation.status] += 1
            stage_counts[annotation.stage] += 1
            view_assignment_counts[annotation.view_assignment] += 1
            scale_authority_counts[annotation.scale_authority] += 1
            unit_status_counts[annotation.unit_status] += 1
            annotation_kind_counts[annotation.annotation_kind] += 1
            scale_denominator_counts[
                str(annotation.declared_scale_denominator or "unresolved")
            ] += 1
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
            "view_assignment_counts": dict(view_assignment_counts),
            "scale_authority_counts": dict(scale_authority_counts),
            "unit_status_counts": dict(unit_status_counts),
            "annotation_kind_counts": dict(annotation_kind_counts),
            "scale_denominator_counts": dict(scale_denominator_counts),
            **_view_summary(conn, run_id),
            "note_bound_annotations": sum(note_counts.values()),
            "note_count": len(note_counts),
            "note_counts": dict(note_counts),
            "elapsed_s": round(elapsed, 4),
            "mean_page_ms": round(1000.0 * elapsed / len(pages), 3),
        },
        per_page,
    )


def _views(conn: sqlite3.Connection, run_id: str, page_uid: str) -> list[dict[str, Any]]:
    try:
        rows = conn.execute(
            "SELECT * FROM drawing_views WHERE run_id = ? AND page_uid = ? "
            "ORDER BY view_index",
            (run_id, page_uid),
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    out: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        for key in (
            "heading_bbox_json",
            "region_json",
            "scale_declarations_json",
            "applicable_scales_json",
            "references_json",
            "evidence_json",
        ):
            raw = item.pop(key, None)
            try:
                item[key.replace("_json", "")] = json.loads(raw) if raw else None
            except (TypeError, ValueError, json.JSONDecodeError):
                item[key.replace("_json", "")] = None
        out.append(item)
    return out


def _render_overlay(
    pdf_path: Path,
    *,
    page_index: int,
    annotations: list[Any],
    out_path: Path,
    views: list[dict[str, Any]] | None = None,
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
        for view in views or ():
            region = view.get("region")
            if region:
                xs.extend([region[0], region[2]])
                ys.extend([region[1], region[3]])
            heading_bbox = view.get("heading_bbox")
            if heading_bbox:
                xs.extend([heading_bbox[0], heading_bbox[2]])
                ys.extend([heading_bbox[1], heading_bbox[3]])
        if not xs or not ys:
            return
        clip = fitz.Rect(min(xs) - 25, min(ys) - 25, max(xs) + 25, max(ys) + 25)
        for view in views or ():
            region = view.get("region")
            heading_bbox = view.get("heading_bbox")
            label = str(view.get("heading") or "?")
            scales = ",".join(f"1:{value}" for value in (view.get("applicable_scales") or []))
            if region:
                page.draw_rect(
                    fitz.Rect(*region), color=(0.0, 0.55, 0.55), width=0.9
                )
            if heading_bbox:
                page.draw_rect(
                    fitz.Rect(*heading_bbox), color=(0.55, 0.1, 0.65), width=0.9
                )
                page.insert_text(
                    (heading_bbox[0], max(0.0, heading_bbox[1] - 3.0)),
                    f"{label} {scales}",
                    fontsize=7.0,
                    color=(0.4, 0.05, 0.5),
                )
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
    parser.add_argument(
        "--baseline-db",
        default=None,
        help="optional earlier bim_review.sqlite3 for status/scale transitions",
    )
    args = parser.parse_args(argv)

    db_path = Path(args.db).expanduser().resolve()
    if not db_path.exists():
        raise SystemExit(f"database not found: {db_path}")
    conn = _connect(db_path)
    try:
        summary, per_page = _summary(conn, from_db=args.from_db)
        if args.baseline_db:
            baseline_path = Path(args.baseline_db).expanduser().resolve()
            if not baseline_path.exists():
                raise SystemExit(f"baseline database not found: {baseline_path}")
            baseline_conn = _connect(baseline_path)
            try:
                baseline_run = baseline_conn.execute(
                    "SELECT run_id FROM runs ORDER BY created_at DESC LIMIT 1"
                ).fetchone()
                baseline_run_id = str(baseline_run["run_id"]) if baseline_run else ""
                summary["transitions"] = _transitions(
                    _persisted(conn, str(summary["run_id"])),
                    _persisted(baseline_conn, baseline_run_id),
                )
            finally:
                baseline_conn.close()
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
            for page in _pages(conn, str(summary["run_id"])):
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
                    scale=_identity_scale(conn, str(summary["run_id"]), uid),
                )
                out_path = Path(args.overlay_dir) / f"{page['rel_path']}.png"
                _render_overlay(
                    root / str(page["rel_path"]),
                    page_index=int(page["page_index"]),
                    annotations=list(detection.annotations),
                    out_path=out_path,
                    views=_views(conn, str(summary["run_id"]), uid),
                )
                print(f"overlay: {out_path}")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
