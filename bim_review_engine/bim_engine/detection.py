"""Phase 3 detection controller: run, resume and repeat discrepancy detection.

Detection reads the Phase 2 drawing-intelligence layer and writes the Phase 3
finding layer. It never re-extracts PDFs and never mutates Phase 1/2 rows.

The controller is independent of any AI/chat session: all state lives in SQLite,
so a detection pass can be interrupted and resumed by a fresh process, and
findings are keyed by content-derived fingerprints so repeated execution is
idempotent and processing-order independent.
"""

from __future__ import annotations

import collections
import json
import re
import time
import traceback
import uuid
from typing import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .analysis_coverage import build_coverage_summary
from .adaptive_analysis import (
    PLAN_STATE_OUTCOME_RECORDED,
    PLAN_STATE_PLANNED,
    build_adaptive_plan,
    outcome_summary as adaptive_outcome_summary,
    plan_limitations_for_contract,
    record_adaptive_plan,
)
from .config import Config
from .constants import (
    DET_COMPLETED,
    DET_FAILED,
    DET_RUNNING,
    DET_RULE_COMPLETED,
    DET_RULE_FAILED,
    DET_RULE_PENDING,
    DET_RULE_RUNNING,
    EVAL_NOT_APPLICABLE,
    RULE_SET_VERSION,
    SCHEMA_VERSION,
)
from .findings import RuleContext
from .findings_store import FindingsStore
from .index_store import IndexStore
from .profiles import norm_identifier
from .native_dimension_comparison import (
    CROSS_REVISION_REFUSAL_EVIDENCE_AUTHORITY_UNPROVEN,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AUTHORITY_UNPROVEN,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED,
    NATIVE_DIMENSION_COMPARISON_VERSION,
    cross_revision_engineering_gap,
    cross_view_engineering_gap,
    duplicate_submission_engineering_gap,
    grid_correspondence_engineering_gap,
    latest_native_dimension_comparison,
    run_native_dimension_comparison,
)
from .rules import ALL_RULES, RULES_BY_ID
from .storage import Database


class DetectionRunNotFoundError(Exception):
    pass


class NotIndexedError(Exception):
    pass


def new_detection_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"det-{stamp}-{uuid.uuid4().hex[:8]}"


@dataclass
class DetectionOutcome:
    detection_id: str
    run_id: str
    status: str
    rule_set_version: str
    rules_total: int = 0
    rules_run: int = 0
    rules_completed: int = 0
    rules_failed: int = 0
    rules_pending: int = 0
    rules_skipped: int = 0
    rules_not_applicable: int = 0
    findings_created: int = 0
    findings_total: int = 0
    evaluations: int = 0
    duration_s: float = 0.0
    complete: bool = False
    counts: dict = field(default_factory=dict)
    # Stage 3 additive: engineering-rule completion is not read coverage.
    analysis_coverage: dict | None = None
    coverage_status: str | None = None
    # Stage 4B-2: deterministic native type-level dimension comparison
    # status/counts (no provider and no OCR). `None` when the explicit
    # development flag is disabled.
    native_dimension_comparison: dict | None = None
    # Adaptive Engine-1: the persisted evidence-driven plan and its real
    # per-check outcome. `None` when planning failed; that absence is reported.
    adaptive_analysis: dict | None = None

    def to_dict(self) -> dict:
        return {
            "detection_id": self.detection_id,
            "run_id": self.run_id,
            "status": self.status,
            "rule_set_version": self.rule_set_version,
            "rules_total": self.rules_total,
            "rules_run": self.rules_run,
            "rules_completed": self.rules_completed,
            "rules_failed": self.rules_failed,
            "rules_pending": self.rules_pending,
            "rules_skipped": self.rules_skipped,
            "rules_not_applicable": self.rules_not_applicable,
            "findings_created": self.findings_created,
            "findings_total": self.findings_total,
            "evaluations": self.evaluations,
            "duration_s": self.duration_s,
            "complete": self.complete,
            "counts": self.counts,
            "analysis_coverage": self.analysis_coverage,
            "coverage_status": self.coverage_status,
            # Additive optional field. ``None`` when the development-only
            # comparison was not enabled; otherwise the actual detection result.
            "native_dimension_comparison": self.native_dimension_comparison,
            "adaptive_analysis": self.adaptive_analysis,
        }


