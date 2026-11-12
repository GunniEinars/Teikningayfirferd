"""V2 — durable cross-drawing comparison persistence and projection.

The V2 deterministic specialist already *performs* real cross-drawing comparisons
(``skill_dimension.compare_dimension_pairs``) but the V2 runtime discarded their
outcomes: only conflicting candidates were mirrored, so equal and refused
comparisons left no durable record and the review contract could not show that a
pair had been examined.

This module closes that gap without adding a second comparison engine or a second
evidence model:

* it consumes the ``pair_comparison`` observations the existing executor emits;
* it persists them through the *existing* canonical ``visual_comparisons`` store;
* it is idempotent by the deterministic comparison key (an evidence pair can
  never be counted twice);
* it produces the honest aggregate counts (completed / attempted / refused /
  unexamined) used by the review contract and the report.

A relationship edge only makes a pair eligible; the executor determines whether
the readings are actually comparable. Equality is stored as a completed
comparison, never as an invented inconsistency finding.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, Mapping, Sequence

from .constants import (
    CSTATE_COMPARABLE_DIFFERENT,
    CSTATE_COMPARABLE_EQUAL,
    CSTATE_NOT_COMPARABLE,
    DCMP_DIFFERENT,
    DCMP_EQUAL,
    DCMP_NOT_COMPARABLE,
    DIM_BASIS_NATIVE_TAGGED_CHAIN,
    DIM_BASIS_OCR_CORROBORATED_CHAIN,
    SCHEMA_VERSION,
)
from .index_store import IndexStore, stable_hash
from .v2_evidence_materialization import existing_materialized_visual_run_id
from .visual_store import VisualStore

V2_COMPARISON_VERSION = "1.2.0"
#: 1.2.0 persists the explicit ``scope=type_level`` on a general printed-mark
#: comparison, matching the V1 record for the same value-specific claim. The
#: comparison key and the dedupe/currentness rules are unchanged.
#: Phase label for a deterministic comparison-only visual run (no provider read).
V2_COMPARISON_PHASE = "v2_engineering_comparison"
V2_COMPARISON_KIND = "v2_dimension_consistency"

__all__ = [
    "V2_COMPARISON_VERSION",
    "V2_COMPARISON_PHASE",
    "V2_COMPARISON_KIND",
    "comparison_records_from_execution",
    "comparison_summary",
    "ensure_comparison_visual_run",
    "persist_dimension_comparisons",
]


def comparison_records_from_execution(
    execution: Any,
) -> tuple[Mapping[str, Any], ...]:
    """Every pair-comparison record an execution actually produced.

    The orchestrator keeps specialist ``observations`` separate from candidates,
    so reading them never promotes a comparison to a finding.
    """
    out: list[Mapping[str, Any]] = []
    for result in getattr(execution, "results", ()) or ():
        for obs in getattr(result, "observations", ()) or ():
            if isinstance(obs, Mapping) and obs.get("kind") == "pair_comparison":
                out.append(dict(obs))
    out.sort(
        key=lambda r: (
            str(r.get("source_page_uid") or ""),
            str(r.get("target_page_uid") or ""),
            str(r.get("element_identifier") or ""),
            str(r.get("direction") or ""),
            str(r.get("comparison_key") or ""),
        )
    )
    return tuple(out)


def comparison_summary(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Honest pair-level and record-level counts.

    * ``compared`` — the pair produced at least one equal or conflicting record;
    * ``attempted`` — at least one record exists (including a refusal);
    * ``refused`` — only incomparable/not-comparable records remain;
    * ``unexamined`` — a pair record explicitly marks ``attempted=False``.
    """
    by_outcome: dict[str, int] = {}
    by_state: dict[str, int] = {}
    pairs: dict[frozenset[str], list[Mapping[str, Any]]] = {}
    for rec in records:
        outcome = str(rec.get("outcome") or "")
        state = str(rec.get("comparison_state") or "")
        by_outcome[outcome] = by_outcome.get(outcome, 0) + 1
        by_state[state] = by_state.get(state, 0) + 1
        src = str(rec.get("source_page_uid") or "")
        tgt = str(rec.get("target_page_uid") or "")
        if src and tgt and src != tgt:
            pairs.setdefault(frozenset((src, tgt)), []).append(rec)
    compared = refused = unexamined = 0
    for recs in pairs.values():
        outcomes = {str(r.get("outcome") or "") for r in recs}
        attempted = any(bool(r.get("attempted", True)) for r in recs)
        if outcomes & {DCMP_EQUAL, DCMP_DIFFERENT}:
            compared += 1
        elif not attempted:
            unexamined += 1
        else:
            refused += 1
    return {
        "comparison_version": V2_COMPARISON_VERSION,
        "records": len(records),
        "pairs": len(pairs),
        "by_outcome": dict(sorted(by_outcome.items())),
        "by_state": dict(sorted(by_state.items())),
        "pairs_compared": compared,
        "pairs_refused": refused,
        "pairs_unexamined": unexamined,
        "pairs_attempted": compared + refused,
    }


