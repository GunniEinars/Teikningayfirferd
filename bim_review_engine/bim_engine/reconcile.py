"""Cross-drawing reference resolution and relationship-graph construction.

Resolution is a pure function of the *stored* evidence for a run, so it is
independent of the order pages were indexed in and can be repeated any number
of times. The graph is scoped by ``run_id``; a match between two drawing numbers
never crosses runs, and never becomes "confirmed" from a number match alone.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .constants import (
    AMBIGUOUS,
    EDGE_CONFIRMED,
    EDGE_DIRECT,
    EDGE_DRAWING_MENTIONS,
    EDGE_DRAWING_REFERENCES,
    EDGE_IDENTITY_OF_PAGE,
    EDGE_INFERRED,
    EDGE_MARKER_BELONGS_TO,
    EDGE_MARKER_POINTS_TO,
    EDGE_SHARED_ELEMENT_MARK,
    EDGE_SELF_REFERENCE,
    INSUFFICIENT,
    REF_CALLOUT,
    REF_TITLE_BLOCK,
    RESOLVED_SELF,
    RESOLVED_UNIQUE,
    TARGET_ABSENT,
)
from .index_store import IndexStore
from .printed_callouts import LOCAL_CALLOUT_METHOD, view_printed_labels
from .profiles import identifier_parts
from .storage import Database
from .structural_notes import collect_view_size_notes
from .tagged_dimensions import add_shared_element_edges
from .view_references import build_view_reference_graph, store_view_reference_edges

_COMMON_PREFIX_MIN = 4


@dataclass
class Candidate:
    page_uid: str
    identity_id: int | None
    match_kind: str
    score: float
    evidence: str


@dataclass
class Resolution:
    status: str
    target_page_uid: str | None
    candidates: list[Candidate] = field(default_factory=list)


def _is_subsequence(short: tuple, long: tuple) -> bool:
    it = iter(long)
    return all(any(x == y for y in it) for x in short)


def _compatible_parts(ref_parts: tuple, ident_parts: tuple) -> bool:
    """True when a reference is a truncated/expanded variant of an identifier.

    Requires a shared project prefix and one group sequence to be a
    subsequence of the other. This deliberately does NOT match different series
    (e.g. ``5-S1-002`` vs ``3-S1-002``) because neither is a subsequence of the
    other.
    """
    if not ref_parts or not ident_parts or ref_parts == ident_parts:
        return False
    if len(ref_parts) < _COMMON_PREFIX_MIN or len(ident_parts) < _COMMON_PREFIX_MIN:
        return False
    prefix = 0
    for a, b in zip(ref_parts, ident_parts):
        if a == b:
            prefix += 1
        else:
            break
    if prefix < _COMMON_PREFIX_MIN:
        return False
    return _is_subsequence(ref_parts, ident_parts) or _is_subsequence(ident_parts, ref_parts)


def resolve_reference(
    ref,
    by_norm: dict[str, list],
    identities,
    *,
    local_view_labels: dict[str, set[str]] | None = None,
) -> Resolution:
    ref_norm = ref["normalized_identifier"]
    ref_parts = identifier_parts(ref_norm)

    # GENERALIZATION-4E: a local detail callout is a printed balloon whose label
    # equals a view heading on the same page. It is not a drawing number. The
    # indexer verified the view label when it wrote the self-resolved row; this
    # re-checks that the same printed label is still present, so a stale row can
    # never remain resolved after the view evidence changes.
    if str(ref["method"] or "") == LOCAL_CALLOUT_METHOD:
        labels = (local_view_labels or {}).get(str(ref["page_uid"]), set())
        if ref_norm in labels:
            return Resolution(
                status=RESOLVED_SELF,
                target_page_uid=ref["page_uid"],
                candidates=[
                    Candidate(
                        ref["page_uid"],
                        None,
                        "local_printed_view_label",
                        1.0,
                        f"label={ref_norm}",
                    )
                ],
            )
        return Resolution(status=TARGET_ABSENT, target_page_uid=None)

    if ref["reference_type"] == REF_TITLE_BLOCK:
        # The sheet's own number resolves to itself by construction.
        own = None
        for idrow in identities:
            if idrow["page_uid"] == ref["page_uid"]:
                own = idrow
                break
        if own is not None:
            return Resolution(
                status=RESOLVED_SELF,
                target_page_uid=ref["page_uid"],
                candidates=[Candidate(ref["page_uid"], own["identity_id"], "self", 1.0, "title_block")],
            )
        return Resolution(status=INSUFFICIENT, target_page_uid=None)

    exact_rows = by_norm.get(ref_norm, [])
    if exact_rows:
        cands = [
            Candidate(r["page_uid"], r["identity_id"], "exact", 1.0, f"normalized={ref_norm}")
            for r in exact_rows
        ]
        if len(cands) == 1:
            status = RESOLVED_SELF if cands[0].page_uid == ref["page_uid"] else RESOLVED_UNIQUE
            return Resolution(status=status, target_page_uid=cands[0].page_uid, candidates=cands)
        return Resolution(status=AMBIGUOUS, target_page_uid=None, candidates=cands)

    partials: list[Candidate] = []
    for idrow in identities:
        if not idrow["normalized_identifier"]:
            continue
        for value in (idrow["normalized_identifier"], idrow["filename_identifier"], idrow["titleblock_identifier"]):
            if not value:
                continue
            iparts = identifier_parts(value)
            if _compatible_parts(ref_parts, iparts):
                score = round(min(len(ref_parts), len(iparts)) / max(len(ref_parts), len(iparts)), 3)
                partials.append(Candidate(idrow["page_uid"], idrow["identity_id"], "partial", score, f"parts={'-'.join(iparts)}"))
                break
    if partials:
        # A partial match is never auto-resolved: it is recorded as insufficient
        # (one candidate) or ambiguous (several) for future review.
        if len(partials) == 1:
            return Resolution(status=INSUFFICIENT, target_page_uid=None, candidates=partials)
        return Resolution(status=AMBIGUOUS, target_page_uid=None, candidates=partials)

    return Resolution(status=TARGET_ABSENT, target_page_uid=None)


def _identity_node_key(idrow) -> str:
    norm = idrow["normalized_identifier"]
    if norm:
        return norm
    return "unidentified:" + idrow["page_uid"]


def reconcile(db: Database, store: IndexStore, run_id: str) -> dict:
    """Resolve every reference in a run and rebuild the relationship graph.

    Idempotent: reconciliation rows for the run are cleared and rebuilt from
    stored evidence in a deterministic order.
    """
    store.clear_reconciliation(run_id)

    # EV-9F: a guard-rejected sheet number is not a resolution target.
    identities = store.iter_effective_identities(run_id)
    by_norm: dict[str, list] = {}
    for idrow in identities:
        for value in (idrow["normalized_identifier"], idrow["filename_identifier"], idrow["titleblock_identifier"]):
            if value:
                by_norm.setdefault(value, []).append(idrow)
    # De-duplicate: a single page must not appear twice under the same key.
    for key, rows in by_norm.items():
        seen = []
        uniq = []
        for r in rows:
            if r["page_uid"] not in seen:
                seen.append(r["page_uid"])
                uniq.append(r)
        by_norm[key] = uniq

    identity_by_page = {i["page_uid"]: i for i in identities}
    local_view_labels: dict[str, set[str]] = {}
    try:
        for row in db.conn.execute(
            "SELECT page_uid, heading FROM drawing_views WHERE run_id = ?", (run_id,)
        ):
            labels = local_view_labels.setdefault(str(row["page_uid"]), set())
            labels.update(view_printed_labels(row["heading"]))
    except Exception:  # noqa: BLE001 - older schema has no view evidence
        local_view_labels = {}

    # Node ids.
    page_node: dict[str, int] = {}
    for rp in db.get_run_pages(run_id):
        puid = rp["page_uid"]
        idrow = identity_by_page.get(puid)
        label = idrow["full_identifier"] if idrow else None
        page_node[puid] = store.upsert_node(
            run_id, "page", puid, puid, label, {"page_index": int(rp["page_index"])}
        )
    ident_node: dict[str, int] = {}
    for idrow in identities:
        key = _identity_node_key(idrow)
        ident_node[idrow["page_uid"]] = store.upsert_node(
            run_id, "drawing_identity", key, idrow["page_uid"], idrow["full_identifier"],
            {"agreement": idrow["agreement"], "type": idrow["drawing_type"]},
        )
        store.add_edge(
            run_id, EDGE_IDENTITY_OF_PAGE, page_node[idrow["page_uid"]], ident_node[idrow["page_uid"]],
            EDGE_DIRECT, 1.0, None, None, src_key=idrow["page_uid"], dst_key=key,
        )

    marker_node: dict[int, int] = {}
    marker_key_by_id: dict[int, str] = {}
    for marker in store.iter_markers(run_id):
        mkey = marker["marker_key"]
        marker_key_by_id[marker["marker_id"]] = mkey
        marker_node[marker["marker_id"]] = store.upsert_node(
            run_id, "marker", mkey, marker["page_uid"], marker["marker_label"],
            {"kind": marker["marker_kind"], "method": marker["method"]},
        )
        if marker["page_uid"] in page_node:
            store.add_edge(
                run_id, EDGE_MARKER_BELONGS_TO, marker_node[marker["marker_id"]],
                page_node[marker["page_uid"]], EDGE_DIRECT, 0.9, None, None,
                src_key=mkey, dst_key=marker["page_uid"],
            )

    refs = store.iter_references(run_id)
    status_counts: dict[str, int] = {}
    for ref in sorted(refs, key=lambda r: (r["page_uid"], r["reference_key"])):
        resolution = resolve_reference(
            ref,
            by_norm,
            identities,
            local_view_labels=local_view_labels,
        )
        status_counts[resolution.status] = status_counts.get(resolution.status, 0) + 1
        store.set_resolution(
            ref["reference_id"], resolution.status, resolution.target_page_uid, len(resolution.candidates)
        )
        for cand in resolution.candidates:
            store.add_candidate(
                run_id, ref["reference_id"], cand.page_uid, cand.identity_id,
                cand.match_kind, cand.score, cand.evidence,
            )

        if ref["reference_type"] == REF_TITLE_BLOCK:
            continue  # identity_of_page already captured

        src_puid = ref["page_uid"]
        if src_puid not in page_node:
            continue
        src = page_node[src_puid]
        ref_key = ref["reference_key"]

        if ref["reference_type"] == REF_CALLOUT:
            edge_type = EDGE_DRAWING_REFERENCES
            base = EDGE_CONFIRMED if resolution.status in (RESOLVED_UNIQUE, RESOLVED_SELF) else EDGE_INFERRED
        else:
            edge_type = EDGE_DRAWING_MENTIONS
            base = EDGE_DIRECT if resolution.status in (RESOLVED_UNIQUE, RESOLVED_SELF) else EDGE_INFERRED

        if resolution.status in (RESOLVED_UNIQUE, RESOLVED_SELF) and resolution.target_page_uid:
            tgt_id = identity_by_page.get(resolution.target_page_uid)
            tgt_key = _identity_node_key(tgt_id) if tgt_id else resolution.target_page_uid
            tgt_node = ident_node.get(resolution.target_page_uid)
            if tgt_node is None:
                tgt_node = store.upsert_node(
                    run_id, "drawing_identity", tgt_key, resolution.target_page_uid, None, None
                )
                ident_node[resolution.target_page_uid] = tgt_node
            store.add_edge(
                run_id, edge_type, src, tgt_node, base, ref["confidence"], ref["reference_id"],
                {"reference_key": ref_key, "status": resolution.status},
                src_key=src_puid, dst_key=tgt_key,
            )
            if resolution.status == RESOLVED_SELF:
                store.add_edge(
                    run_id, EDGE_SELF_REFERENCE, src, src, EDGE_DIRECT, 1.0, ref["reference_id"],
                    {"reference_key": ref_key}, src_key=src_puid, dst_key=src_puid,
                )
            if ref["marker_id"] is not None and ref["marker_id"] in marker_node:
                mkey = marker_key_by_id.get(ref["marker_id"], str(ref["marker_id"]))
                store.add_edge(
                    run_id, EDGE_MARKER_POINTS_TO, marker_node[ref["marker_id"]], tgt_node,
                    EDGE_DIRECT, ref["confidence"], ref["reference_id"],
                    {"reference_key": ref_key}, src_key=mkey, dst_key=tgt_key,
                )
        else:
            tgt_key = "target:" + ref["normalized_identifier"]
            tgt_node = store.upsert_node(
                run_id, "reference_target", tgt_key, None, ref["raw_identifier"],
                {"status": resolution.status, "candidate_count": len(resolution.candidates)},
            )
            store.add_edge(
                run_id, edge_type, src, tgt_node, EDGE_INFERRED, ref["confidence"], ref["reference_id"],
                {"reference_key": ref_key, "status": resolution.status},
                src_key=src_puid, dst_key=tgt_key,
            )

    shared_element_edges = add_shared_element_edges(db, store, run_id, page_node)

    # Phase 20: printed callout -> unique printed target view. This is a
    # view-level navigation/context relationship, persisted in the same graph
    # but deliberately outside RELATIONSHIP_EDGE_TYPES so it cannot create a
    # comparison or change the accepted page-level comparison records.
    view_projection = build_view_reference_graph(
        db, store, run_id, note_provider=collect_view_size_notes
    )
    if view_projection.stale_evidence:
        view_counts = {"view_nodes": 0, "view_edges": 0, "view_edges_attempted": 0}
    else:
        view_counts = store_view_reference_edges(store, run_id, view_projection)

    return {
        "references": len(refs),
        "status_counts": status_counts,
        "nodes": len(store.iter_nodes(run_id)),
        "edges": len(store.iter_edges(run_id)),
        "shared_element_edges": shared_element_edges,
        "view_reference_links_admitted": (
            0
            if view_projection.stale_evidence
            else view_projection.counts.get("view_links_admitted", 0)
        ),
        "view_reference_stale_links_suppressed": (
            view_projection.counts.get("view_links_admitted", 0)
            if view_projection.stale_evidence
            else 0
        ),
        "view_reference_edges": view_counts.get("view_edges", 0),
        "view_reference_nodes": view_counts.get("view_nodes", 0),
        "view_reference_counts": view_projection.counts,
        "view_reference_skipped_reason": (
            "stale view/annotation evidence: " + "; ".join(view_projection.stale_reasons)
            if view_projection.stale_evidence
            else None
        ),
    }


def graph_signature(store: IndexStore, run_id: str) -> list[tuple]:
    """Order-independent signature of the relationship graph.

    Two runs that indexed the same pages in a different order must produce the
    same signature. Used directly by the processing-order-independence tests.
    """
    nodes = {n["node_id"]: n for n in store.iter_nodes(run_id)}
    sig = []
    for e in store.iter_edges(run_id):
        s = nodes.get(e["src_node_id"])
        d = nodes.get(e["dst_node_id"])
        if s is None or d is None:
            continue
        sig.append(
            (
                e["edge_type"],
                s["node_type"], s["node_key"],
                d["node_type"], d["node_key"],
                e["basis"],
                (
                    e["edge_key"]
                    if e["edge_type"] == EDGE_SHARED_ELEMENT_MARK
                    else ""
                ),
            )
        )
    return sorted(sig)