class DetectionController:
    def __init__(self, db: Database, config: Config):
        self.db = db
        self.config = config
        self.store = FindingsStore(db)
        self.index_store = IndexStore(db)

    # ------------------------------------------------------------------
    def _build_context(self, run_id: str, detection_id: str) -> RuleContext:
        # EV-9F: the rules see a guard-rejected sheet number as no number.
        identities = self.index_store.iter_effective_identities(run_id)
        if not identities:
            raise NotIndexedError(
                f"Run {run_id} has no indexed drawing identities. Run 'index' (Phase 2) first."
            )
        refs = self.index_store.iter_references(run_id)
        markers = self.index_store.iter_markers(run_id)
        run_pages = self.db.get_run_pages(run_id)

        rel_path_by_page: dict[str, str] = {}
        page_index_by_page: dict[str, int] = {}
        for row in self.db.conn.execute(
            "SELECT rp.page_uid, rp.page_index, rf.rel_path FROM run_pages rp "
            "JOIN run_files rf ON rf.run_file_id = rp.run_file_id WHERE rp.run_id = ?",
            (run_id,),
        ):
            rel_path_by_page[row["page_uid"]] = row["rel_path"]
            page_index_by_page[row["page_uid"]] = int(row["page_index"])

        identity_by_page = {i["page_uid"]: i for i in identities}
        # EV-9E: set-wide comparisons (R-E1, R-H1) are scoped by the printed
        # project number when the set contains more than one. The project
        # number is a separate title-block field, not the sheet number, so this
        # evidence survives a guard-rejected sheet identity.
        project_by_page: dict[str, str] = {}
        project_name_by_page: dict[str, str] = {}
        try:
            for field_key, target in (
                ("project_number", project_by_page),
                ("project", project_name_by_page),
            ):
                for row in self.db.conn.execute(
                    "SELECT page_uid, field_value FROM titleblock_fields "
                    "WHERE run_id = ? AND field_key = ? "
                    "ORDER BY page_uid, rowid",
                    (run_id, field_key),
                ):
                    key = norm_identifier(str(row["field_value"] or ""))
                    if key:
                        target[str(row["page_uid"])] = key
        except Exception:  # no title-block table / older fixture
            project_by_page = {}
            project_name_by_page = {}
        ref_by_id = {r["reference_id"]: r for r in refs}
        marker_by_id = {m["marker_id"]: m for m in markers}

        prefixes: set[str] = set()
        arities = collections.Counter()
        for ident in identities:
            full = ident["full_identifier"]
            if not full:
                continue
            # A whitespace-separated printed code (``P1 -11``, ``B1 036``) has
            # the same series structure as a dash/dot-separated one. Preserve
            # that structure for convention and reference classification.
            parts = [p for p in re.split(r"[-.\s]+", full) if p]
            prefixes.add(parts[0])
            arities[len(parts)] += 1
        canonical_arity = arities.most_common(1)[0][0] if arities else 0

        run = self.db.get_run(run_id)
        meta = self.index_store.get_index_meta(run_id)
        return RuleContext(
            db=self.db,
            store=self.index_store,
            run_id=run_id,
            detection_id=detection_id,
            rule_set_version=RULE_SET_VERSION,
            identities=identities,
            refs=refs,
            markers=markers,
            run_pages=run_pages,
            rel_path_by_page=rel_path_by_page,
            page_index_by_page=page_index_by_page,
            identity_by_page=identity_by_page,
            ref_by_id=ref_by_id,
            marker_by_id=marker_by_id,
            collection_prefixes=prefixes,
            canonical_arity=canonical_arity,
            manifest_fingerprint=run["source_root_hash"] if run else None,
            project_by_page=project_by_page,
            project_name_by_page=project_name_by_page,
        )

    # ------------------------------------------------------------------
    def detect(
        self, run_id: str, rule_ids: list[str] | None = None, force: bool = False,
        limit: int | None = None, detection_id: str | None = None, resume: bool = False,
        notes: str | None = None,
    ) -> DetectionOutcome:
        if self.db.get_run(run_id) is None:
            raise DetectionRunNotFoundError(run_id)

        started = time.perf_counter()

        if detection_id:
            det = self.store.get_detection(detection_id)
            if det is None or det["run_id"] != run_id:
                raise DetectionRunNotFoundError(detection_id)
        elif resume:
            det = self.store.latest_detection(run_id)
            if det is None or det["status"] != DET_RUNNING:
                raise DetectionRunNotFoundError(
                    f"no incomplete detection pass to resume for run {run_id}"
                )
        else:
            detection_id = new_detection_id()
            run = self.db.get_run(run_id)
            meta = self.index_store.get_index_meta(run_id)
            self.store.create_detection(
                detection_id=detection_id,
                run_id=run_id,
                rule_set_version=RULE_SET_VERSION,
                engine_version=self.config.engine_version,
                schema_version=SCHEMA_VERSION,
                manifest_fingerprint=run["source_root_hash"] if run else None,
                index_digest=meta["digest"] if meta else None,
                notes=notes,
            )
            det = self.store.get_detection(detection_id)

        assert det is not None
        detection_id = det["detection_id"]
        selected_ids = self._selected_rule_ids(det, rule_ids)
        selected = self._select_rules(selected_ids)
        selected_ids = [r.rule_id for r in selected]
        if det["selected_rules_json"] is None or rule_ids is not None:
            # Record the exact deduplicated scope for status()/reports. A
            # resumed pass keeps its original scope unless the caller explicitly
            # supplies a new one.
            self.store.set_selected_rules(detection_id, selected_ids)
        self.store.register_rules(ALL_RULES)
        self.store.ensure_states(detection_id, selected)

        reverted = self.store.reset_running_rules(detection_id)
        if reverted:
            self.db.add_event(run_id, "detection_recovery", f"reverted {reverted} in-flight rule(s)")

        if force:
            self._reset_rules_to_pending(detection_id, [r.rule_id for r in selected])

        ctx = self._build_context(run_id, detection_id)

        # Adaptive Engine-1: classify the actual persisted evidence and select
        # the supported checks *before* executing them. The plan is read-only;
        # a planning failure never blocks detection, but it is reported as an
        # explicit limitation rather than silently omitted.
        adaptive_plan = None
        adaptive_plan_payload: dict | None = None
        adaptive_limitation = ""
        try:
            adaptive_plan = build_adaptive_plan(
                self.db,
                run_id,
                engine_version=self.config.engine_version,
                min_native_text_chars=self.config.min_native_text_chars,
                ocr_requested=bool(
                    getattr(self.config, "ocr_fusion_enabled", False)
                ),
                ocr_feature_requested=bool(
                    getattr(self.config, "ocr_experimental_enabled", False)
                    or getattr(self.config, "ocr_fusion_enabled", False)
                ),
            )
            record_adaptive_plan(self.db, adaptive_plan, state=PLAN_STATE_PLANNED)
            # The plan is the coordinator's selection. Rules may use it to
            # bound their scope, but they must still re-validate their own
            # evidence (the plan is never evidence by itself).
            ctx.adaptive_plan = adaptive_plan.to_dict()
        except Exception as exc:  # fail closed; never claim a plan was built
            adaptive_plan = None
            adaptive_limitation = (
                "Aðlögunarstýring gat ekki greint sönnunargögn þessarar "
                f"keyrslu ({type(exc).__name__}); þekja er ekki fullyrt."
            )
            self.db.add_error(
                run_id,
                "adaptive_analysis",
                f"plan_{type(exc).__name__}",
                str(exc) or type(exc).__name__,
                traceback_text=traceback.format_exc(limit=5),
            )

        comparison_report = None
        comparison_ok = True
        evidence_revalidation_pages = self.index_store.evidence_revalidation_pages(
            run_id
        )
        evidence_compatible = not evidence_revalidation_pages
        comparison_requested = bool(
            getattr(self.config, "native_dimension_comparison_enabled", False)
            or getattr(self.config, "ocr_engineering_comparison_enabled", False)
        )
        if comparison_requested:
            try:
                comparison_report = run_native_dimension_comparison(
                    self.db,
                    run_id,
                    config=self.config,
                    index_store=self.index_store,
                )
                comparison_ok = comparison_report.engineering_complete
            except Exception as exc:  # fail closed, never claim a completed check
                comparison_ok = False
                self.db.add_error(
                    run_id,
                    "native_dimension_comparison",
                    f"comparison_{exc.__class__.__name__}",
                    str(exc) or exc.__class__.__name__,
                    traceback_text=traceback.format_exc(limit=5),
                )

        pending = self.store.pending_rules(detection_id, [r.rule_id for r in selected])
        pending_by_id = {p["rule_id"]: p for p in pending}

        rules_run = 0
        findings_created = 0
        for rule in selected:
            if rule.rule_id not in pending_by_id:
                continue
            if limit is not None and rules_run >= limit:
                break
            rules_run += 1
            self.store.claim_rule(detection_id, rule.rule_id, rule.rule_version)
            try:
                result = rule.evaluate(ctx)
                self.store.record_evaluations(
                    detection_id, run_id, rule.rule_id, rule.rule_version, result.evaluations
                )
                created = 0
                for cand in result.candidates:
                    self.store.upsert_finding(
                        run_id, detection_id, RULE_SET_VERSION, cand,
                        group_label=cand.title_is,
                    )
                    created += 1
                findings_created += created
                self.store.complete_rule(
                    detection_id, rule.rule_id, rule.rule_version,
                    evaluated=len(result.evaluations), findings=created,
                )
            except Exception as exc:  # a failing rule must not abort the pass
                self.store.fail_rule(detection_id, rule.rule_id, rule.rule_version,
                                     f"{exc.__class__.__name__}: {exc}")
                self.db.add_error(
                    run_id, "detection", f"rule_{exc.__class__.__name__}",
                    str(exc) or exc.__class__.__name__,
                    traceback_text=traceback.format_exc(limit=5),
                )

        selected_set = set(selected_ids)
        selected_states = [
            state
            for state in self.store.rule_states(detection_id)
            if state["rule_id"] in selected_set
        ]
        states = collections.Counter(state["status"] for state in selected_states)
        remaining = states.get(DET_RULE_PENDING, 0) + states.get(DET_RULE_RUNNING, 0)
        failed = states.get(DET_RULE_FAILED, 0)
        completed = states.get(DET_RULE_COMPLETED, 0)
        missing_states = len(selected_set) - len(
            {state["rule_id"] for state in selected_states}
        )
        # A selected rule with no state was never executed and is incomplete,
        # not silently complete.
        remaining += max(0, missing_states)
        if remaining:
            status = DET_RUNNING
        elif failed:
            status = DET_FAILED
        else:
            status = DET_COMPLETED
        self.store.set_detection_status(detection_id, status, completed=remaining == 0)

        counts = self.store.finding_counts(run_id)
        eval_counts = self.store.evaluation_counts(detection_id)
        total_evals = sum(sum(d.values()) for d in eval_counts.values())
        not_applicable_rules = sum(
            1
            for rid in selected_set
            if eval_counts.get(rid)
            and set(eval_counts[rid]) == {EVAL_NOT_APPLICABLE}
        )
        skipped = sum(
            1
            for rid in selected_set
            if rid not in {state["rule_id"] for state in selected_states}
        )
        outcome = DetectionOutcome(
            detection_id=detection_id,
            run_id=run_id,
            status=status,
            rule_set_version=RULE_SET_VERSION,
            rules_total=len(selected_set),
            rules_run=rules_run,
            rules_completed=completed,
            rules_failed=failed,
            rules_pending=remaining,
            rules_skipped=skipped,
            rules_not_applicable=not_applicable_rules,
            findings_created=findings_created,
            findings_total=counts["total"],
            evaluations=total_evals,
            duration_s=round(time.perf_counter() - started, 3),
            complete=(remaining == 0 and failed == 0),
            counts=counts,
            native_dimension_comparison=(
                comparison_report.to_dict() if comparison_report is not None else None
            ),
        )
        all_rules = {rule.rule_id for rule in ALL_RULES}
        all_rules_evaluated = selected_set == all_rules
        engineering_complete = (
            outcome.complete
            and all_rules_evaluated
            and completed == len(all_rules)
            and failed == 0
            and comparison_ok
            and evidence_compatible
        )
        adaptive_limitations: tuple[str, ...] = ()
        if adaptive_plan is not None:
            try:
                summary = adaptive_outcome_summary(self.db, run_id, detection_id)
                summary["rule_execution"] = {
                    "rule_set_version": RULE_SET_VERSION,
                    "selected_rules": sorted(selected_set),
                    "all_supported_rules_evaluated": bool(all_rules_evaluated),
                    "completed_rules": sorted(
                        state["rule_id"]
                        for state in selected_states
                        if state["status"] == DET_RULE_COMPLETED
                    ),
                    "failed_rules": sorted(
                        state["rule_id"]
                        for state in selected_states
                        if state["status"] == DET_RULE_FAILED
                    ),
                    "pending_rules": sorted(
                        state["rule_id"]
                        for state in selected_states
                        if state["status"] in (DET_RULE_PENDING, DET_RULE_RUNNING)
                    ),
                    "not_applicable_rules": sorted(
                        rid
                        for rid in selected_set
                        if eval_counts.get(rid)
                        and set(eval_counts[rid]) == {EVAL_NOT_APPLICABLE}
                    ),
                    "findings_created": findings_created,
                }
                adaptive_plan_payload = record_adaptive_plan(
                    self.db,
                    adaptive_plan,
                    state=PLAN_STATE_OUTCOME_RECORDED,
                    outcome=summary,
                )
                adaptive_limitations = plan_limitations_for_contract(
                    adaptive_plan_payload
                )
                outcome.adaptive_analysis = adaptive_plan_payload
            except Exception as exc:  # fail closed; the plan stays "planned"
                adaptive_limitations = (
                    "Aðlögunarstýring gat ekki skráð niðurstöður sínar "
                    f"({type(exc).__name__}); þekja er ekki fullyrt.",
                )
                self.db.add_error(
                    run_id,
                    "adaptive_analysis",
                    f"outcome_{type(exc).__name__}",
                    str(exc) or type(exc).__name__,
                    traceback_text=traceback.format_exc(limit=5),
                )
        if adaptive_limitation:
            adaptive_limitations = adaptive_limitations + (adaptive_limitation,)
        coverage = build_coverage_summary(
            self.db,
            run_id,
            task_complete=outcome.complete,
            engineering_rules=("complete" if engineering_complete else "partial"),
            findings_total=counts["total"],
            additional_reportable_findings=(
                comparison_report.advisory_candidates
                if comparison_report is not None
                else 0
            ),
            extra_limitations=(
                _cross_view_coverage_limitations(
                    comparison_report.to_dict()
                    if comparison_report is not None
                    else None
                )
                + _cross_revision_coverage_limitations(
                    comparison_report.to_dict()
                    if comparison_report is not None
                    else None
                )
                + _view_reference_coverage_limitations(
                    comparison_report.to_dict()
                    if comparison_report is not None
                    else None
                )
                + (
                    (
                        "Engin sambærileg málsetningartengd gerð fannst milli "
                        "tengdra teikninga; því var enginn samanburður "
                        "framkvæmdur. Þetta er þekjuskortur, ekki staðfesting á "
                        "því að teikningarnar séu réttar.",
                    )
                    if comparison_report is not None
                    and comparison_report.engineering_gap_reason
                    == "no_comparable_subjects"
                    else ()
                )
                + adaptive_limitations
            ),
        )
        outcome.analysis_coverage = coverage.to_dict()
        outcome.coverage_status = coverage.status
        return outcome

    @staticmethod
    def _dedupe_rule_ids(rule_ids: Sequence[str]) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for rid in rule_ids:
            if rid in seen:
                continue
            seen.add(rid)
            out.append(rid)
        return out

    def _selected_rule_ids(self, det, rule_ids: list[str] | None) -> list[str]:
        if rule_ids:
            return self._dedupe_rule_ids(rule_ids)
        stored = det["selected_rules_json"] if det is not None else None
        if stored:
            try:
                parsed = json.loads(stored)
            except (TypeError, ValueError):
                parsed = None
            if isinstance(parsed, list) and parsed:
                return self._dedupe_rule_ids([str(item) for item in parsed])
        return [r.rule_id for r in ALL_RULES]

    def _select_rules(self, rule_ids: list[str] | None):
        if not rule_ids:
            return list(ALL_RULES)
        selected = []
        for rid in self._dedupe_rule_ids(rule_ids):
            rule = RULES_BY_ID.get(rid)
            if rule is None:
                raise KeyError(f"unknown rule: {rid}")
            selected.append(rule)
        return selected

    def _reset_rules_to_pending(self, detection_id: str, rule_ids: list[str]) -> None:
        with self.db.transaction() as cur:
            placeholders = ",".join("?" for _ in rule_ids)
            cur.execute(
                f"UPDATE detection_states SET status = ?, completed_at = NULL, claimed_at = NULL, "
                f"error = NULL WHERE detection_id = ? AND rule_id IN ({placeholders})",
                (DET_RULE_PENDING, detection_id, *rule_ids),
            )

    # ------------------------------------------------------------------
    def status(self, run_id: str, detection_id: str | None = None) -> dict:
        if self.db.get_run(run_id) is None:
            raise DetectionRunNotFoundError(run_id)
        det = self.store.get_detection(detection_id) if detection_id else self.store.latest_detection(run_id)
        result: dict = {
            "run_id": run_id,
            "detection_id": det["detection_id"] if det else None,
            "status": det["status"] if det else "not_started",
            "rule_set_version": det["rule_set_version"] if det else RULE_SET_VERSION,
            "findings": self.store.finding_counts(run_id),
        }
        selected_ids: list[str] = []
        if det:
            selected_ids = self._selected_rule_ids(det, None)
            states = [
                state
                for state in self.store.rule_states(det["detection_id"])
                if state["rule_id"] in set(selected_ids)
            ]
            result["rule_states"] = {s["rule_id"]: s["status"] for s in states}
            result["evaluation_counts"] = self.store.evaluation_counts(det["detection_id"])
            state_counts = collections.Counter(s["status"] for s in states)
            failed = state_counts.get(DET_RULE_FAILED, 0)
            incomplete = state_counts.get(DET_RULE_PENDING, 0) + state_counts.get(
                DET_RULE_RUNNING, 0
            )
            missing = len(set(selected_ids)) - len({s["rule_id"] for s in states})
            incomplete += max(0, missing)
            all_rules = {rule.rule_id for rule in ALL_RULES}
            all_rules_selected = set(selected_ids) == all_rules
            all_selected_complete = (
                bool(selected_ids)
                and incomplete == 0
                and failed == 0
                and all(s["status"] == DET_RULE_COMPLETED for s in states)
            )
            all_rules_complete = all_rules_selected and all_selected_complete
            result["rule_completeness"] = {
                "selected_rules": sorted(set(selected_ids)),
                "rules_total": len(set(selected_ids)),
                "rules_completed": state_counts.get(DET_RULE_COMPLETED, 0),
                "rules_failed": failed,
                "rules_incomplete": incomplete,
                "rules_skipped": max(0, missing),
                "full_applicable_ruleset": all_rules_selected,
                "evaluated_completely": all_rules_complete,
            }
        else:
            all_rules_complete = False
        comparison_status = latest_native_dimension_comparison(self.db, run_id)
        evidence_revalidation_pages = self.index_store.evidence_revalidation_pages(
            run_id
        )
        evidence_incompatible = bool(evidence_revalidation_pages)
        index_meta_row = self.index_store.get_index_meta(run_id)
        current_index_digest = (
            str(index_meta_row["digest"] or "") if index_meta_row is not None else ""
        )
        comparison_current = bool(
            comparison_status
            and comparison_status.get("version") == NATIVE_DIMENSION_COMPARISON_VERSION
            and not evidence_incompatible
            and (
                not current_index_digest
                or comparison_status.get("index_digest") == current_index_digest
            )
        )
        if bool(
            getattr(self.config, "native_dimension_comparison_enabled", False)
            or getattr(self.config, "ocr_engineering_comparison_enabled", False)
        ):
            if not comparison_current or comparison_status.get("status") not in (
                "completed",
                "disabled",
            ):
                all_rules_complete = False
            elif (
                int(
                    comparison_status.get("related_page_pairs_without_subject")
                    or 0
                )
                > 0
                and int(comparison_status.get("pairs_considered") or 0) <= 0
                and int(comparison_status.get("cross_view_pairs_admitted") or 0)
                <= 0
                and int(
                    comparison_status.get("cross_revision_pairs_admitted") or 0
                )
                <= 0
                and int(
                    comparison_status.get("duplicate_submission_pairs_admitted")
                    or 0
                )
                <= 0
            ):
                # The pass ran but no comparable subject existed. Reporting
                # "complete engineering rules" here would claim coverage that
                # the evidence does not support.
                all_rules_complete = False
            elif int(comparison_status.get("pairs_refused") or 0) > 0:
                all_rules_complete = False
            elif cross_view_engineering_gap(comparison_status) is not None:
                # A failed/stopped/interrupted cross-view pass is an explicit
                # engineering gap. The page-level pass may have completed, but
                # complete native engineering coverage cannot be claimed.
                all_rules_complete = False
            elif (
                int(comparison_status.get("cross_view_pairs_refused") or 0) > 0
                or int(comparison_status.get("cross_view_refusal_events") or 0) > 0
                or int(comparison_status.get("cross_view_quarantined_candidates") or 0)
                > 0
            ):
                # Same-sheet cross-view refusals/limitations are engineering
                # gaps even though the page-pair pass completed.
                all_rules_complete = False
            if int(
                comparison_status.get("view_reference_subject_pairs_refused") or 0
            ) > 0 or str(
                comparison_status.get("view_reference_status") or ""
            ) in ("failed", "evidence_stale"):
                # CORE-Q5: a printed view reference that could not bind the
                # subject is an engineering gap, not agreement. The page-level
                # pass may have completed, but complete coverage cannot be
                # claimed.
                all_rules_complete = False
            if cross_revision_engineering_gap(comparison_status) is not None:
                all_rules_complete = False
            if int(
                comparison_status.get("cross_revision_quarantined_candidates") or 0
            ) > 0:
                all_rules_complete = False
            if duplicate_submission_engineering_gap(comparison_status) is not None:
                all_rules_complete = False
            if int(
                comparison_status.get("duplicate_submission_pairs_refused") or 0
            ) > 0:
                all_rules_complete = False
        cross_view_limitations = (
            _cross_view_coverage_limitations(comparison_status)
            + _cross_revision_coverage_limitations(comparison_status)
            + _view_reference_coverage_limitations(comparison_status)
            + _duplicate_submission_coverage_limitations(comparison_status)
            + _grid_correspondence_coverage_limitations(comparison_status)
        )
        if (
            comparison_status is not None
            and comparison_status.get("status") == "completed"
            and int(
                comparison_status.get("related_page_pairs_without_subject") or 0
            )
            > 0
            and int(comparison_status.get("pairs_considered") or 0) <= 0
            and int(comparison_status.get("cross_view_pairs_admitted") or 0) <= 0
            and int(comparison_status.get("cross_revision_pairs_admitted") or 0) <= 0
            and int(
                comparison_status.get("duplicate_submission_pairs_admitted") or 0
            )
            <= 0
        ):
            cross_view_limitations += (
                "Engin sambærileg málsetningartengd gerð fannst milli tengdra "
                "teikninga; því var enginn samanburður framkvæmdur. Þetta er "
                "þekjuskortur, ekki staðfesting á því að teikningarnar séu réttar.",
            )
        coverage = build_coverage_summary(
            self.db,
            run_id,
            task_complete=bool(det["status"] == DET_COMPLETED) if det else None,
            engineering_rules="complete" if all_rules_complete else "partial",
            findings_total=self.store.finding_counts(run_id)["total"],
            additional_reportable_findings=(
                int(comparison_status.get("advisory_candidates") or 0)
                if comparison_current
                and comparison_status.get("status") == "completed"
                else 0
            ),
            extra_limitations=cross_view_limitations,
        )
        result["analysis_coverage"] = coverage.to_dict()
        result["coverage_status"] = coverage.status
        result["native_dimension_comparison"] = comparison_status
        result["evidence_revalidation"] = {
            "incompatible_pages": len(evidence_revalidation_pages),
            "evidence_incompatible": evidence_incompatible,
        }
        return result