def _comparison_visual_run_id(run_id: str) -> str:
    return stable_hash("v2-comparison-visual-run", V2_COMPARISON_VERSION, run_id)


def ensure_comparison_visual_run(
    db: Any, run_id: str, *, store: VisualStore | None = None
) -> str:
    """Return the canonical visual run comparisons are attached to.

    Materialized provider evidence is the preferred container (so the review
    contract/report see observations and comparisons together). When no provider
    materialization exists (deterministic-only analysis), a deterministic,
    non-live comparison run is created. No provider is contacted.
    """
    store = store or VisualStore(db)
    materialized = existing_materialized_visual_run_id(db, run_id)
    if materialized is not None:
        row = store.get_visual_run(materialized)
        # Only a materialization pass may complete its own run. If the canonical
        # run is still ``running`` (a crashed/partial materialization), attach the
        # deterministic comparisons to the separate comparison container instead
        # of falsely completing the partial evidence run.
        if row is not None and str(row["status"] or "") == "completed":
            if not row["completed_at"]:
                # A completed row without a timestamp is an old/partial write of
                # the completion state; stamping it is truthful. A ``running``
                # row is never completed here (only the materializer owns that).
                store.set_visual_run_status(materialized, "completed", completed=True)
            return materialized
    vrid = _comparison_visual_run_id(run_id)
    row = store.get_visual_run(vrid)
    if row is None:
        store.create_visual_run(
            vrid,
            run_id,
            V2_COMPARISON_PHASE,
            provider="deterministic",
            model=None,
            model_version=None,
            prompt_version=V2_COMPARISON_VERSION,
            response_schema_version=V2_COMPARISON_VERSION,
            visual_rule_version=V2_COMPARISON_VERSION,
            engine_version=V2_COMPARISON_VERSION,
            schema_version=SCHEMA_VERSION,
            visual_config=None,
            manifest_fingerprint=None,
            index_digest=None,
            detection_id=None,
            authorized=True,
            is_live=False,
            budget=None,
            status="running",
            notes=(
                "V2 deterministic cross-drawing comparison records "
                "(no provider read in this run)"
            ),
            skills_enabled=True,
        )
    store.set_visual_run_status(vrid, "completed", completed=True)
    return vrid


def _comparison_value(rec: Mapping[str, Any], side: str) -> str | None:
    anchor = rec.get(side)
    if not isinstance(anchor, Mapping):
        return None
    raw = anchor.get("raw_value")
    return None if raw is None else str(raw)


def _record_page_uids(rec: Mapping[str, Any]) -> list[str]:
    """Every page a comparison record actually consumed."""

    pages: set[str] = set()
    for key in ("source_page_uid", "target_page_uid"):
        value = str(rec.get(key) or "")
        if value:
            pages.add(value)
    for side in ("source", "target"):
        anchor = rec.get(side)
        if isinstance(anchor, Mapping):
            value = str(anchor.get("page_uid") or "")
            if value:
                pages.add(value)
    return sorted(pages)


def _record_chain_dependent(rec: Mapping[str, Any]) -> bool:
    """Whether this comparison rests on a tagged-chain reading.

    A record with no basis metadata is treated as chain-dependent: that is the
    conservative default for a persistent V2 dimension comparison, so an
    unproven dependency can never be presented as current.
    """

    bases = []
    for side in ("source", "target"):
        anchor = rec.get(side)
        if isinstance(anchor, Mapping):
            basis = str(anchor.get("basis") or "").strip()
            if basis:
                bases.append(basis)
    if not bases:
        return True
    return any(
        basis in {
            DIM_BASIS_NATIVE_TAGGED_CHAIN,
            DIM_BASIS_OCR_CORROBORATED_CHAIN,
        }
        for basis in bases
    )


