"""Phase 9B — deterministic cross-drawing intelligence.

This module does **not** create a second source of truth and does not add a new
execution pipeline. It is a deterministic, read-only *projection* over the Phase
1/2 evidence the engine already persists:

* ``drawing_identities`` — the sheet's own identity, discipline, category, type,
  revision/issue and scale, with its filename/title-block agreement provenance;
* ``markers`` — section/detail/elevation/view glyphs positively located on a page;
* ``"references"`` + ``reference_candidates`` — every printed reference, its
  classification, its resolution status (``resolved_unique`` / ``resolved_self``
  / ``ambiguous`` / ``target_absent`` / ``insufficient``) and its candidate
  targets;
* ``relationship_nodes`` / ``relationship_edges`` — the reconciled graph built by
  :mod:`bim_engine.reconcile`.

The projection answers the Phase 9 question "which drawings are actually related,
how, and on what evidence" so that skill routing can schedule *targeted* work
instead of treating a collection as 500 independent PDFs. It never fabricates a
relationship to fill a gap: an unresolved reference stays unresolved, an
ambiguous reference stays ambiguous, and an unsupported view kind is reported as
``unknown`` rather than guessed.

Everything here is pure and offline (no model, no network), so it is cheap to
build and safe to unit-test.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from .constants import (
    AMBIGUOUS,
    EDGE_DRAWING_MENTIONS,
    EDGE_DRAWING_REFERENCES,
    EDGE_ELEMENT_MARK,
    EDGE_SHARED_ELEMENT_MARK,
    INSUFFICIENT,
    MARKER_DETAIL,
    MARKER_ELEVATION,
    MARKER_SECTION,
    MARKER_VIEW,
    REF_CALLOUT,
    RESOLVED_SELF,
    RESOLVED_UNIQUE,
    TARGET_ABSENT,
)
from .index_store import IndexStore, stable_hash
from .identity_guard import effective_identity

__all__ = [
    "RELATIONSHIP_EDGE_TYPES",
    "RESOLVED_EDGE_STATUSES",
    "VIEW_KIND_PLAN",
    "VIEW_KIND_SECTION",
    "VIEW_KIND_ELEVATION",
    "VIEW_KIND_DETAIL",
    "VIEW_KIND_VIEW",
    "VIEW_KIND_UNKNOWN",
    "DrawingNode",
    "Relationship",
    "CrossDrawingGraph",
    "build_cross_drawing_graph",
    "classify_view_kinds",
]

# Only these edge types assert a *drawing-to-drawing* relationship. Marker
# ownership, self-reference and identity-of-page edges are structural and never
# create a comparison candidate on their own.
RELATIONSHIP_EDGE_TYPES = (
    EDGE_DRAWING_REFERENCES,
    EDGE_DRAWING_MENTIONS,
    EDGE_SHARED_ELEMENT_MARK,
)

RESOLVED_EDGE_STATUSES = (RESOLVED_UNIQUE, RESOLVED_SELF)

VIEW_KIND_PLAN = "plan"
VIEW_KIND_SECTION = "section"
VIEW_KIND_ELEVATION = "elevation"
VIEW_KIND_DETAIL = "detail"
VIEW_KIND_VIEW = "view"
VIEW_KIND_UNKNOWN = "unknown"

# Deterministic precedence when a page carries several positive view signals.
_VIEW_PRECEDENCE = (
    VIEW_KIND_PLAN,
    VIEW_KIND_SECTION,
    VIEW_KIND_ELEVATION,
    VIEW_KIND_DETAIL,
    VIEW_KIND_VIEW,
)

# Marker kind -> view kind. Marker evidence is a positive, located signal.
_MARKER_VIEW_KIND = {
    MARKER_SECTION: VIEW_KIND_SECTION,
    MARKER_DETAIL: VIEW_KIND_DETAIL,
    MARKER_ELEVATION: VIEW_KIND_ELEVATION,
    MARKER_VIEW: VIEW_KIND_VIEW,
}

# Title-block category *hints* (Icelandic + English), matched after ASCII-folding
# and lower-casing. A hint is weaker evidence than a located marker and is only
# used when the marker evidence does not already decide the view kind.
_CATEGORY_VIEW_HINTS: tuple[tuple[str, str], ...] = (
    (VIEW_KIND_PLAN, "grunnmynd"),
    (VIEW_KIND_PLAN, "plan"),
    (VIEW_KIND_SECTION, "snid"),
    (VIEW_KIND_SECTION, "snið"),
    (VIEW_KIND_SECTION, "section"),
    (VIEW_KIND_ELEVATION, "hlid"),
    (VIEW_KIND_ELEVATION, "hlið"),
    (VIEW_KIND_ELEVATION, "elevation"),
    (VIEW_KIND_ELEVATION, "facade"),
    (VIEW_KIND_DETAIL, "smáatriði"),
    (VIEW_KIND_DETAIL, "smáatr"),
    (VIEW_KIND_DETAIL, "deili"),
    (VIEW_KIND_DETAIL, "deil"),
    (VIEW_KIND_DETAIL, "detail"),
)

_ASCII_FOLD = str.maketrans({
    "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ý": "y", "ð": "d",
    "þ": "th", "æ": "ae", "ö": "o",
})


def _fold(text: str | None) -> str:
    return (text or "").translate(_ASCII_FOLD).lower()


def classify_view_kinds(
    *,
    marker_kinds: Iterable[str] = (),
    drawing_category: str | None = None,
) -> tuple[str, ...]:
    """Deterministic view-kind classification with honest uncertainty.

    Marker evidence (a located section/detail/elevation glyph) is authoritative
    for the kinds it positively supports. A title-block category only *adds* a
    hint when no marker supports any kind. When neither source supports a kind,
    the result is exactly ``("unknown",)`` — never a guess.
    """
    kinds: set[str] = set()
    for kind in marker_kinds:
        mapped = _MARKER_VIEW_KIND.get(kind)
        if mapped:
            kinds.add(mapped)
    if not kinds:
        folded = _fold(drawing_category)
        for view_kind, hint in _CATEGORY_VIEW_HINTS:
            if hint and hint in folded:
                kinds.add(view_kind)
                break
    if not kinds:
        return (VIEW_KIND_UNKNOWN,)
    return tuple(k for k in _VIEW_PRECEDENCE if k in kinds)


@dataclass(frozen=True)
class DrawingNode:
    """One drawing (page) and its evidence-backed cross-drawing attributes.

    ``provenance`` names the stored sources each attribute came from, so a
    reviewer can always trace an attribute back to the row that produced it.
    Unsupported attributes are ``None`` / ``("unknown",)`` rather than guessed.
    """

    page_uid: str
    identifier: str | None = None
    normalized_identifier: str | None = None
    discipline: str | None = None
    drawing_type: str | None = None
    drawing_category: str | None = None
    revision: str | None = None
    scale: str | None = None
    identifier_agreement: str | None = None
    view_kinds: tuple[str, ...] = (VIEW_KIND_UNKNOWN,)
    confidence: float | None = None
    provenance: tuple[str, ...] = ()

    @property
    def primary_view_kind(self) -> str:
        return self.view_kinds[0] if self.view_kinds else VIEW_KIND_UNKNOWN

    def to_dict(self) -> dict:
        return {
            "page_uid": self.page_uid,
            "identifier": self.identifier,
            "normalized_identifier": self.normalized_identifier,
            "discipline": self.discipline,
            "drawing_type": self.drawing_type,
            "drawing_category": self.drawing_category,
            "revision": self.revision,
            "scale": self.scale,
            "identifier_agreement": self.identifier_agreement,
            "view_kinds": list(self.view_kinds),
            "confidence": self.confidence,
            "provenance": list(self.provenance),
        }


@dataclass(frozen=True)
class Relationship:
    """One source->target relationship with its evidence and resolution state.

    ``resolution_status`` is copied verbatim from the reference row (never
    recomputed here): ``resolved_unique`` / ``resolved_self`` / ``ambiguous`` /
    ``target_absent`` / ``insufficient``. A relationship is only usable for a
    targeted comparison when both endpoints are real pages and the resolution is
    a resolved status.
    """

    dedupe_key: str
    edge_type: str
    basis: str
    confidence: float | None
    source_page_uid: str
    target_page_uid: str | None
    target_identifier: str | None
    resolution_status: str
    reference_id: int | None = None
    reference_type: str | None = None
    marker_kind: str | None = None
    edge_key: str | None = None
    provenance: tuple[str, ...] = ()
    # Edge evidence (for a shared element mark this names the explicit mark and
    # the properties it authorises). Never inferred; copied from the stored edge.
    evidence: Mapping[str, Any] | None = None

    @property
    def is_resolved(self) -> bool:
        return (
            self.resolution_status in RESOLVED_EDGE_STATUSES
            and bool(self.source_page_uid)
            and bool(self.target_page_uid)
        )

    @property
    def is_missing(self) -> bool:
        return self.resolution_status == TARGET_ABSENT

    @property
    def is_ambiguous(self) -> bool:
        return self.resolution_status in (AMBIGUOUS, INSUFFICIENT)

    def to_dict(self) -> dict:
        return {
            "dedupe_key": self.dedupe_key,
            "edge_type": self.edge_type,
            "basis": self.basis,
            "confidence": self.confidence,
            "source_page_uid": self.source_page_uid,
            "target_page_uid": self.target_page_uid,
            "target_identifier": self.target_identifier,
            "resolution_status": self.resolution_status,
            "reference_id": self.reference_id,
            "reference_type": self.reference_type,
            "marker_kind": self.marker_kind,
            "edge_key": self.edge_key,
            "provenance": list(self.provenance),
            "evidence": dict(self.evidence) if self.evidence else None,
        }


@dataclass(frozen=True)
class CrossDrawingGraph:
    """The deterministic cross-drawing projection for one analysis run."""

    run_id: str
    drawings: tuple[DrawingNode, ...] = ()
    relationships: tuple[Relationship, ...] = ()
    unresolved: tuple[Relationship, ...] = field(default_factory=tuple)

    def drawing(self, page_uid: str) -> DrawingNode | None:
        for d in self.drawings:
            if d.page_uid == page_uid:
                return d
        return None

    def relationships_between(self, a: str, b: str) -> tuple[Relationship, ...]:
        pair = frozenset((a, b))
        return tuple(
            r for r in self.relationships
            if r.target_page_uid and frozenset((r.source_page_uid, r.target_page_uid)) == pair
        )

    def resolved_page_pairs(self) -> frozenset[frozenset[str]]:
        """Distinct page pairs joined by at least one *resolved* relationship.

        This is the safe candidate set for targeted cross-drawing analysis; it is
        never widened speculatively and never substitutes label identity for a
        real relationship edge.
        """
        pairs: set[frozenset[str]] = set()
        for r in self.relationships:
            if r.is_resolved and r.target_page_uid != r.source_page_uid:
                pairs.add(frozenset((r.source_page_uid, r.target_page_uid)))
        return frozenset(pairs)

    def candidate_pairs(self) -> tuple[tuple[str, str], ...]:
        """Deterministic, de-duplicated, order-stable candidate pairs."""
        out = {
            tuple(sorted((r.source_page_uid, r.target_page_uid)))
            for r in self.relationships
            if r.target_page_uid and r.target_page_uid != r.source_page_uid
        }
        return tuple(sorted(out))

    @property
    def _all_references(self) -> tuple[Relationship, ...]:
        """Every relationship, including the edge-less unresolved references.

        ``unresolved`` holds references that produced no page-to-page edge (for
        example an unreadable title-block identifier with no matching identity).
        They must be included here or a "missing"/"ambiguous" query would
        silently under-report them.
        """
        return (*self.relationships, *self.unresolved)

    @property
    def missing_references(self) -> tuple[Relationship, ...]:
        return tuple(r for r in self._all_references if r.is_missing)

    @property
    def ambiguous_references(self) -> tuple[Relationship, ...]:
        return tuple(r for r in self._all_references if r.is_ambiguous)

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "drawings": [d.to_dict() for d in self.drawings],
            "relationships": [r.to_dict() for r in self.relationships],
            "unresolved": [r.to_dict() for r in self.unresolved],
            "candidate_pairs": [list(p) for p in self.candidate_pairs()],
            "counts": {
                "drawings": len(self.drawings),
                "relationships": len(self.relationships),
                "resolved_pairs": len(self.resolved_page_pairs()),
                "missing_references": len(self.missing_references),
                "ambiguous_references": len(self.ambiguous_references),
            },
        }


def _drawing_nodes(db, store: IndexStore, run_id: str) -> tuple[tuple[DrawingNode, ...], dict[str, str]]:
    """Build drawing nodes and a ``page_uid -> marker_kind`` view-signal map."""
    markers_by_page: dict[str, list[str]] = {}
    for m in store.iter_markers(run_id):
        markers_by_page.setdefault(m["page_uid"], []).append(m["marker_kind"])

    nodes: list[DrawingNode] = []
    seen: set[str] = set()
    for rp in db.get_run_pages(run_id):
        seen.add(rp["page_uid"])
    for i in store.iter_identities(run_id):
        seen.add(i["page_uid"])
    for puid in sorted(seen):
        raw_ident = store.get_identity_for_page(run_id, puid)
        # EV-15B-8J: the guard's effective view; a rejected sheet number is a
        # node with no printed identifier, exactly like a page with no number.
        ident = (
            effective_identity(raw_ident) if raw_ident is not None else None
        )
        provenance: list[str] = []
        if ident is not None:
            provenance.append("drawing_identities")
        if markers_by_page.get(puid):
            provenance.append("markers")
        category = ident["drawing_category"] if ident is not None else None
        view_kinds = classify_view_kinds(
            marker_kinds=markers_by_page.get(puid, ()),
            drawing_category=category,
        )
        nodes.append(
            DrawingNode(
                page_uid=puid,
                identifier=ident["full_identifier"] if ident is not None else None,
                normalized_identifier=(
                    ident["normalized_identifier"] if ident is not None else None
                ),
                discipline=ident["discipline"] if ident is not None else None,
                drawing_type=ident["drawing_type"] if ident is not None else None,
                drawing_category=category,
                revision=ident["revision_issue"] if ident is not None else None,
                scale=ident["scale"] if ident is not None else None,
                identifier_agreement=ident["agreement"] if ident is not None else None,
                view_kinds=view_kinds,
                confidence=(float(ident["confidence"]) if ident is not None and ident["confidence"] is not None else None),
                provenance=tuple(provenance) or ("pages",),
            )
        )
    return tuple(nodes), {p: v for p, v in markers_by_page.items()}


def build_cross_drawing_graph(
    db, run_id: str, *, store: IndexStore | None = None
) -> CrossDrawingGraph:
    """Build the deterministic cross-drawing graph for one run.

    Pure and idempotent: it reads stored evidence and returns a value object. It
    performs no writes, so it is safe to call on a stopped or read-only run.
    """
    store = store or IndexStore(db)
    drawings, _markers_by_page = _drawing_nodes(db, store, run_id)

    refs_by_id: dict[int, object] = {}
    for ref in store.iter_references(run_id):
        refs_by_id[int(ref["reference_id"])] = ref

    node_by_id = {n["node_id"]: n for n in store.iter_nodes(run_id)}

    relationships: list[Relationship] = []
    for e in store.iter_edges(run_id):
        if e["edge_type"] not in RELATIONSHIP_EDGE_TYPES:
            continue
        src = node_by_id.get(e["src_node_id"])
        dst = node_by_id.get(e["dst_node_id"])
        if src is None or dst is None:
            continue
        ref = refs_by_id.get(e["reference_id"]) if e["reference_id"] is not None else None
        resolution = ref["resolution_status"] if ref is not None else None
        if not resolution or resolution == "pending":
            # Derive honestly from the edge basis when no reference row backs it,
            # but never upgrade an unresolved reference to "resolved".
            resolution = RESOLVED_UNIQUE if e["basis"] in ("direct", "confirmed", EDGE_ELEMENT_MARK) and dst["page_uid"] else TARGET_ABSENT
        provenance = ["relationship_edges"]
        if ref is not None:
            provenance.append('"references"')
        marker_id = ref["marker_id"] if ref is not None else None
        marker_kind = None
        if marker_id is not None:
            marker = store.get_marker(marker_id)
            if marker is not None:
                marker_kind = marker["marker_kind"]
                provenance.append("markers")
        edge_key = e["edge_key"]
        source_page = src["page_uid"] or (ref["page_uid"] if ref is not None else "")
        try:
            edge_evidence = (
                json.loads(e["evidence_json"])
                if e["evidence_json"] and isinstance(e["evidence_json"], str)
                else None
            )
        except (TypeError, ValueError):
            edge_evidence = None
        rel = Relationship(
            dedupe_key=stable_hash(
                "crossrel", e["edge_type"], source_page,
                dst["page_uid"] or (ref["normalized_identifier"] if ref is not None else dst["node_key"]),
                e["reference_id"] or 0,
            ),
            edge_type=e["edge_type"],
            basis=e["basis"],
            confidence=float(e["confidence"]) if e["confidence"] is not None else None,
            source_page_uid=source_page,
            target_page_uid=dst["page_uid"],
            target_identifier=(
                dst["label"]
                or (ref["raw_identifier"] if ref is not None else None)
            ),
            resolution_status=resolution,
            reference_id=e["reference_id"],
            reference_type=ref["reference_type"] if ref is not None else None,
            marker_kind=marker_kind,
            edge_key=edge_key,
            provenance=tuple(provenance),
            evidence=edge_evidence,
        )
        relationships.append(rel)

    # Unresolved references that produced no page-to-page edge (missing /
    # ambiguous) are surfaced so routing can see them without inventing targets.
    edge_refs = {r.reference_id for r in relationships if r.reference_id is not None}
    unresolved: list[Relationship] = []
    for ref in store.iter_references(run_id):
        rid = int(ref["reference_id"])
        if rid in edge_refs:
            continue
        status = ref["resolution_status"]
        if status not in (AMBIGUOUS, INSUFFICIENT, TARGET_ABSENT):
            continue
        unresolved.append(
            Relationship(
                dedupe_key=stable_hash("crossref", ref["reference_key"], status),
                edge_type=(
                    EDGE_DRAWING_REFERENCES
                    if ref["reference_type"] == REF_CALLOUT
                    else EDGE_DRAWING_MENTIONS
                ),
                basis="inferred",
                confidence=float(ref["confidence"]) if ref["confidence"] is not None else None,
                source_page_uid=ref["page_uid"],
                target_page_uid=ref["resolved_target_page_uid"],
                target_identifier=ref["normalized_identifier"] or ref["raw_identifier"],
                resolution_status=status,
                reference_id=rid,
                reference_type=ref["reference_type"],
                edge_key=None,
                provenance=('"references"',),
            )
        )

    relationships.sort(key=lambda r: (r.source_page_uid, r.target_page_uid or "", r.edge_type, r.dedupe_key))
    unresolved.sort(key=lambda r: (r.source_page_uid, r.target_identifier or "", r.dedupe_key))
    return CrossDrawingGraph(
        run_id=run_id,
        drawings=drawings,
        relationships=tuple(relationships),
        unresolved=tuple(unresolved),
    )