def _cross_view_coverage_limitations(comparison_status: dict | None) -> tuple[str, ...]:
    """Human-readable same-sheet cross-view limitations for coverage.

    Quarantined evidence is not silently treated as absent evidence. One line is
    emitted per category so the coverage card can explain *why* the engineering
    review is partial without duplicating the same limitation for every chain
    row. The engine report already deduplicates these events per
    ``(mark, property, validation_status)``.
    """

    if not isinstance(comparison_status, dict):
        return ()
    gap_status = cross_view_engineering_gap(comparison_status)
    out: list[str] = []
    if gap_status:
        reason = str(comparison_status.get("cross_view_reason") or "").strip()
        reason_suffix = f" Reason: {reason}." if reason else ""
        if gap_status == "failed":
            out.append(
                "The same-sheet cross-view comparison pass failed, so complete "
                "native engineering coverage cannot be claimed for this run. "
                "Comparisons and findings persisted before the failure remain "
                "visible and require human review; they are not evidence that the "
                "cross-view review completed." + reason_suffix
            )
        elif gap_status in {"stopped", "interrupted"}:
            out.append(
                "The same-sheet cross-view comparison pass was "
                f"{gap_status}, so engineering coverage is partial. The run must "
                "be resumed before the cross-view review can be considered "
                "complete; persisted comparisons and findings remain visible."
                + reason_suffix
            )
        else:
            out.append(
                "The same-sheet cross-view comparison pass did not complete "
                f"(status {gap_status}); engineering coverage is partial and no "
                "completed cross-view review is claimed." + reason_suffix
            )
    quarantined = int(comparison_status.get("cross_view_quarantined_candidates") or 0)
    events = int(comparison_status.get("cross_view_refusal_events") or 0)
    if quarantined:
        out.append(
            f"{quarantined} same-sheet cross-view candidate(s) were preserved but "
            "quarantined by the chain extractor (for example a missing printed "
            "column-class note or a missing explicit millimetre declaration). "
            "Quarantined evidence was not compared and produced no finding, but it "
            "is not absent evidence: engineering review coverage is partial."
        )
    other_refusals = max(0, events - quarantined)
    if other_refusals:
        out.append(
            f"{other_refusals} same-sheet cross-view candidate(s) were refused "
            "because the view membership, scale or reading was missing or "
            "ambiguous. A refusal produced no finding and leaves engineering "
            "coverage partial."
        )
    return tuple(out)