def persist_dimension_comparisons(
    db: Any,
    run_id: str,
    execution: Any,
    *,
    visual_run_id: str | None = None,
    store: VisualStore | None = None,
) -> dict[str, Any]:
    """Persist every comparison record once and return the honest accounting.

    Replaying the identical execution inserts nothing and returns the existing
    rows' ids, so a crash/restart cannot duplicate a logical evidence pair.
    """
    records = comparison_records_from_execution(execution)
    if not records:
        return {
            "visual_run_id": None,
            "visual_run_ids": [],
            "inserted": 0,
            "deduplicated": 0,
            "summary": comparison_summary(()),
        }
    store = store or VisualStore(db)
    index_store = IndexStore(db)
    # One authoritative derived-evidence snapshot for this write pass. It is
    # captured once and embedded per comparison (additively, in the existing
    # deterministic JSON) so a re-indexed page cannot silently reactivate an old
    # V2 result merely because the source PDF hash is unchanged.
    dependency_state = index_store.evidence_revalidation_state(run_id)
    vrid = visual_run_id or ensure_comparison_visual_run(db, run_id, store=store)
    if visual_run_id and store.get_visual_run(visual_run_id) is None:
        # A materialization report can name a run that was never actually created
        # (zero committed observations). Never write a comparison against a
        # non-existent run: fall back to the canonical comparison container.
        vrid = ensure_comparison_visual_run(db, run_id, store=store)
    inserted = deduplicated = 0
    actual_containers: set[str] = set()
    for rec in records:
        authority = str(rec.get("evidence_authority") or "verified_native")
        cmp = SimpleNamespace(
            outcome=str(rec.get("outcome") or ""),
            confidence="high" if authority == "verified_native" else "low",
            explanation_is=str(rec.get("reason") or ""),
            source_value=_comparison_value(rec, "source"),
            target_value=_comparison_value(rec, "target"),
            limitations_is=(
                "Vélrænn samanburður; jafnvirði eða munur er ekki staðfesting á "
                "verkfræðilegri villu og krefst mannlegrar yfirferðar."
            ),
        )
        chain_dependent = _record_chain_dependent(rec)
        deterministic = {
            **dict(rec),
            "comparison_version": V2_COMPARISON_VERSION,
            "evidence_dependencies": index_store.evidence_dependency_snapshot(
                run_id,
                _record_page_uids(rec),
                chain_dependent=chain_dependent,
                state=dependency_state,
            ),
        }
        _, was_inserted, actual_vrid = store.record_comparison_once(
            vrid,
            run_id,
            source_page_uid=rec.get("source_page_uid"),
            target_page_uid=rec.get("target_page_uid"),
            relationship_edge_id=None,
            both_sides_examined=bool(rec.get("source") and rec.get("target")),
            cmp=cmp,
            observation_id=None,
            comparison_kind=V2_COMPARISON_KIND,
            comparison_type=rec.get("comparison_type"),
            deterministic_outcome=str(rec.get("outcome") or ""),
            deterministic=deterministic,
            rule_version=str(rec.get("skill_version") or ""),
            comparison_state=str(rec.get("comparison_state") or ""),
            completeness={
                "comparison_key": rec.get("comparison_key"),
                "attempted": bool(rec.get("attempted", True)),
                "evidence_authority": authority,
                "subject_key": rec.get("subject_key"),
                "comparison_group": rec.get("comparison_group"),
                "element_type": rec.get("element_type"),
                "source_basis": (rec.get("source") or {}).get("basis"),
                "target_basis": (rec.get("target") or {}).get("basis"),
            },
            source_region=(
                {"evidence": dict(rec["source"])} if rec.get("source") else None
            ),
            target_region=(
                {"evidence": dict(rec["target"])} if rec.get("target") else None
            ),
            skill_id=rec.get("skill_id"),
            skill_version=rec.get("skill_version"),
        )
        actual_containers.add(actual_vrid)
        if was_inserted:
            inserted += 1
        else:
            deduplicated += 1
    containers = sorted(actual_containers) or [vrid]
    return {
        "visual_run_id": containers[0],
        "visual_run_ids": containers,
        "inserted": inserted,
        "deduplicated": deduplicated,
        "summary": comparison_summary(records),
    }
