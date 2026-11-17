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
from .messages import cat_evidence as EVM
from .findings_store import FindingsStore
from .index_store import IndexStore
from .storage import Database
from .visual_store import page_file_index

CONTRACT_TYPE = "bim_review_engine.drawing_evidence"
#: 1.3.0 (EV-15B-8J): drawing identifiers come from the identity guard's
#: effective view; a rejected sheet number reads as no number.
CONTRACT_VERSION = "1.3.0"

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

#: Identity semantics for the evidence contract. A source-side marker or
#: reference is an observation *on the source drawing*; it is not an observation
#: on the target drawing. A target reference side is reference context unless
#: ``observed_evidence`` is true, in which case coordinates/evidence really were
#: recorded on the target page.
EVIDENCE_SEMANTICS = {
    "source_locations": (
        "Observed evidence on the actual source drawing(s): marker glyphs and "
        "reference text occurrences. drawing_identifier is the canonical identity "
        "of the page that contains the observation, never a marker label or the "
        "identifier the reference points at."
    ),
    "target_locations": (
        "Target-side entries. observed_evidence=true means real evidence on the "
        "target page. observed_evidence=false means reference context only: the "
        "referenced target drawing is identified (resolved PDF) or is explicitly "
        "missing/ambiguous (no PDF). No coordinates are invented for context."
    ),
    "target_references": (
        "One entry per referenced target identifier, kept separate from source "
        "drawings. Resolution status, the resolved target PDF (if any), and the "
        "source pages that contain the reference are reported. A missing target "
        "never borrows the source PDF."
    ),
}

_STATUS_RESOLVED = "resolved"
_STATUS_SELF = "resolved_self"
_STATUS_MISSING = "missing"
_STATUS_AMBIGUOUS = "ambiguous"
_STATUS_MALFORMED = "unresolved_malformed"
_STATUS_FOREIGN = "unresolved_foreign_project"
_STATUS_UNRESOLVED = "unresolved"

# EV-15B-2: the labels and reference-context notes render from the message
# catalogue; the Icelandic dictionaries keep their exact former bytes.
_RESOLUTION_LABELS = {
    _STATUS_RESOLVED: EVM.RESOLVED,
    _STATUS_SELF: EVM.SELF,
    _STATUS_MISSING: EVM.MISSING,
    _STATUS_AMBIGUOUS: EVM.AMBIGUOUS,
    _STATUS_MALFORMED: EVM.MALFORMED,
    _STATUS_FOREIGN: EVM.FOREIGN,
    _STATUS_UNRESOLVED: EVM.UNRESOLVED,
}
_RESOLUTION_LABEL_IS = {
    status: message().render("is") for status, message in _RESOLUTION_LABELS.items()
}
_NOTE_RESOLVED = EVM.NOTE_RESOLVED
_NOTE_MISSING = EVM.NOTE_MISSING
_NOTE_AMBIGUOUS = EVM.NOTE_AMBIGUOUS
_NOTE_MALFORMED = EVM.NOTE_MALFORMED
_NOTE_FOREIGN = EVM.NOTE_FOREIGN
_NOTE_SELF = EVM.NOTE_SELF
_NOTE_UNRESOLVED = EVM.NOTE_UNRESOLVED
_NOTE_TARGET_EXISTS = EVM.NOTE_TARGET_EXISTS


def _label(status: str, locale: str) -> str:
    message = _RESOLUTION_LABELS.get(status)
    return message().render(locale) if message else status


def _note_for_status(status: str) -> "object":
    return {
        _STATUS_MISSING: _NOTE_MISSING,
        _STATUS_AMBIGUOUS: _NOTE_AMBIGUOUS,
        _STATUS_MALFORMED: _NOTE_MALFORMED,
        _STATUS_FOREIGN: _NOTE_FOREIGN,
        _STATUS_SELF: _NOTE_SELF,
    }.get(status, _NOTE_UNRESOLVED)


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


