"""Persistence for the Phase 3 discrepancy-detection layer (schema v3).

This module owns all SQL for the v3 tables, mirroring the layering of Phase 2:
the derived detection layer can be regenerated from the preserved evidence
without touching Phase 1 extraction or Phase 2 indexing rows.

Two invariants matter most:

* **Findings are stable.** A finding is keyed by a content-derived fingerprint
  unique per run. Repeated detection updates ``last_seen_detection_id`` but a
  human review status is never overwritten by the machine.
* **Evaluation is auditable.** ``rule_evaluations`` records every scope a rule
  examined and every scope it could not decide, so a rule that evaluated nothing
  can never masquerade as coverage.
"""

from __future__ import annotations

import json
from typing import Any, Iterable, Sequence

from .constants import (
    DET_RULE_COMPLETED,
    DET_RULE_FAILED,
    DET_RULE_PENDING,
    DET_RULE_RUNNING,
    MACHINE_DETECTED,
    REVIEW_UNREVIEWED,
)
from .findings import FindingCandidate, Rule, RuleEvaluation
from .messages.store import flush_pending as flush_message_index
from .storage import Database, utcnow


def _json(value: Any) -> str | None:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str) if value else None


class FindingsStore:
    def __init__(self, db: Database):
        self.db = db

    # -- rule definitions ---------------------------------------------------
    def register_rules(self, rules: Sequence[Rule]) -> None:
        now = utcnow()
        with self.db.transaction() as cur:
            for rule in rules:
                d = rule.definition()
                cur.execute(
                    """
                    INSERT OR REPLACE INTO rule_definitions
                        (rule_id, rule_version, category, title_is, description_is,
                         default_severity, requires_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        d["rule_id"], d["rule_version"], d["category"], d["title_is"],
                        d["description_is"], d["default_severity"],
                        json.dumps(d["requires"], ensure_ascii=False), now,
                    ),
                )

    def list_rule_definitions(self) -> list:
        return self.db.conn.execute(
            "SELECT * FROM rule_definitions ORDER BY category, rule_id"
        ).fetchall()

    # -- detection runs -----------------------------------------------------
    def create_detection(
        self, detection_id: str, run_id: str, rule_set_version: str, engine_version: str,
        schema_version: int, manifest_fingerprint: str | None, index_digest: str | None,
        notes: str | None = None, selected_rule_ids: Sequence[str] | None = None,
    ) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                INSERT INTO detection_runs (detection_id, run_id, rule_set_version, status,
                    started_at, manifest_fingerprint, index_digest, engine_version,
                    schema_version, notes, selected_rules_json)
                VALUES (?, ?, ?, 'running', ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    detection_id, run_id, rule_set_version, utcnow(),
                    manifest_fingerprint, index_digest, engine_version, schema_version, notes,
                    _json(list(selected_rule_ids)) if selected_rule_ids is not None else None,
                ),
            )

    def set_selected_rules(self, detection_id: str, rule_ids: Sequence[str]) -> None:
        """Persist the deduplicated rule scope for this detection pass."""
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE detection_runs SET selected_rules_json = ? WHERE detection_id = ?",
                (_json(list(rule_ids)), detection_id),
            )

    def get_detection(self, detection_id: str):
        return self.db.conn.execute(
            "SELECT * FROM detection_runs WHERE detection_id = ?", (detection_id,)
        ).fetchone()

    def list_detections(self, run_id: str) -> list:
        return self.db.conn.execute(
            "SELECT * FROM detection_runs WHERE run_id = ? ORDER BY started_at DESC, detection_id DESC",
            (run_id,),
        ).fetchall()

    def latest_detection(self, run_id: str):
        return self.db.conn.execute(
            "SELECT * FROM detection_runs WHERE run_id = ? ORDER BY started_at DESC, detection_id DESC LIMIT 1",
            (run_id,),
        ).fetchone()

    def set_detection_status(self, detection_id: str, status: str, completed: bool = False) -> None:
        with self.db.transaction() as cur:
            if completed:
                cur.execute(
                    "UPDATE detection_runs SET status = ?, completed_at = ? WHERE detection_id = ?",
                    (status, utcnow(), detection_id),
                )
            else:
                cur.execute(
                    "UPDATE detection_runs SET status = ? WHERE detection_id = ?",
                    (status, detection_id),
                )

    # -- per-rule states ----------------------------------------------------
    def ensure_states(self, detection_id: str, rules: Sequence[Rule]) -> None:
        with self.db.transaction() as cur:
            for rule in rules:
                # A rule-version bump supersedes older states for the same rule.
                cur.execute(
                    "DELETE FROM detection_states WHERE detection_id = ? AND rule_id = ? "
                    "AND rule_version != ?",
                    (detection_id, rule.rule_id, rule.rule_version),
                )
                cur.execute(
                    """
                    INSERT OR IGNORE INTO detection_states
                        (detection_id, rule_id, rule_version, status)
                    VALUES (?, ?, ?, ?)
                    """,
                    (detection_id, rule.rule_id, rule.rule_version, DET_RULE_PENDING),
                )

    def pending_rules(self, detection_id: str, rule_ids: Sequence[str] | None = None) -> list:
        sql = (
            "SELECT * FROM detection_states WHERE detection_id = ? AND status IN (?, ?)"
        )
        params: list = [detection_id, DET_RULE_PENDING, DET_RULE_FAILED]
        if rule_ids:
            placeholders = ",".join("?" for _ in rule_ids)
            sql += f" AND rule_id IN ({placeholders})"
            params.extend(rule_ids)
        sql += " ORDER BY rule_id"
        return self.db.conn.execute(sql, tuple(params)).fetchall()

    def reset_running_rules(self, detection_id: str) -> int:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE detection_states SET status = ?, claimed_at = NULL "
                "WHERE detection_id = ? AND status = ?",
                (DET_RULE_PENDING, detection_id, DET_RULE_RUNNING),
            )
            return cur.rowcount

    def claim_rule(self, detection_id: str, rule_id: str, rule_version: str) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE detection_states SET status = ?, claimed_at = ? "
                "WHERE detection_id = ? AND rule_id = ? AND rule_version = ?",
                (DET_RULE_RUNNING, utcnow(), detection_id, rule_id, rule_version),
            )

    def complete_rule(
        self, detection_id: str, rule_id: str, rule_version: str,
        evaluated: int, findings: int,
    ) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                UPDATE detection_states SET status = ?, completed_at = ?,
                    evaluated_count = ?, finding_count = ?, error = NULL
                WHERE detection_id = ? AND rule_id = ? AND rule_version = ?
                """,
                (DET_RULE_COMPLETED, utcnow(), evaluated, findings,
                 detection_id, rule_id, rule_version),
            )

    def fail_rule(self, detection_id: str, rule_id: str, rule_version: str, error: str) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                "UPDATE detection_states SET status = ?, error = ? "
                "WHERE detection_id = ? AND rule_id = ? AND rule_version = ?",
                (DET_RULE_FAILED, error[:1000], detection_id, rule_id, rule_version),
            )

    def rule_states(self, detection_id: str) -> list:
        return self.db.conn.execute(
            "SELECT * FROM detection_states WHERE detection_id = ? ORDER BY rule_id",
            (detection_id,),
        ).fetchall()

    # -- evaluations --------------------------------------------------------
    def record_evaluations(
        self, detection_id: str, run_id: str, rule_id: str, rule_version: str,
        evaluations: Iterable[RuleEvaluation],
    ) -> None:
        now = utcnow()
        with self.db.transaction() as cur:
            for ev in evaluations:
                cur.execute(
                    """
                    INSERT OR REPLACE INTO rule_evaluations
                        (detection_id, run_id, rule_id, rule_version, scope_kind, scope_key,
                         outcome, records_examined, records_applicable, reason, details_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        detection_id, run_id, rule_id, rule_version, ev.scope_kind, ev.scope_key,
                        ev.outcome, ev.records_examined, ev.records_applicable, ev.reason,
                        _json(ev.details), now,
                    ),
                )

    def evaluation_counts(self, detection_id: str, rule_id: str | None = None) -> dict:
        sql = (
            "SELECT rule_id, outcome, COUNT(*) n FROM rule_evaluations "
            "WHERE detection_id = ?"
        )
        params: list = [detection_id]
        if rule_id:
            sql += " AND rule_id = ?"
            params.append(rule_id)
        sql += " GROUP BY rule_id, outcome"
        rows = self.db.conn.execute(sql, tuple(params)).fetchall()
        if rule_id:
            # A specific rule returns a flat {outcome: count} mapping.
            return {r["outcome"]: int(r["n"]) for r in rows}
        out: dict[str, dict[str, int]] = {}
        for r in rows:
            out.setdefault(r["rule_id"], {})[r["outcome"]] = int(r["n"])
        return out

    # -- findings -----------------------------------------------------------
    def upsert_finding(
        self, run_id: str, detection_id: str, rule_set_version: str,
        candidate: FindingCandidate, group_label: str | None = None,
    ) -> tuple[int, bool]:
        """Insert or refresh a finding, preserving human review state.

        Returns ``(finding_id, created)``.
        """
        fingerprint = candidate.fingerprint()
        now = utcnow()
        existing = self.db.conn.execute(
            "SELECT finding_id, review_status FROM findings WHERE run_id = ? AND finding_fingerprint = ?",
            (run_id, fingerprint),
        ).fetchone()

        with self.db.transaction() as cur:
            # EV-15B: persist the messages behind the Icelandic texts rendered so far
            # (append-only, keyed by the exact text; never alters a finding row).
            flush_message_index(cur, self.db)
            if existing is None:
                cur.execute(
                    """
                    INSERT INTO findings (run_id, detection_id, first_seen_detection_id,
                        last_seen_detection_id, finding_fingerprint, group_key, rule_id,
                        rule_version, rule_set_version, category, confidence, severity,
                        machine_status, review_status, title_is, summary_is, detail_is,
                        reviewer_action_is, uncertainty_is, source_identifier,
                        target_identifiers_json, comparison_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, detection_id, detection_id, detection_id, fingerprint,
                        candidate.group_key, candidate.rule_id, candidate.rule_version,
                        rule_set_version, candidate.category, candidate.confidence,
                        candidate.severity, MACHINE_DETECTED, REVIEW_UNREVIEWED,
                        candidate.title_is, candidate.summary_is, candidate.detail_is,
                        candidate.reviewer_action_is, candidate.uncertainty_is,
                        candidate.source_identifier, _json(candidate.target_identifiers),
                        _json(candidate.comparison), now, now,
                    ),
                )
                finding_id = int(cur.lastrowid)
                created = True
            else:
                finding_id = int(existing["finding_id"])
                created = False
                # Refresh machine fields; NEVER touch review_* columns.
                cur.execute(
                    """
                    UPDATE findings SET detection_id = ?, last_seen_detection_id = ?,
                        group_key = ?, rule_id = ?, rule_version = ?, rule_set_version = ?,
                        category = ?, confidence = ?, severity = ?, machine_status = ?,
                        title_is = ?, summary_is = ?, detail_is = ?, reviewer_action_is = ?,
                        uncertainty_is = ?, source_identifier = ?, target_identifiers_json = ?,
                        comparison_json = ?, updated_at = ?
                    WHERE finding_id = ?
                    """,
                    (
                        detection_id, detection_id, candidate.group_key, candidate.rule_id,
                        candidate.rule_version, rule_set_version, candidate.category,
                        candidate.confidence, candidate.severity, MACHINE_DETECTED,
                        candidate.title_is, candidate.summary_is, candidate.detail_is,
                        candidate.reviewer_action_is, candidate.uncertainty_is,
                        candidate.source_identifier, _json(candidate.target_identifiers),
                        _json(candidate.comparison), now, finding_id,
                    ),
                )

            # Evidence and drawing links are derived; refresh them deterministically.
            cur.execute("DELETE FROM finding_evidence WHERE finding_id = ?", (finding_id,))
            cur.execute("DELETE FROM finding_drawings WHERE finding_id = ?", (finding_id,))
            for i, dr in enumerate(candidate.drawings):
                cur.execute(
                    """
                    INSERT INTO finding_drawings (finding_id, relation, ordinal, page_uid,
                        drawing_identifier, rel_path)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (finding_id, dr.relation, i, dr.page_uid, dr.drawing_identifier, dr.rel_path),
                )
            for i, ev in enumerate(candidate.evidence):
                cur.execute(
                    """
                    INSERT INTO finding_evidence (finding_id, side, role, ordinal, page_uid,
                        rel_path, block_no, line_no, span_no, anchor_key, reference_id,
                        marker_id, target_identifier, anchor_text, x0, y0, x1, y1, note)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        finding_id, ev.side, ev.role, i, ev.page_uid, ev.rel_path,
                        ev.block_no, ev.line_no, ev.span_no, ev.anchor_key, ev.reference_id,
                        ev.marker_id, ev.target_identifier, ev.anchor_text,
                        ev.x0, ev.y0, ev.x1, ev.y1, ev.note,
                    ),
                )

            # Group bookkeeping.
            if candidate.group_key:
                cur.execute(
                    """
                    INSERT INTO finding_groups (run_id, group_key, rule_id, category, label_is, member_count)
                    VALUES (?, ?, ?, ?, ?, 0)
                    ON CONFLICT(run_id, group_key) DO UPDATE SET
                        rule_id = excluded.rule_id, category = excluded.category,
                        label_is = COALESCE(excluded.label_is, finding_groups.label_is)
                    """,
                    (run_id, candidate.group_key, candidate.rule_id, candidate.category, group_label),
                )
        if candidate.group_key:
            self._refresh_group_count(run_id, candidate.group_key)
        return finding_id, created

    def _refresh_group_count(self, run_id: str, group_key: str) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """
                UPDATE finding_groups SET member_count = (
                    SELECT COUNT(*) FROM findings WHERE run_id = ? AND group_key = ?
                ) WHERE run_id = ? AND group_key = ?
                """,
                (run_id, group_key, run_id, group_key),
            )

    # -- finding queries ----------------------------------------------------
    def list_findings(
        self, run_id: str, rule_id: str | None = None, severity: str | None = None,
        confidence: str | None = None, review_status: str | None = None,
        group_key: str | None = None, limit: int | None = None,
    ) -> list:
        sql = "SELECT * FROM findings WHERE run_id = ?"
        params: list = [run_id]
        if rule_id:
            sql += " AND rule_id = ?"
            params.append(rule_id)
        if severity:
            sql += " AND severity = ?"
            params.append(severity)
        if confidence:
            sql += " AND confidence = ?"
            params.append(confidence)
        if review_status:
            sql += " AND review_status = ?"
            params.append(review_status)
        if group_key:
            sql += " AND group_key = ?"
            params.append(group_key)
        sql += " ORDER BY category, rule_id, severity, finding_id"
        if limit is not None:
            sql += f" LIMIT {int(limit)}"
        return self.db.conn.execute(sql, tuple(params)).fetchall()

    def get_finding(self, finding_id: int):
        return self.db.conn.execute(
            "SELECT * FROM findings WHERE finding_id = ?", (finding_id,)
        ).fetchone()

    def get_evidence(self, finding_id: int) -> list:
        return self.db.conn.execute(
            "SELECT * FROM finding_evidence WHERE finding_id = ? ORDER BY side, ordinal, evidence_id",
            (finding_id,),
        ).fetchall()

    def get_finding_drawings(self, finding_id: int) -> list:
        return self.db.conn.execute(
            "SELECT * FROM finding_drawings WHERE finding_id = ? ORDER BY relation, ordinal",
            (finding_id,),
        ).fetchall()

    def list_groups(self, run_id: str) -> list:
        return self.db.conn.execute(
            "SELECT * FROM finding_groups WHERE run_id = ? ORDER BY category, group_key",
            (run_id,),
        ).fetchall()

    def count_stale_findings(self, run_id: str, detection_id: str) -> int:
        """Findings not re-detected in the given (latest) detection pass.

        These are retained rather than deleted so a human review status is never
        lost; they are surfaced so a changed dataset/rule-set is visible.
        """
        row = self.db.conn.execute(
            "SELECT COUNT(*) n FROM findings WHERE run_id = ? AND last_seen_detection_id != ?",
            (run_id, detection_id),
        ).fetchone()
        return int(row["n"]) if row else 0

    def finding_counts(self, run_id: str) -> dict:
        by_sev: dict[str, int] = {}
        for r in self.db.conn.execute(
            "SELECT severity, COUNT(*) n FROM findings WHERE run_id = ? GROUP BY severity", (run_id,)
        ):
            by_sev[r["severity"]] = int(r["n"])
        by_rule: dict[str, int] = {}
        for r in self.db.conn.execute(
            "SELECT rule_id, COUNT(*) n FROM findings WHERE run_id = ? GROUP BY rule_id", (run_id,)
        ):
            by_rule[r["rule_id"]] = int(r["n"])
        by_conf: dict[str, int] = {}
        for r in self.db.conn.execute(
            "SELECT confidence, COUNT(*) n FROM findings WHERE run_id = ? GROUP BY confidence", (run_id,)
        ):
            by_conf[r["confidence"]] = int(r["n"])
        review: dict[str, int] = {}
        for r in self.db.conn.execute(
            "SELECT review_status, COUNT(*) n FROM findings WHERE run_id = ? GROUP BY review_status",
            (run_id,),
        ):
            review[r["review_status"]] = int(r["n"])
        total = self.db.conn.execute(
            "SELECT COUNT(*) n FROM findings WHERE run_id = ?", (run_id,)
        ).fetchone()["n"]
        return {
            "total": int(total),
            "by_severity": by_sev,
            "by_rule": by_rule,
            "by_confidence": by_conf,
            "by_review_status": review,
        }

    # -- human review -------------------------------------------------------
    def set_review_status(
        self, finding_id: int, review_status: str, note: str | None = None,
        reviewed_by: str | None = None,
    ) -> None:
        """Backward-compatible wrapper over the validated, audited review path.

        The review columns, the revision counter and the append-only
        ``review_events`` row are written by
        :func:`bim_engine.review_mutation.apply_review`; this method never writes
        the review columns directly, so there is no unaudited review write path.
        """
        from .review_mutation import apply_review, local_reviewer_identity

        row = self.get_finding(finding_id)
        if row is None:
            return
        apply_review(
            self.db,
            run_id=row["run_id"],
            finding_kind="phase3_finding",
            finding_id=int(finding_id),
            new_status=review_status,
            note=note,
            reviewed_by=reviewed_by or local_reviewer_identity(),
            allow_noop=True,
        )