def _cross_revision_coverage_limitations(
    comparison_status: dict | None,
) -> tuple[str, ...]:
    """Human-readable cross-revision limitations for coverage.

    A refused or quarantine-limited explicit revision pair is an engineering
    gap. A missing revision relationship is not: unrelated drawings are not
    silently turned into a cross-revision requirement. This function never
    claims a revision is newer and never converts a change into a defect.
    """

    if not isinstance(comparison_status, dict):
        return ()
    gap_status = cross_revision_engineering_gap(comparison_status)
    out: list[str] = []
    if gap_status:
        out.append(
            "The cross-revision comparison pass did not complete "
            f"(status {gap_status}); engineering coverage is partial and no "
            "completed cross-revision review is claimed."
        )
    refused = int(comparison_status.get("cross_revision_pairs_refused") or 0)
    if refused:
        out.append(
            f"{refused} possible cross-revision comparison(s) were refused "
            "because the base drawing number, revision identity, project, "
            "drawing context or current source could not be proven. A refusal "
            "is not agreement and leaves engineering coverage partial."
        )
    refusal_counts = comparison_status.get("cross_revision_refusal_counts") or {}
    if isinstance(refusal_counts, dict):
        ocr_or_unproven = sum(
            int(refusal_counts.get(reason) or 0)
            for reason in (
                CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED,
                CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AUTHORITY_UNPROVEN,
                CROSS_REVISION_REFUSAL_EVIDENCE_AUTHORITY_UNPROVEN,
            )
        )
        if ocr_or_unproven:
            out.append(
                f"Of these, {ocr_or_unproven} possible cross-revision "
                "comparison(s) were refused because the printed drawing identity "
                "was OCR-only, its evidence origin was not proven native/fused, or "
                "a required revision/project field was not proven native. Filename "
                "agreement is not corroboration and an OCR-only identity cannot "
                "authorize a revision claim; engineering coverage is partial."
            )
    quarantined = int(
        comparison_status.get("cross_revision_quarantined_candidates") or 0
    )
    if quarantined:
        out.append(
            f"{quarantined} cross-revision candidate(s) were preserved but "
            "quarantined by the chain extractor; they were not compared and "
            "produced no finding, but they are not absent evidence. Engineering "
            "coverage is partial."
        )
    return tuple(out)