def _identity_map(db: Database, run_id: str) -> dict[str, dict]:
    """Canonical drawing identity per page (read-only, deterministic).

    EV-15B-8J: read through the identity guard's effective view, so a sheet
    number the guard rejected is shown exactly like a page with no number. The
    existing precedence (highest confidence first, one row per page) is kept;
    only the sheet-number columns of a rejected row are blank.
    """
    from .identity_guard import effective_identity

    out: dict[str, dict] = {}
    for row in db.conn.execute(
        "SELECT * FROM drawing_identities WHERE run_id = ? "
        "ORDER BY page_uid, confidence DESC, rowid",
        (run_id,),
    ):
        effective = effective_identity(row)
        out.setdefault(
            effective["page_uid"],
            {
                "page_uid": effective["page_uid"],
                "full_identifier": effective["full_identifier"],
                "normalized_identifier": effective["normalized_identifier"],
                "agreement": effective["agreement"],
                "confidence": effective["confidence"],
            },
        )
    return out


def _page_drawing_identifier(
    identities: dict[str, dict] | None, page_uid: str | None, rel_path: str | None
) -> str | None:
    """The canonical drawing identity of the page that contains an observation.

    Never a marker label and never the identifier a reference points at. When no
    identity row exists (a legacy/partial run), the actual file name is used as
    the only non-invented fallback.
    """
    if page_uid and identities:
        row = identities.get(page_uid)
        if row and row.get("full_identifier"):
            return str(row["full_identifier"])
    if rel_path:
        name = str(rel_path).replace("\\", "/").rsplit("/", 1)[-1]
        return name[:-4] if name.lower().endswith(".pdf") else name
    return None


def _resolution_status(status: str | None, finding_class: str | None) -> str:
    """Normalise a stored reference status into explicit evidence vocabulary."""
    raw = str(status or "")
    if raw == "resolved_unique":
        return _STATUS_RESOLVED
    if raw == "resolved_self":
        return _STATUS_SELF
    if raw == "ambiguous":
        # R-D1 reports the reference's *structural* class (malformed / foreign /
        # missing). Its candidate set can still be a partial-match ambiguity; the
        # stored status is kept separately in stored_resolution_status.
        if finding_class == "malformed":
            return _STATUS_MALFORMED
        if finding_class == "foreign_typo":
            return _STATUS_FOREIGN
        if finding_class == "missing":
            return _STATUS_MISSING
        return _STATUS_AMBIGUOUS
    if raw in ("target_absent", "insufficient", ""):
        if finding_class == "malformed":
            return _STATUS_MALFORMED
        if finding_class == "foreign_typo":
            return _STATUS_FOREIGN
        if raw == "target_absent" or finding_class == "missing":
            return _STATUS_MISSING
        return _STATUS_UNRESOLVED
    return raw or _STATUS_UNRESOLVED


def _resolve_entry(
    *, reference_identifier: str, page_uid: str | None, rel_path: str | None,
    resolution_status: str, finding_class: str | None, index: dict[str, dict],
    identities: dict[str, dict] | None,
) -> dict:
    """Resolve a target identifier to a target PDF when one really exists."""
    meta = index.get(page_uid) if page_uid else None
    actual_path = (meta or {}).get("rel_path") or rel_path
    status = _resolution_status(resolution_status, finding_class)
    if status in (_STATUS_RESOLVED, _STATUS_SELF) and meta is not None and page_uid:
        pdf = _pdf_ref(meta)
        drawing_identifier = _page_drawing_identifier(
            identities, page_uid, actual_path
        )
    else:
        pdf = {"rel_path": None, "content_sha256": None, "size_bytes": None,
               "available": False}
        drawing_identifier = None
    # A self-reference resolves to the source page; it must never be presented
    # as an independent target PDF (the UI has a dedicated explanation for it).
    resolved = bool(pdf.get("available")) and status == _STATUS_RESOLVED
    if not resolved:
        # Only a genuinely resolved, independent target may carry a PDF. A
        # self-reference or a stored "resolved" row without a usable target must
        # not leak the source (or any other) PDF into target reference metadata.
        if status == _STATUS_RESOLVED:
            status = _STATUS_UNRESOLVED
        pdf = {"rel_path": None, "content_sha256": None, "size_bytes": None,
               "available": False}
        drawing_identifier = None
    note_message = _NOTE_RESOLVED if resolved else _note_for_status(status)
    note_is = note_message().render("is")
    note_en = note_message().render("en")
    return {
        "drawing_identifier": drawing_identifier or reference_identifier,
        "reference_identifier": reference_identifier,
        "resolution_status": status,
        "stored_resolution_status": resolution_status or None,
        "resolution_label_is": _label(status, "is"),
        "resolution_label_en": _label(status, "en"),
        "resolution_class": finding_class,
        "resolved": resolved,
        "page_uid": page_uid if resolved else None,
        "page_index": (meta or {}).get("page_index") if resolved else None,
        "rel_path": actual_path if resolved else None,
        "pdf": pdf,
        "observed_evidence": False,
        "evidence_note_is": note_is,
        "evidence_note_en": note_en,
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
    evidence_role: str | None = None,
    observed_evidence: bool = True,
    reference_identifier: str | None = None,
    marker_label: str | None = None,
    reference_resolution: dict | None = None,
) -> dict:
    return {
        "role": role,
        "evidence_role": evidence_role,
        "observed_evidence": bool(observed_evidence),
        "evidence_id": evidence_id,
        "drawing_identifier": drawing_identifier,
        "reference_identifier": reference_identifier,
        "marker_label": marker_label,
        "page_uid": page_uid,
        "page_index": (meta or {}).get("page_index"),
        "pdf": _pdf_ref(meta),
        "frame": _frame(meta),
        "reference_resolution": reference_resolution,
        "location": location,
    }


