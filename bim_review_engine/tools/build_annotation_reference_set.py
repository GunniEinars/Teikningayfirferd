"""Build a source-grounded, reviewer-facing annotation reference set.

This tool is a development aid. It samples *diverse* persisted annotation
evidence (including cases the engine currently refuses, marks ambiguous or
cannot assign to a view), renders the real PDF regions for each case, and emits
a standalone review page plus a machine-readable case file.

The output contains drawing content. Always write it outside Git.

The generated labels are intentionally empty. A developer or software reviewer
may fill them, but they remain explicitly provisional until a qualified
engineer confirms the source evidence. The tool never fabricates approval.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import random
import sqlite3
import sys
import zlib
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bim_engine.dimension_annotations import DIMENSION_ANNOTATION_VERSION  # noqa: E402

try:
    import fitz  # type: ignore
except Exception:  # pragma: no cover
    fitz = None  # type: ignore[assignment]


def _connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _decode(row: sqlite3.Row, key: str) -> Any:
    raw = row[key] if key in row.keys() else None
    try:
        return json.loads(raw) if raw else None
    except (TypeError, ValueError, json.JSONDecodeError):
        return None


def _category(item: dict[str, Any], page_views: list[dict[str, Any]]) -> str:
    if item.get("stage") == "note_bound_local_detail":
        return "note_bound"
    if item.get("linkage"):
        return "s2_linked"
    if item.get("status") == "observed":
        return "observed"
    if item.get("status") == "refused":
        return "refused"
    if item.get("view_assignment") == "unknown":
        return "unknown_view"
    if item.get("view_assignment") in ("ambiguous_local", "ambiguous_frame"):
        return "ambiguous_scale"
    if item.get("status") == "ambiguous":
        return "ambiguous_geometry"
    if len(page_views) > 1:
        return "supported_multi_view"
    return "supported_single_view"


def _page_rows(conn: sqlite3.Connection, run_id: str) -> dict[str, dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT p.page_uid, p.page_index, p.width_pt, p.height_pt,
               rf.rel_path
        FROM pages p
        JOIN page_geometry pg ON pg.page_uid = p.page_uid
        JOIN run_pages rp ON rp.page_uid = p.page_uid AND rp.run_id = ?
        JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        """,
        (run_id,),
    ).fetchall()
    return {str(row["page_uid"]): dict(row) for row in rows}


def _views(conn: sqlite3.Connection, run_id: str) -> dict[str, list[dict[str, Any]]]:
    try:
        rows = conn.execute(
            "SELECT * FROM drawing_views WHERE run_id = ? ORDER BY page_uid, view_index",
            (run_id,),
        ).fetchall()
    except sqlite3.OperationalError:
        return {}
    out: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        item = dict(row)
        for key in (
            "heading_bbox_json", "region_json", "scale_declarations_json",
            "applicable_scales_json", "references_json", "evidence_json",
        ):
            raw = item.pop(key, None)
            try:
                item[key.replace("_json", "")] = json.loads(raw) if raw else None
            except (TypeError, ValueError, json.JSONDecodeError):
                item[key.replace("_json", "")] = None
        out.setdefault(str(item["page_uid"]), []).append(item)
    return out


def _selected(
    conn: sqlite3.Connection, run_id: str, limit: int, seed: int
) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM dimension_annotations WHERE run_id = ? ORDER BY page_uid, annotation_key",
        (run_id,),
    ).fetchall()
    pages = _page_rows(conn, run_id)
    views = _views(conn, run_id)
    items: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        uid = str(item["page_uid"])
        page = pages.get(uid)
        if page is None:
            continue
        for key in (
            "text_bbox_json", "termination_json", "alternatives_json",
            "association_json", "note_binding_json", "linkage_json",
            "evidence_json", "applicable_scales_json",
        ):
            raw = item.pop(key, None)
            try:
                item[key.replace("_json", "")] = json.loads(raw) if raw else None
            except (TypeError, ValueError, json.JSONDecodeError):
                item[key.replace("_json", "")] = None
        item["page"] = page
        item["views"] = views.get(uid, [])
        item["category"] = _category(item, item["views"])
        items.append(item)
    rng = random.Random(seed)
    by_category: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        by_category.setdefault(item["category"], []).append(item)
    for bucket in by_category.values():
        rng.shuffle(bucket)
    order = sorted(by_category, key=lambda key: (-len(by_category[key]), key))
    picked: list[dict[str, Any]] = []
    while len(picked) < limit and any(by_category.values()):
        for key in order:
            bucket = by_category.get(key) or []
            if bucket and len(picked) < limit:
                picked.append(bucket.pop())
    rng.shuffle(picked)
    return picked


