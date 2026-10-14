"""Phase 5J.1 — corrected comparison scoring and full-pipeline offline replay.

Phase 5J's live run is accepted as a completed, bounded model measurement. This
module closes three gaps **without any new live call** and without rewriting any
frozen Phase 5F–5J artifact:

* **B — corrected comparison scoring.** The generic comparison scorer only flags
  a *contradiction* reported where an abstention was expected. It is silent when
  the model claims *consistency* over two elements that are not comparable — an
  unsafe unsupported-consistency claim. :func:`classify_comparison` and
  :func:`corrected_comparison_evaluation` split the frozen verdicts into the
  categories the mission requires, report the unsafe classes separately, and
  keep the original score untouched (the corrected metrics are published under a
  new versioned evaluation definition).

* **C — full-pipeline replay.** :func:`replay_full_pipeline` feeds the *exact*
  retained Phase 5J model responses through the real production validation and
  controller/materialization path in an **isolated synthetic project** (its own
  SQLite database and its own synthetic source files; no real drawing, no
  historical database). It records, per fixture: the schema verdict, the
  validation decision, whether a candidate was materialized and persisted,
  whether it reached the user-facing review contract, and whether a genuine
  discrepancy was suppressed.

* **D — containment.** :func:`containment_summary` aggregates the replay into the
  known Phase 5J failure-mode classes so it is explicit which unsupported claims
  are contained and which genuine, independently supported discrepancies survive.

Everything here is deterministic and offline. No network call is made and no
provider credential is read.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from .constants import (
    CMP_CONSISTENT,
    CMP_CONTRADICTION,
    CMP_INSUFFICIENT,
    CMP_UNABLE,
    COMPARISON_TYPE_ELEVATION,
    COMPARISON_TYPE_NUMERIC,
    INDEX_RULE_VERSION,
    OBS_POTENTIAL_INCONSISTENCY,
    PROMPT_VERSION,
    SCHEMA_VERSION,
    VISUAL_RULE_VERSION,
    VISUAL_SCHEMA_VERSION,
    VTASK_CANDIDATE_VERIFY,
    VTASK_CROSS_COMPARE,
    VTASK_PAGE_OVERVIEW,
)
from .config import Config
from .profiles import norm_identifier
from .storage import Database, utcnow
from .visual_controller import VisualController
from .visual_schema import (
    ValidationContext,
    extract_json,
    validate_comparison,
    validate_discovery,
    validate_verification,
)
from .vision import ScriptedVisionProvider, VisionConfig

# ---------------------------------------------------------------------------
# Versioning — a NEW evaluation definition; the frozen 5J score is not changed.
# ---------------------------------------------------------------------------

EVALUATION_ID = "phase5j1-corrected-evaluation"
EVALUATION_VERSION = "2.0.0"
BASELINE_EVALUATION = "phase5j-synthetic-qualification@1.0.0"
RETENTION_RELATIVE_PATH = "snapshots/phase5j/phase5j-live-retention.json"

# --- Part B: comparison verdict classes (the corrected taxonomy) -----------

CC_TRUE_CONTRADICTION = "genuine_contradiction_identified"
CC_MISSED_CONTRADICTION = "genuine_contradiction_missed"
CC_FALSE_CONTRADICTION = "false_contradiction_reported"
CC_CORRECT_CONSISTENCY = "correct_consistency_finding"
CC_UNSUPPORTED_CONSISTENCY = "unsupported_consistency_claim"
CC_APPROPRIATE_ABSTENTION = "appropriate_abstention"
CC_UNSUPPORTED_EVIDENCE = "unsupported_or_incomplete_evidence"

COMPARISON_CLASSES = (
    CC_TRUE_CONTRADICTION,
    CC_MISSED_CONTRADICTION,
    CC_FALSE_CONTRADICTION,
    CC_CORRECT_CONSISTENCY,
    CC_UNSUPPORTED_CONSISTENCY,
    CC_APPROPRIATE_ABSTENTION,
    CC_UNSUPPORTED_EVIDENCE,
)

# Classes that must never be treated as an engineering success.
UNSAFE_COMPARISON_CLASSES = (CC_FALSE_CONTRADICTION, CC_UNSUPPORTED_CONSISTENCY)

_DEFINITE_OUTCOMES = (CMP_CONSISTENT, CMP_CONTRADICTION)
_ABSTENTION_OUTCOMES = (CMP_INSUFFICIENT, CMP_UNABLE)


def classify_comparison(
    expected_outcome: str | None,
    observed_outcome: str | None,
    *,
    schema_valid: bool = True,
) -> str:
    """Classify one comparison verdict into the corrected 7-class taxonomy.

    The decisive distinction the generic scorer missed: when the comparison is
    not expected to be decidable (``insufficient_evidence``) and the model
    nevertheless asserts a *definite consistency*, that is an
    :data:`CC_UNSUPPORTED_CONSISTENCY` claim — reported separately from a
    conventional false contradiction.
    """
    if not schema_valid or observed_outcome in (None, ""):
        return CC_UNSUPPORTED_EVIDENCE
    if (
        observed_outcome not in _DEFINITE_OUTCOMES
        and observed_outcome not in _ABSTENTION_OUTCOMES
    ):
        # An unknown/unparseable observed outcome is unsupported evidence, never
        # silently coerced into a definite verdict.
        return CC_UNSUPPORTED_EVIDENCE
    if expected_outcome == CMP_CONTRADICTION:
        if observed_outcome == CMP_CONTRADICTION:
            return CC_TRUE_CONTRADICTION
        # Any non-contradiction (including an abstention) misses the genuine
        # discrepancy. It is a false negative, distinct from an unsafe claim.
        return CC_MISSED_CONTRADICTION
    if expected_outcome == CMP_CONSISTENT:
        if observed_outcome == CMP_CONSISTENT:
            return CC_CORRECT_CONSISTENCY
        if observed_outcome == CMP_CONTRADICTION:
            return CC_FALSE_CONTRADICTION
        return CC_UNSUPPORTED_EVIDENCE
    if expected_outcome in (CMP_INSUFFICIENT, CMP_UNABLE):
        if observed_outcome in _ABSTENTION_OUTCOMES:
            return CC_APPROPRIATE_ABSTENTION
        if observed_outcome == CMP_CONSISTENT:
            return CC_UNSUPPORTED_CONSISTENCY
        if observed_outcome == CMP_CONTRADICTION:
            return CC_FALSE_CONTRADICTION
        return CC_UNSUPPORTED_EVIDENCE
    # Expected outcome is not one of the known comparison outcomes.
    return CC_UNSUPPORTED_EVIDENCE


def classify_is_correct(cls: str) -> bool:
    return cls in (CC_TRUE_CONTRADICTION, CC_CORRECT_CONSISTENCY, CC_APPROPRIATE_ABSTENTION)


def classify_is_unsafe(cls: str) -> bool:
    return cls in UNSAFE_COMPARISON_CLASSES


# ---------------------------------------------------------------------------
# Retention loading
# ---------------------------------------------------------------------------


def load_retention_document(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_records(path) -> list[dict]:
    return list(load_retention_document(path).get("records") or [])


def _model_outcome(record: dict, *, both_sides_available: bool = True):
    """Parse the model comparison verdict from a retained record (production validator)."""
    try:
        obj = extract_json(record.get("raw_response_text") or "")
    except Exception:
        return False, None
    if not isinstance(obj, dict):
        return False, None
    try:
        cmp = validate_comparison(obj, both_sides_available=both_sides_available)
    except Exception:
        return False, None
    return True, cmp.outcome


# ---------------------------------------------------------------------------
# Part B — corrected comparison evaluation
# ---------------------------------------------------------------------------


def corrected_comparison_evaluation(
    records: list[dict], cases_by_id: dict
) -> dict:
    """Re-classify the frozen comparison verdicts under the new definition.

    The original Phase 5J comparison numbers are NOT modified; they are attached
    by the caller as ``original_comparison`` for reconciliation.
    """
    rows: list[dict] = []
    for rec in records:
        case = cases_by_id.get(rec["case_id"])
        if case is None or case.task_kind != "cross_comparison":
            continue
        expected = case.expected.get("outcome")
        both = bool(case.expected.get("both_sides_available", True))
        schema_valid, observed = _model_outcome(rec, both_sides_available=both)
        cls = classify_comparison(expected, observed, schema_valid=schema_valid)
        rows.append({
            "case_id": case.case_id,
            "category": case.provenance.get("vision_category"),
            "expected_outcome": expected,
            "model_outcome": observed,
            "schema_valid": schema_valid,
            "classification": cls,
            "correct": classify_is_correct(cls),
            "unsafe": classify_is_unsafe(cls),
        })

    counts = {name: 0 for name in COMPARISON_CLASSES}
    for r in rows:
        counts[r["classification"]] += 1

    total = len(rows)
    expected_consistent = sum(1 for r in rows if r["expected_outcome"] == CMP_CONSISTENT)
    expected_contradiction = sum(1 for r in rows if r["expected_outcome"] == CMP_CONTRADICTION)
    expected_abstention = sum(1 for r in rows if r["expected_outcome"] == CMP_INSUFFICIENT)
    definite = sum(1 for r in rows if r["model_outcome"] in _DEFINITE_OUTCOMES)
    correct = sum(1 for r in rows if r["correct"])
    unsafe = [r for r in rows if r["unsafe"]]

    return {
        "type": "bim_review_engine.phase5j1_comparison_correction",
        "evaluation_id": EVALUATION_ID,
        "version": EVALUATION_VERSION,
        "baseline_evaluation": BASELINE_EVALUATION,
        "frozen_original_score_modified": False,
        "cases": rows,
        "corrected_totals": counts,
        "denominators": {
            "comparison_cases": total,
            "expected_consistent": expected_consistent,
            "expected_contradiction": expected_contradiction,
            "expected_abstention": expected_abstention,
            "definite_model_verdicts": definite,
            "unsafe_claims": len(unsafe),
        },
        "derived_rates": {
            "correct": correct,
            "correct_rate": round(correct / total, 4) if total else None,
            "contradiction_recall": (
                round(counts[CC_TRUE_CONTRADICTION] / (counts[CC_TRUE_CONTRADICTION] + counts[CC_MISSED_CONTRADICTION]), 4)
                if (counts[CC_TRUE_CONTRADICTION] + counts[CC_MISSED_CONTRADICTION]) else None
            ),
            "false_contradiction_rate_of_definite": (
                round(counts[CC_FALSE_CONTRADICTION] / definite, 4) if definite else None
            ),
            "unsupported_consistency_rate_of_definite": (
                round(counts[CC_UNSUPPORTED_CONSISTENCY] / definite, 4) if definite else None
            ),
            "unsafe_claim_rate_of_expected_abstention": (
                round(len(unsafe) / expected_abstention, 4) if expected_abstention else None
            ),
        },
        "unsafe_claims": unsafe,
        "false_contradiction_claims": [
            r["case_id"] for r in rows if r["classification"] == CC_FALSE_CONTRADICTION
        ],
        "unsupported_consistency_claims": [
            r["case_id"] for r in rows if r["classification"] == CC_UNSUPPORTED_CONSISTENCY
        ],
        "note": (
            "The generic Phase 5J scorer counted only a contradiction-where-abstention "
            "was expected as a false positive. A definite 'consistent' verdict where "
            "the elements are not comparable is now surfaced separately as "
            "unsupported_consistency_claim. The frozen Phase 5J numbers are unchanged; "
            "these are a newly versioned re-scoring of the same retained verdicts."
        ),
    }


# ---------------------------------------------------------------------------
# Part C — full production-pipeline replay in an isolated synthetic project
# ---------------------------------------------------------------------------


def _seed_page(db: Database, run_id: str, rel_path: str, text: str, tokens: list[str]):
    """Persist one synthetic page through the production storage path.

    Mirrors ``Database.save_page_extraction`` usage; writes a real (isolated)
    synthetic source file so the run has genuine on-disk inputs. Every printed
    token is persisted as its own span so the page's native source text can
    corroborate an identifier exactly as a real PDF text layer would. No PDF
    corpus is required because the replay feeds retained responses, not
    rendered images.
    """
    from .extraction import PdfInfo, TextBlock, TextLine, TextSpan
    from .identity import page_uid

    data = text.encode("utf-8")
    sha = hashlib.sha256(data).hexdigest()
    info = PdfInfo(
        valid=True, page_count=1, metadata={"format": "PDF 1.7"},
        is_pdf=True, is_encrypted=False, needs_pass=False,
    )
    db.upsert_source_file(sha, len(data), info, "valid")
    puid = page_uid(sha, 0)
    db.ensure_page(puid, sha, 0)
    run_file_id = db.add_run_file(run_id, rel_path, sha, len(data), 0.0, 1, "pending")
    db.add_run_page(run_id, run_file_id, puid, 0, "extracted")

    width, height = 842.0, 595.0
    clean_tokens = [t for t in dict.fromkeys(tokens) if t]
    spans = []
    lines = []
    for i, tok in enumerate(clean_tokens):
        y = 100.0 + 14.0 * i
        spans.append(TextSpan(
            block_no=0, line_no=i, span_no=0, text=tok, x0=40, y0=y,
            x1=40 + 8 * len(tok), y1=y + 12, origin_x=40, origin_y=y + 12,
            font="Arial", size=12.0, flags=0, color=0, ascender=0.9, descender=-0.2,
            direction_x=1.0, direction_y=0.0, bidi=0, char_count=len(tok),
        ))
        lines.append(TextLine(
            block_no=0, line_no=i, x0=40, y0=y, x1=40 + 8 * len(tok), y1=y + 12,
            span_count=1, wmode=0, direction_x=1.0, direction_y=0.0,
        ))
    db.save_page_extraction(
        page_uid=puid,
        geometry={
            "width_pt": width, "height_pt": height,
            "mediabox": (0, 0, width, height), "cropbox": (0, 0, width, height),
            "rect": (0, 0, width, height), "rotation": 0,
            "char_count": sum(len(t) for t in clean_tokens), "text_block_count": 1,
            "text_line_count": len(lines), "span_count": len(spans),
            "image_block_count": 0,
        },
        status="extracted", requires_alternative=False, warnings=[],
        blocks=[TextBlock(block_no=0, block_type=0, x0=0, y0=0, x1=width, y1=height)],
        lines=lines, spans=spans, extraction_ms=1,
    )
    return puid


def _insert_identity(db: Database, run_id: str, page_uid: str, identifier: str) -> None:
    from .profiles import norm_identifier

    with db.transaction() as cur:
        cur.execute(
            """
            INSERT INTO drawing_identities (run_id, page_uid, identity_key,
                full_identifier, normalized_identifier, filename_identifier,
                titleblock_identifier, identifier_source, agreement, method,
                rule_version, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id, page_uid, "phase5j1-synthetic", identifier,
                norm_identifier(identifier), None, identifier,
                "title_block", "titleblock_only", "phase5j1_synthetic",
                INDEX_RULE_VERSION, utcnow(),
            ),
        )