# ---------------------------------------------------------------------------
# Phase 3 findings
# ---------------------------------------------------------------------------


def _phase3_observations(
    db, index, evidence_rows, *, identities, source_pages: set, target_pages: set
) -> tuple[list[dict], list[dict]]:
    """Every persisted evidence row, located on the page where it really is.

    A persisted ``side='target'`` row is *not* automatically a target-drawing
    observation: Phase 3 records the printed reference text on the source sheet.
    The actual page identity therefore decides whether a row is a source
    observation or a target observation. All rows are preserved exactly once.
    """
    source_out: list[dict] = []
    target_out: list[dict] = []
    for row in evidence_rows:
        page_uid = row["page_uid"]
        meta = index.get(page_uid)
        is_reference_text = row["reference_id"] is not None and row["marker_id"] is None
        if source_pages:
            on_source = page_uid in source_pages
        else:
            # Without a source drawing link, a printed reference row is still a
            # source-sheet observation, never a verified target observation.
            on_source = is_reference_text or row["side"] == "source"
        if target_pages:
            on_target = page_uid in target_pages
        else:
            on_target = (not is_reference_text) and row["side"] == "target"
        if on_source:
            observed_side = "source"
        elif on_target:
            observed_side = "target"
        elif is_reference_text:
            # The printed reference text is on a page not named by the finding's
            # drawing links. It is still a source-sheet observation, never a
            # verified target-side observation.
            observed_side = "source"
        else:
            observed_side = row["side"]
        drawing_identifier = _page_drawing_identifier(
            identities, page_uid, row["rel_path"]
        )
        rect = _rect(row["x0"], row["y0"], row["x1"], row["y1"])
        span_ok = _native_span_exists(
            db, page_uid, row["block_no"], row["line_no"], row["span_no"]
        )
        # CR6: an OCR documentary observation has a real bbox but no native text
        # span. It must never be presented as a native PDF text layer location.
        is_ocr_documentary = str(row["role"] or "") == "ocr_documentary_reference"
        if rect is None:
            status, reason = STATUS_SHEET_ONLY, "no coordinates recorded for this evidence"
        elif is_ocr_documentary:
            status, reason = (
                STATUS_APPROXIMATE,
                "bbox recorded from an OCR observation, not a native PDF text layer",
            )
        elif span_ok:
            status, reason = STATUS_EXACT, "bbox re-verified against the native text span"
        else:
            status, reason = STATUS_EXACT, "bbox recorded from the native PDF text layer"
        anchor = _span_anchor(page_uid, row["block_no"], row["line_no"], row["span_no"],
                              row["anchor_key"])
        if is_ocr_documentary:
            evidence_role, marker_label, reference_identifier = (
                "ocr_documentary_reference",
                None,
                None,
            )
        elif row["marker_id"] is not None:
            evidence_role, marker_label = "marker", row["target_identifier"] or None
            reference_identifier = None
        elif row["reference_id"] is not None:
            evidence_role, marker_label = "reference", None
            reference_identifier = row["target_identifier"] or None
        elif str(row["role"] or "") in {
            "chain_member_text",
            "chain_overall_text",
            "chain_member_sibling",
        }:
            # EV-3D: R-J7 records the contradicted member, the overall and the
            # sibling members. Preserve that role so the reviewer sees which
            # text box is which; it is still an observed native location.
            evidence_role = str(row["role"])
            marker_label = None
            reference_identifier = None
        else:
            evidence_role, marker_label, reference_identifier = "evidence", None, None
        location = _location_payload(
            rect=rect, status=status, reason=reason,
            provenance={
                "origin": "phase3_finding_evidence",
                "evidence_origin": "ocr" if is_ocr_documentary else "native",
                "evidence_id": row["evidence_id"],
                "reference_id": row["reference_id"],
                "marker_id": row["marker_id"],
                "native_span_verified": span_ok,
                "page_identifier": drawing_identifier,
                "observed_on": observed_side,
            },
            source_text=row["anchor_text"],
            span_anchor=anchor,
        )
        side_obj = _side(
            role=observed_side,
            drawing_identifier=drawing_identifier,
            page_uid=page_uid,
            evidence_id=row["evidence_id"],
            meta=meta,
            location=location,
            evidence_role=evidence_role,
            observed_evidence=True,
            reference_identifier=reference_identifier,
            marker_label=marker_label,
        )
        if observed_side == "target":
            target_out.append(side_obj)
        else:
            # An unrecognised stored side is still an observed row; keeping it
            # on the source side is the truthful default (the page is known).
            source_out.append(side_obj)
    return source_out, target_out