def _box(annotation: dict[str, Any]) -> list[float]:
    xs: list[float] = []
    ys: list[float] = []
    tb = annotation.get("text_bbox") or [0, 0, 0, 0]
    xs.extend([tb[0], tb[2]])
    ys.extend([tb[1], tb[3]])
    if annotation.get("boundaries") and annotation.get("dimension_line") is not None:
        if annotation.get("orientation") == "H":
            xs.extend(annotation["boundaries"])
            ys.extend([annotation["dimension_line"]] * 2)
        else:
            ys.extend(annotation["boundaries"])
            xs.extend([annotation["dimension_line"]] * 2)
    association = annotation.get("association") or {}
    footprint = association.get("footprint")
    if footprint:
        xs.extend([footprint[0], footprint[2]])
        ys.extend([footprint[1], footprint[3]])
    note = (annotation.get("note_binding") or {}).get("note_bbox")
    if note:
        xs.extend([note[0], note[2]])
        ys.extend([note[1], note[3]])
    if not xs:
        return [0.0, 0.0, 200.0, 200.0]
    return [min(xs), min(ys), max(xs), max(ys)]


def _draw_case(page: "fitz.Page", annotation: dict[str, Any]) -> None:
    tb = annotation.get("text_bbox")
    if tb:
        page.draw_rect(fitz.Rect(*tb), color=(0.1, 0.35, 0.9), width=0.8)
    line = annotation.get("dimension_line")
    boundaries = annotation.get("boundaries")
    if line is not None and boundaries:
        b0, b1 = boundaries
        if annotation.get("orientation") == "H":
            page.draw_line((b0, line), (b1, line), color=(0.85, 0.1, 0.1), width=0.9)
            page.draw_line((b0, line - 2), (b0, line + 2), color=(0, 0.55, 0), width=0.9)
            page.draw_line((b1, line - 2), (b1, line + 2), color=(0, 0.55, 0), width=0.9)
        else:
            page.draw_line((line, b0), (line, b1), color=(0.85, 0.1, 0.1), width=0.9)
            page.draw_line((line - 2, b0), (line + 2, b0), color=(0, 0.55, 0), width=0.9)
            page.draw_line((line - 2, b1), (line + 2, b1), color=(0, 0.55, 0), width=0.9)
    footprint = (annotation.get("association") or {}).get("footprint")
    if footprint:
        page.draw_rect(fitz.Rect(*footprint), color=(0.9, 0.45, 0), width=0.9)
    note = (annotation.get("note_binding") or {}).get("note_bbox")
    if note:
        page.draw_rect(fitz.Rect(*note), color=(0.55, 0.1, 0.65), width=0.9)