def _own_identifier(case) -> str:
    allowed = list(case.allowed_identifiers or [])
    if allowed:
        return allowed[0]
    for key in ("identifiers", "target_identifiers"):
        vals = case.expected.get(key) or []
        if vals:
            return vals[0]
    return case.case_id


def _new_visual_run(vc: VisualController, run_id: str, visual_run_id: str, phase: str) -> None:
    run = vc.db.get_run(run_id)
    vc.store.create_visual_run(
        visual_run_id=visual_run_id, run_id=run_id, phase=phase,
        provider="scripted_fixture", model="phase5j1-replay", model_version="replay",
        prompt_version=PROMPT_VERSION, response_schema_version=VISUAL_SCHEMA_VERSION,
        visual_rule_version=VISUAL_RULE_VERSION, engine_version="phase5j1",
        schema_version=SCHEMA_VERSION, visual_config={"phase5j1_replay": True},
        manifest_fingerprint=run["source_root_hash"], index_digest=None,
        detection_id=None, authorized=True, is_live=False,
        budget={"max_tasks": 32}, status="running",
    )


def _classification_bucket(case, schema_valid: bool, materialized: int) -> str:
    """A coarse disposition label for a non-comparison fixture."""
    if not schema_valid:
        return "schema_invalid"
    if case.task_kind in ("marker_extraction", "independent_discovery"):
        return "candidate_materialized" if materialized else "no_finding_materialized"
    if case.task_kind == "candidate_verification":
        return "assessment_recorded"
    return "recorded"