def _phase3_target_references(
    db, index, evidence_rows, drawings, *, identities, finding_class: str | None
) -> list[dict]:
    """One reference entry per referenced target identifier (resolved or not)."""
    entries: dict[str, dict] = {}
    order: dict[str, tuple] = {}
    for row in evidence_rows:
        reference_id = row["reference_id"]
        if reference_id is None:
            continue
        ref = db.conn.execute(
            "SELECT reference_id, page_uid, raw_identifier, normalized_identifier, "
            "resolution_status, resolved_target_page_uid FROM \"references\" "
            "WHERE reference_id = ?",
            (reference_id,),
        ).fetchone()
        ident = (
            (ref["normalized_identifier"] if ref is not None else None)
            or row["target_identifier"]
        )
        if not ident:
            continue
        entry = entries.setdefault(ident, {
            "reference_identifier": str(ident),
            "reference_ids": [],
            "source_page_uids": [],
            "resolution_status": (
                str(ref["resolution_status"] or "") if ref is not None else "insufficient"
            ),
            "page_uid": None,
            "rel_path": None,
            "occurrence_count": 0,
        })
        entry["reference_ids"].append(int(reference_id))
        entry["occurrence_count"] += 1
        if row["page_uid"] and row["page_uid"] not in entry["source_page_uids"]:
            entry["source_page_uids"].append(row["page_uid"])
        # A resolved page is authoritative; never replace it with a later row.
        if ref is not None:
            if not entry["page_uid"] and ref["resolved_target_page_uid"]:
                entry["page_uid"] = ref["resolved_target_page_uid"]
            # Prefer an unresolved status if duplicate rows disagree.
            if (
                entry["resolution_status"] in ("", "resolved_unique")
                and ref["resolution_status"]
            ):
                entry["resolution_status"] = str(ref["resolution_status"])
        order.setdefault(ident, (1, entry["reference_ids"][0]))
    # A linked target drawing is also a reference, even when the evidence row
    # does not carry a reference_id (other rules may record only the link).
    for pos, d in enumerate(drawings):
        if d["relation"] != "target":
            continue
        ident = d["drawing_identifier"] or _page_drawing_identifier(
            identities, d["page_uid"], d["rel_path"]
        )
        if not ident:
            continue
        entry = entries.setdefault(ident, {
            "reference_identifier": str(ident),
            "reference_ids": [],
            "source_page_uids": [],
            "resolution_status": "resolved_unique",
            "page_uid": d["page_uid"],
            "rel_path": d["rel_path"],
            "occurrence_count": 0,
        })
        if not entry["page_uid"] and d["page_uid"]:
            entry["page_uid"] = d["page_uid"]
        if not entry["rel_path"] and d["rel_path"]:
            entry["rel_path"] = d["rel_path"]
        # The persisted drawing-link order is authoritative for target order.
        order[ident] = (0, d["ordinal"] if d["ordinal"] is not None else pos)
    out: list[dict] = []
    for ident in sorted(entries, key=lambda k: (order.get(k, (2, 0)), k)):
        entry = entries[ident]
        out.append(_resolve_entry(
            reference_identifier=entry["reference_identifier"],
            page_uid=entry["page_uid"],
            rel_path=entry["rel_path"],
            resolution_status=entry["resolution_status"],
            finding_class=finding_class,
            index=index,
            identities=identities,
        ) | {
            "reference_ids": entry["reference_ids"],
            "source_page_uids": entry["source_page_uids"],
            "occurrence_count": entry["occurrence_count"],
        })
    return out