def _render_case(
    pdf_path: Path,
    page_index: int,
    annotation: dict[str, Any],
    views: list[dict[str, Any]],
    out_dir: Path,
    case_id: str,
) -> tuple[str, str | None]:
    if fitz is None:
        raise SystemExit("PyMuPDF is required for reference-set rendering")
    doc = fitz.open(str(pdf_path))
    try:
        page = doc.load_page(page_index)
        box = _box(annotation)
        clip = fitz.Rect(box[0] - 80, box[1] - 80, box[2] + 80, box[3] + 80)
        clip = clip & page.rect
        _draw_case(page, annotation)
        pix = page.get_pixmap(matrix=fitz.Matrix(3.2, 3.2), clip=clip, alpha=False)
        crop_path = out_dir / f"{case_id}-crop.png"
        pix.save(str(crop_path))
        context_path: Path | None = None
        matching = [
            view for view in views
            if view.get("view_key") == annotation.get("view_key")
        ]
        if matching:
            view = matching[0]
            anchor = view.get("region") or view.get("heading_bbox") or box
            ctx = fitz.Rect(
                anchor[0] - 30, anchor[1] - 30, anchor[2] + 30, anchor[3] + 30
            ) & page.rect
            if view.get("region"):
                page.draw_rect(fitz.Rect(*view["region"]), color=(0, 0.55, 0.55), width=1.0)
            if view.get("heading_bbox"):
                page.draw_rect(fitz.Rect(*view["heading_bbox"]), color=(0.55, 0.1, 0.65), width=1.0)
            for declaration in view.get("scale_declarations") or ():
                bbox = declaration.get("bbox")
                if bbox:
                    page.draw_rect(fitz.Rect(*bbox), color=(0.85, 0.1, 0.1), width=1.0)
            if view.get("heading_bbox"):
                hb = view["heading_bbox"]
                page.insert_text(
                    (hb[0], max(0.0, hb[1] - 3.0)),
                    f"{view.get('heading') or '?'} "
                    + ",".join(f"1:{v}" for v in (view.get("applicable_scales") or [])),
                    fontsize=7.0,
                    color=(0.4, 0.05, 0.5),
                )
            pix = page.get_pixmap(matrix=fitz.Matrix(4.0, 4.0), clip=ctx, alpha=False)
            context_path = out_dir / f"{case_id}-view.png"
            pix.save(str(context_path))
        else:
            # No view was assigned. Show the local declaration neighborhood so
            # the reviewer can judge the ambiguity instead of guessing from the
            # annotation crop alone. This is context, not an asserted boundary.
            ctx = fitz.Rect(
                box[0] - 520, box[1] - 520, box[2] + 520, box[3] + 520
            ) & page.rect
            for view in views:
                anchor = view.get("region") or view.get("heading_bbox")
                if not anchor:
                    continue
                if (
                    anchor[2] < ctx.x0 or anchor[0] > ctx.x1
                    or anchor[3] < ctx.y0 or anchor[1] > ctx.y1
                ):
                    continue
                page.draw_rect(
                    fitz.Rect(*anchor), color=(0.0, 0.55, 0.55), width=0.9
                )
                for declaration in view.get("scale_declarations") or ():
                    bbox = declaration.get("bbox")
                    if bbox:
                        page.draw_rect(
                            fitz.Rect(*bbox), color=(0.85, 0.1, 0.1), width=0.9
                        )
                page.insert_text(
                    (anchor[0], max(0.0, anchor[1] - 3.0)),
                    f"{view.get('heading') or '?'} "
                    + ",".join(f"1:{v}" for v in (view.get("applicable_scales") or [])),
                    fontsize=7.0,
                    color=(0.4, 0.05, 0.5),
                )
            page.draw_rect(fitz.Rect(*box), color=(0.1, 0.35, 0.9), width=1.0)
            pix = page.get_pixmap(matrix=fitz.Matrix(2.2, 2.2), clip=ctx, alpha=False)
            context_path = out_dir / f"{case_id}-context.png"
            pix.save(str(context_path))
        return (crop_path.name, context_path.name if context_path else None)
    finally:
        doc.close()