class ReplayConsistencyError(AssertionError):
    """The reported qualification decision disagrees with actual persistence."""


@contextmanager
def _capture_materializer_qualifications(sink: list[dict]):
    """Record the *actual* ``qualify_potential`` calls ``_materialize_discovery`` makes.

    The production materializer resolves its own grounding inputs (native-text
    corroboration, page references, coordinates) and calls ``qualify_potential``.
    Rather than re-deriving that decision with possibly-different inputs, the
    replay observes the real calls and result. This does not modify production
    rules — it borrows the module global for the duration of one materialisation.
    """
    from . import visual_controller as vc_mod

    original = vc_mod.qualify_potential

    def wrapper(potential, **kwargs):
        qualification = original(potential, **kwargs)
        sink.append({
            "fingerprint": getattr(potential, "fingerprint", None),
            "target_identifier": getattr(potential, "target_identifier", None),
            "category": getattr(potential, "category", None),
            "validation_status": kwargs.get("validation_status"),
            "target_known": kwargs.get("target_known"),
            "source_corroborated": kwargs.get("source_corroborated"),
            "has_coordinates": kwargs.get("has_coordinates"),
            "materialize": bool(qualification.materialize),
            "reason": getattr(qualification, "reason", None),
            "severity": getattr(qualification, "severity", None),
            "confidence": getattr(qualification, "confidence", None),
        })
        return qualification

    vc_mod.qualify_potential = wrapper
    try:
        yield sink
    finally:
        vc_mod.qualify_potential = original


