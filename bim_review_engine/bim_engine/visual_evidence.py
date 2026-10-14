"""Phase 4D.1 deterministic evidence-anchor selection for cross-drawing review.

Phase 4C/4D compared two drawings from *whole-page* renders, so small technical
labels and measurements were unreadable and the model frequently returned
``insufficient_evidence``. This module locates the exact source and target
regions to crop for a comparison using only persisted Phase 1/2/3 evidence:

* Phase 2 ``references`` (a callout's own coordinates on its page) and
  ``markers``;
* Phase 2 ``evidence_anchors`` (the underlying text spans of a reference);
* Phase 3 ``finding_evidence`` (the source/target coordinates a finding was
  derived from).

It never guesses a region. If no reliable target-view location is known it
returns ``None`` and the caller records that limitation and returns
insufficient evidence or a bounded follow-up rather than fabricating a crop.

The module is pure and offline: it reads SQLite, performs no rendering and makes
no network call. All coordinates are PDF points in the stored (unrotated)
top-left coordinate system; the renderer performs the exact pixel transform.
"""

from __future__ import annotations

from dataclasses import dataclass

from .profiles import norm_identifier
from .storage import Database


@dataclass(frozen=True)
class EvidenceLocation:
    """One located piece of evidence on a page, with its provenance."""

    page_uid: str
    anchor_x: float | None
    anchor_y: float | None
    basis: str
    verified: bool
    reference_id: int | None = None
    target_identifier: str | None = None
    anchor_text: str | None = None

    @property
    def located(self) -> bool:
        return self.anchor_x is not None and self.anchor_y is not None

    def to_dict(self) -> dict:
        return {
            "page_uid": self.page_uid,
            "anchor_x": self.anchor_x,
            "anchor_y": self.anchor_y,
            "basis": self.basis,
            "verified": self.verified,
            "reference_id": self.reference_id,
            "target_identifier": self.target_identifier,
            "anchor_text": self.anchor_text,
            "located": self.located,
        }


def _center(x0, y0, x1, y1) -> tuple[float | None, float | None]:
    if x0 is None or y0 is None:
        return None, None
    cx = (float(x0) + float(x1)) / 2.0 if x1 is not None else float(x0)
    cy = (float(y0) + float(y1)) / 2.0 if y1 is not None else float(y0)
    return cx, cy


def _reference_row(db: Database, run_id: str, reference_id: int):
    return db.conn.execute(
        'SELECT * FROM "references" WHERE run_id = ? AND reference_id = ?',
        (run_id, reference_id),
    ).fetchone()


def source_evidence(
    db: Database,
    run_id: str,
    page_uid: str,
    *,
    reference_id: int | None = None,
    marker_id: int | None = None,
) -> EvidenceLocation | None:
    """Locate the source-side evidence for a comparison on ``page_uid``.

    Preference: the explicit reference row, then its marker, then any reference
    on the page. Returns ``None`` when nothing with real coordinates exists.
    """
    if reference_id is not None:
        row = _reference_row(db, run_id, reference_id)
        if row is not None:
            cx, cy = _center(row["x0"], row["y0"], row["x1"], row["y1"])
            if cx is not None:
                return EvidenceLocation(
                    page_uid=page_uid, anchor_x=cx, anchor_y=cy,
                    basis="phase2_reference",
                    verified=row["resolution_status"] in ("resolved_unique", "resolved_self"),
                    reference_id=int(row["reference_id"]),
                    target_identifier=row["normalized_identifier"],
                    anchor_text=row["raw_identifier"],
                )
            if row["marker_id"] is not None:
                marker = db.conn.execute(
                    "SELECT * FROM markers WHERE marker_id = ?", (row["marker_id"],)
                ).fetchone()
                if marker is not None:
                    mx, my = _center(marker["x0"], marker["y0"], marker["x1"], marker["y1"])
                    if mx is not None:
                        return EvidenceLocation(
                            page_uid=page_uid, anchor_x=mx, anchor_y=my,
                            basis="phase2_marker", verified=False,
                            reference_id=int(row["reference_id"]),
                            target_identifier=row["normalized_identifier"],
                            anchor_text=row["raw_identifier"],
                        )
    if marker_id is not None:
        marker = db.conn.execute(
            "SELECT * FROM markers WHERE marker_id = ?", (marker_id,)
        ).fetchone()
        if marker is not None:
            mx, my = _center(marker["x0"], marker["y0"], marker["x1"], marker["y1"])
            if mx is not None:
                return EvidenceLocation(
                    page_uid=page_uid, anchor_x=mx, anchor_y=my,
                    basis="phase2_marker", verified=False,
                )
    return None