def _case_json(item: dict[str, Any], crop: str, context: str | None) -> dict[str, Any]:
    return {
        "case_id": item["case_id"],
        "category": item["category"],
        "page_uid": item["page_uid"],
        "pdf_rel_path": item["page"]["rel_path"],
        "page_index": item["page"]["page_index"],
        "width_pt": item["page"]["width_pt"],
        "height_pt": item["page"]["height_pt"],
        "printed_text": item["printed_text"],
        "printed_value": item["printed_value"],
        "orientation": item["orientation"],
        "text_bbox": item["text_bbox"],
        "dimension_line": item.get("dimension_line"),
        "boundaries": item.get("boundaries"),
        "span_pt": item.get("span_pt"),
        "declared_scale_denominator": item.get("declared_scale_denominator"),
        "scale_agreement": item.get("scale_agreement"),
        "engine_status": item.get("status"),
        "engine_stage": item.get("stage"),
        "engine_view_assignment": item.get("view_assignment"),
        "engine_view_scale_status": item.get("view_scale_status"),
        "engine_scale_authority": item.get("scale_authority"),
        "engine_applicable_scales": item.get("applicable_scales") or [],
        "engine_unit": item.get("printed_unit"),
        "engine_unit_status": item.get("unit_status"),
        "engine_annotation_kind": item.get("annotation_kind"),
        "engine_property_status": item.get("property_status"),
        "engine_reason": item.get("reason"),
        "engine_view_evidence": (item.get("evidence") or {}).get("view"),
        "view": next(
            (
                {
                    "view_key": view.get("view_key"),
                    "heading": view.get("heading"),
                    "scope_kind": view.get("scope_kind"),
                    "region_basis": view.get("region_basis"),
                    "applicable_scales": view.get("applicable_scales") or [],
                    "scale_status": view.get("scale_status"),
                }
                for view in item["views"]
                if view.get("view_key") == item.get("view_key")
            ),
            None,
        ),
        "crop_rel_path": f"crops/{crop}",
        "view_crop_rel_path": f"crops/{context}" if context else None,
        "held_out": (
            int(hashlib.sha256(item["case_id"].encode()).hexdigest()[:8], 16) % 4 == 0
        ),
        "label_status": "unreviewed",
        "reviewer_label": None,
        "reviewer_correction": None,
        "reviewer_notes": None,
    }