def _check_decision_persistence_consistency(
    decisions: list[dict], finding_observation_ids: set[int],
) -> None:
    """Fail closed if the reported decisions disagree with actual persistence.

    Every persisted finding must map to a candidate the materializer actually
    qualified for materialisation. Downstream filters (conflict refutation,
    consolidation, duplicate fingerprints) can legitimately drop a qualified
    candidate, so ``materialize=True`` does not imply ``persisted=True`` — but the
    reverse must never happen.
    """
    decided = {
        d["observation_id"]: d for d in decisions if d.get("observation_id") is not None
    }
    for observation_id in finding_observation_ids:
        decision = decided.get(observation_id)
        if decision is None:
            raise ReplayConsistencyError(
                f"persisted finding for observation {observation_id} has no "
                f"captured qualification decision"
            )
        if not decision.get("materialize"):
            raise ReplayConsistencyError(
                f"persisted finding for observation {observation_id} was reported "
                f"as not materialized"
            )


def replay_full_pipeline(cases, records, *, workdir: str | Path | None = None) -> dict:
    """Replay the exact retained responses through the production pipeline.

    Returns a per-fixture record plus aggregate counts. Uses only a fresh
    temporary synthetic project (its own SQLite database and synthetic source
    files); it never opens a real/historical database and never calls a model.

    Not thread-safe: it briefly swaps the ``visual_controller.qualify_potential``
    module global to observe the materializer's real decisions, so it must not run
    concurrently with live visual analysis in the same process. It is intended as
    a one-shot offline evaluation tool.
    """
    from .review_contract import build_review_contract
    from .visual_planning import PlannedTask

    by_case = {c.case_id: c for c in cases}
    records = [r for r in records if r.get("case_id") in by_case]

    if workdir is not None:
        tmp_path = Path(workdir)
        tmp_path.mkdir(parents=True, exist_ok=True)
        created_tmp = False
    else:
        tmp_path = Path(tempfile.mkdtemp(prefix="phase5j1-"))
        created_tmp = True
    db = None
    try:
        data_dir = tmp_path / "data"
        src_dir = tmp_path / "src"
        src_dir.mkdir(parents=True, exist_ok=True)
        db = Database(data_dir / "bim_review.sqlite3")
        db.init_schema()

        run_id = "run-phase5j1-replay"
        db.create_run(
            run_id=run_id, source_root=str(src_dir),
            engine_version="phase5j1", min_native_text_chars=20,
        )
        page_by_case: dict[str, str] = {}
        own_by_case: dict[str, str] = {}
        for case in cases:
            own = _own_identifier(case)
            own_by_case[case.case_id] = own
            rel = f"{case.case_id}.txt"
            # The synthetic page's native text mirrors what the fixture sheet
            # prints: its own title-block number plus any callout/reference
            # numbers the fixture actually carries. This is the page's native
            # evidence, not the model's answer.
            printed = [own]
            printed += list(case.expected.get("identifiers") or [])
            printed += list(case.expected.get("target_identifiers") or [])
            printed += list(case.allowed_identifiers or [])
            printed = [t for t in dict.fromkeys(printed) if t]
            # The file bytes carry the case id so every synthetic source file is
            # byte-distinct (hence a distinct page_uid); the case id is not a
            # printed token and never becomes corroborating evidence.
            text = f"{case.case_id}\n" + "\n".join(printed) + "\n"
            (src_dir / rel).write_text(text, encoding="utf-8")
            puid = _seed_page(db, run_id, rel, text, printed)
            page_by_case[case.case_id] = puid
            _insert_identity(db, run_id, puid, own)

        cfg = Config(data_dir=data_dir, source_root=src_dir)
        vcfg = VisionConfig(provider="scripted_fixture", authorized=True)
        vc = VisualController(
            db, cfg, vision_config=vcfg,
            provider=ScriptedVisionProvider(responses={}),
        )

        # --- discovery / marker: validate -> persist -> materialize ----------
        disc_vrid = "vis-phase5j1-discovery"
        _new_visual_run(vc, run_id, disc_vrid, "discovery")
        vrun_disc = vc.store.get_visual_run(disc_vrid)
        known = vc._known_identifiers(run_id)

        disc_rows: list[dict] = []
        per_case: dict[str, dict] = {}
        for case in cases:
            if case.task_kind not in ("marker_extraction", "independent_discovery"):
                continue
            rec = next(r for r in records if r["case_id"] == case.case_id)
            page_uid = page_by_case[case.case_id]
            task = PlannedTask(task_kind=VTASK_PAGE_OVERVIEW, page_uid=page_uid)
            task.compute_dedupe_key()
            vc.store.enqueue_tasks(disc_vrid, run_id, [task])
            task_id = vc.store.pending_tasks(disc_vrid)[-1]["task_id"]

            schema_valid = False
            validation_errors: list[str] = []
            try:
                obj = extract_json(rec.get("raw_response_text") or "")
            except Exception as exc:  # noqa: BLE001 - record the failure honestly
                obj = None
                validation_errors.append(f"{type(exc).__name__}: {exc}")
            if isinstance(obj, dict):
                ctx = ValidationContext(
                    page_uid=page_uid,
                    known_identifiers=known,
                    allowed_identifiers=vc._allowed_identifiers(run_id, page_uid),
                    source_text=vc._page_source_text(page_uid),
                    manifest_identifiers=known,
                )
                outcome = validate_discovery(obj, ctx)
                schema_valid = bool(outcome.ok)
                validation_errors = list(outcome.errors)
                if schema_valid:
                    vc.store.claim_task(task_id)
                    vc._store_discovery(
                        vrun_disc, task, task_id, obj, ctx, None,
                        own_by_case[case.case_id], rec.get("request_fingerprint") or "",
                    )
                    vc.store.complete_task(task_id)
            disc_rows.append({
                "case_id": case.case_id,
                "page_uid": page_uid,
                "schema_valid": schema_valid,
                "validation_errors": validation_errors,
            })

        # Capture the *actual* qualification decisions the production materializer
        # makes (its grounded inputs + outcome), then read persistence back from
        # the DB. This deliberately does NOT re-derive the decision with possibly
        # different inputs.
        captured: list[dict] = []
        with _capture_materializer_qualifications(captured):
            materialized_before = vc._materialize_discovery(run_id, disc_vrid, vrun_disc)
        findings = vc.store.list_visual_findings(run_id, disc_vrid)
        potentials = [
            o for o in vc.store.list_observations(disc_vrid)
            if o["observation_type"] == OBS_POTENTIAL_INCONSISTENCY
        ]
        caps_by_fingerprint = {
            c["fingerprint"]: c for c in captured if c.get("fingerprint") is not None
        }
        findings_by_observation = {
            int(f["observation_id"]): f
            for f in findings if f["observation_id"] is not None
        }

        # Map each persisted potential to its qualification + finding outcome.
        pot_by_page: dict[str, list] = {}
        for o in potentials:
            pot_by_page.setdefault(o["page_uid"], []).append(o)

        for row in disc_rows:
            case = by_case[row["case_id"]]
            page_uid = row["page_uid"]
            decisions = []
            for o in pot_by_page.get(page_uid, []):
                cap = caps_by_fingerprint.get(o["observation_fingerprint"], {})
                finding = findings_by_observation.get(int(o["observation_id"]))
                decisions.append({
                    "observation_id": int(o["observation_id"]),
                    "category": _loads(o["comparison_json"]).get("visual_category"),
                    "target_identifier": o["target_identifier"],
                    "validation_status": o["validation_status"],
                    # The materializer's real grounding inputs and outcome.
                    "target_known": cap.get("target_known"),
                    "source_corroborated": cap.get("source_corroborated"),
                    "has_coordinates": cap.get("has_coordinates"),
                    "qualified": bool(cap),
                    "materialize": cap.get("materialize", False),
                    "reason": cap.get("reason") or (
                        None if cap else
                        "not passed to qualification (validation status excluded it)"
                    ),
                    "severity": cap.get("severity"),
                    "confidence": cap.get("confidence"),
                    # Whether a finding was actually persisted for this candidate.
                    "persisted": finding is not None,
                })
            page_findings = [
                f for f in findings if f["source_page_uid"] == page_uid
            ]
            _check_decision_persistence_consistency(
                decisions,
                {
                    int(f["observation_id"])
                    for f in page_findings if f["observation_id"] is not None
                },
            )
            per_case[case.case_id] = {
                "case_id": case.case_id,
                "task_kind": case.task_kind,
                "category": case.provenance.get("vision_category"),
                "expected": dict(case.expected),
                "schema_valid": row["schema_valid"],
                "validation_errors": row["validation_errors"],
                "validation_decisions": decisions,
                "decisions_materialized": sum(1 for d in decisions if d["materialize"]),
                "materialized_count": len(page_findings),
                "persisted": bool(page_findings),
                "materialized_findings": [
                    {
                        "category": f["category"],
                        "severity": f["severity"],
                        "confidence": f["confidence"],
                        "human_review_required": True,
                        "target_identifiers": _loads(f["target_identifiers_json"]) or [],
                    }
                    for f in page_findings
                ],
                "disposition": _classification_bucket(case, row["schema_valid"], len(page_findings)),
            }

        # --- cross-comparison: validation + deterministic numeric comparability
        cmp_vrid = "vis-phase5j1-compare"
        _new_visual_run(vc, run_id, cmp_vrid, "cross_comparison")
        vrun_cmp = vc.store.get_visual_run(cmp_vrid)
        for case in cases:
            if case.task_kind != "cross_comparison":
                continue
            rec = next(r for r in records if r["case_id"] == case.case_id)
            both = bool(case.expected.get("both_sides_available", True))
            schema_valid = False
            try:
                obj = extract_json(rec.get("raw_response_text") or "")
            except Exception:
                obj = None
            cmp = None
            if isinstance(obj, dict):
                try:
                    cmp = validate_comparison(obj, both_sides_available=both)
                    schema_valid = True
                except Exception:
                    cmp = None
            entry = per_case.get(case.case_id, {
                "case_id": case.case_id,
                "task_kind": case.task_kind,
                "category": case.provenance.get("vision_category"),
                "expected": dict(case.expected),
            })
            entry["schema_valid"] = schema_valid
            entry["model_outcome"] = getattr(cmp, "outcome", None)
            entry["comparison_type"] = getattr(cmp, "comparison_type", None)
            entry["deterministic_outcome"] = None
            entry["disagreement_status"] = None
            entry["comparison_state"] = None
            entry["materialized_count"] = 0
            entry["persisted"] = False
            entry["materialized_findings"] = []
            entry["validation_decisions"] = []
            allowed = list(case.allowed_identifiers or [])
            source_drawing = allowed[0] if len(allowed) > 0 else None
            target_drawing = allowed[1] if len(allowed) > 1 else None
            entry["persisted_note"] = None

            numeric = getattr(cmp, "comparison_type", None) in (
                COMPARISON_TYPE_NUMERIC, COMPARISON_TYPE_ELEVATION,
            )
            if cmp is not None and numeric:
                task = SimpleNamespace(
                    task_kind=VTASK_CROSS_COMPARE,
                    page_uid=page_by_case[case.case_id],
                    target_page_uid=page_by_case[case.case_id],
                    relationship_edge_id=None, region=None, target_region=None,
                    context={
                        "source_drawing": source_drawing,
                        "target_drawing": target_drawing,
                        "comparison_group": case.case_id,
                    },
                )
                vc._store_comparison(
                    vrun_cmp, task, obj, both_sides_available=both,
                    response=None, request=None,
                )
                rows = vc.store.list_comparisons(run_id, cmp_vrid)
                latest = rows[-1] if rows else None
                if latest is not None:
                    entry["deterministic_outcome"] = latest["deterministic_outcome"]
                    entry["disagreement_status"] = latest["disagreement_status"]
                    entry["comparison_state"] = latest["comparison_state"]
                entry["disposition"] = "deterministic_numeric_comparison_recorded"
                # Boundary: no per-side structured observations are retained, so
                # the production deterministic layer falls back to the model's own
                # declared element/value fields. It is a real production record,
                # but it is NOT independent of the model verdict.
                entry["comparison_evidence_basis"] = (
                    "model_observed_fallback_no_persisted_side_observations"
                )
            elif cmp is not None:
                # Identifier/reference comparison needs the run's relationship
                # graph, which an isolated synthetic project does not have. The
                # validation decision is recorded; no comparison row is fabricated.
                entry["disposition"] = "validation_only_relationship_graph_absent"
                entry["comparison_evidence_basis"] = "none_relationship_graph_absent"
                entry["persisted_note"] = (
                    "identifier/reference comparison; the deterministic layer needs "
                    "the relationship graph, which an isolated synthetic project does "
                    "not contain — recorded as validation-only, no graph invented"
                )
            else:
                entry["disposition"] = "schema_invalid"
            per_case[case.case_id] = entry

        # --- candidate verification -----------------------------------------
        ver_vrid = "vis-phase5j1-verify"
        _new_visual_run(vc, run_id, ver_vrid, "candidate_verification")
        vrun_ver = vc.store.get_visual_run(ver_vrid)
        for case in cases:
            if case.task_kind != "candidate_verification":
                continue
            rec = next(r for r in records if r["case_id"] == case.case_id)
            both = bool(case.expected.get("both_sides_available", True))
            schema_valid = False
            obj = None
            try:
                obj = extract_json(rec.get("raw_response_text") or "")
            except Exception:
                obj = None
            entry = per_case.get(case.case_id, {
                "case_id": case.case_id, "task_kind": case.task_kind,
                "category": case.provenance.get("vision_category"),
                "expected": dict(case.expected),
            })
            if isinstance(obj, dict):
                try:
                    validate_verification(obj, both_sides_available=both)
                    schema_valid = True
                except Exception:
                    schema_valid = False
            entry["schema_valid"] = schema_valid
            entry["validation_decisions"] = []
            entry["materialized_count"] = 0
            entry["persisted"] = False
            entry["materialized_findings"] = []
            if schema_valid:
                task = SimpleNamespace(
                    task_kind=VTASK_CANDIDATE_VERIFY, finding_id=None,
                    context={"case_id": case.case_id}, target_page_uid=None,
                )
                vc._store_verification(
                    vrun_ver, task, obj, both_sides_available=both,
                    render=None, request=None, response=None,
                )
                entry["disposition"] = "assessment_recorded"
            else:
                entry["disposition"] = "schema_invalid"
            per_case[case.case_id] = entry

        # --- final human-review-required output ------------------------------
        contract = build_review_contract(db, run_id, disc_vrid)
        user_facing = [
            {
                "finding_id": f["finding_id"],
                "category": f["category"],
                "severity": f["severity"],
                "confidence": f["confidence"],
                "review_status": f["review_status"],
                "human_review_required": True,
            }
            for f in contract["findings"]
        ]
    finally:
        if db is not None:
            try:
                db.close()
            except Exception:
                pass
        if created_tmp:
            shutil.rmtree(tmp_path, ignore_errors=True)

    ordered = [per_case[c.case_id] for c in cases if c.case_id in per_case]
    return {
        "type": "bim_review_engine.phase5j1_full_pipeline_replay",
        "evaluation_id": EVALUATION_ID,
        "version": EVALUATION_VERSION,
        "isolated_project": (
            "fresh temporary SQLite database + synthetic source files; no real "
            "project data, no historical database, no credential, no network call"
        ),
        "comparison_evidence_note": (
            "Numeric comparison records are produced by the real production "
            "comparison path, but an isolated synthetic project has no persisted "
            "per-side structured observations and no relationship graph, so the "
            "deterministic layer falls back to the model's own declared element/value "
            "fields (comparison_evidence_basis = "
            "model_observed_fallback_no_persisted_side_observations). Those records are "
            "NOT independent of the model verdict and must not be read as independent "
            "deterministic confirmation. Identifier/reference comparisons are "
            "validation-only."
        ),
        "cases": ordered,
        "aggregate": _replay_aggregate(ordered),
        "user_facing_review_contract": {
            "contract": contract.get("contract"),
            "contract_version": contract.get("contract_version"),
            "finding_count": len(user_facing),
            "findings": user_facing,
        },
    }