def _target_reference_side(entry: dict, index: dict[str, dict]) -> dict:
    """Reference context for the target pane; never invented target evidence."""
    page_uid = entry.get("page_uid") if entry.get("resolved") else None
    meta = index.get(page_uid) if page_uid else None
    drawing_identifier = (
        entry.get("drawing_identifier") if entry.get("resolved")
        else entry.get("reference_identifier")
    )
    resolution = {
        "status": entry.get("resolution_status"),
        "label_is": entry.get("resolution_label_is"),
        "label_en": entry.get("resolution_label_en"),
        "class": entry.get("resolution_class"),
        "resolved": bool(entry.get("resolved")),
        "pdf_available": bool((entry.get("pdf") or {}).get("available")),
        "observed_evidence": False,
        "note_is": entry.get("evidence_note_is"),
        "note_en": entry.get("evidence_note_en"),
    }
    location = _location_payload(
        rect=None,
        status=STATUS_SHEET_ONLY,
        reason=entry.get("evidence_note_is") or "target reference context",
        provenance={
            "origin": "phase3_target_reference",
            "reference_identifier": entry.get("reference_identifier"),
            "reference_ids": entry.get("reference_ids"),
            "resolution_status": entry.get("resolution_status"),
            "observed_evidence": False,
        },
        source_text=entry.get("reference_identifier"),
    )
    location["reason_en"] = entry.get("evidence_note_en") or "target reference context"
    return _side(
        role="target",
        drawing_identifier=drawing_identifier,
        page_uid=page_uid,
        evidence_id=None,
        meta=meta,
        location=location,
        evidence_role="target_reference",
        observed_evidence=False,
        reference_identifier=entry.get("reference_identifier"),
        reference_resolution=resolution,
    )