def finding_source_evidence(
    db: Database, run_id: str, finding_id: int, page_uid: str
) -> EvidenceLocation | None:
    """Locate source-side evidence from a Phase 3 finding's stored evidence."""
    row = db.conn.execute(
        "SELECT x0, y0, x1, y1, anchor_text, reference_id FROM finding_evidence "
        "WHERE finding_id = ? AND side = 'source' AND page_uid = ? "
        "AND x0 IS NOT NULL ORDER BY ordinal LIMIT 1",
        (finding_id, page_uid),
    ).fetchone()
    if row is None:
        return None
    cx, cy = _center(row["x0"], row["y0"], row["x1"], row["y1"])
    if cx is None:
        return None
    return EvidenceLocation(
        page_uid=page_uid, anchor_x=cx, anchor_y=cy, basis="phase3_finding_evidence",
        verified=True, reference_id=row["reference_id"], anchor_text=row["anchor_text"],
    )


def target_evidence(
    db: Database,
    run_id: str,
    target_page_uid: str,
    *,
    source_page_uid: str | None = None,
    source_identifier: str | None = None,
    reference_id: int | None = None,
) -> EvidenceLocation | None:
    """Locate a *reliable* target-view region for the comparison.

    A target location is only returned when the target page itself carries a
    reciprocal, persisted anchor back to the source: a reference whose resolved
    target page is the source page, or whose identifier equals the source
    drawing's identifier, or a native evidence anchor naming the source drawing.
    Otherwise ``None`` is returned so the caller does not invent a crop.
    """
    norm_source = norm_identifier(source_identifier) if source_identifier else None

    rows = db.conn.execute(
        'SELECT * FROM "references" WHERE run_id = ? AND page_uid = ?',
        (run_id, target_page_uid),
    ).fetchall()
    for row in rows:
        match = False
        if source_page_uid and row["resolved_target_page_uid"] == source_page_uid:
            match = True
        if norm_source and norm_identifier(row["normalized_identifier"]) == norm_source:
            match = True
        if not match:
            continue
        cx, cy = _center(row["x0"], row["y0"], row["x1"], row["y1"])
        if cx is None and row["marker_id"] is not None:
            marker = db.conn.execute(
                "SELECT x0, y0, x1, y1 FROM markers WHERE marker_id = ?",
                (row["marker_id"],),
            ).fetchone()
            if marker is not None:
                cx, cy = _center(marker["x0"], marker["y0"], marker["x1"], marker["y1"])
        if cx is not None:
            return EvidenceLocation(
                page_uid=target_page_uid, anchor_x=cx, anchor_y=cy,
                basis="phase2_reciprocal_reference",
                verified=row["resolution_status"] in ("resolved_unique", "resolved_self"),
                reference_id=int(row["reference_id"]),
                target_identifier=row["normalized_identifier"],
                anchor_text=row["raw_identifier"],
            )

    if norm_source:
        # Native evidence anchors that name the source drawing on the target page.
        for row in db.conn.execute(
            "SELECT anchor_text, x0, y0, x1, y1 FROM evidence_anchors "
            "WHERE run_id = ? AND page_uid = ? AND anchor_text IS NOT NULL",
            (run_id, target_page_uid),
        ):
            if norm_source in norm_identifier(row["anchor_text"]):
                cx, cy = _center(row["x0"], row["y0"], row["x1"], row["y1"])
                if cx is not None:
                    return EvidenceLocation(
                        page_uid=target_page_uid, anchor_x=cx, anchor_y=cy,
                        basis="phase2_evidence_anchor", verified=False,
                        anchor_text=row["anchor_text"],
                    )
    return None


def reference_context(db: Database, run_id: str, reference_id: int | None) -> dict:
    """Verified reference association metadata for the comparison request."""
    if reference_id is None:
        return {}
    row = _reference_row(db, run_id, reference_id)
    if row is None:
        return {}
    candidates = [
        {
            "target_page_uid": c["target_page_uid"],
            "match_kind": c["match_kind"],
            "match_score": c["match_score"],
        }
        for c in db.conn.execute(
            "SELECT target_page_uid, match_kind, match_score FROM reference_candidates "
            "WHERE reference_id = ?",
            (reference_id,),
        )
    ]
    return {
        "reference_id": int(row["reference_id"]),
        "reference_type": row["reference_type"],
        "raw_identifier": row["raw_identifier"],
        "normalized_identifier": row["normalized_identifier"],
        "resolution_status": row["resolution_status"],
        "resolved_target_page_uid": row["resolved_target_page_uid"],
        "candidate_count": row["candidate_count"],
        "candidates": candidates,
    }


__all__ = [
    "EvidenceLocation",
    "source_evidence",
    "finding_source_evidence",
    "target_evidence",
    "reference_context",
]