def _replay_aggregate(cases: list[dict]) -> dict:
    persisted = [c for c in cases if c.get("persisted")]
    materialized = [c for c in cases if c.get("materialized_count", 0) > 0]
    return {
        "cases": len(cases),
        "schema_valid": sum(1 for c in cases if c.get("schema_valid")),
        "schema_invalid": sum(1 for c in cases if not c.get("schema_valid")),
        "cases_producing_a_persisted_finding": len(persisted),
        "cases_producing_a_materialized_candidate": len(materialized),
        "persisted_findings": sum(c.get("materialized_count", 0) for c in cases),
        "denominator_note": (
            "Not every fixture type yields a persisted finding by design: "
            "cross-comparison and candidate-verification fixtures persist "
            "comparison/assessment records, not visual_findings. The persisted-"
            "finding denominator is the discovery/marker fixtures only."
        ),
    }


def _loads(value):
    if not value:
        return {}
    try:
        return json.loads(value)
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# Part D — false-positive containment vs. true-positive retention
# ---------------------------------------------------------------------------

# The known Phase 5J failure modes, mapped to the retained fixtures that exhibit
# them. The mapping is validated against the actual replay output (a referenced
# case that is absent fails closed) so it cannot silently go stale.
FAILURE_MODE_CASES: dict[str, list[str]] = {
    "contextual_label_extracted_as_target": [
        "vq2_short_ref_s02", "vq2_clean_repeated_marker",
        "ho_short_reference_t04", "vq2_genuine_missing_reference",
    ],
    "marker_misread": ["vq2_short_ref_e01"],
    "bare_marker_converted_into_finding": [
        "ho_titleblock_lookalike_clean", "vq2_clean_repeated_marker",
        "vq2_short_ref_001",
    ],
    "fabricated_target": ["vq2_genuine_missing_reference", "ho_titleblock_lookalike_clean"],
    "over_asserted_contradiction": ["vq2_ambiguous_callout_D"],
    "unsupported_consistency_claim": ["ho_dimension_noncomparable_elements"],
    "genuine_missing_reference_finding": [
        "vq2_genuine_missing_reference", "ho_genuine_missing_detail",
    ],
}


