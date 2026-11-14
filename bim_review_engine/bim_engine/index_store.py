"""Persistence for the Phase 2 drawing-intelligence layer.

This module owns all SQL for the v2 tables, keeping Phase 1's ``storage.py``
focused on PDF extraction. All writes are run-scoped and atomic; derived rows
for a page are replaced in a single transaction so a crash can never record a
half-indexed page as complete.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from typing import Any, Sequence

from .constants import (
    INDEX_FAILED,
    INDEX_INDEXED,
    INDEX_PENDING,
    INDEX_PROCESSING,
    REF_CALLOUT,
    VALID_QUARANTINED,
)
from .drawing_identity import DrawingIdentity
from .printed_callouts import LOCAL_CALLOUT_METHOD
from .references import Marker, Reference
from .storage import Database, utcnow
from .textgroups import TextRun

#: Semantic version of the per-comparison evidence-dependency snapshot stored
#: additively in the existing ``deterministic_json`` payload. It participates in
#: the comparison's dedupe identity, so a comparison re-produced against
#: revalidated evidence is a genuine refresh, never a silent reuse.
EVIDENCE_DEPENDENCY_VERSION = "1.0.0"


def stable_hash(*parts: Any) -> str:
    h = hashlib.sha256()
    for part in parts:
        h.update(repr(part).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def _anchor_key(owner_type: str, owner_key: str, role: str, addr: tuple[int, int, int]) -> str:
    return stable_hash("anchor", owner_type, owner_key, role, addr)


class IndexStore:
    def __init__(self, db: Database):
        self.db = db

    # -- index state -------------------------------------------------------
    def ensure_index_states(self, run_id: str, rule_version: str) -> int:
        """Create a pending index row for every page in the run (idempotent)."""
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT OR IGNORE INTO index_states (run_id, page_uid, status, rule_version)
                SELECT ?, rp.page_uid, ?, ? FROM run_pages rp WHERE rp.run_id = ?
                """,
                (run_id, INDEX_PENDING, rule_version, run_id),
            )
            return cur.rowcount

    def ensure_index_meta(self, run_id: str, rule_version: str, profile: str) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT OR IGNORE INTO index_run_meta (run_id, rule_version, profile, status)
                VALUES (?, ?, ?, ?)
                """,
                (run_id, rule_version, profile, "pending"),
            )

    def set_index_meta(self, run_id: str, **fields: Any) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.db.transaction() as cur:
            cur.execute(
                f"UPDATE index_run_meta SET {cols} WHERE run_id = ?",
                (*fields.values(), run_id),
            )

    def get_index_meta(self, run_id: str):
        return self.db.conn.execute(
            "SELECT * FROM index_run_meta WHERE run_id = ?", (run_id,)
        ).fetchone()

    def pending_pages(self, run_id: str, rule_version: str, force: bool = False) -> list:
        if force:
            return self.db.conn.execute(
                "SELECT * FROM index_states WHERE run_id = ? AND status != ? "
                "ORDER BY page_uid",
                (run_id, INDEX_PROCESSING),
            ).fetchall()
        return self.db.conn.execute(
            "SELECT * FROM index_states WHERE run_id = ? AND "
            "(status IN (?, ?) OR rule_version != ?) ORDER BY page_uid",
            (run_id, INDEX_PENDING, INDEX_FAILED, rule_version),
        ).fetchall()

    def reset_processing(self, run_id: str) -> int:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE index_states SET status = ?, claimed_at = NULL "
                "WHERE run_id = ? AND status = ?",
                (INDEX_PENDING, run_id, INDEX_PROCESSING),
            )
            return cur.rowcount

    def reset_all(self, run_id: str) -> int:
        """Mark every page as needing reindexing (rule change / forced reindex)."""
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE index_states SET status = ?, claimed_at = NULL, rule_version = ? "
                "WHERE run_id = ?",
                (INDEX_PENDING, "", run_id),
            )
            return cur.rowcount

    # -- semantic evidence revalidation -----------------------------------
    def evidence_revalidation_state(self, run_id: str) -> dict[str, dict[str, Any]]:
        """Per-page derived engineering-evidence state (read-only).

        This is the single projection used both to queue revalidation and to
        decide whether a persisted V2 comparison/finding still rests on current
        evidence. A page is ``stale`` when it carries a tagged dimension chain
        from an older ``evidence_admission_version``/extractor, a chain without
        complete or consistent per-component provenance, or an OCR-assisted
        annotation whose persisted OCR engineering-evidence version is not
        current.

        The state also records a per-page *generation* timestamp derived only
        from existing durable rows (chain/annotation creation and the coverage
        pass that last revalidated the page). Comparing that generation with the
        timestamp recorded when a comparison was first produced is what prevents
        an old V2 result from becoming current again merely because its page was
        re-indexed.

        Native-only material with no chain/OCR-annotation evidence is not
        touched. Raw OCR observations and the OCR cache are deliberately not
        part of this check: they remain reusable.
        """

        import sqlite3

        from .constants import TAGGED_DIMENSION_EXTRACTOR_VERSION
        from .ocr_engineering_evidence import (
            ocr_annotation_evidence_is_current,
        )
        from .tagged_dimensions import (
            chain_context_is_native,
            chain_evidence_compatibility,
        )

        def _empty(page_uid: str) -> dict[str, Any]:
            return {
                "page_uid": page_uid,
                "has_chains": False,
                "chain_stale": False,
                "chain_comparison_current": False,
                "chain_generation": None,
                # Per-chain projection keyed by the canonical ``chain_key``.
                # A page may carry several chains; page-level presence must never
                # stand in for the exact chain a comparison consumed.
                "chains": {},
                "has_annotations": False,
                "ocr_annotations_total": 0,
                "ocr_annotations_current": 0,
                "ocr_annotations_stale": 0,
                "annotation_stale": False,
                "annotation_generation": None,
                "pass_generation": None,
                "stale": False,
                "generation": None,
            }

        state: dict[str, dict[str, Any]] = {}

        def _entry(page_uid: str) -> dict[str, Any]:
            return state.setdefault(page_uid, _empty(page_uid))

        def _later(current: str | None, candidate: Any) -> str | None:
            text = str(candidate or "")
            if not text:
                return current
            if current is None or text > current:
                return text
            return current

        # Every persisted chain is validated, not only the rows that visibly
        # lack a marker. A row can carry the current version string yet declare
        # corrupt/contradictory component provenance; that must still fail closed.
        try:
            rows = self.db.conn.execute(
                "SELECT page_uid, chain_key, element_mark, element_type, "
                "property_name, direction, value, unit, scale, validation_status, "
                "extractor_version, footprint_json, chain_json, created_at "
                "FROM dimension_chains WHERE run_id = ?",
                (run_id,),
            ).fetchall()
        except sqlite3.OperationalError:  # pre-v10 database
            rows = ()
        for row in rows:
            page_uid = str(row["page_uid"])
            entry = _entry(page_uid)
            entry["has_chains"] = True
            entry["chain_generation"] = _later(
                entry["chain_generation"], row["created_at"]
            )
            chain_key = str(row["chain_key"] or "")
            extractor_current = (
                str(row["extractor_version"]) == TAGGED_DIMENSION_EXTRACTOR_VERSION
            )
            try:
                payload = json.loads(row["chain_json"] or "null")
            except (TypeError, ValueError):
                payload = None
            compatible = extractor_current
            if compatible:
                compatible, _reason = chain_evidence_compatibility(payload)
            origin = ""
            if isinstance(payload, dict):
                origin = str(payload.get("evidence_origin") or "").strip().lower()
            context_native = (
                origin != "ocr" or chain_context_is_native(payload)
            )
            # Current admission, but an OCR chain whose comparison context is not
            # explicitly native cannot support a comparable V2 result. It is not
            # a revalidation target; it simply is not comparison-eligible.
            comparison_usable = bool(compatible and context_native)
            validation_comparable = (
                str(row["validation_status"]) != VALID_QUARANTINED
            )
            try:
                footprint = json.loads(row["footprint_json"] or "null")
            except (TypeError, ValueError):
                footprint = None
            boundaries = (
                payload.get("boundaries") if isinstance(payload, dict) else None
            )
            if chain_key:
                entry["chains"][chain_key] = {
                    "chain_key": chain_key,
                    "element_mark": str(row["element_mark"] or ""),
                    "element_type": str(row["element_type"] or ""),
                    "property_name": str(row["property_name"] or ""),
                    "direction": str(row["direction"] or ""),
                    "value": row["value"],
                    "unit": str(row["unit"] or ""),
                    "scale": str(row["scale"] or ""),
                    "validation_status": str(row["validation_status"] or ""),
                    "created_at": str(row["created_at"] or ""),
                    "evidence_origin": origin,
                    "footprint": (
                        list(footprint)
                        if isinstance(footprint, (list, tuple))
                        else None
                    ),
                    "boundaries": (
                        list(boundaries)
                        if isinstance(boundaries, (list, tuple))
                        else None
                    ),
                    "compatible": bool(compatible),
                    "comparison_current": comparison_usable,
                    "validation_comparable": bool(validation_comparable),
                }
            if not extractor_current:
                entry["chain_stale"] = True
                continue
            if not compatible:
                entry["chain_stale"] = True
                continue
            if not context_native:
                continue
            entry["chain_comparison_current"] = True

        try:
            annotation_rows = self.db.conn.execute(
                "SELECT page_uid, evidence_json, created_at FROM dimension_annotations "
                "WHERE run_id = ? AND instr(evidence_json, '\"evidence_origin\"') > 0",
                (run_id,),
            ).fetchall()
        except sqlite3.OperationalError:  # pre-v12 database
            annotation_rows = ()
        for row in annotation_rows:
            page_uid = str(row["page_uid"])
            entry = _entry(page_uid)
            entry["has_annotations"] = True
            entry["annotation_generation"] = _later(
                entry["annotation_generation"], row["created_at"]
            )
            try:
                evidence = json.loads(row["evidence_json"] or "{}")
            except (TypeError, ValueError):
                evidence = None
            if not isinstance(evidence, dict):
                evidence = {}
            if str(evidence.get("evidence_origin") or "") != "ocr":
                continue
            entry["ocr_annotations_total"] += 1
            if ocr_annotation_evidence_is_current(evidence):
                entry["ocr_annotations_current"] += 1
            else:
                entry["ocr_annotations_stale"] += 1
                entry["annotation_stale"] = True

        try:
            pass_rows = self.db.conn.execute(
                "SELECT page_uid, MAX(updated_at) AS generation "
                "FROM analysis_run_pass_completeness WHERE analysis_run_id = ? "
                "GROUP BY page_uid",
                (run_id,),
            ).fetchall()
        except sqlite3.OperationalError:  # pre-v15 database
            pass_rows = ()
        for row in pass_rows:
            entry = _entry(str(row["page_uid"]))
            entry["pass_generation"] = _later(
                entry["pass_generation"], row["generation"]
            )

        for entry in state.values():
            entry["stale"] = bool(entry["chain_stale"] or entry["annotation_stale"])
            generation = None
            for key in ("chain_generation", "annotation_generation", "pass_generation"):
                generation = _later(generation, entry[key])
            entry["generation"] = generation
        return state

    def evidence_revalidation_pages(self, run_id: str) -> list[str]:
        """Pages whose persisted engineering evidence must be revalidated."""

        state = self.evidence_revalidation_state(run_id)
        return sorted(page for page, entry in state.items() if entry["stale"])

    def dependency_generation(
        self, entry: dict[str, Any] | None, *, chain_dependent: bool
    ) -> str | None:
        """The relevant per-page evidence generation for one comparison.

        A chain-backed V2 comparison depends on the chain/coverage-pass rows; a
        native-text/level comparison depends on the annotation/coverage-pass
        rows. Any re-index/revalidation writes a newer generation, which makes
        the old comparison non-current until it is produced again.
        """

        if not entry:
            return None
        keys = (
            ("chain_generation", "pass_generation")
            if chain_dependent
            else ("annotation_generation", "pass_generation")
        )
        latest = None
        for key in keys:
            value = str(entry.get(key) or "")
            if value and (latest is None or value > latest):
                latest = value
        return latest

    def evidence_dependency_snapshot(
        self,
        run_id: str,
        page_uids: Sequence[str],
        *,
        chain_dependent: bool,
        state: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Record the evidence generation a new V2 comparison actually consumed.

        This is additive metadata inside the existing comparison payload; it is
        not a second evidence store and it creates no new table. It lets the
        read-side projection distinguish "never changed" from "the page was
        revalidated after this result was produced".
        """

        if state is None:
            state = self.evidence_revalidation_state(run_id)
        pages: dict[str, dict[str, Any]] = {}
        for page_uid in sorted({str(page) for page in page_uids if page}):
            entry = state.get(page_uid)
            pages[page_uid] = {
                "present": entry is not None,
                "generation": self.dependency_generation(
                    entry, chain_dependent=chain_dependent
                ),
                "chain_stale": bool(entry and entry.get("chain_stale")),
                "annotation_stale": bool(entry and entry.get("annotation_stale")),
                "has_chains": bool(entry and entry.get("has_chains")),
                "chain_comparison_current": bool(
                    entry and entry.get("chain_comparison_current")
                ),
            }
        return {
            "version": EVIDENCE_DEPENDENCY_VERSION,
            "chain_dependent": bool(chain_dependent),
            "pages": pages,
        }

    def evidence_dependency_is_current(
        self,
        snapshot: Any,
        state: dict[str, dict[str, Any]] | None = None,
        *,
        run_id: str | None = None,
    ) -> tuple[bool, str]:
        """Whether a recorded dependency snapshot still matches current evidence.

        Fails closed: an absent/malformed snapshot, an unknown page, missing
        evidence that the comparison consumed, or a generation change all make
        the historical result non-current.
        """

        if not isinstance(snapshot, dict):
            return False, "dependency_snapshot_missing"
        if str(snapshot.get("version") or "") != EVIDENCE_DEPENDENCY_VERSION:
            return False, "dependency_version_incompatible"
        pages = snapshot.get("pages")
        if not isinstance(pages, dict) or not pages:
            return False, "dependency_pages_missing"
        chain_dependent = bool(snapshot.get("chain_dependent"))
        if state is None:
            if run_id is None:
                return False, "dependency_state_unavailable"
            state = self.evidence_revalidation_state(run_id)
        for page_uid, recorded in pages.items():
            page = str(page_uid)
            entry = state.get(page)
            if entry is None:
                return False, f"dependency_page_missing:{page}"
            if chain_dependent:
                # A chain-dependent comparison consumed a dimension chain on
                # every dependent page. Its presence and comparison usability
                # must be demonstrable in the *current* evidence and in what the
                # comparison recorded; a coverage-pass generation alone proves
                # neither.
                if bool(entry.get("chain_stale")):
                    return False, f"chain_evidence_incompatible:{page}"
                if not bool(entry.get("has_chains")):
                    return False, f"source_evidence_unproven:{page}"
                if not str(entry.get("chain_generation") or ""):
                    # A chain row exists but its evidence generation is absent.
                    # A coverage-pass timestamp must not conceal that.
                    return False, f"source_evidence_unproven:{page}"
                if not bool(entry.get("chain_comparison_current")):
                    return False, f"chain_evidence_not_comparable:{page}"
                if bool(recorded.get("chain_stale")):
                    return False, f"chain_evidence_incompatible:{page}"
                if not bool(recorded.get("has_chains")):
                    return False, f"source_evidence_unproven:{page}"
                if not bool(recorded.get("chain_comparison_current")):
                    return False, f"chain_evidence_not_comparable:{page}"
            current_generation = self.dependency_generation(
                entry, chain_dependent=chain_dependent
            )
            recorded_generation = recorded.get("generation")
            recorded_generation = (
                str(recorded_generation) if recorded_generation else None
            )
            if recorded_generation and not current_generation:
                return False, f"evidence_missing_since_comparison:{page}"
            if current_generation and not recorded_generation:
                return False, f"evidence_generation_unrecorded:{page}"
            if (
                recorded_generation
                and current_generation
                and recorded_generation != current_generation
            ):
                return False, f"evidence_changed_since_comparison:{page}"
        return True, "current"

    def queue_evidence_revalidation(self, run_id: str) -> list[str]:
        """Return stale-evidence pages to the pending queue (idempotent).

        The pages are re-indexed under the current evidence-admission rules. The
        verified OCR cache is untouched, so a warm page reuses completed OCR
        results and performs no new inference merely because the downstream
        engineering interpretation changed.
        """

        pages = self.evidence_revalidation_pages(run_id)
        if not pages:
            return []
        for start in range(0, len(pages), 400):
            chunk = pages[start : start + 400]
            placeholders = ",".join("?" for _ in chunk)
            with self.db.transaction() as cur:
                cur.execute(
                    "UPDATE index_states SET status = ?, claimed_at = NULL, "
                    "error = NULL WHERE run_id = ? AND status != ? "
                    f"AND page_uid IN ({placeholders})",
                    (INDEX_PENDING, run_id, INDEX_PROCESSING, *chunk),
                )
        return pages

    def page_rel_path(self, run_id: str, page_uid: str) -> str | None:
        row = self.db.conn.execute(
            """
            SELECT rf.rel_path FROM run_pages rp
            JOIN run_files rf ON rf.run_file_id = rp.run_file_id
            WHERE rp.run_id = ? AND rp.page_uid = ?
            """,
            (run_id, page_uid),
        ).fetchone()
        return row["rel_path"] if row else None

    def claim_page(self, run_id: str, page_uid: str) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE index_states SET status = ?, claimed_at = ?, attempts = attempts + 1 "
                "WHERE run_id = ? AND page_uid = ?",
                (INDEX_PROCESSING, utcnow(), run_id, page_uid),
            )

    def mark_indexed(
        self, run_id: str, page_uid: str, rule_version: str, counts: dict[str, int]
    ) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                UPDATE index_states SET status = ?, rule_version = ?, indexed_at = ?,
                    identity_count = ?, group_count = ?, marker_count = ?, reference_count = ?,
                    error = NULL
                WHERE run_id = ? AND page_uid = ?
                """,
                (
                    INDEX_INDEXED,
                    rule_version,
                    utcnow(),
                    counts.get("identity", 0),
                    counts.get("groups", 0),
                    counts.get("markers", 0),
                    counts.get("references", 0),
                    run_id,
                    page_uid,
                ),
            )

    def mark_pending(
        self, run_id: str, page_uid: str, error: str | None = None
    ) -> None:
        """Return an interrupted page to the pending queue without marking it done."""

        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE index_states SET status = ?, error = ?, claimed_at = NULL "
                "WHERE run_id = ? AND page_uid = ?",
                (INDEX_PENDING, error[:1000] if error else None, run_id, page_uid),
            )

    def mark_failed(self, run_id: str, page_uid: str, error: str) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE index_states SET status = ?, error = ? WHERE run_id = ? AND page_uid = ?",
                (INDEX_FAILED, error[:1000], run_id, page_uid),
            )

    # -- coverage passes --------------------------------------------------
    def start_coverage_pass(
        self, run_id: str, *, feature_enabled: bool, policy_version: str = ""
    ) -> str:
        pass_id = "covpass-" + uuid.uuid4().hex
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO analysis_run_passes(analysis_run_id, pass_id, "
                "feature_enabled, policy_version, status, started_at, "
                "pages_evaluated) VALUES(?,?,?,?,?,?,0)",
                (
                    run_id,
                    pass_id,
                    1 if feature_enabled else 0,
                    str(policy_version),
                    "running",
                    utcnow(),
                ),
            )
        return pass_id

    def finish_coverage_pass(self, pass_id: str, *, status: str = "completed") -> None:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE analysis_run_passes SET status = ?, completed_at = ?, "
                "pages_evaluated = (SELECT COUNT(*) FROM "
                "analysis_run_pass_completeness WHERE pass_id = ?) "
                "WHERE pass_id = ?",
                (str(status), utcnow(), str(pass_id), str(pass_id)),
            )

    def latest_coverage_pass(self, run_id: str):
        return self.db.conn.execute(
            "SELECT * FROM analysis_run_passes WHERE analysis_run_id = ? "
            "ORDER BY started_at DESC, rowid DESC LIMIT 1",
            (run_id,),
        ).fetchone()

    def record_page_coverage(
        self,
        *,
        run_id: str,
        pass_id: str,
        page_uid: str,
        source_sha256: str,
        native_complete: bool,
        ocr_required: bool,
        ocr_complete: bool,
        page_status: str,
        reasons: Sequence[str],
        identity_status: str = "not_evaluated",
        identity_applicability: str = "not_evaluated",
        generation_id: str = "",
        regions_total: int = 0,
        regions_completed: int = 0,
        regions_unread: int = 0,
        regions_inspected_no_text: int = 0,
        regions_no_text: int = 0,
        engineering_analysis_status: str = "not_evaluated",
        identity_snapshot: dict | None = None,
    ) -> None:
        """Persist a non-OCR page's current-pass coverage without importing OCR.

        The indexing controller must record an explicit current-pass result for
        every page it touches, including OCR-disabled and failed pages. Otherwise
        an earlier pass's success row could be mistaken for the current pass.
        ``identity_snapshot`` preserves this pass's identity/provenance even if a
        later pass replaces the live ``drawing_identities`` row. ``None`` leaves
        an existing snapshot unchanged; an empty dict explicitly clears it.
        """

        reasons_json = json.dumps(list(reasons), ensure_ascii=False, sort_keys=True)
        identity_json = (
            json.dumps(identity_snapshot, ensure_ascii=False, sort_keys=True)
            if identity_snapshot is not None
            else None
        )
        now = utcnow()
        values = (
            run_id,
            pass_id,
            page_uid,
            source_sha256,
            str(generation_id),
            1 if native_complete else 0,
            1 if ocr_required else 0,
            1 if ocr_complete else 0,
            int(regions_total),
            int(regions_completed),
            int(regions_unread),
            int(regions_inspected_no_text),
            int(regions_no_text),
            str(page_status),
            str(identity_status),
            str(identity_applicability),
            str(engineering_analysis_status),
            reasons_json,
            now,
        )
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO analysis_run_pass_completeness("
                "analysis_run_id, pass_id, page_uid, source_file_sha256, "
                "generation_id, native_complete, ocr_required, ocr_complete, "
                "regions_total, regions_completed, regions_unread, "
                "regions_inspected_no_text, regions_no_text, page_status, "
                "identity_status, identity_applicability, "
                "engineering_analysis_status, reasons_json, "
                "identity_snapshot_json, updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(analysis_run_id, pass_id, page_uid) DO UPDATE SET "
                "source_file_sha256=excluded.source_file_sha256, "
                "generation_id=excluded.generation_id, "
                "native_complete=excluded.native_complete, "
                "ocr_required=excluded.ocr_required, "
                "ocr_complete=excluded.ocr_complete, "
                "regions_total=excluded.regions_total, "
                "regions_completed=excluded.regions_completed, "
                "regions_unread=excluded.regions_unread, "
                "regions_inspected_no_text=excluded.regions_inspected_no_text, "
                "regions_no_text=excluded.regions_no_text, "
                "page_status=excluded.page_status, "
                "identity_status=excluded.identity_status, "
                "identity_applicability=excluded.identity_applicability, "
                "engineering_analysis_status=excluded.engineering_analysis_status, "
                "reasons_json=excluded.reasons_json, "
                "identity_snapshot_json=COALESCE("
                "excluded.identity_snapshot_json, identity_snapshot_json), "
                "updated_at=excluded.updated_at",
                (*values[:18], identity_json, values[18]),
            )
            cur.execute(
                "INSERT INTO analysis_run_completeness("
                "analysis_run_id, page_uid, source_file_sha256, generation_id, "
                "pass_id, native_complete, ocr_required, ocr_complete, "
                "regions_total, regions_completed, regions_unread, "
                "regions_inspected_no_text, regions_no_text, page_status, "
                "identity_status, identity_applicability, "
                "engineering_analysis_status, reasons_json, "
                "identity_snapshot_json, updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(analysis_run_id, page_uid) DO UPDATE SET "
                "source_file_sha256=excluded.source_file_sha256, "
                "generation_id=excluded.generation_id, pass_id=excluded.pass_id, "
                "native_complete=excluded.native_complete, "
                "ocr_required=excluded.ocr_required, "
                "ocr_complete=excluded.ocr_complete, "
                "regions_total=excluded.regions_total, "
                "regions_completed=excluded.regions_completed, "
                "regions_unread=excluded.regions_unread, "
                "regions_inspected_no_text=excluded.regions_inspected_no_text, "
                "regions_no_text=excluded.regions_no_text, "
                "page_status=excluded.page_status, "
                "identity_status=excluded.identity_status, "
                "identity_applicability=excluded.identity_applicability, "
                "engineering_analysis_status=excluded.engineering_analysis_status, "
                "reasons_json=excluded.reasons_json, "
                "identity_snapshot_json=COALESCE("
                "excluded.identity_snapshot_json, identity_snapshot_json), "
                "updated_at=excluded.updated_at",
                (
                    run_id,
                    page_uid,
                    source_sha256,
                    str(generation_id),
                    pass_id,
                    *values[5:18],
                    identity_json,
                    values[18],
                ),
            )

    def record_page_failure(
        self,
        *,
        run_id: str,
        pass_id: str,
        page_uid: str,
        source_sha256: str,
        native_complete: bool,
        feature_enabled: bool,
        error: str,
    ) -> None:
        page_status = "partially_analyzed" if native_complete else "unread"
        self.record_page_coverage(
            run_id=run_id,
            pass_id=pass_id,
            page_uid=page_uid,
            source_sha256=source_sha256,
            native_complete=native_complete,
            ocr_required=bool(feature_enabled),
            ocr_complete=False,
            page_status=page_status,
            reasons=(
                f"page processing did not complete: {error}",
                "absence of results for this page is not evidence of a clean drawing",
            ),
            identity_status="unresolved" if feature_enabled else "not_evaluated",
            identity_applicability="not_evaluated",
            identity_snapshot={},
        )

    def count_index_states(self, run_id: str) -> dict[str, int]:
        rows = self.db.conn.execute(
            "SELECT status, COUNT(*) n FROM index_states WHERE run_id = ? GROUP BY status",
            (run_id,),
        ).fetchall()
        return {r["status"]: int(r["n"]) for r in rows}

    def indexed_page_uids(self, run_id: str) -> list[str]:
        return [
            r["page_uid"]
            for r in self.db.conn.execute(
                "SELECT page_uid FROM index_states WHERE run_id = ? AND status = ? ORDER BY page_uid",
                (run_id, INDEX_INDEXED),
            ).fetchall()
        ]

    def page_rule_version(self, run_id: str, page_uid: str) -> str | None:
        row = self.db.conn.execute(
            "SELECT rule_version FROM index_states WHERE run_id = ? AND page_uid = ?",
            (run_id, page_uid),
        ).fetchone()
        return row["rule_version"] if row else None

    # -- writing one page --------------------------------------------------
    def write_page_index(
        self,
        run_id: str,
        page_uid: str,
        identity: DrawingIdentity,
        groups: Sequence[TextRun],
        markers: Sequence[Marker],
        references: Sequence[Reference],
        rule_version: str,
    ) -> dict[str, int]:
        """Atomically replace all derived Phase 2 rows for one page."""
        now = utcnow()
        with self.db.transaction() as cur:
            # Clear previous derived rows for this page (order respects FKs).
            cur.execute(
                "DELETE FROM reference_candidates WHERE reference_id IN "
                "(SELECT reference_id FROM \"references\" WHERE run_id = ? AND page_uid = ?)",
                (run_id, page_uid),
            )
            cur.execute('DELETE FROM "references" WHERE run_id = ? AND page_uid = ?', (run_id, page_uid))
            cur.execute("DELETE FROM markers WHERE run_id = ? AND page_uid = ?", (run_id, page_uid))
            cur.execute(
                "DELETE FROM evidence_anchors WHERE run_id = ? AND page_uid = ?",
                (run_id, page_uid),
            )
            cur.execute("DELETE FROM text_groups WHERE run_id = ? AND page_uid = ?", (run_id, page_uid))
            cur.execute(
                "DELETE FROM titleblock_fields WHERE run_id = ? AND page_uid = ?",
                (run_id, page_uid),
            )
            cur.execute(
                "DELETE FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
                (run_id, page_uid),
            )

            identity_key = stable_hash("identity", rule_version, page_uid)
            cur.execute(
                """
                INSERT INTO drawing_identities (run_id, page_uid, identity_key, full_identifier,
                    normalized_identifier, filename_identifier, titleblock_identifier,
                    identifier_source, agreement, drawing_title, drawing_type, drawing_category,
                    discipline, revision_issue, scale, confidence, evidence_json, method,
                    rule_version, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id, page_uid, identity_key, identity.full_identifier,
                    identity.normalized_identifier, identity.filename_identifier,
                    identity.titleblock_identifier, identity.identifier_source,
                    identity.agreement, identity.drawing_title, identity.drawing_type,
                    identity.drawing_category, identity.discipline, identity.revision_issue,
                    identity.scale, identity.confidence,
                    json.dumps(identity.evidence, ensure_ascii=False, sort_keys=True),
                    identity.method, rule_version, now,
                ),
            )
            identity_id = int(cur.lastrowid)

            field_count = 0
            for key in sorted(identity.titleblock.fields):
                fv = identity.titleblock.fields[key]
                field_key_hash = stable_hash("field", page_uid, key)
                cur.execute(
                    """
                    INSERT INTO titleblock_fields (run_id, page_uid, identity_id, field_key,
                        field_value, label_text, x0, y0, x1, y1, method, confidence, field_key_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, page_uid, identity_id, key, fv.value, fv.label_text,
                        fv.x0, fv.y0, fv.x1, fv.y1, fv.method, fv.confidence, field_key_hash,
                    ),
                )
                field_count += 1
                self._insert_anchors(
                    cur, run_id, page_uid, "titleblock_field", field_key_hash, fv.anchors
                )

            # Persist the reconstructed groups that carry evidence.
            group_count = 0
            persisted_group_keys: set[str] = set()
            wanted_runs: list[TextRun] = []
            wanted_runs.extend(groups)
            for run in wanted_runs:
                if not run.members:
                    continue
                gkey = stable_hash(
                    "group", page_uid, run.members[0].address,
                    tuple((m.address, m.text) for m in run.members),
                )
                if gkey in persisted_group_keys:
                    continue
                persisted_group_keys.add(gkey)
                origin = str(getattr(run, "evidence_origin", "native") or "native")
                if origin == "ocr":
                    method = "spatial_run_ocr"
                    confidence = min(0.9, float(getattr(run, "ocr_confidence", None) or 0.5))
                elif origin == "fused":
                    method = "spatial_run_fused"
                    confidence = 0.9
                else:
                    method = "spatial_run"
                    confidence = 0.9
                cur.execute(
                    """
                    INSERT INTO text_groups (run_id, page_uid, group_key, group_kind, text,
                        x0, y0, x1, y1, member_count, method, confidence, rule_version)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, page_uid, gkey, "text_run", run.text,
                        run.x0, run.y0, run.x1, run.y1, len(run.members),
                        method, confidence, rule_version,
                    ),
                )
                group_count += 1
                anchors = [("member", m) for m in run.members]
                self._insert_anchors(cur, run_id, page_uid, "text_group", gkey, anchors)

            # Markers first so references can point at their DB ids.
            marker_ids: list[int] = []
            for marker in markers:
                mkey = stable_hash(
                    "marker", page_uid, marker.method,
                    round(marker.x0, 1), round(marker.y0, 1), marker.marker_label,
                )
                cur.execute(
                    """
                    INSERT INTO markers (run_id, page_uid, marker_key, marker_kind,
                        marker_label, raw_text, x0, y0, x1, y1, method, confidence, rule_version)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, page_uid, mkey, marker.marker_kind, marker.marker_label,
                        marker.raw_text, marker.x0, marker.y0, marker.x1, marker.y1,
                        marker.method, marker.confidence, rule_version,
                    ),
                )
                marker_id = int(cur.lastrowid)
                marker_ids.append(marker_id)
                self._insert_anchors(cur, run_id, page_uid, "marker", mkey, marker.anchors)

            reference_count = 0
            for ref in references:
                rkey = stable_hash(
                    "reference", page_uid, ref.reference_type, ref.normalized_identifier,
                    round(ref.x0, 1), round(ref.y0, 1),
                )
                marker_id = (
                    marker_ids[ref.marker_index]
                    if ref.marker_index is not None and 0 <= ref.marker_index < len(marker_ids)
                    else None
                )
                cur.execute(
                    """
                    INSERT INTO "references" (run_id, page_uid, reference_key, source_identity_id,
                        marker_id, reference_type, raw_identifier, normalized_identifier,
                        x0, y0, x1, y1, context_text, method, confidence, is_self_reference,
                        resolution_status, rule_version, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
                    """,
                    (
                        run_id, page_uid, rkey, identity_id, marker_id, ref.reference_type,
                        ref.raw_identifier, ref.normalized_identifier, ref.x0, ref.y0,
                        ref.x1, ref.y1, ref.context_text, ref.method, ref.confidence,
                        int(ref.is_self_reference), rule_version, now,
                    ),
                )
                reference_count += 1
                self._insert_anchors(cur, run_id, page_uid, "reference", rkey, ref.anchors)

        return {
            "identity": 1,
            "fields": field_count,
            "groups": group_count,
            "markers": len(markers),
            "references": reference_count,
        }

    def write_local_callout_references(
        self,
        run_id: str,
        page_uid: str,
        callouts: Sequence[Any],
        rule_version: str,
    ) -> dict[str, int]:
        """Persist admitted local detail callouts as explicit references.

        A local callout is not a cross-sheet drawing number. It is a printed
        balloon whose label equals exactly one printed view heading on the same
        page. The row is therefore stored as a self-resolved callout reference
        with the exact balloon geometry, so the existing view-reference
        projection and UI can display it without a parallel relationship store.
        """

        admitted = [
            callout
            for callout in callouts
            if bool(getattr(callout, "admitted", False))
        ]
        if not admitted:
            return {"markers": 0, "references": 0}
        now = utcnow()
        marker_count = 0
        reference_count = 0
        with self.db.transaction() as cur:
            cur.execute(
                'DELETE FROM "references" WHERE run_id = ? AND page_uid = ? AND method = ?',
                (run_id, page_uid, LOCAL_CALLOUT_METHOD),
            )
            cur.execute(
                "DELETE FROM markers WHERE run_id = ? AND page_uid = ? AND method = ?",
                (run_id, page_uid, LOCAL_CALLOUT_METHOD),
            )
            for callout in admitted:
                label = str(getattr(callout, "label", "") or "")
                normalized = str(getattr(callout, "normalized_label", "") or label)
                if not label:
                    continue
                callout_bbox = tuple(
                    float(value) for value in getattr(callout, "callout_bbox", ())
                )
                label_bbox = tuple(
                    float(value) for value in getattr(callout, "label_bbox", ())
                )
                if len(callout_bbox) != 4 or len(label_bbox) != 4:
                    continue
                marker_key = stable_hash(
                    "local-callout-marker",
                    page_uid,
                    normalized,
                    *(round(value, 1) for value in callout_bbox),
                )
                cur.execute(
                    """
                    INSERT INTO markers (run_id, page_uid, marker_key, marker_kind,
                        marker_label, raw_text, x0, y0, x1, y1, method, confidence, rule_version)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        page_uid,
                        marker_key,
                        "detail_callout",
                        label,
                        label,
                        callout_bbox[0],
                        callout_bbox[1],
                        callout_bbox[2],
                        callout_bbox[3],
                        LOCAL_CALLOUT_METHOD,
                        float(getattr(callout, "confidence", 0.85) or 0.85),
                        rule_version,
                    ),
                )
                marker_id = int(cur.lastrowid)
                marker_count += 1
                reference_key = stable_hash(
                    "local-callout-reference",
                    page_uid,
                    normalized,
                    *(round(value, 1) for value in label_bbox),
                )
                drawing_number = getattr(callout, "drawing_number", None)
                context_text = " ".join(
                    part for part in (label, str(drawing_number or "")) if part
                )[:200]
                cur.execute(
                    """
                    INSERT INTO "references" (run_id, page_uid, reference_key,
                        source_identity_id, marker_id, reference_type, raw_identifier,
                        normalized_identifier, x0, y0, x1, y1, context_text, method,
                        confidence, is_self_reference, resolution_status,
                        resolved_target_page_uid, candidate_count, rule_version, created_at)
                    VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1,
                        'resolved_self', ?, 1, ?, ?)
                    """,
                    (
                        run_id,
                        page_uid,
                        reference_key,
                        marker_id,
                        REF_CALLOUT,
                        label,
                        normalized,
                        label_bbox[0],
                        label_bbox[1],
                        label_bbox[2],
                        label_bbox[3],
                        context_text,
                        LOCAL_CALLOUT_METHOD,
                        float(getattr(callout, "confidence", 0.85) or 0.85),
                        page_uid,
                        rule_version,
                        now,
                    ),
                )
                reference_count += 1
        return {"markers": marker_count, "references": reference_count}

    def _insert_anchors(self, cur, run_id, page_uid, owner_type, owner_key, anchors) -> None:
        for item in anchors:
            if isinstance(item, tuple):
                role, span = item
            else:  # objects with .role / .span (references.Anchor)
                role, span = item.role, item.span
            akey = _anchor_key(owner_type, owner_key, role, span.address)
            cur.execute(
                """
                INSERT OR IGNORE INTO evidence_anchors (run_id, page_uid, owner_type, owner_key,
                    role, block_no, line_no, span_no, anchor_text, x0, y0, x1, y1, font, size, anchor_key)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id, page_uid, owner_type, owner_key, role, span.block_no,
                    span.line_no, span.span_no, span.text, span.x0, span.y0, span.x1, span.y1,
                    span.font, span.size, akey,
                ),
            )

    # -- reading -----------------------------------------------------------
    def get_identity_for_page(self, run_id: str, page_uid: str):
        return self.db.conn.execute(
            "SELECT * FROM drawing_identities WHERE run_id = ? AND page_uid = ?",
            (run_id, page_uid),
        ).fetchone()

    def iter_identities(self, run_id: str):
        return self.db.conn.execute(
            "SELECT * FROM drawing_identities WHERE run_id = ? ORDER BY page_uid",
            (run_id,),
        ).fetchall()

    def iter_effective_identities(self, run_id: str) -> list:
        """Identities as the cross-sheet logic must see them (EV-9F).

        A sheet number rejected by the file-level identity guard is blank in
        this view, exactly like a page the extractor found no number for. The
        stored rows are unchanged; use :meth:`iter_identities` for the printed
        values as extracted.
        """
        from .identity_guard import effective_identities

        return effective_identities(self.iter_identities(run_id))

    def annotate_identity_guard(self, run_id: str) -> int:
        """Persist the file-level sheet-number guard decision as evidence.

        Recomputed from scratch on every complete index; the identifier
        columns are never changed. Returns the number of rejected pages.
        """
        from .identity_guard import annotate, input_digest

        # An index pass that rewrote no identity row needs no recomputation.
        key = f"identity_guard:{run_id}"
        digest = input_digest(self.db.conn, run_id)
        cached = self.db.get_meta(key)
        if cached:
            try:
                stored_digest, stored_count = cached.split("|", 1)
                if stored_digest == digest:
                    return int(stored_count)
            except ValueError:
                pass
        count = annotate(self.db.conn, run_id)
        self.db.set_meta(key, f"{input_digest(self.db.conn, run_id)}|{count}")
        return count

    def clear_identity_guard(self, run_id: str) -> int:
        """Remove stale guard evidence while the set is not fully indexed.

        The guard needs every page of a file. While an index pass leaves pages
        pending, a decision computed on an earlier complete set may no longer
        describe the current evidence, so it is withdrawn until the set
        completes and :meth:`annotate_identity_guard` recomputes it. Only the
        guard entry is removed; identifier columns are never touched. Returns
        the number of pages whose guard entry was removed.
        """
        from .identity_guard import EVIDENCE_KEY

        updates: list[tuple[str, int]] = []
        cleared_pages: set[str] = set()
        for row in self.db.conn.execute(
            "SELECT identity_id, page_uid, evidence_json FROM drawing_identities "
            "WHERE run_id = ? ORDER BY identity_id",
            (run_id,),
        ).fetchall():
            if not row["evidence_json"] or EVIDENCE_KEY not in row["evidence_json"]:
                continue
            try:
                evidence = json.loads(row["evidence_json"] or "{}")
            except (TypeError, ValueError):
                continue
            if not isinstance(evidence, dict) or EVIDENCE_KEY not in evidence:
                continue
            evidence.pop(EVIDENCE_KEY, None)
            cleared_pages.add(str(row["page_uid"]))
            updates.append(
                (
                    json.dumps(evidence, ensure_ascii=False, sort_keys=True),
                    row["identity_id"],
                )
            )
        if updates:
            with self.db.conn:
                self.db.conn.executemany(
                    "UPDATE drawing_identities SET evidence_json = ? "
                    "WHERE identity_id = ?",
                    updates,
                )
        return len(cleared_pages)

    def annotate_set_identity_scope(self, run_id: str) -> int:
        """Add read-only set-level reconciliation evidence to identities.

        A printed drawing number can be set-wide (for example EFLA ``101481``)
        while each sheet carries a secondary unlabelled code (``02_2_23_01``).
        When *every* page sharing a printed number carries a distinct secondary
        code, the repeat is a set-level identifier, not a duplicate sheet. The
        annotation is evidence only: it never changes the drawing identity and
        it is ignored unless the group is complete. Returns the number of
        annotated identity rows.
        """
        rows = list(
            self.db.conn.execute(
                "SELECT identity_id, page_uid, normalized_identifier, "
                "identifier_source, evidence_json FROM drawing_identities "
                "WHERE run_id = ? ORDER BY page_uid",
                (run_id,),
            )
        )
        groups: dict[str, list] = {}
        parsed: dict[int, dict] = {}
        for row in rows:
            try:
                evidence = json.loads(row["evidence_json"] or "{}")
            except (TypeError, ValueError):
                evidence = {}
            parsed[row["identity_id"]] = evidence
            normalized = row["normalized_identifier"] or ""
            if normalized:
                groups.setdefault(normalized, []).append(row)

        # Recompute from scratch so a re-index cannot preserve stale scope.
        updates: list[tuple[str, int]] = []
        for row in rows:
            evidence = parsed[row["identity_id"]]
            if "set_identity_scope" in evidence:
                evidence.pop("set_identity_scope", None)
                updates.append(
                    (
                        json.dumps(evidence, ensure_ascii=False, sort_keys=True),
                        row["identity_id"],
                    )
                )

        annotated: set[int] = set()
        for normalized, group in groups.items():
            pages = {row["page_uid"] for row in group}
            if len(pages) < 2:
                continue
            if any(
                not str(row["identifier_source"] or "").startswith("titleblock")
                for row in group
            ):
                continue
            codes: dict[str, str] = {}
            complete = True
            for row in group:
                evidence = parsed[row["identity_id"]]
                sheet_codes = evidence.get("sheet_codes") or []
                code = next(
                    (
                        str(item.get("normalized") or "")
                        for item in sheet_codes
                        if item.get("normalized")
                    ),
                    "",
                )
                if not code:
                    complete = False
                    break
                codes[row["page_uid"]] = code
            if not complete:
                continue
            distinct = set(codes.values())
            if len(distinct) < 2:
                continue
            for row in group:
                evidence = parsed[row["identity_id"]]
                evidence["set_identity_scope"] = {
                    "scope": "repeated_drawing_number_with_distinct_sheet_codes",
                    "drawing_number": normalized,
                    "sheet_code": codes.get(row["page_uid"]),
                    "page_count": len(codes),
                    "distinct_sheet_codes": len(distinct),
                    "authority": "reconciliation_evidence_not_identity",
                }
                updates.append(
                    (
                        json.dumps(evidence, ensure_ascii=False, sort_keys=True),
                        row["identity_id"],
                    )
                )
                annotated.add(row["identity_id"])

        # Additive GENERALIZATION-3 read-only series/authority reconciliation.
        # It records what the set structure supports but never changes the
        # printed identity, its authority or any finding.
        series_groups: dict[str, set[str]] = {}
        identity_groups: dict[str, set[str]] = {}
        for row in rows:
            normalized = row["normalized_identifier"] or ""
            if not normalized:
                continue
            identity_groups.setdefault(normalized, set()).add(row["page_uid"])
            parts = [
                part
                for part in re.split(r"[-/\s]+", normalized)
                if part
            ]
            series_key = (
                "-".join(parts[:-1])
                if len(parts) >= 2 and any(ch.isdigit() for ch in parts[-1])
                else normalized
            )
            series_groups.setdefault(series_key, set()).add(row["page_uid"])
        for row in rows:
            normalized = row["normalized_identifier"] or ""
            if not normalized:
                continue
            evidence = parsed[row["identity_id"]]
            if "set_identity_reconciliation" in evidence:
                evidence.pop("set_identity_reconciliation", None)
            parts = [
                part
                for part in re.split(r"[-/\s]+", normalized)
                if part
            ]
            series_key = (
                "-".join(parts[:-1])
                if len(parts) >= 2 and any(ch.isdigit() for ch in parts[-1])
                else normalized
            )
            evidence["set_identity_reconciliation"] = {
                "series_key": series_key,
                "series_page_count": len(series_groups.get(series_key, ())),
                "repeated_identity_page_count": len(
                    identity_groups.get(normalized, ())
                ),
                "repeated_identity": len(identity_groups.get(normalized, ())) >= 2,
                "authority": evidence.get("identifier_authority"),
                "note": (
                    "read_only_set_reconciliation_evidence_not_an_identity_change"
                ),
            }
            updates.append(
                (
                    json.dumps(evidence, ensure_ascii=False, sort_keys=True),
                    row["identity_id"],
                )
            )

        with self.db.conn:
            for evidence_json, identity_id in updates:
                self.db.conn.execute(
                    "UPDATE drawing_identities SET evidence_json = ? "
                    "WHERE identity_id = ?",
                    (evidence_json, identity_id),
                )
        return len(annotated)

    def iter_references(self, run_id: str, page_uid: str | None = None):
        if page_uid:
            return self.db.conn.execute(
                'SELECT * FROM "references" WHERE run_id = ? AND page_uid = ? ORDER BY page_uid, reference_id',
                (run_id, page_uid),
            ).fetchall()
        return self.db.conn.execute(
            'SELECT * FROM "references" WHERE run_id = ? ORDER BY page_uid, reference_id',
            (run_id,),
        ).fetchall()

    def get_reference(self, reference_id: int):
        return self.db.conn.execute(
            'SELECT * FROM "references" WHERE reference_id = ?', (reference_id,)
        ).fetchone()

    def get_marker(self, marker_id: int):
        return self.db.conn.execute(
            "SELECT * FROM markers WHERE marker_id = ?", (marker_id,)
        ).fetchone()

    def iter_markers(self, run_id: str, page_uid: str | None = None):
        if page_uid:
            return self.db.conn.execute(
                "SELECT * FROM markers WHERE run_id = ? AND page_uid = ? ORDER BY marker_id",
                (run_id, page_uid),
            ).fetchall()
        return self.db.conn.execute(
            "SELECT * FROM markers WHERE run_id = ? ORDER BY page_uid, marker_id", (run_id,)
        ).fetchall()

    def get_anchors(self, run_id: str, owner_type: str, owner_key: str):
        return self.db.conn.execute(
            "SELECT * FROM evidence_anchors WHERE run_id = ? AND owner_type = ? AND owner_key = ? "
            "ORDER BY role, block_no, line_no, span_no",
            (run_id, owner_type, owner_key),
        ).fetchall()

    def count_derived(self, run_id: str) -> dict[str, int]:
        q = self.db.conn.execute
        view_edges = q(
            "SELECT COUNT(*) n FROM relationship_edges WHERE run_id = ? AND edge_type = 'view_references_view'",
            (run_id,),
        ).fetchone()["n"]
        total_edges = q(
            "SELECT COUNT(*) n FROM relationship_edges WHERE run_id = ?", (run_id,)
        ).fetchone()["n"]
        return {
            "identities": q("SELECT COUNT(*) n FROM drawing_identities WHERE run_id = ?", (run_id,)).fetchone()["n"],
            "titleblock_fields": q("SELECT COUNT(*) n FROM titleblock_fields WHERE run_id = ?", (run_id,)).fetchone()["n"],
            "text_groups": q("SELECT COUNT(*) n FROM text_groups WHERE run_id = ?", (run_id,)).fetchone()["n"],
            "markers": q("SELECT COUNT(*) n FROM markers WHERE run_id = ?", (run_id,)).fetchone()["n"],
            "references": q('SELECT COUNT(*) n FROM "references" WHERE run_id = ?', (run_id,)).fetchone()["n"],
            "evidence_anchors": q("SELECT COUNT(*) n FROM evidence_anchors WHERE run_id = ?", (run_id,)).fetchone()["n"],
            "nodes": q("SELECT COUNT(*) n FROM relationship_nodes WHERE run_id = ?", (run_id,)).fetchone()["n"],
            "edges": total_edges,
            "view_reference_edges": view_edges,
            "page_relationship_edges": total_edges - view_edges,
        }

    def reference_type_counts(self, run_id: str) -> dict[str, int]:
        rows = self.db.conn.execute(
            'SELECT reference_type, COUNT(*) n FROM "references" WHERE run_id = ? GROUP BY reference_type',
            (run_id,),
        ).fetchall()
        return {r["reference_type"]: int(r["n"]) for r in rows}

    def resolution_counts(self, run_id: str) -> dict[str, int]:
        rows = self.db.conn.execute(
            'SELECT resolution_status, COUNT(*) n FROM "references" WHERE run_id = ? GROUP BY resolution_status',
            (run_id,),
        ).fetchall()
        return {r["resolution_status"]: int(r["n"]) for r in rows}

    # -- reconciliation writes --------------------------------------------
    def clear_reconciliation(self, run_id: str) -> None:
        with self.db.transaction() as cur:
            cur.execute("DELETE FROM reference_candidates WHERE run_id = ?", (run_id,))
            cur.execute("DELETE FROM relationship_edges WHERE run_id = ?", (run_id,))
            cur.execute("DELETE FROM relationship_nodes WHERE run_id = ?", (run_id,))
            cur.execute(
                'UPDATE "references" SET resolution_status = ?, resolved_target_page_uid = NULL, '
                "candidate_count = 0 WHERE run_id = ?",
                ("pending", run_id),
            )

    def upsert_node(self, run_id: str, node_type: str, node_key: str, page_uid: str | None,
                    label: str | None, attrs: dict | None) -> int:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO relationship_nodes (run_id, node_type, node_key, page_uid, label, attrs_json)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id, node_type, node_key) DO UPDATE SET
                    page_uid = excluded.page_uid, label = excluded.label, attrs_json = excluded.attrs_json
                """,
                (run_id, node_type, node_key, page_uid, label,
                 json.dumps(attrs, ensure_ascii=False, sort_keys=True) if attrs else None),
            )
            row = self.db.conn.execute(
                "SELECT node_id FROM relationship_nodes WHERE run_id = ? AND node_type = ? AND node_key = ?",
                (run_id, node_type, node_key),
            ).fetchone()
            return int(row["node_id"])

    def add_edge(self, run_id: str, edge_type: str, src_node_id: int, dst_node_id: int,
                 basis: str, confidence: float | None, reference_id: int | None,
                 evidence: dict | None, src_key: str | None = None, dst_key: str | None = None) -> int:
        # The edge key is derived from stable node keys (not autoincrement ids),
        # so it is identical regardless of the order pages were processed in.
        if src_key is None:
            src_key = str(src_node_id)
        if dst_key is None:
            dst_key = str(dst_node_id)
        ekey = stable_hash("edge", edge_type, src_key, dst_key, reference_id)
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT OR IGNORE INTO relationship_edges (run_id, edge_type, src_node_id, dst_node_id,
                    basis, confidence, reference_id, edge_key, evidence_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id, edge_type, src_node_id, dst_node_id, basis, confidence,
                    reference_id, ekey,
                    json.dumps(evidence, ensure_ascii=False, sort_keys=True) if evidence else None,
                ),
            )
            return max(0, int(cur.rowcount or 0))

    def set_resolution(self, reference_id: int, status: str, target_page_uid: str | None,
                       candidate_count: int) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                'UPDATE "references" SET resolution_status = ?, resolved_target_page_uid = ?, '
                "candidate_count = ? WHERE reference_id = ?",
                (status, target_page_uid, candidate_count, reference_id),
            )

    def add_candidate(self, run_id: str, reference_id: int, target_page_uid: str,
                      target_identity_id: int | None, match_kind: str, match_score: float,
                      evidence: str | None) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO reference_candidates (run_id, reference_id, target_page_uid,
                    target_identity_id, match_kind, match_score, evidence)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (run_id, reference_id, target_page_uid, target_identity_id,
                 match_kind, match_score, evidence),
            )

    def iter_candidates(self, run_id: str, reference_id: int | None = None):
        if reference_id is not None:
            return self.db.conn.execute(
                "SELECT * FROM reference_candidates WHERE run_id = ? AND reference_id = ? "
                "ORDER BY match_score DESC, target_page_uid",
                (run_id, reference_id),
            ).fetchall()
        return self.db.conn.execute(
            "SELECT * FROM reference_candidates WHERE run_id = ? ORDER BY reference_id, match_score DESC",
            (run_id,),
        ).fetchall()

    def iter_edges(self, run_id: str):
        return self.db.conn.execute(
            "SELECT * FROM relationship_edges WHERE run_id = ? ORDER BY edge_type, src_node_id, dst_node_id",
            (run_id,),
        ).fetchall()

    def iter_nodes(self, run_id: str):
        return self.db.conn.execute(
            "SELECT * FROM relationship_nodes WHERE run_id = ? ORDER BY node_type, node_key",
            (run_id,),
        ).fetchall()

    def write_view_reference_edges(
        self,
        run_id: str,
        nodes: Sequence[dict[str, Any]],
        edges: Sequence[dict[str, Any]],
    ) -> int:
        """Atomically persist admitted view-level relationships.

        This is a bulk companion to :meth:`upsert_node`/:meth:`add_edge`. It is
        used by reconciliation after the graph has been cleared, and it keeps
        the view-level evidence in the same versioned relationship graph rather
        than creating a parallel graph store.
        """

        if not nodes or not edges:
            return 0
        written = 0
        with self.db.transaction() as cur:
            for node in nodes:
                cur.execute(
                    """
                    INSERT INTO relationship_nodes (run_id, node_type, node_key, page_uid, label, attrs_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(run_id, node_type, node_key) DO UPDATE SET
                        page_uid = excluded.page_uid, label = excluded.label,
                        attrs_json = excluded.attrs_json
                    """,
                    (
                        run_id,
                        node["node_type"],
                        node["node_key"],
                        node.get("page_uid"),
                        node.get("label"),
                        json.dumps(node.get("attrs") or {}, ensure_ascii=False, sort_keys=True),
                    ),
                )
            node_ids: dict[tuple[str, str], int] = {}
            for node in nodes:
                key = (str(node["node_type"]), str(node["node_key"]))
                if key in node_ids:
                    continue
                row = cur.execute(
                    "SELECT node_id FROM relationship_nodes "
                    "WHERE run_id = ? AND node_type = ? AND node_key = ?",
                    (run_id, key[0], key[1]),
                ).fetchone()
                if row is not None:
                    node_ids[key] = int(row["node_id"])
            for edge in edges:
                src = node_ids.get(("drawing_view", str(edge["src_key"])))
                dst = node_ids.get(("drawing_view", str(edge["dst_key"])))
                if src is None or dst is None:
                    continue
                ekey = stable_hash(
                    "edge",
                    edge["edge_type"],
                    edge["src_key"],
                    edge["dst_key"],
                    edge.get("reference_id"),
                )
                cur.execute(
                    """
                    INSERT OR IGNORE INTO relationship_edges (run_id, edge_type, src_node_id,
                        dst_node_id, basis, confidence, reference_id, edge_key, evidence_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        edge["edge_type"],
                        src,
                        dst,
                        edge.get("basis"),
                        edge.get("confidence"),
                        edge.get("reference_id"),
                        ekey,
                        json.dumps(edge.get("evidence") or {}, ensure_ascii=False, sort_keys=True),
                    ),
                )
                written += max(0, int(cur.rowcount or 0))
        return written