def _view_reference_coverage_limitations(
    comparison_status: dict | None,
) -> tuple[str, ...]:
    """Human-readable CORE-Q5 printed view-reference limitations for coverage.

    A printed view reference is a *scope constraint*, never a comparison. When it
    is ambiguous, refused or unreadable, the affected subject comparison is
    refused rather than silently bound to the whole page. That refusal is an
    engineering gap, so the run must not present complete coverage.
    """

    if not isinstance(comparison_status, dict):
        return ()
    out: list[str] = []
    status = str(comparison_status.get("view_reference_status") or "").strip()
    if status in ("failed", "evidence_stale"):
        reason = str(comparison_status.get("view_reference_reason") or "").strip()
        suffix = f" Reason: {reason}." if reason else ""
        out.append(
            "The printed view-reference subject-binding check could not use "
            f"current evidence (status {status}), so no view-scoped cross-drawing "
            "comparison was admitted. Engineering coverage is partial." + suffix
        )
    refused = int(
        comparison_status.get("view_reference_subject_pairs_refused") or 0
    )
    if refused:
        counts = comparison_status.get("view_reference_refusal_counts") or {}
        detail = (
            ", ".join(f"{key}={value}" for key, value in sorted(counts.items()))
            if isinstance(counts, dict) and counts
            else ""
        )
        suffix = f" Reasons: {detail}." if detail else ""
        out.append(
            f"{refused} cross-drawing subject comparison(s) were refused because "
            "the printed view reference did not identify exactly one target view "
            "that contains the same independently admitted subject on both "
            "sides. A view reference is not subject identity and a refusal is "
            "not agreement; engineering coverage is partial." + suffix
        )
    return tuple(out)