def build_finding_evidence(
    db: Database, run_id: str, finding_id: int, *, index: dict[str, dict] | None = None,
    identities: dict[str, dict] | None = None,
) -> dict:
    """Build the evidence contract for one Phase 3 finding (both sides, all rows)."""
    fstore = FindingsStore(db)
    f = fstore.get_finding(finding_id)
    if f is None:
        raise KeyError(f"finding not found: {finding_id}")
    if index is None:
        index = page_file_index(db, run_id)
    if identities is None:
        identities = _identity_map(db, run_id)
    evidence = fstore.get_evidence(finding_id)
    drawings = fstore.get_finding_drawings(finding_id)
    source_pages = {d["page_uid"] for d in drawings if d["relation"] == "source" and d["page_uid"]}
    target_pages = {d["page_uid"] for d in drawings if d["relation"] == "target" and d["page_uid"]}
    source_locations, target_observations = _phase3_observations(
        db, index, evidence, identities=identities,
        source_pages=source_pages, target_pages=target_pages,
    )
    comparison = _loads(f["comparison_json"]) or {}
    finding_class = comparison.get("class") if isinstance(comparison, dict) else None
    target_references = _phase3_target_references(
        db, index, evidence, drawings,
        identities=identities, finding_class=finding_class,
    )
    # Reference context is a distinct target-side object; observed target
    # locations (if any) stay first and are never mixed with context entries.
    target_locations = list(target_observations)
    target_locations.extend(
        _target_reference_side(entry, index) for entry in target_references
    )
    links = [
        {
            "relation": d["relation"],
            "drawing_identifier": d["drawing_identifier"],
            "page_uid": d["page_uid"],
            "rel_path": d["rel_path"],
            "pdf": _pdf_ref(index.get(d["page_uid"])),
            "available": _pdf_ref(index.get(d["page_uid"]))["available"],
            "observed_evidence": False,
        }
        for d in drawings
    ]
    source_ids: list[str] = []
    for side_obj in source_locations:
        ident = side_obj.get("drawing_identifier")
        if ident and ident not in source_ids:
            source_ids.append(ident)
    target_ids = [e["reference_identifier"] for e in target_references]
    return {
        "origin": "phase3_finding",
        "evidence_contract_version": CONTRACT_VERSION,
        "evidence_semantics": EVIDENCE_SEMANTICS,
        "finding": {
            "kind": "phase3_finding",
            "id": int(finding_id),
            "fingerprint": f["finding_fingerprint"],
            "category": f["category"],
            "severity": f["severity"],
            "confidence": f["confidence"],
            "review_status": f["review_status"],
            "source_identifier": f["source_identifier"] or (source_ids[0] if source_ids else None),
            "source_identifiers": source_ids,
            "target_identifiers": target_ids,
            "title_is": f["title_is"],
        },
        # Primary location = first evidence row in the deterministic
        # (side, ordinal, evidence_id) order; kept for backward compatibility.
        "source": source_locations[0] if source_locations else None,
        "target": target_locations[0] if target_locations else None,
        # Every recorded source observation (the primary is included first).
        "source_locations": source_locations,
        # Actual target-page observations, then reference context. The
        # observed_evidence flag distinguishes them explicitly.
        "target_locations": target_locations,
        "target_references": target_references,
        "linked_drawings": links,
    }


# ---------------------------------------------------------------------------
# Visual findings and cross-drawing comparisons
# ---------------------------------------------------------------------------


