"""Phase 4E.4 §4 — versioned, read-only Drawing Evidence Locator contract.

This module turns the persisted Phase 3 findings and Phase 4 visual comparisons
into a stable, versioned JSON document that the future Tauri PDF viewer can
consume to show *exactly where* on which drawing an item of evidence lives — and
to open **both sides** of a cross-drawing finding.

Design guarantees
-----------------
* **Read-only.** It never writes to the database or the drawings.
* **No invented coordinates.** A bounding rectangle is emitted only when one was
  really recorded; otherwise ``rect`` is ``null`` and the location is reported as
  approximate or sheet-only.
* **Exactness is explicit.** A location is ``exact`` only when its geometry comes
  from the native PDF text layer (a Phase 1 text span or a Phase 2 reference /
  marker bounding box). Model-estimated positions are always ``approximate`` and
  are visibly distinguished; a drawing with no coordinates is ``sheet_only``.
* **All evidence is preserved.** Every persisted evidence row for a finding is
  emitted; ``source`` / ``target`` hold the deterministic *primary* location and
  ``source_locations`` / ``target_locations`` hold every location including the
  primary. Nothing is dropped, merged or deduplicated.
* **Provenance and confidence** are recorded per location.

The document is a pure function of the database; two calls with the same data
produce identical geometry (the timestamp aside).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from .constants import DIM_BASIS_MODEL_LOCALIZED
from .findings_store import FindingsStore
from .index_store import IndexStore
from .storage import Database
from .visual_store import page_file_index

CONTRACT_TYPE = "bim_review_engine.drawing_evidence"
CONTRACT_VERSION = "1.1.0"

# Location status vocabulary.
STATUS_EXACT = "exact"
STATUS_APPROXIMATE = "approximate"
STATUS_SHEET_ONLY = "sheet_only"

EXACTNESS_POLICY = (
    "exact = geometry from the native PDF text layer (Phase 1 text span or Phase 2 "
    "reference/marker bounding box); approximate = model-estimated or point-only "
    "location; sheet_only = the drawing/page is known but no coordinates were "
    "recorded. Coordinates are never invented. Every recorded evidence row is "
    "emitted: source/target are the primary location, source_locations/"
    "target_locations contain all of them."
)


def _loads(value):
    if not value:
        return None
    try:
        return json.loads(value)
    except Exception:
        return None


def _rect(x0, y0, x1, y1):
    if x0 is None or y0 is None or x1 is None or y1 is None:
        return None
    x0, y0, x1, y1 = float(x0), float(y0), float(x1), float(y1)
    return {
        "x0": min(x0, x1), "y0": min(y0, y1),
        "x1": max(x0, x1), "y1": max(y0, y1),
        "width": abs(x1 - x0), "height": abs(y1 - y0),
    }


def _point(rect: dict | None) -> dict | None:
    if not rect:
        return None
    return {"x": (rect["x0"] + rect["x1"]) / 2.0, "y": (rect["y0"] + rect["y1"]) / 2.0}


def _frame(meta: dict | None) -> dict:
    if not meta:
        return {}
    return {
        "cropbox": [meta.get("crop_x0"), meta.get("crop_y0"),
                    meta.get("crop_x1"), meta.get("crop_y1")],
        "mediabox": [meta.get("media_x0"), meta.get("media_y0"),
                     meta.get("media_x1"), meta.get("media_y1")],
        "page_rect": [meta.get("rect_x0"), meta.get("rect_y0"),
                      meta.get("rect_x1"), meta.get("rect_y1")],
        "rotation": meta.get("rotation"),
        "coordinate_origin": "top-left",
        "coordinate_unit": "pt",
    }


def _pdf_ref(meta: dict | None) -> dict:
    if not meta:
        return {"rel_path": None, "content_sha256": None, "size_bytes": None,
                "available": False}
    return {
        "rel_path": meta.get("rel_path"),
        "content_sha256": meta.get("sha256"),
        "size_bytes": meta.get("size_bytes"),
        "available": bool(meta.get("rel_path") and meta.get("sha256")),
    }


def _native_span_exists(db: Database, page_uid, block_no, line_no, span_no) -> bool:
    if page_uid is None or block_no is None or line_no is None or span_no is None:
        return False
    row = db.conn.execute(
        "SELECT 1 FROM text_spans WHERE page_uid = ? AND block_no = ? AND line_no = ? "
        "AND span_no = ? LIMIT 1",
        (page_uid, block_no, line_no, span_no),
    ).fetchone()
    return row is not None


def _span_anchor(page_uid, block_no, line_no, span_no, anchor_key=None) -> dict | None:
    if page_uid is None:
        return None
    if block_no is None and line_no is None and span_no is None:
        return None
    return {
        "page_uid": page_uid,
        "block_no": block_no,
        "line_no": line_no,
        "span_no": span_no,
        "anchor_key": anchor_key,
    }


def _location_payload(
    *,
    rect: dict | None,
    status: str,
    reason: str,
    provenance: dict,
    source_text: str | None = None,
    span_anchor: dict | None = None,
    confidence: str | None = None,
    point: dict | None = None,
) -> dict:
    return {
        "status": status,
        "reason": reason,
        "rect": rect,
        "point": point if point is not None else _point(rect),
        "source_text": source_text,
        "native_span_anchor": span_anchor,
        "confidence": confidence,
        "provenance": provenance,
    }


def _side(
    *,
    role: str,
    drawing_identifier: str | None,
    page_uid: str | None,
    evidence_id=None,
    meta: dict | None,
    location: dict,
) -> dict:
    return {
        "role": role,
        "evidence_id": evidence_id,
        "drawing_identifier": drawing_identifier,
        "page_uid": page_uid,
        "page_index": (meta or {}).get("page_index"),
        "pdf": _pdf_ref(meta),
        "frame": _frame(meta),
        "location": location,
    }


# ---------------------------------------------------------------------------
# Phase 3 findings
# ---------------------------------------------------------------------------


def _phase3_sides(db, index, evidence_rows, side) -> list[dict]:
    """One side object per persisted evidence row for ``side`` (all preserved)."""
    out: list[dict] = []
    for row in evidence_rows:
        if row["side"] != side:
            continue
        page_uid = row["page_uid"]
        meta = index.get(page_uid)
        rect = _rect(row["x0"], row["y0"], row["x1"], row["y1"])
        span_ok = _native_span_exists(
            db, page_uid, row["block_no"], row["line_no"], row["span_no"]
        )
        if rect is None:
            status, reason = STATUS_SHEET_ONLY, "no coordinates recorded for this evidence"
        elif span_ok:
            status, reason = STATUS_EXACT, "bbox re-verified against the native text span"
        else:
            status, reason = STATUS_EXACT, "bbox recorded from the native PDF text layer"
        anchor = _span_anchor(page_uid, row["block_no"], row["line_no"], row["span_no"],
                              row["anchor_key"])
        location = _location_payload(
            rect=rect, status=status, reason=reason,
            provenance={
                "origin": "phase3_finding_evidence",
                "evidence_id": row["evidence_id"],
                "reference_id": row["reference_id"],
                "marker_id": row["marker_id"],
                "native_span_verified": span_ok,
            },
            source_text=row["anchor_text"],
            span_anchor=anchor,
        )
        out.append(_side(
            role=side, drawing_identifier=row["target_identifier"] or None, page_uid=page_uid,
            evidence_id=row["evidence_id"], meta=meta, location=location,
        ))
    return out


def build_finding_evidence(
    db: Database, run_id: str, finding_id: int, *, index: dict[str, dict] | None = None
) -> dict:
    """Build the evidence contract for one Phase 3 finding (both sides, all rows)."""
    fstore = FindingsStore(db)
    f = fstore.get_finding(finding_id)
    if f is None:
        raise KeyError(f"finding not found: {finding_id}")
    if index is None:
        index = page_file_index(db, run_id)
    evidence = fstore.get_evidence(finding_id)
    drawings = fstore.get_finding_drawings(finding_id)
    source_locations = _phase3_sides(db, index, evidence, "source")
    target_locations = _phase3_sides(db, index, evidence, "target")
    links = [
        {
            "relation": d["relation"],
            "drawing_identifier": d["drawing_identifier"],
            "page_uid": d["page_uid"],
            "rel_path": d["rel_path"],
        }
        for d in drawings
    ]
    return {
        "origin": "phase3_finding",
        "finding": {
            "kind": "phase3_finding",
            "id": int(finding_id),
            "fingerprint": f["finding_fingerprint"],
            "category": f["category"],
            "severity": f["severity"],
            "confidence": f["confidence"],
            "review_status": f["review_status"],
            "source_identifier": f["source_identifier"],
            "title_is": f["title_is"],
        },
        # Primary location = first evidence row in the deterministic
        # (side, ordinal, evidence_id) order; kept for backward compatibility.
        "source": source_locations[0] if source_locations else None,
        "target": target_locations[0] if target_locations else None,
        # Every recorded location (the primary is included first).
        "source_locations": source_locations,
        "target_locations": target_locations,
        "linked_drawings": links,
    }


# ---------------------------------------------------------------------------
# Visual findings and cross-drawing comparisons
# ---------------------------------------------------------------------------


def _visual_observation_side(db, index, obs_row) -> dict | None:
    if obs_row is None:
        return None
    page_uid = obs_row["page_uid"]
    meta = index.get(page_uid)
    rect = _rect(obs_row["pdf_x0"], obs_row["pdf_y0"], obs_row["pdf_x1"], obs_row["pdf_y1"])
    explicit_point = None
    if rect is None and obs_row["pdf_x0"] is not None and obs_row["pdf_y0"] is not None:
        explicit_point = {"x": float(obs_row["pdf_x0"]), "y": float(obs_row["pdf_y0"])}
    if rect is None and explicit_point is None:
        status, reason = STATUS_SHEET_ONLY, "model did not report a location"
    else:
        status, reason = STATUS_APPROXIMATE, (
            "model-estimated position; not corroborated against the native text layer"
        )
    return _side(
        role=obs_row["comparison_role"] or "source",
        drawing_identifier=obs_row["source_identifier"] or obs_row["target_identifier"],
        page_uid=page_uid, evidence_id=obs_row["observation_id"], meta=meta,
        location=_location_payload(
            rect=rect, status=status, reason=reason, point=explicit_point,
            provenance={
                "origin": "visual_observation",
                "observation_id": obs_row["observation_id"],
                "observation_type": obs_row["observation_type"],
                "validation_status": obs_row["validation_status"],
                "render_kind": (_loads(obs_row["comparison_json"]) or {}).get(
                    "structured", {}).get("render_kind"),
            },
            source_text=obs_row["text_seen"] or obs_row["evidence_text"],
            confidence=obs_row["confidence"],
        ),
    )


def _comparison_anchor_side(
    *, role: str, page_uid: str | None, anchor: dict,
    drawing_identifier: str | None, meta: dict | None,
) -> dict:
    """A V2 dimension-comparison anchor (point + source-grounded provenance).

    The V2 deterministic comparator stores a point (``pdf_x``/``pdf_y``) and the
    reading's basis, unit basis and datum in ``source_region_json``. A point is
    never promoted to a verified bounding box: the location is reported as
    ``approximate`` (point-only), and a model-localized anchor keeps that fact in
    its provenance. An AI-estimated coordinate is therefore never presented as
    native verified text.
    """
    x = anchor.get("pdf_x")
    y = anchor.get("pdf_y")
    try:
        x = float(x)
        y = float(y)
    except (TypeError, ValueError):
        x = y = None
    basis = str(anchor.get("basis") or "")
    approximate = bool(anchor.get("approximate")) or basis == DIM_BASIS_MODEL_LOCALIZED
    if x is not None and y is not None:
        status = STATUS_APPROXIMATE
        reason = (
            "model-estimated position; not corroborated against the native text layer"
            if approximate
            else "native text anchor point; point-only (no verified bounding box)"
        )
        point = {"x": x, "y": y}
    else:
        status = STATUS_SHEET_ONLY
        reason = "no coordinates recorded for this comparison side"
        point = None
    return _side(
        role=role,
        drawing_identifier=drawing_identifier,
        page_uid=page_uid,
        meta=meta,
        location=_location_payload(
            rect=None,
            status=status,
            reason=reason,
            point=point,
            provenance={
                "origin": "v2_dimension_comparison_anchor",
                "basis": basis or None,
                "unit_basis": anchor.get("unit_basis"),
                "datum": anchor.get("datum"),
                "validation_status": anchor.get("validation_status"),
                "approximate": approximate,
            },
            source_text=anchor.get("raw_value"),
        ),
    )


def _comparison_region_side(db, index, *, role, page_uid, region, drawing_identifier) -> dict:
    """Build a side for a comparison region (Phase 2 reference bbox or anchor)."""
    meta = index.get(page_uid)
    rect = None
    source_text = None
    native_verified = False
    reference_id = None
    if region and isinstance(region.get("evidence"), dict):
        return _comparison_anchor_side(
            role=role, page_uid=page_uid, anchor=region["evidence"],
            drawing_identifier=drawing_identifier, meta=meta,
        )
    if region:
        reference_id = region.get("reference_id")
    if reference_id is not None:
        ref = db.conn.execute(
            'SELECT x0, y0, x1, y1, raw_identifier FROM "references" WHERE reference_id = ?',
            (reference_id,),
        ).fetchone()
        if ref is not None:
            rect = _rect(ref["x0"], ref["y0"], ref["x1"], ref["y1"])
            source_text = ref["raw_identifier"]
            native_verified = rect is not None
    if rect is not None and native_verified:
        status, reason = STATUS_EXACT, "Phase 2 reference bounding box (native text layer)"
        explicit_point = None
    elif region and region.get("anchor_x") is not None:
        status, reason = STATUS_APPROXIMATE, (
            "point anchor from Phase 2 evidence; no verified bounding box"
        )
        explicit_point = {"x": float(region["anchor_x"]), "y": float(region["anchor_y"])}
    else:
        status, reason = STATUS_SHEET_ONLY, "no reliable location for this side"
        explicit_point = None
    return _side(
        role=role, drawing_identifier=drawing_identifier, page_uid=page_uid,
        evidence_id=reference_id, meta=meta,
        location=_location_payload(
            rect=rect, status=status, reason=reason, point=explicit_point,
            provenance={
                "origin": "visual_comparison_region",
                "reference_id": reference_id,
                "region_basis": (region or {}).get("basis"),
                "region_verified": bool((region or {}).get("verified")),
            },
            source_text=source_text,
        ),
    )


def build_comparison_side(
    db: Database,
    *,
    role: str,
    page_uid: str | None,
    region: dict | None,
    drawing_identifier: str | None,
    index: dict[str, dict] | None = None,
    run_id: str | None = None,
) -> dict | None:
    """One comparison side through the canonical evidence-location contract.

    Used by the review contract to expose the *same* navigable evidence object
    the drawing workspace already understands, without a parallel locator.
    ``run_id`` is only needed when the caller does not pass a page/file index.
    """
    if not page_uid:
        return None
    if index is None:
        if not run_id:
            return None
        index = page_file_index(db, run_id)
    return _comparison_region_side(
        db, index, role=role, page_uid=page_uid, region=region or {},
        drawing_identifier=drawing_identifier,
    )


def build_comparison_evidence(
    db: Database, visual_run_id: str, *, index: dict[str, dict] | None = None
) -> list[dict]:
    """Both sides of every cross-drawing comparison in a visual run."""
    index_store = IndexStore(db)
    items: list[dict] = []
    rows = db.conn.execute(
        "SELECT * FROM visual_comparisons WHERE visual_run_id = ? ORDER BY comparison_id",
        (visual_run_id,),
    ).fetchall()
    if not rows:
        return items
    run_id = rows[0]["run_id"]
    if index is None:
        index = page_file_index(db, run_id)
    for c in rows:
        source = _comparison_region_side(
            db, index, role="source", page_uid=c["source_page_uid"],
            region=_loads(c["source_region_json"]),
            drawing_identifier=_drawing_id(index_store, run_id, c["source_page_uid"]),
        )
        target = _comparison_region_side(
            db, index, role="target", page_uid=c["target_page_uid"],
            region=_loads(c["target_region_json"]),
            drawing_identifier=_drawing_id(index_store, run_id, c["target_page_uid"]),
        )
        items.append({
            "origin": "visual_comparison",
            "finding": {
                "kind": "visual_comparison",
                "id": c["comparison_id"],
                "visual_run_id": visual_run_id,
                "comparison_type": c["comparison_type"],
                "deterministic_outcome": c["deterministic_outcome"],
                "disagreement_status": c["disagreement_status"],
                "comparison_state": c["comparison_state"],
                "review_status": "unreviewed",
            },
            "source": source,
            "target": target,
            "source_locations": [source],
            "target_locations": [target],
            "linked_drawings": [],
        })
    return items


def _drawing_id(index_store: IndexStore, run_id, page_uid):
    if not page_uid:
        return None
    ident = index_store.get_identity_for_page(run_id, page_uid)
    return ident["full_identifier"] if ident else None


def build_visual_finding_evidence(
    db: Database, visual_finding_id: int, *, index: dict[str, dict] | None = None
) -> dict:
    """Evidence contract for one visually discovered finding (all locations)."""
    store_row = db.conn.execute(
        "SELECT * FROM visual_findings WHERE visual_finding_id = ?", (visual_finding_id,)
    ).fetchone()
    if store_row is None:
        raise KeyError(f"visual finding not found: {visual_finding_id}")
    run_id = store_row["run_id"]
    if index is None:
        index = page_file_index(db, run_id)
    obs = None
    if store_row["observation_id"]:
        obs = db.conn.execute(
            "SELECT * FROM visual_observations WHERE observation_id = ?",
            (store_row["observation_id"],),
        ).fetchone()
    source_locations: list[dict] = []
    if obs is not None:
        side = _visual_observation_side(db, index, obs)
        if side is not None:
            source_locations.append(side)
    if not source_locations and store_row["source_page_uid"]:
        source_locations.append(_side(
            role="source", drawing_identifier=store_row["source_identifier"],
            page_uid=store_row["source_page_uid"], meta=index.get(store_row["source_page_uid"]),
            location=_location_payload(
                rect=None, status=STATUS_SHEET_ONLY,
                reason="no coordinate evidence recorded for this visual finding",
                provenance={"origin": "visual_finding", "observation_id": None},
                confidence=store_row["confidence"],
            ),
        ))
    target_locations: list[dict] = []
    targets = _loads(store_row["target_page_uids_json"]) or []
    target_ids = _loads(store_row["target_identifiers_json"]) or []
    for i, tp in enumerate(targets):
        target_locations.append(_side(
            role="target",
            drawing_identifier=target_ids[i] if i < len(target_ids) else None,
            page_uid=tp, meta=index.get(tp),
            location=_location_payload(
                rect=None, status=STATUS_SHEET_ONLY,
                reason="target drawing identified without a verified location",
                provenance={"origin": "visual_finding_target"},
            ),
        ))
    return {
        "origin": "visual_finding",
        "finding": {
            "kind": "visual_finding",
            "id": int(visual_finding_id),
            "fingerprint": store_row["fingerprint"],
            "category": store_row["category"],
            "severity": store_row["severity"],
            "confidence": store_row["confidence"],
            "review_status": store_row["review_status"],
            "source_identifier": store_row["source_identifier"],
            "title_is": store_row["title_is"],
        },
        "source": source_locations[0] if source_locations else None,
        "target": target_locations[0] if target_locations else None,
        "source_locations": source_locations,
        "target_locations": target_locations,
        "linked_drawings": [],
    }


def _visual_run_ids(db: Database, run_id: str, visual_run_id: str | None) -> list[str]:
    if visual_run_id:
        return [visual_run_id]
    return [
        r["visual_run_id"]
        for r in db.conn.execute(
            "SELECT visual_run_id FROM visual_runs WHERE run_id = ? "
            "ORDER BY started_at, visual_run_id",
            (run_id,),
        ).fetchall()
    ]


def build_evidence_document(
    db: Database, run_id: str, *, visual_run_id: str | None = None,
    include_phase3: bool = True, include_visual: bool = True,
) -> dict:
    """The full, versioned evidence-locator document for a run.

    The page/file index is built exactly once and reused for every finding.
    """
    index = page_file_index(db, run_id)
    items: list[dict] = []
    if include_phase3:
        for f in FindingsStore(db).list_findings(run_id):
            items.append(build_finding_evidence(db, run_id, int(f["finding_id"]), index=index))
    if include_visual:
        for vrid in _visual_run_ids(db, run_id, visual_run_id):
            for vf in db.conn.execute(
                "SELECT visual_finding_id FROM visual_findings WHERE visual_run_id = ? "
                "ORDER BY visual_finding_id",
                (vrid,),
            ).fetchall():
                items.append(build_visual_finding_evidence(
                    db, int(vf["visual_finding_id"]), index=index))
            items.extend(build_comparison_evidence(db, vrid, index=index))
    return {
        "contract": CONTRACT_TYPE,
        "contract_version": CONTRACT_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "visual_run_id": visual_run_id,
        "visual_run_scope": "explicit" if visual_run_id else "all_passes",
        "exactness_policy": EXACTNESS_POLICY,
        "coordinate_frame": {
            "origin": "top-left", "unit": "pt",
            "note": "PDF points; mm = pt * 25.4 / 72. Viewer applies CropBox/rotation.",
        },
        "counts": _document_counts(items),
        "items": items,
    }


def _document_counts(items: list[dict]) -> dict:
    exact = approximate = sheet_only = 0
    locations = 0
    for item in items:
        for key in ("source_locations", "target_locations"):
            for side in item.get(key, []) or []:
                locations += 1
                status = (side.get("location") or {}).get("status")
                if status == STATUS_EXACT:
                    exact += 1
                elif status == STATUS_APPROXIMATE:
                    approximate += 1
                elif status == STATUS_SHEET_ONLY:
                    sheet_only += 1
    return {
        "items": len(items),
        "locations": locations,
        "exact": exact,
        "approximate": approximate,
        "sheet_only": sheet_only,
    }


__all__ = [
    "CONTRACT_TYPE",
    "CONTRACT_VERSION",
    "STATUS_EXACT",
    "STATUS_APPROXIMATE",
    "STATUS_SHEET_ONLY",
    "EXACTNESS_POLICY",
    "build_finding_evidence",
    "build_visual_finding_evidence",
    "build_comparison_side",
    "build_comparison_evidence",
    "build_evidence_document",
]