def _duplicate_submission_coverage_limitations(
    comparison_status: dict | None,
) -> tuple[str, ...]:
    """Human-readable GENERALIZATION-4A duplicate-submission limitations.

    A pair that met the candidate definition but could not prove its
    correspondence is an engineering gap. A pair that was screened out below the
    calibrated structural floor (or otherwise did not meet the candidate
    definition) is recorded in the pass counts but does not, by itself, make an
    unrelated run partial.
    """

    if not isinstance(comparison_status, dict):
        return ()
    out: list[str] = []
    gap_status = duplicate_submission_engineering_gap(comparison_status)
    if gap_status:
        reason = str(
            comparison_status.get("duplicate_submission_reason") or ""
        ).strip()
        suffix = f" Reason: {reason}." if reason else ""
        out.append(
            "The duplicate-submission correspondence pass did not complete "
            f"(status {gap_status}); engineering coverage is partial and no "
            "completed duplicate-submission comparison is claimed." + suffix
        )
    refused = int(
        comparison_status.get("duplicate_submission_pairs_refused") or 0
    )
    if refused:
        counts = comparison_status.get("duplicate_submission_refusal_counts") or {}
        detail = (
            ", ".join(f"{key}={value}" for key, value in sorted(counts.items()))
            if isinstance(counts, dict) and counts
            else ""
        )
        suffix = f" Reasons: {detail}." if detail else ""
        out.append(
            f"{refused} possible duplicate-submission comparison(s) were refused "
            "because the native identity, distinct submissions, page structure or "
            "exact dimension geometry could not be proven. A refusal is not "
            "agreement; engineering coverage is partial." + suffix
        )
    return tuple(out)