def _html(cases: list[dict[str, Any]], out_dir: Path) -> str:
    cards: list[str] = []
    for case in cases:
        def image(rel: str | None, alt: str) -> str:
            if not rel:
                return ""
            path = out_dir / rel
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            return (
                f'<figure><img src="data:image/png;base64,{data}" alt="{html.escape(alt)}">'
                f"<figcaption>{html.escape(alt)}</figcaption></figure>"
            )
        cards.append(
            f"""
<section class="case" data-case="{html.escape(case['case_id'])}">
  <h2>{html.escape(case['case_id'])} · {html.escape(case['category'])}</h2>
  <p class="meta">{html.escape(case['pdf_rel_path'])} · page {case['page_index']} ·
     printed <strong>{html.escape(str(case['printed_text']))}</strong> · {html.escape(case['orientation'])}</p>
  <p class="meta">engine: {html.escape(str(case['engine_status']))} ·
     view: {html.escape(str(case['engine_view_assignment']))} ·
     scale: {html.escape(str(case['declared_scale_denominator']))} ·
     unit: {html.escape(str(case['engine_unit']))} / {html.escape(str(case['engine_unit_status']))}</p>
  <p class="reason">{html.escape(str(case['engine_reason']))}</p>
  <div class="images">{image(case['crop_rel_path'], 'annotation crop')}{image(case['view_crop_rel_path'], 'view declaration')}</div>
  <div class="decision">
    <fieldset><legend>Er þetta raunveruleg vídd í upprunateikningunni?</legend>
      <label><input type="radio" name="{case['case_id']}-source" value="yes"> Já</label>
      <label><input type="radio" name="{case['case_id']}-source" value="no"> Nei</label>
      <label><input type="radio" name="{case['case_id']}-source" value="unsure"> Óvíst</label>
    </fieldset>
    <fieldset><legend>Er niðurstaða vélarinnar rétt?</legend>
    <label><input type="radio" name="{case['case_id']}-label" value="confirm"> Staðfesta</label>
    <label><input type="radio" name="{case['case_id']}-label" value="correct"> Leiðrétta</label>
    <label><input type="radio" name="{case['case_id']}-label" value="reject"> Hafna</label>
    <label><input type="radio" name="{case['case_id']}-label" value="unsure"> Óvíst</label>
    </fieldset>
    <label>Leiðrétt gildi <input name="{case['case_id']}-value" placeholder="t.d. 500"></label>
    <label>Leiðréttur kvarði <input name="{case['case_id']}-scale" placeholder="t.d. 1:20"></label>
    <label>Leiðrétt sýn <input name="{case['case_id']}-view" placeholder="sýnarheiti"></label>
    <label>Athugasemd <textarea name="{case['case_id']}-notes" rows="2"></textarea></label>
  </div>
</section>"""
        )
    payload = (
        json.dumps(cases, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    return f"""<!doctype html>
<html lang="is"><head><meta charset="utf-8">
<title>Víddarmerkingar — vinnsluskrá til yfirferðar</title>
<style>
body{{font-family:system-ui,sans-serif;margin:0;background:#f4f4f4;color:#111}}
header{{position:sticky;top:0;background:#1f2937;color:#fff;padding:14px 22px;z-index:2}}
main{{max-width:1180px;margin:0 auto;padding:18px}}
.case{{background:#fff;border:1px solid #d1d5db;border-radius:10px;padding:16px;margin:0 0 18px}}
h2{{margin:0 0 6px;font-size:17px}} .meta{{margin:3px 0;color:#374151;font-size:13px}}
.reason{{margin:8px 0;color:#6b7280;font-size:12px}}
.images{{display:flex;gap:12px;flex-wrap:wrap}} figure{{margin:0;max-width:560px}}
img{{max-width:100%;border:1px solid #9ca3af;border-radius:6px;background:#fff}}
figcaption{{font-size:11px;color:#6b7280}}
.decision{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:8px;margin-top:10px;font-size:13px}}
input[type=text],textarea{{width:100%;box-sizing:border-box}}
button{{font-size:15px;padding:8px 14px;border:0;border-radius:7px;background:#0f766e;color:#fff;cursor:pointer}}
.notice{{background:#fef3c7;border:1px solid #f59e0b;border-radius:8px;padding:10px 14px;margin:0 0 18px;font-size:13px}}
</style></head><body>
<header><strong>Víddarmerkingar — vinnsluskrá til yfirferðar</strong>
<button onclick="exportLabels()">Flytja út yfirferð (JSON)</button></header>
<main>
<p class="notice">Þessi skrá inniheldur raunverulegt teikningaefni og má ekki fara í Git.
Merkimiðar eru <strong>ekki</strong> staðfestir af verkfræðingi fyrr en sá sem hefur til þess
þekkingu staðfestir þá. Sjálfvirkur texti er tillaga, ekki staðfesting.</p>
<div id="cases">{''.join(cards)}</div>
</main>
<script>
const CASES = {payload};
const KEY = 'phase19-annotation-reference-labels-v1';
function read(){{
  const out = {{}};
  for (const c of CASES) {{
    const id = c.case_id;
    const label = document.querySelector(`input[name="${{id}}-label"]:checked`);
    const source = document.querySelector(`input[name="${{id}}-source"]:checked`);
    const val = document.querySelector(`input[name="${{id}}-value"]`);
    const scale = document.querySelector(`input[name="${{id}}-scale"]`);
    const view = document.querySelector(`input[name="${{id}}-view"]`);
    const notes = document.querySelector(`textarea[name="${{id}}-notes"]`);
    out[id] = {{reviewer_label: label ? label.value : null,
      source_valid_dimension: source ? source.value : null,
      correction_value: val ? val.value : '',
      correction_scale: scale ? scale.value : '',
      correction_view: view ? view.value : '',
      notes: notes ? notes.value : ''}};
  }}
  return out;
}}
function restore(){{
  const saved = JSON.parse(localStorage.getItem(KEY) || '{{}}');
  for (const [id, item] of Object.entries(saved)) {{
    if (item.reviewer_label) {{
      const el = document.querySelector(`input[name="${{id}}-label"][value="${{item.reviewer_label}}"]`);
      if (el) el.checked = true;
    }}
    if (item.source_valid_dimension) {{
      const el = document.querySelector(`input[name="${{id}}-source"][value="${{item.source_valid_dimension}}"]`);
      if (el) el.checked = true;
    }}
    for (const [field, value] of [['value', item.correction_value], ['scale', item.correction_scale], ['view', item.correction_view], ['notes', item.notes]]) {{
      const el = document.querySelector(`[name="${{id}}-${{field}}"]`);
      if (el && value) el.value = value;
    }}
  }}
}}
function exportLabels(){{
  const labels = read();
  localStorage.setItem(KEY, JSON.stringify(labels));
  const blob = new Blob([JSON.stringify({{
    label_status: 'developer_or_software_reviewer_provisional',
    engineer_confirmed: false,
    exported_at: new Date().toISOString(),
    labels
  }}, null, 2)], {{type: 'application/json'}});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'annotation-reference-labels.json';
  a.click();
}}
restore();
</script></body></html>"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--limit", type=int, default=80)
    parser.add_argument("--seed", type=int, default=20261018)
    args = parser.parse_args(argv)

    db_path = Path(args.db).expanduser().resolve()
    out_dir = Path(args.out_dir).expanduser().resolve()
    crops = out_dir / "crops"
    crops.mkdir(parents=True, exist_ok=True)
    conn = _connect(db_path)
    try:
        run = conn.execute("SELECT run_id, source_root FROM runs ORDER BY created_at DESC LIMIT 1").fetchone()
        if run is None:
            raise SystemExit("no run row")
        run_id = str(run["run_id"])
        source_root = Path(run["source_root"])
        items = _selected(conn, run_id, args.limit, args.seed)
        cases: list[dict[str, Any]] = []
        for index, item in enumerate(items, start=1):
            digest = hashlib.sha256(
                f"{item['page_uid']}|{item['annotation_key']}".encode()
            ).hexdigest()[:10]
            item["case_id"] = f"case-{index:03d}-{digest}"
            pdf_rel = str(item["page"]["rel_path"])
            pdf_path = (source_root / pdf_rel).resolve()
            try:
                pdf_path.relative_to(source_root.resolve())
            except ValueError:
                raise SystemExit(
                    f"source path escapes the run source root: {pdf_rel!r}"
                )
            crop, context = _render_case(
                pdf_path,
                int(item["page"]["page_index"]),
                item,
                item["views"],
                crops,
                item["case_id"],
            )
            cases.append(_case_json(item, crop, context))
        (out_dir / "reference_set.json").write_text(
            json.dumps(
                {
                    "run_id": run_id,
                    "source_root": str(source_root),
                    "sampling": "deterministic stratified sample by evidence category",
                    "seed": args.seed,
                    "engine_extractor_version": DIMENSION_ANNOTATION_VERSION,
                    "label_policy": (
                        "Labels are provisional developer/software-reviewer labels "
                        "until a qualified engineer confirms them on the source drawing."
                    ),
                    "cases": cases,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (out_dir / "review.html").write_text(_html(cases, out_dir), encoding="utf-8")
        (out_dir / "README.txt").write_text(
            "Reviewer workflow\n"
            "1. Open review.html in a browser.\n"
            "2. For each case, confirm/correct/reject the source evidence.\n"
            "3. Export the JSON labels; keep this directory outside Git.\n\n"
            "A developer/software reviewer label is provisional. It is not a\n"
            "qualified engineer's confirmation and must not be reported as one.\n",
            encoding="utf-8",
        )
        print(json.dumps({
            "cases": len(cases),
            "categories": {
                category: sum(1 for case in cases if case["category"] == category)
                for category in sorted({case["category"] for case in cases})
            },
            "out_dir": str(out_dir),
        }, indent=2))
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
