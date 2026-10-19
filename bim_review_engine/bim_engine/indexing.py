"""Phase 2 indexing controller: page-by-page drawing intelligence.

The controller is independent of any AI/chat session. All state lives in
SQLite, so indexing can be interrupted and resumed by a fresh process, and the
per-page results are idempotent and rule-version aware.
"""

from __future__ import annotations

import time
import traceback
from dataclasses import dataclass, field

from .config import Config
from .constants import (
    INDEX_FAILED,
    INDEX_INDEXED,
    INDEX_PENDING,
    INDEX_PROCESSING,
    INDEX_RULE_VERSION,
    STAGE_PAGE,
)
from .drawing_identity import build_identity
from .index_store import IndexStore, stable_hash
from .profiles import find_identifiers, get_profile, detect_profile
from .reconcile import graph_signature, reconcile
from .references import extract_markers_and_references
from .storage import Database, utcnow
from .dimension_annotations import (
    detect_dimension_annotations,
    store_dimension_annotations,
    store_drawing_views,
)
from .tagged_dimensions import (
    detect_tagged_dimension_evidence,
    store_dimension_candidates,
    store_tagged_dimension_chains,
)
from .textgroups import group_text_runs, spans_from_rows


class IndexRunNotFoundError(Exception):
    pass


@dataclass
class IndexOutcome:
    run_id: str
    status: str
    indexed_now: int = 0
    pages_total: int = 0
    indexed: int = 0
    failed: int = 0
    pending: int = 0
    markers: int = 0
    references: int = 0
    identities: int = 0
    edges: int = 0
    duration_s: float = 0.0
    complete: bool = False
    digest: str | None = None
    counts: dict[str, int] = field(default_factory=dict)