def _grid_correspondence_coverage_limitations(
    comparison_status: dict | None,
) -> tuple[str, ...]:
    """Human-readable CONSTRUCTION REVIEW-1 grid-correspondence limitations.

    A set with no confirmed grid-system correspondence has nothing this pass can
    admit, so it is neutral. A failed pass or a refused axis-pair candidate is an
    explicit engineering gap and must keep the coverage partial. A completed
    pass with admitted equalities is not a defect claim and is disclosed as a
    type-level correspondence, never as engineering sign-off.
    """

    if not isinstance(comparison_status, dict):
        return ()
    out: list[str] = []
    gap_status = grid_correspondence_engineering_gap(comparison_status)
    if gap_status:
        reason = str(
            comparison_status.get("grid_correspondence_reason") or ""
        ).strip()
        suffix = f" Reason: {reason}." if reason else ""
        out.append(
            "The cross-page grid-system correspondence pass did not complete "
            f"(status {gap_status}); engineering coverage is partial and no "
            "completed grid correspondence comparison is claimed." + suffix
        )
    refused = int(
        comparison_status.get("grid_correspondence_pairs_refused") or 0
    )
    if refused:
        counts = (
            comparison_status.get("grid_correspondence_refusal_counts") or {}
        )
        detail = (
            ", ".join(f"{key}={value}" for key, value in sorted(counts.items()))
            if isinstance(counts, dict) and counts
            else ""
        )
        suffix = f" Reasons: {detail}." if detail else ""
        out.append(
            f"{refused} grid-axis span candidate(s) inside a structurally "
            "qualified grid system were refused because one page carried "
            "conflicting or unsupported readings for the same value-independent "
            "axis pair. A refusal is not agreement; engineering coverage is "
            "partial." + suffix
        )
    admitted = int(
        comparison_status.get("grid_correspondence_pairs_admitted") or 0
    )
    value_independent = int(
        comparison_status.get(
            "grid_correspondence_value_independent_pairs_admitted"
        )
        or 0
    )
    different = int(
        comparison_status.get("grid_correspondence_different_comparisons") or 0
    )
    if admitted:
        qualification = (
            "a value-independent structural cross-page grid-system "
            "correspondence"
            if value_independent
            else "confirmed cross-page grid-system correspondence"
        )
        if different:
            out.append(
                f"{admitted} grid-axis span(s) were compared inside {qualification}; "
                f"{different} carried a different printed value and are reported as "
                "advisory inquiry comparisons, not confirmed construction defects. "
                "The correspondence did not require the compared values to agree. "
                "These are type-level observations, not physical grid-line "
                "instances and not engineering sign-off."
            )
        else:
            out.append(
                f"{admitted} grid-axis span(s) were compared inside {qualification}. "
                "These are type-level agreements, not physical grid-line instances "
                "and not engineering sign-off. The correspondence did not require "
                "the compared values to agree."
            )
    return tuple(out)