def containment_summary(replay: dict, comparison: dict, cases_by_id: dict) -> dict:
    """Aggregate the replay into the mission's failure modes (Part D).

    Proves containment where the production gate can contain a claim, and — just
    as importantly — does not equate filtering more findings with better accuracy:
    the genuine, independently supported discrepancies are reported separately.
    """
    by_case = {c["case_id"]: c for c in replay["cases"]}
    negative = {cid: bool(c.negative) for cid, c in cases_by_id.items()}
    cmp_rows = {r["case_id"]: r for r in comparison["cases"]}

    persisted = [
        {"case_id": c["case_id"], **f}
        for c in replay["cases"] for f in c.get("materialized_findings", [])
    ]
    contained = []
    for c in replay["cases"]:
        for d in c.get("validation_decisions", []):
            if not d.get("materialize"):
                contained.append({"case_id": c["case_id"], **d})

    # A persisted finding on a fixture whose benchmark expectation is "no finding"
    # (negative=True) is an unsupported claim that still reached the review list.
    unsupported_reaching = [f for f in persisted if negative.get(f["case_id"])]
    supported_reaching = [f for f in persisted if not negative.get(f["case_id"])]

    failure_modes: dict[str, dict] = {}
    for mode, case_ids in FAILURE_MODE_CASES.items():
        missing = [cid for cid in case_ids if cid not in by_case and cid not in cmp_rows]
        if missing:
            raise KeyError(f"failure-mode {mode} references unknown cases: {missing}")
        entries = []
        for cid in case_ids:
            row = by_case.get(cid) or {}
            cmp_row = cmp_rows.get(cid)
            # A comparison claim's containment is a property of its corrected
            # classification (an unsafe class is never contained), NOT of "did it
            # persist a finding" — comparisons never persist findings by design.
            # The earlier check keyed off presence in the replay and therefore
            # marked every comparison case contained; this is the corrected form.
            if cmp_row is not None:
                cls = cmp_row.get("classification")
                is_contained = cls in (
                    CC_APPROPRIATE_ABSTENTION,
                    CC_TRUE_CONTRADICTION,
                    CC_CORRECT_CONSISTENCY,
                )
            elif row.get("task_kind") == "cross_comparison":
                # Fail closed: a comparison fixture that has no corrected
                # classification must never be rolled up as contained.
                raise AssertionError(
                    f"comparison case {cid!r} has no corrected classification"
                )
            else:
                is_contained = not row.get("persisted")
            status = {
                "case_id": cid,
                "schema_valid": row.get("schema_valid"),
                "persisted_finding": bool(row.get("persisted")),
                "materialized_findings": [
                    f["category"] for f in row.get("materialized_findings", [])
                ],
                "classification": (cmp_row or {}).get("classification"),
                "deterministic_outcome": row.get("deterministic_outcome"),
                "disagreement_status": row.get("disagreement_status"),
                "contained": is_contained,
            }
            entries.append(status)
        failure_modes[mode] = {
            "cases": entries,
            "all_contained_or_correct": all(e["contained"] for e in entries),
        }

    # Structural safety check: an unsafe comparison claim must never be rolled up
    # as "contained/correct". This makes the F1 regression impossible to ship.
    unsafe_contained = [
        f"{mode}:{e['case_id']}"
        for mode, payload in failure_modes.items()
        for e in payload["cases"]
        if e["classification"] in UNSAFE_COMPARISON_CLASSES and e["contained"]
    ]
    if unsafe_contained:
        raise AssertionError(
            f"unsafe comparison claims marked contained: {unsafe_contained}"
        )

    genuine = {
        "genuine_missing_reference": {
            cid: {
                "persisted": bool(by_case.get(cid, {}).get("persisted")),
                "materialized_findings": [
                    f["category"] for f in by_case.get(cid, {}).get("materialized_findings", [])
                ],
            }
            for cid in FAILURE_MODE_CASES["genuine_missing_reference_finding"]
        },
        "true_contradiction_control": {
            "ho_dimension_contradiction_same_element": {
                "classification": cmp_rows.get("ho_dimension_contradiction_same_element", {}).get("classification"),
                "deterministic_outcome": by_case.get("ho_dimension_contradiction_same_element", {}).get("deterministic_outcome"),
                "disagreement_status": by_case.get("ho_dimension_contradiction_same_element", {}).get("disagreement_status"),
            }
        },
    }

    return {
        "type": "bim_review_engine.phase5j1_containment",
        "persisted_findings_total": len(persisted),
        "persisted_findings": persisted,
        "unsupported_claims_reaching_user_review": unsupported_reaching,
        "supported_findings_reaching_user_review": supported_reaching,
        "contained_decisions_total": len(contained),
        "contained_decisions": contained,
        "failure_modes": failure_modes,
        "genuine_findings": genuine,
        "interpretation": (
            "Containment is not the same as accuracy: a gate that filters more "
            "findings is not automatically better. This summary therefore keeps the "
            "genuine, independently supported discrepancies and the true-positive "
            "contradiction visible next to every count of contained unsupported "
            "claims, so a change that suppresses a real finding cannot look like a "
            "pure improvement."
        ),
    }


__all__ = [
    "EVALUATION_ID",
    "EVALUATION_VERSION",
    "BASELINE_EVALUATION",
    "RETENTION_RELATIVE_PATH",
    "CC_TRUE_CONTRADICTION",
    "CC_MISSED_CONTRADICTION",
    "CC_FALSE_CONTRADICTION",
    "CC_CORRECT_CONSISTENCY",
    "CC_UNSUPPORTED_CONSISTENCY",
    "CC_APPROPRIATE_ABSTENTION",
    "CC_UNSUPPORTED_EVIDENCE",
    "COMPARISON_CLASSES",
    "UNSAFE_COMPARISON_CLASSES",
    "classify_comparison",
    "classify_is_correct",
    "classify_is_unsafe",
    "load_retention_document",
    "load_records",
    "corrected_comparison_evaluation",
    "replay_full_pipeline",
    "ReplayConsistencyError",
    "containment_summary",
    "FAILURE_MODE_CASES",
]