def _visual_observation_side(db, index, obs_row, identities=None) -> dict | None:
    if obs_row is None:
        return None
    page_uid = obs_row["page_uid"]
    meta = index.get(page_uid)
    role = obs_row["comparison_role"] or "source"
    drawing_identifier = _page_drawing_identifier(
        identities, page_uid,
        (obs_row["source_identifier"] if role == "source"
         else obs_row["target_identifier"]) or obs_row["source_identifier"],
    )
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
        role=role,
        drawing_identifier=drawing_identifier,
        page_uid=page_uid, evidence_id=obs_row["observation_id"], meta=meta,
        evidence_role="visual_observation",
        observed_evidence=True,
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
    origin: str = "v2_dimension_comparison_anchor",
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
    # GENERALIZATION-4A: a duplicate-submission comparison anchors on the exact
    # native dimension line and subject boundary. The observation already stores
    # a verified bounding box derived from the native text bbox and the native
    # dimension-line/termination coordinates. It is exposed as a rectangle only
    # for this explicitly labelled native layout evidence; every other anchor
    # keeps the existing point-only/sheet-only contract.
    rect = None
    evidence_geometry = anchor.get("evidence_geometry")
    evidence_geometry = (
        evidence_geometry if isinstance(evidence_geometry, dict) else {}
    )
    if (
        evidence_geometry.get("kind") == "duplicate_submission_layout_dimension"
        and not approximate
    ):
        bbox = evidence_geometry.get("evidence_bbox")
        if isinstance(bbox, (list, tuple)) and len(bbox) >= 4:
            rect = _rect(bbox[0], bbox[1], bbox[2], bbox[3])
    if rect is not None:
        status = STATUS_EXACT
        reason = (
            "native dimension-line and subject-boundary bounding box "
            "(stored native geometry)"
        )
        point = _point(rect)
    elif x is not None and y is not None:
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
        evidence_role="comparison_anchor",
        observed_evidence=True,
        location=_location_payload(
            rect=rect,
            status=status,
            reason=reason,
            point=point,
            provenance={
                "origin": origin,
                "basis": basis or None,
                "unit_basis": anchor.get("unit_basis"),
                "datum": anchor.get("datum"),
                "validation_status": anchor.get("validation_status"),
                "approximate": approximate,
                "evidence_geometry_kind": evidence_geometry.get("kind"),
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
        evidence_role="comparison_region",
        observed_evidence=True,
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
    from .identity_guard import effective_identity

    ident = index_store.get_identity_for_page(run_id, page_uid)
    return effective_identity(ident)["full_identifier"] if ident else None


def build_visual_finding_evidence(
    db: Database, visual_finding_id: int, *, index: dict[str, dict] | None = None,
    identities: dict[str, dict] | None = None,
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
    if identities is None:
        identities = _identity_map(db, run_id)
    obs = None
    if store_row["observation_id"]:
        obs = db.conn.execute(
            "SELECT * FROM visual_observations WHERE observation_id = ?",
            (store_row["observation_id"],),
        ).fetchone()
    source_locations: list[dict] = []
    if obs is not None:
        side = _visual_observation_side(db, index, obs, identities=identities)
        if side is not None:
            source_locations.append(side)
    if not source_locations and store_row["source_page_uid"]:
        source_locations.append(_side(
            role="source",
            drawing_identifier=_page_drawing_identifier(
                identities, store_row["source_page_uid"], None
            ) or store_row["source_identifier"],
            page_uid=store_row["source_page_uid"], meta=index.get(store_row["source_page_uid"]),
            evidence_role="visual_observation",
            observed_evidence=True,
            location=_location_payload(
                rect=None, status=STATUS_SHEET_ONLY,
                reason="no coordinate evidence recorded for this visual finding",
                provenance={"origin": "visual_finding", "observation_id": None},
                confidence=store_row["confidence"],
            ),
        ))
    target_locations: list[dict] = []
    target_references: list[dict] = []
    targets = _loads(store_row["target_page_uids_json"]) or []
    target_ids = _loads(store_row["target_identifiers_json"]) or []
    # A V1/V2 comparison record carries the exact anchor point and page for both
    # sides. Use it instead of a sheet-only fallback so the report and the
    # Results two-sided evidence view can render both drawings at the readings.
    comparison = _loads(store_row["comparison_json"]) or {}
    comparison_source = comparison.get("source") or {}
    comparison_target = comparison.get("target") or {}
    anchor_origin = (
        "v1_general_annotation_anchor"
        if comparison.get("pipeline") == "v1_general_annotation"
        else "v2_dimension_comparison_anchor"
    )
    if (
        comparison_source.get("pdf_x") is not None
        and comparison_source.get("pdf_y") is not None
        and comparison_source.get("page_uid")
    ):
        source_locations = [
            _comparison_anchor_side(
                role="source",
                page_uid=comparison_source.get("page_uid"),
                anchor=comparison_source,
                drawing_identifier=(
                    _page_drawing_identifier(
                        identities, comparison_source.get("page_uid"), None
                    )
                    or comparison_source.get("source_identifier")
                    or store_row["source_identifier"]
                ),
                meta=index.get(comparison_source.get("page_uid")),
                origin=anchor_origin,
            )
        ]
    if (
        comparison_target.get("pdf_x") is not None
        and comparison_target.get("pdf_y") is not None
        and comparison_target.get("page_uid")
    ):
        target_locations.append(
            _comparison_anchor_side(
                role="target",
                page_uid=comparison_target.get("page_uid"),
                anchor=comparison_target,
                drawing_identifier=(
                    _page_drawing_identifier(
                        identities, comparison_target.get("page_uid"), None
                    )
                    or comparison_target.get("source_identifier")
                ),
                meta=index.get(comparison_target.get("page_uid")),
                origin=anchor_origin,
            )
        )
    for i, tp in enumerate(targets):
        ident = target_ids[i] if i < len(target_ids) else None
        meta = index.get(tp)
        resolved_ident = _page_drawing_identifier(identities, tp, None) or ident
        reference_identifier = ident or resolved_ident
        pdf = _pdf_ref(meta)
        visual_status = (
            _STATUS_RESOLVED if pdf.get("available") else _STATUS_UNRESOLVED
        )
        entry = {
            "drawing_identifier": resolved_ident or reference_identifier,
            "reference_identifier": reference_identifier,
            "resolution_status": visual_status,
            "resolution_label_is": _label(visual_status, "is"),
            "resolution_label_en": _label(visual_status, "en"),
            "resolution_class": None,
            "resolved": bool(pdf.get("available")),
            "page_uid": tp if pdf.get("available") else None,
            "page_index": (meta or {}).get("page_index") if pdf.get("available") else None,
            "rel_path": (meta or {}).get("rel_path") if pdf.get("available") else None,
            "pdf": pdf,
            "observed_evidence": False,
            "evidence_note_is": _NOTE_TARGET_EXISTS().render("is"),
            "evidence_note_en": _NOTE_TARGET_EXISTS().render("en"),
            "reference_ids": [],
            "source_page_uids": [store_row["source_page_uid"]] if store_row["source_page_uid"] else [],
            "occurrence_count": 1,
        }
        target_references.append(entry)
        target_locations.append(_target_reference_side(entry, index))
    return {
        "origin": "visual_finding",
        "evidence_contract_version": CONTRACT_VERSION,
        "evidence_semantics": EVIDENCE_SEMANTICS,
        "finding": {
            "kind": "visual_finding",
            "id": int(visual_finding_id),
            "fingerprint": store_row["fingerprint"],
            "category": store_row["category"],
            "severity": store_row["severity"],
            "confidence": store_row["confidence"],
            "review_status": store_row["review_status"],
            "source_identifier": store_row["source_identifier"]
            or (source_locations[0]["drawing_identifier"] if source_locations else None),
            "title_is": store_row["title_is"],
        },
        "source": source_locations[0] if source_locations else None,
        "target": target_locations[0] if target_locations else None,
        "source_locations": source_locations,
        "target_locations": target_locations,
        "target_references": target_references,
        "linked_drawings": [
            {
                "relation": "target",
                "drawing_identifier": e["drawing_identifier"],
                "page_uid": e["page_uid"],
                "rel_path": e["rel_path"],
                "pdf": e["pdf"],
                "available": bool(e["pdf"].get("available")),
                "observed_evidence": False,
            }
            for e in target_references
        ],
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
    identities = _identity_map(db, run_id)
    items: list[dict] = []
    if include_phase3:
        for f in FindingsStore(db).list_findings(run_id):
            items.append(build_finding_evidence(
                db, run_id, int(f["finding_id"]), index=index, identities=identities))
    if include_visual:
        for vrid in _visual_run_ids(db, run_id, visual_run_id):
            for vf in db.conn.execute(
                "SELECT visual_finding_id FROM visual_findings WHERE visual_run_id = ? "
                "ORDER BY visual_finding_id",
                (vrid,),
            ).fetchall():
                items.append(build_visual_finding_evidence(
                    db, int(vf["visual_finding_id"]), index=index, identities=identities))
            items.extend(build_comparison_evidence(db, vrid, index=index))
    return {
        "contract": CONTRACT_TYPE,
        "contract_version": CONTRACT_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "visual_run_id": visual_run_id,
        "visual_run_scope": "explicit" if visual_run_id else "all_passes",
        "exactness_policy": EXACTNESS_POLICY,
        "evidence_semantics": EVIDENCE_SEMANTICS,
        "coordinate_frame": {
            "origin": "top-left", "unit": "pt",
            "note": "PDF points; mm = pt * 25.4 / 72. Viewer applies CropBox/rotation.",
        },
        "counts": _document_counts(items),
        "items": items,
    }


def _document_counts(items: list[dict]) -> dict:
    exact = approximate = sheet_only = 0
    observed = context = target_references = 0
    for item in items:
        target_references += len(item.get("target_references") or [])
        for key in ("source_locations", "target_locations"):
            for side in item.get(key, []) or []:
                if side.get("observed_evidence", True):
                    observed += 1
                    status = (side.get("location") or {}).get("status")
                    if status == STATUS_EXACT:
                        exact += 1
                    elif status == STATUS_APPROXIMATE:
                        approximate += 1
                    elif status == STATUS_SHEET_ONLY:
                        sheet_only += 1
                else:
                    context += 1
    return {
        "items": len(items),
        # Legacy meaning preserved: observed evidence locations only. Reference
        # context is counted separately and never inflates evidence coverage.
        "locations": observed,
        "observed_locations": observed,
        "reference_context_locations": context,
        "target_references": target_references,
        "all_sides": observed + context,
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