def _project_property_coverage_limitations(
    comparison_status: dict | None,
) -> tuple[str, ...]:
    """Human-readable CONSTRUCTION REVIEW-3 project-property limitations."""

    if not isinstance(comparison_status, dict):
        return ()
    out: list[str] = []
    status = str(comparison_status.get("project_property_status") or "").strip()
    if status and status not in ("completed", "not_applicable"):
        reason = str(
            comparison_status.get("project_property_reason") or ""
        ).strip()
        suffix = f" Ástæða: {reason}." if reason else ""
        out.append(
            "Verkefnaskýrði eiginleikasamanburðurinn lauk ekki "
            f"(staða {status}); verkfræðileg þekja er hlutlæg." + suffix
        )
    conflicts = int(
        comparison_status.get("project_property_identity_conflicts") or 0
    )
    if conflicts:
        out.append(
            f"{conflicts} blað/plötur bera prentað verkefnisnúmer sem víkur frá "
            "meirihluta sömu teikningarafðar. Þau voru ekki blönduð í "
            "eiginleikasamanburðinn; staðfesta þarf prentaða verkefnisnúmerið."
        )
    same_page = int(
        comparison_status.get("project_property_same_page_conflicts") or 0
    )
    if same_page:
        out.append(
            f"{same_page} skýrt prentuð eiginleikamerki bera fleiri en eitt gildi "
            "á sama blaði. Slíkur innanblaðságreiningur er varðveittur sem "
            "rannsóknarathugun og er ekki tekinn sem samræmi milli blaða."
        )
    incompatible = int(
        comparison_status.get("project_property_incompatible_comparisons") or 0
    )
    if incompatible:
        out.append(
            f"{incompatible} pör skýrðra eiginleika voru ekki borin saman vegna "
            "þess að eining, viðmið eða samanburðarskilyrði voru ekki staðfest."
        )
    # A completed equality/difference is a completed comparison, not a coverage
    # limitation. The counts are exposed in the coverage projection and the
    # difference is a finding; adding an "admitted" limitation here would
    # incorrectly downgrade a fully analysed run to partial.
    return tuple(out)


def finding_signature(store: FindingsStore, run_id: str, detection_id: str | None = None) -> list[tuple]:
    """Order-independent, id-independent signature of a run's *active* findings.

    Active means re-detected in the given (or latest) detection pass. Findings
    that are no longer produced (e.g. after a target drawing is indexed later)
    are retained for review but excluded here, so the signature proves the final
    result is independent of processing order and batching.

    Two detection passes over the same run with the same rules must produce the
    same signature regardless of processing order. Used directly by the
    processing-order-independence tests.
    """
    if detection_id is None:
        det = store.latest_detection(run_id)
        detection_id = det["detection_id"] if det else None
    sig = []
    for f in store.list_findings(run_id):
        if detection_id is not None and f["last_seen_detection_id"] != detection_id:
            continue
        sig.append(
            (
                f["rule_id"],
                f["finding_fingerprint"],
                f["category"],
                f["confidence"],
                f["severity"],
                f["source_identifier"],
                f["target_identifiers_json"],
            )
        )
    return sorted(sig, key=lambda t: (t[0], t[1]))