class IndexingController:
    def __init__(self, db: Database, config: Config):
        self.db = db
        self.config = config
        self.store = IndexStore(db)

    # ------------------------------------------------------------------
    def _profile_for_runs(self, runs):
        if self.config.profile and self.config.profile != "auto":
            return get_profile(self.config.profile)
        name = detect_profile([r.text for r in runs])
        return get_profile(name)

    def index_page(self, run_id: str, page_uid: str) -> dict[str, int]:
        """Extract identity, groups, markers and references for one page and persist them.

        Raises on failure; the caller records the failure against the page.
        """
        page = self.db.get_page(page_uid)
        if page is None:
            raise LookupError(f"page not found: {page_uid}")
        rows = self.db.get_spans(page_uid)
        spans = spans_from_rows(rows)
        runs = group_text_runs(spans)
        profile = self._profile_for_runs(runs)
        page_w = float(page["width_pt"] or 0.0)
        page_h = float(page["height_pt"] or 0.0)
        rel_path = self.store.page_rel_path(run_id, page_uid) or page_uid

        identity = build_identity(page_uid, rel_path, runs, profile, page_w, page_h)
        references, markers = extract_markers_and_references(
            runs, profile, identity, page_w, page_h
        )

        # Persist only evidence-bearing reconstructed groups.
        marker_addrs = {a.span.address for m in markers for a in m.anchors}
        group_runs = []
        for run in runs:
            has_id = bool(find_identifiers(profile, run.text))
            is_marker = any(m.address in marker_addrs for m in run.members)
            if has_id or is_marker:
                group_runs.append(run)

        counts = self.store.write_page_index(
            run_id, page_uid, identity, group_runs, markers, references, profile.rule_version
        )
        # Element-bound dimension chains are native evidence. They are derived
        # only from the page's preserved text spans and vector primitives; a page
        # extracted before geometry persistence simply yields no chains. Every
        # mark/footprint/chain attempt is also preserved as candidate audit
        # evidence, including refusals and ambiguous nested footprints.
        geometry_version = self.db.get_page_geometry_version(page_uid)
        detection = detect_tagged_dimension_evidence(
            page_uid=page_uid,
            spans=rows,
            geometry=self.db.get_page_geometry(page_uid),
            page_width=page_w,
            page_height=page_h,
            scale=getattr(identity, "scale", None),
            geometry_version=geometry_version,
        )
        counts["dimension_chains"] = store_tagged_dimension_chains(
            self.db, run_id, page_uid, detection.chains
        )
        counts["dimension_candidates"] = store_dimension_candidates(
            self.db, run_id, page_uid, detection.candidates
        )
        # General printed-dimension annotations are a separate evidence layer.
        # They never require an explicit mark, a leader, a closed footprint or a
        # second axis, and they never write a comparison. A Stage-C footprint
        # association is linked to an already admitted chain as provenance only.
        annotation_detection = detect_dimension_annotations(
            page_uid=page_uid,
            spans=rows,
            geometry=self.db.get_page_geometry(page_uid),
            page_width=page_w,
            page_height=page_h,
            scale=getattr(identity, "scale", None),
            geometry_version=geometry_version,
            admitted_chains=detection.chains,
        )
        counts["dimension_annotations"] = store_dimension_annotations(
            self.db, run_id, page_uid, annotation_detection.annotations
        )
        counts["drawing_views"] = store_drawing_views(
            self.db, run_id, page_uid, annotation_detection.views
        )
        return counts

    # ------------------------------------------------------------------
    def index_run(
        self, run_id: str, limit: int | None = None, force: bool = False,
        do_reconcile: bool = True,
    ) -> IndexOutcome:
        run = self.db.get_run(run_id)
        if run is None:
            raise IndexRunNotFoundError(run_id)
        started = time.perf_counter()
        self.store.ensure_index_states(run_id, INDEX_RULE_VERSION)
        self.store.ensure_index_meta(run_id, INDEX_RULE_VERSION, self.config.profile or "auto")
        # Keep the run-level rule version/profile honest across re-index runs.
        self.store.set_index_meta(
            run_id, rule_version=INDEX_RULE_VERSION, profile=self.config.profile or "auto"
        )
        self.store.set_index_meta(run_id, status="running", started_at=utcnow())

        reverted = self.store.reset_processing(run_id)
        if reverted:
            self.db.add_event(run_id, "index_recovery", f"reverted {reverted} in-flight index page(s)")

        pending = self.store.pending_pages(run_id, INDEX_RULE_VERSION, force=force)
        indexed_now = 0
        for state in pending:
            if limit is not None and indexed_now >= limit:
                break
            puid = state["page_uid"]
            self.store.claim_page(run_id, puid)
            try:
                self.index_page(run_id, puid)
                self.store.mark_indexed(run_id, puid, INDEX_RULE_VERSION, {})
                indexed_now += 1
            except Exception as exc:  # per-page failure is recoverable
                self.store.mark_failed(run_id, puid, f"{exc.__class__.__name__}: {exc}")
                self.db.add_error(
                    run_id, STAGE_PAGE, f"index_{exc.__class__.__name__}",
                    str(exc) or exc.__class__.__name__,
                    page_uid=puid, traceback_text=traceback.format_exc(limit=5),
                )
                indexed_now += 1

        # Refresh per-page counts stored in index_states.
        self._refresh_counts(run_id)

        digest = None
        if do_reconcile:
            rec = reconcile(self.db, self.store, run_id)
            digest = self._digest(run_id)
            self.store.set_index_meta(run_id, digest=digest)

        counts = self.store.count_index_states(run_id)
        total = self.db.total_pages_for_run(run_id)
        remaining = counts.get(INDEX_PENDING, 0) + counts.get(INDEX_PROCESSING, 0)
        status = "completed" if remaining == 0 and counts.get(INDEX_FAILED, 0) == 0 else (
            "completed_with_failures" if remaining == 0 else "running"
        )
        self.store.set_index_meta(
            run_id,
            status=status,
            completed_at=utcnow() if remaining == 0 else None,
        )
        derived = self.store.count_derived(run_id)
        outcome = IndexOutcome(
            run_id=run_id,
            status=status,
            indexed_now=indexed_now,
            pages_total=total,
            indexed=counts.get(INDEX_INDEXED, 0),
            failed=counts.get(INDEX_FAILED, 0),
            pending=remaining,
            markers=derived["markers"],
            references=derived["references"],
            identities=derived["identities"],
            edges=derived["edges"],
            duration_s=round(time.perf_counter() - started, 3),
            complete=(remaining == 0 and counts.get(INDEX_FAILED, 0) == 0),
            digest=digest,
            counts=counts,
        )
        return outcome

    def reindex(self, run_id: str, limit: int | None = None, do_reconcile: bool = True) -> IndexOutcome:
        if self.db.get_run(run_id) is None:
            raise IndexRunNotFoundError(run_id)
        self.store.ensure_index_states(run_id, INDEX_RULE_VERSION)
        self.store.reset_all(run_id)
        return self.index_run(run_id, limit=limit, force=True, do_reconcile=do_reconcile)

    def reconcile(self, run_id: str) -> dict:
        if self.db.get_run(run_id) is None:
            raise IndexRunNotFoundError(run_id)
        rec = reconcile(self.db, self.store, run_id)
        self.store.set_index_meta(run_id, digest=self._digest(run_id))
        return rec

    def _refresh_counts(self, run_id: str) -> None:
        rows = self.store.db.conn.execute(
            """
            SELECT i.page_uid,
              (SELECT COUNT(*) FROM drawing_identities d WHERE d.run_id = i.run_id AND d.page_uid = i.page_uid) ident,
              (SELECT COUNT(*) FROM text_groups g WHERE g.run_id = i.run_id AND g.page_uid = i.page_uid) grp,
              (SELECT COUNT(*) FROM markers m WHERE m.run_id = i.run_id AND m.page_uid = i.page_uid) mkr,
              (SELECT COUNT(*) FROM "references" r WHERE r.run_id = i.run_id AND r.page_uid = i.page_uid) ref
            FROM index_states i WHERE i.run_id = ?
            """,
            (run_id,),
        ).fetchall()
        with self.store.db.transaction() as cur:
            for r in rows:
                cur.execute(
                    "UPDATE index_states SET identity_count=?, group_count=?, marker_count=?, reference_count=? "
                    "WHERE run_id=? AND page_uid=?",
                    (r["ident"], r["grp"], r["mkr"], r["ref"], run_id, r["page_uid"]),
                )

    def _digest(self, run_id: str) -> str:
        sig = graph_signature(self.store, run_id)
        return stable_hash("digest", run_id, INDEX_RULE_VERSION, sig)

    # ------------------------------------------------------------------
    def status(self, run_id: str) -> dict:
        if self.db.get_run(run_id) is None:
            raise IndexRunNotFoundError(run_id)
        meta = self.store.get_index_meta(run_id)
        counts = self.store.count_index_states(run_id)
        return {
            "run_id": run_id,
            "profile": meta["profile"] if meta else None,
            "rule_version": meta["rule_version"] if meta else INDEX_RULE_VERSION,
            "index_status": meta["status"] if meta else "not_started",
            "digest": meta["digest"] if meta else None,
            "pages_total": self.db.total_pages_for_run(run_id),
            "page_states": counts,
            "derived": self.store.count_derived(run_id),
            "reference_types": self.store.reference_type_counts(run_id),
            "resolution_states": self.store.resolution_counts(run_id),
        }
