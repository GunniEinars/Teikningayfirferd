"""Phase 4E.4 Â§6 â€” data contract for the future Tauri Drawing Review workspace.

This module defines the **read-only** JSON contract the future desktop UI will
consume. It does not implement any UI. It assembles, for a run:

* the findings list (Phase 3 deterministic findings and Phase 4 visual findings
  kept distinct, never merged into one trust level);
* each finding's details and its source/target evidence locations (through the
  Phase 4E.4 evidence-locator contract, so exact vs approximate is preserved);
* the PDF location and viewer/zoom information needed to open a page;
* review status and comments (comments are read; writes stay with the existing
  ``review-finding`` / ``visual-review`` commands);
* coverage and uncertainty, so the workspace cannot present a partially analysed
  run as complete.

The desktop build must use **Tauri 2 with the Windows GNU target
``x86_64-pc-windows-gnu`` exclusively**, must not introduce MSVC tooling, and must
package the WebView2 loader (``WebView2Loader.dll``) for restricted corporate
Windows environments. Those facts are emitted as static ``viewer`` metadata so
the UI and the packaging pipeline share one source of truth.
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Mapping

from .discovery import sha256_file
from .bulk_review import (
    FINDING_ISSUE_GROUPING_VERSION,
    SOURCE_DOCUMENT_ROLE_VERSION,
    build_document_roles,
    build_issue_groups,
)
from .adaptive_analysis import (
    contract_projection as adaptive_contract_projection,
    latest_adaptive_plan,
    plan_limitations_for_contract,
)
from .drawing_evidence import (
    CONTRACT_VERSION as EVIDENCE_CONTRACT_VERSION,
    EVIDENCE_SEMANTICS,
    build_comparison_side,
    build_finding_evidence,
    build_visual_finding_evidence,
)
from .constants import (
    DET_COMPLETED,
    DIM_BASIS_NATIVE_TAGGED_CHAIN,
    DIM_BASIS_OCR_CORROBORATED_CHAIN,
    PAGE_ALTERNATIVE_REQUIRED,
    PAGE_EXTRACTED,
    PAGE_FAILED,
    VCAT_REVISION_CHANGE,
)
from .cross_view_comparison import CROSS_VIEW_SCOPE
from .finding_provenance import (
    PRODUCER_UNKNOWN,
    PRODUCER_V1_NATIVE,
    PRODUCER_V1_OCR_ASSISTED,
    PRODUCER_V2_DETERMINISTIC,
    PRODUCER_VISUAL_DISCOVERY,
    origin_for_producer,
    producer_key,
    provenance_summary,
)
from .findings_store import FindingsStore
from .index_store import IndexStore
from .native_dimension_comparison import (
    CROSS_REVISION_REFUSAL_EVIDENCE_AUTHORITY_UNPROVEN,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AUTHORITY_UNPROVEN,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED,
    CROSS_REVISION_SCOPE,
    NATIVE_DIMENSION_COMPARISON_PHASE,
    NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED,
    NATIVE_DIMENSION_COMPARISON_VERSION,
    VIEW_REFERENCE_SCOPE,
    cross_revision_engineering_gap,
    cross_view_engineering_gap,
    duplicate_submission_engineering_gap,
    grid_correspondence_engineering_gap,
    latest_native_dimension_comparison,
    project_property_engineering_gap,
)
from .orchestration import ADVISORY_QUESTION_ORIGINS
from .review_carry import plan_previous_decisions
from .messages import CATALOG_VERSION as MESSAGE_CATALOG_VERSION
from .messages import EnglishResolver, MessageError, known, normalize_locale
from .messages import cat_contract as CTM
from .storage import Database
from .v2_comparison import V2_COMPARISON_KIND
from .visual_store import page_file_index

CONTRACT_TYPE = "bim_review_engine.drawing_review"
#: 1.27.0 records the WP2B member-profile type-level subject and the distinct
#: ``member_transverse_extent`` property alongside the existing printed-mark
#: ``marked_element_extent``. The contract shape is unchanged.
#: 1.29.0 (WP4B) exposes the benefit-aware local-VLM task classification
#: (deterministic-verification tasks vs advisory-only tasks) and reports the
#: additional type-level subjects recovered by the footprint-relative
#: element-mark binding. The contract shape is additive.
#: 1.31.0 (CORE-Q5) exposes the printed view-reference scope constraint: a
#: callout can be an admitted drawing/view relationship while the subject
#: comparison is refused (ambiguous, unresolved or outside the referenced
#: view). The projection is additive; no existing field changes meaning.
#: 1.32.0 (CORE-Q7) separates observation location from validated view
#: relationship evidence in the comparison projection. ``source_view_key`` and
#: ``target_view_key`` now carry only an independently established view
#: relationship; the per-reading location is exposed as
#: ``source_observation_view_key`` / ``target_observation_view_key``. Legacy
#: rows that stored the observation view under the relationship names are
#: normalized on read, never rewritten.
#: 1.37.0 (GENERALIZATION-4H) exposes truthful coverage denominators for the
#: persisted dimension evidence (supported/ambiguous/observed/refused/partial,
#: stage-D geometric spans, stage-E semantic subjects) and a page-independent
#: ``distinct_current_claims`` count with comparison authority/scope classes.
#: The contract shape is additive; no existing count changes meaning.
#: 1.38.0 (Adaptive Engine-1) adds the persisted, versioned adaptive analysis
#: plan/outcome: the per-page evidence strategy, the supported-check selection,
#: the checks that are unsupported/deferred and why, and the bounded R-I1
#: duplicate-dimension outcome. The projection is additive and read-only.
#: 1.39.0 (ADAPTIVE ENGINE-2A) exposes additive `measurement_subject_coverage`
#: (qualified native grid-axis span subjects and the explicit comparison-authority
#: gap). No existing count changes meaning.
#: 1.40.0 (CONSTRUCTION REVIEW-1) exposes the cross-page grid-axis-span pass.
#: 1.41.0 (CONSTRUCTION REVIEW-2) additively distinguishes value-agreement and
#: value-independent structural grid correspondences, the pairs compared inside
#: them and the pairs whose printed values differ. Existing counts keep their
#: meaning; a different value is an advisory inquiry, not an analysis gap.
#: 1.42.0 (CONSTRUCTION REVIEW-3) exposes project-scoped explicit-property
#: consistency and its documentary identity inquiries.
#: 1.43.0 (CONSTRUCTION REVIEW-5) exposes read-only advisory OCR drawing-body
#: documentary candidates. It creates no reference, relationship, finding or
#: comparison, and an unmatched OCR code is never a confirmed missing drawing.
#: 1.45.0 (CONSTRUCTION REVIEW-7) exposes the completed consecutive dimension-
#: chain arithmetic check. It is additive; a disagreement remains an advisory
#: inquiry and the printed-value equality is never used to qualify the chain.
#: 1.48.0 (CONSTRUCTION REVIEW-10) exposes `opening_schedule_coverage` inside
#: `analysis_coverage`: the printed H/G door/window type marks referenced on a
#: plan/elevation and whether the project's door/window schedule defines them.
#: The check is type-level and value-independent; an undefined mark is an
#: advisory documentary inquiry, not a confirmed defect, a comparison of measured
#: values or a physical opening instance.
#: 1.49.0 (CONSTRUCTION REVIEW-11) exposes `opening_property_coverage`: the same
#: door/window type mark compared across independent views within one compatible
#: measurement basis. Fabrication and hole readings are refused as incompatible
#: bases; no undocumented transformation is applied and the observed numeric
#: difference is never presented as a discrepancy.
#: 1.53.0 (CONSTRUCTION REVIEW-20) exposes `page_relationship` on a comparison:
#: the printed drawing reference or shared-section/edge evidence that joins the
#: two compared pages. It is deliberately separate from the CORE-Q7
#: `relationship` block, establishes no view-to-view correspondence and never
#: claims a physical-instance identity or a value-derived correspondence.
#: 1.55.0 (CONSTRUCTION REVIEW-24) exposes `revision_basis` and
#: `cross_drawing_revision` on a comparison admitted across two distinct,
#: explicitly cross-referenced drawings whose revision histories are independent.
#: It is a type-level comparison, not a revision claim, not a physical-instance
#: identity and not a value-derived correspondence.
#: 1.56.0 (CONSTRUCTION REVIEW-25) narrows that admission to a subject-local
#: printed-callout/view binding. A page-level note/mention remains available as
#: `page_relationship` provenance but is refused as subject identity with the
#: explicit `cross_drawing_subject_local_reference_unproven` admission reason.
#: The cross-drawing evidence also records `relationship_authority`,
#: `revision_claim=false` and the independent-revision-history semantics.
#: 1.64.0 (EV-9A) carries the EV-9A rule-layer precision corrections: R-D1/R-E2
#: rule versions (fewer false reference targets), the R-I1 nested overall/member
#: exclusion, and the R-D2 "could not check" state with its coverage limitation.
#: 1.65.0 (EV-9A-F) refines those rules: the R-D1/R-E2 reference guards are
#: word-bounded and cue-scoped, the R-I1 nested exclusion has a floor, and R-D2
#: is `not_applicable` on a run without raster pages.
#: 1.66.0 (EV-11A) exposes the identity-coverage block's drawing-page counts and
#: its `identity_low` state/limitation for the cross-sheet rules.
#: 1.67.0 (EV-9F) carries the identity-coverage `guard_rejected_pages` count and
#: its limitation (coverage 1.30.0); no field is removed or renamed.
#: 1.69.0 (EV-15B) adds `title_en`/`summary_en`/`detail_en`/`uncertainty_en` next to each
#: finding's `*_is` text (None when the finding was analysed before English messages existed
#: or no message is stored) and the top-level `english_text` coverage block. `*_is` fields are
#: unchanged and remain the authority. EV-15B-1c adds the comparison-level
#: `type_level_scope_note_en` sibling; it is additive and no stored field changed.
#: 1.69.1 (EV-15B-8J) takes comparison-side and input-accountability drawing
#: identifiers from the identity guard's effective view: a rejected sheet number
#: is shown exactly like a page with no number.
#: 1.69.2 (EV-15B-8B) carries the coverage limitation sentences in the requested
#: locale (Icelandic is now Icelandic, English bytes unchanged). Additive text
#: only; no field, count or stored value changed.
CONTRACT_VERSION = "1.69.2"
V2_COMPARISON_PHASE = "v2_engineering_comparison"


def _local_vlm_projection(db: Any, run_id: str) -> dict[str, Any]:
    """Read-only projection of the bounded advisory local-VLM pass.

    The pass creates no comparison or finding, so this block can never change the
    engineering counts. It exists so the workspace can state truthfully whether a
    planned local visual pass ran, was cached, was partial/paused, or was not
    requested. It is absent for every historical database.
    """
    try:
        from .vlm_assist import latest_report

        payload = latest_report(Path(db.db_path).parent, run_id)
    except Exception:  # noqa: BLE001 - a status projection may never break the contract
        payload = None
    if not payload:
        return {
            "available": False,
            "status": "not_run",
            "engineering_authority": "none",
            "note_is": CTM.LOCAL_VLM_NOT_RUN().render("is"),
            "note_en": CTM.LOCAL_VLM_NOT_RUN().render("en"),
        }
    coverage = dict(payload.get("coverage") or {})
    return {
        "available": True,
        "status": str(payload.get("status") or "unknown"),
        "status_is": payload.get("status_is"),
        "report_key": payload.get("report_key"),
        "generated_at": payload.get("generated_at"),
        "model": payload.get("model"),
        "coverage": coverage,
        "limitations": list(payload.get("limitations") or []),
        "engineering_authority": "none",
        "advisory_only": True,
        # Explicit guard against a UI that mistakes model proposals for results.
        "engineering_admitted": int(coverage.get("engineering_admitted") or 0),
        "comparisons_created": int(coverage.get("comparisons_created") or 0),
        "findings_created": int(coverage.get("findings_created") or 0),
    }

# Viewer / packaging contract. Static facts, not runtime data.
VIEWER_CONTRACT = {
    "host": "tauri",
    "tauri_major": 2,
    "windows_target": "x86_64-pc-windows-gnu",
    "target_exclusive": True,
    "msvc_tooling_allowed": False,
    "requires_webview2_loader": True,
    "webview2_loader_filename": "WebView2Loader.dll",
    "packaging_note": (
        "Build with Tauri 2 for the Windows GNU target x86_64-pc-windows-gnu only. "
        "Do NOT introduce MSVC tooling. WebView2Loader.dll must be shipped alongside "
        "the executable for restricted corporate Windows environments where the "
        "WebView2 runtime/loader cannot be assumed to be preinstalled."
    ),
    "zoom": {
        "model": "pdf_page_to_viewport",
        "fit": "page",
        "min": 0.1,
        "max": 8.0,
        "default": "fit_page",
        "note": "The viewer computes zoom from the page rect; no zoom is baked in.",
    },
    "pdf_renderer": {
        "source": "project_local_pdf",
        "coordinate_origin": "top-left",
        "coordinate_unit": "pt",
        "frame_note": "Apply CropBox and page rotation from each evidence location's frame.",
    },
}


def _review_schema_state(db: Database) -> tuple[int, bool]:
    """Read the schema version and audit availability without mutating anything.

    A legacy database is read as-is (this contract read is read-only and never
    migrates). ``audit_events_available`` is ``False`` when the v8
    ``review_events`` table is absent, so the workspace can report that honestly
    instead of presenting an absent audit log as an empty one. No historical
    event is ever invented.
    """
    try:
        raw = db.get_meta("schema_version")
        version = int(raw) if raw is not None else 0
    except (sqlite3.OperationalError, TypeError, ValueError):
        version = 0
    try:
        has_events = (
            db.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'review_events'"
            ).fetchone()
            is not None
        )
    except sqlite3.OperationalError:
        has_events = False
    return version, has_events


def _latest_detection_id(db: Database, run_id: str) -> str | None:
    row = db.conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? "
        "ORDER BY COALESCE(completed_at, started_at, '') DESC, rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    return row["detection_id"] if row is not None else None


def _finding_provenance(evidence: Mapping[str, Any]) -> dict[str, Any]:
    """Project the evidence producer's *finding-level* provenance.

    The top-level review contract already reports the active evidence-contract
    version and semantics, but those are document metadata. A finding must carry
    the provenance that was actually produced for that finding, so a future
    producer change (or a legacy/partial producer) cannot be silently presented
    under the current document-level values.

    Only a non-empty string origin/version and a mapping semantics object are
    preserved. Missing, null or malformed optional values are reported as
    ``None``: nothing is invented, and no top-level contract value is substituted.
    """
    origin = evidence.get("origin")
    version = evidence.get("evidence_contract_version")
    semantics = evidence.get("evidence_semantics")
    return {
        "origin": origin if isinstance(origin, str) and origin.strip() else None,
        "evidence_contract_version": (
            version if isinstance(version, str) and version.strip() else None
        ),
        "evidence_semantics": (
            dict(semantics) if isinstance(semantics, Mapping) else None
        ),
    }


def _chain_member_projection(f: Mapping[str, Any]) -> dict[str, Any] | None:
    """Presentation projection of a persisted R-J7 finding (EV-3D).

    The numbers and boxes come from the rule's persisted ``comparison_json``.
    They are exposed for display only; no value is recomputed here and no
    value-correctness claim is added. Only R-J7 findings receive this block.
    """

    if str(f["rule_id"] or "") != "R-J7":
        return None
    try:
        comparison = json.loads(f["comparison_json"] or "{}")
    except (TypeError, ValueError):
        return None
    if not isinstance(comparison, Mapping):
        return None
    member = comparison.get("member")
    overall = comparison.get("overall")
    if not isinstance(member, Mapping) or not isinstance(overall, Mapping):
        return None

    def _number(value: Any) -> float | None:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        # EV-14B F2: a non-finite persisted value must never reach the JSON
        # bridge (NaN/Infinity are not strict JSON and the desktop parser
        # rejects them). The field is reported as unknown instead.
        return number if math.isfinite(number) else None

    def _box(value: Any) -> list[float] | None:
        if not isinstance(value, (list, tuple)) or len(value) < 4:
            return None
        try:
            numbers = [float(item) for item in value[:4]]
        except (TypeError, ValueError):
            return None
        if not all(math.isfinite(number) for number in numbers):
            return None
        return [round(number, 3) for number in numbers]

    boxes = member.get("extension_line_boxes")
    extension_boxes = (
        [
            box
            for box in (_box(item) for item in boxes)
            if box is not None
        ]
        if isinstance(boxes, (list, tuple))
        else []
    )

    def _finite_meta(value: Any) -> Any:
        # Labels/metadata copied as-is, except a non-finite float (which the
        # strict JSON bridge cannot carry).
        if isinstance(value, float) and not math.isfinite(value):
            return None
        return value

    return {
        "rule_id": "R-J7",
        "authority": comparison.get("authority"),
        "page_uid": comparison.get("page_uid"),
        "view_key": comparison.get("view_key"),
        "orientation": comparison.get("orientation"),
        "declared_scale_denominator": _finite_meta(
            comparison.get("declared_scale_denominator")
        ),
        "segment_count": _finite_meta(comparison.get("segment_count")),
        "member": {
            "annotation_key": member.get("annotation_key"),
            "printed_text": member.get("printed_text"),
            "printed_mm": _number(member.get("printed_mm")),
            "geometric_mm": _number(member.get("geometric_mm")),
            "anchor_source": member.get("anchor_source"),
            "text_bbox": _box(member.get("text_bbox")),
            "extension_line_boxes": extension_boxes,
            "plausible_geometry_count": member.get("plausible_geometry_count"),
            "geometry_stable": member.get("geometry_stable"),
        },
        "overall": {
            "annotation_key": overall.get("annotation_key"),
            "printed_text": overall.get("printed_text"),
            "printed_mm": _number(overall.get("printed_mm")),
            "geometric_sum_mm": _number(comparison.get("geometric_sum_mm")),
            "text_bbox": _box(overall.get("text_bbox")),
        },
        "printed_value_used_for_chain_identity": comparison.get(
            "printed_value_used_for_chain_identity"
        ),
        "geometry_established_independently_of_values": comparison.get(
            "geometry_established_independently_of_values"
        ),
        "confirmed_defect": comparison.get("confirmed_defect"),
        "states_which_value_is_correct": comparison.get(
            "states_which_value_is_correct"
        ),
        "physical_instance_identity": comparison.get(
            "physical_instance_identity"
        ),
    }


_ENGLISH_TEXT_FIELDS = ("title", "summary", "detail", "uncertainty")


def _computed_english(
    text: Any, resolver: "EnglishResolver | None" = None
) -> str | None:
    """English for a computed Icelandic string (EV-15B-2).

    A string produced by a converted producer in this process resolves through the
    process message registry (``known``); a stored finding text resolves through the
    message index. A plain identifier or an unconverted producer yields ``None``,
    never a fabricated translation.
    """
    value = str(text or "")
    if not value:
        return None
    message = known(value)
    if not message.untranslated_texts():
        try:
            english = message.render("en")
        except MessageError:
            english = None
        if english and english != value:
            return english
    if resolver is not None:
        return resolver.english(value)
    return None


def _attach_english_text(
    db: Database, findings: list[dict], resolver: "EnglishResolver | None" = None
) -> dict:
    """Add English renderings next to the stored Icelandic finding texts (EV-15B).

    The English text is resolved from the message stored for the exact Icelandic text;
    a finding without a stored message keeps `*_en` as None and is counted in the
    coverage block so the interface can say so truthfully.
    """

    resolver = resolver or EnglishResolver(db.conn)
    resolver.prefetch(
        finding.get(f"{name}_is")
        for finding in findings
        for name in _ENGLISH_TEXT_FIELDS
    )
    complete = partial = 0
    for finding in findings:
        present = translated = 0
        for name in _ENGLISH_TEXT_FIELDS:
            english = resolver.english(finding.get(f"{name}_is"))
            finding[f"{name}_en"] = english
            if finding.get(f"{name}_is"):
                present += 1
                translated += 1 if english else 0
        if present and translated == present:
            complete += 1
        elif translated:
            partial += 1
    total = len(findings)
    return {
        "catalog_version": MESSAGE_CATALOG_VERSION,
        "findings": total,
        "english_complete": complete,
        "english_partial": partial,
        "icelandic_only": total - complete - partial,
    }


def _phase3_findings(
    db: Database, run_id: str, index, latest_detection_id: str | None = None
) -> list[dict]:
    out: list[dict] = []
    for f in FindingsStore(db).list_findings(run_id):
        fid = int(f["finding_id"])
        ev = build_finding_evidence(db, run_id, fid, index=index)
        provenance = _finding_provenance(ev)
        last_seen = f["last_seen_detection_id"]
        # A finding not re-detected by the latest pass is superseded/stale: its
        # machine identity still exists, but its evidence was not confirmed by
        # the newest analysis. A human review on it is shown as stale, never
        # silently discarded and never carried onto different evidence.
        stale = bool(latest_detection_id and last_seen != latest_detection_id)
        out.append({
            "finding_id": fid,
            "kind": "phase3_finding",
            "rule_id": f["rule_id"],
            "category": f["category"],
            "severity": f["severity"],
            "confidence": f["confidence"],
            "machine_status": f["machine_status"],
            "review_status": f["review_status"],
            "review_note": f["review_note"],
            "reviewed_by": f["reviewed_by"],
            "reviewed_at": f["reviewed_at"],
            "review_revision": int(f["review_revision"] or 0)
            if "review_revision" in f.keys() else 0,
            "last_seen_detection_id": last_seen,
            "machine_stale": stale,
            "title_is": f["title_is"],
            "summary_is": f["summary_is"],
            "detail_is": f["detail_is"],
            "uncertainty_is": f["uncertainty_is"],
            "fingerprint": f["finding_fingerprint"],
            "chain_member": _chain_member_projection(f),
            "evidence": {
                **provenance,
                "source": ev["source"],
                "target": ev["target"],
                "source_locations": ev["source_locations"],
                "target_locations": ev["target_locations"],
                "target_references": ev.get("target_references", []),
                "linked_drawings": ev["linked_drawings"],
            },
        })
    return out


def _all_visual_run_ids(
    db: Database, run_id: str, visual_run_id: str | None
) -> list[str]:
    """Every visual run, including deterministic comparison-only containers.

    It is used for the comparison projection only. Provider visual coverage,
    observations and staleness are selected from non-comparison phases; the V1
    native comparison container is the one exception for *findings*, because it
    carries deterministic advisory candidates that must remain reviewable.
    """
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


def _visual_run_ids(db: Database, run_id: str, visual_run_id: str | None) -> list[str]:
    """Runs whose findings belong in the review contract.

    The V2 deterministic comparison container is excluded because its findings
    live in the V2 materialization run. The V1 native comparison container is
    included: it is the only container for its deterministic advisory findings,
    and its candidates are labelled with an explicit ``origin`` below.
    """
    if visual_run_id:
        return [visual_run_id]
    return [
        r["visual_run_id"]
        for r in db.conn.execute(
            "SELECT visual_run_id FROM visual_runs WHERE run_id = ? "
            "AND COALESCE(phase, '') NOT IN (?, ?) "
            "ORDER BY started_at, visual_run_id",
            (run_id, V2_COMPARISON_PHASE, NATIVE_DIMENSION_COMPARISON_PHASE),
        ).fetchall()
    ]


def _native_comparison_run_ids(
    db: Database, run_id: str, visual_run_id: str | None
) -> list[str]:
    """Deterministic V1 comparison containers (never provider visual passes)."""
    if visual_run_id:
        return []
    return [
        r["visual_run_id"]
        for r in db.conn.execute(
            "SELECT visual_run_id FROM visual_runs WHERE run_id = ? AND phase = ? "
            "ORDER BY started_at, visual_run_id",
            (run_id, NATIVE_DIMENSION_COMPARISON_PHASE),
        ).fetchall()
    ]


def _visual_run_phases(
    db: Database, run_id: str, vrids: list[str]
) -> dict[str, str]:
    if not vrids:
        return {}
    placeholders = ",".join("?" for _ in vrids)
    rows = db.conn.execute(
        f"SELECT visual_run_id, phase FROM visual_runs WHERE run_id = ? "
        f"AND visual_run_id IN ({placeholders})",
        (run_id, *vrids),
    ).fetchall()
    return {str(r["visual_run_id"]): str(r["phase"] or "") for r in rows}


def _parse_contract_timestamp(value: Any) -> datetime | None:
    """Parse a persisted UTC timestamp, failing closed on ambiguous input."""

    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _payload_page_uids(
    payload: Mapping[str, Any] | None,
    *,
    source_page_uid: Any = None,
    target_page_uids: Any = None,
) -> tuple[str, ...]:
    """Every page a persisted comparison/finding depends on."""

    pages: set[str] = set()
    if source_page_uid:
        pages.add(str(source_page_uid))
    if isinstance(target_page_uids, (list, tuple)):
        for page in target_page_uids:
            if page:
                pages.add(str(page))
    if isinstance(payload, Mapping):
        for key in ("source_page_uid", "target_page_uid"):
            value = payload.get(key)
            if value:
                pages.add(str(value))
        for side in ("source", "target"):
            anchor = payload.get(side)
            if isinstance(anchor, Mapping):
                value = anchor.get("page_uid")
                if value:
                    pages.add(str(value))
    return tuple(sorted(pages))


def _payload_chain_dependent(payload: Mapping[str, Any] | None) -> bool:
    """Whether a V2 comparison rests on a tagged-chain reading.

    A payload with no anchor-basis metadata is conservatively treated as
    chain-dependent, so an unproven dependency can never be presented as
    current.
    """

    if not isinstance(payload, Mapping):
        return True
    bases: list[str] = []
    for side in ("source", "target"):
        anchor = payload.get(side)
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


def _normalized_dependency_text(value: Any) -> str:
    return "".join(str(value or "").casefold().split())


#: Canonical outcome categories shared by findings and comparison records.
#: The persisted spellings differ between V1-era and V2-era rows; both map to
#: the same engineering outcome, and an unknown outcome fails closed.
_CLAIM_OUTCOME_CATEGORIES = {
    "equal_comparable": "equal",
    "comparable_equal": "equal",
    "different_comparable": "different",
    "comparable_different": "different",
    "not_comparable": "not_comparable",
    "insufficient_evidence": "insufficient",
    "source_conflict": "source_conflict",
    "evaluation_error": "error",
}


def _normalized_claim_number(value: Any) -> float | None:
    """A finite measurement at the comparison engine's canonical precision."""

    if isinstance(value, bool) or value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(numeric):
        return None
    return round(numeric, 3)


def _normalized_claim_outcome(value: Any) -> str | None:
    text = _normalized_dependency_text(value)
    return _CLAIM_OUTCOME_CATEGORIES.get(text)


def _claim_side(
    page_uid: Any,
    *,
    normalized: Any,
    raw: Any,
    unit: Any,
    datum: Any,
) -> tuple | None:
    """One side of a canonical claim: page, actual value, unit and datum.

    ``raw`` is accepted for signature parity but deliberately not used when a
    normalised number is present, so ``500`` and ``7.2 m`` (both 7200 mm) are not
    treated as different claims. A side whose value cannot be established is
    ``None`` and makes the whole claim unmatchable (fail closed).
    """

    del raw  # documented above: the normalised number is the canonical value
    page = str(page_uid or "").strip()
    number = _normalized_claim_number(normalized)
    if not page or number is None:
        return None
    return (
        page,
        number,
        _normalized_dependency_text(unit),
        _normalized_dependency_text(datum),
    )


def _claim_signature(
    *,
    sides: list[tuple | None],
    element_identifier: Any,
    property_name: Any,
    direction: Any,
    outcome: Any,
) -> tuple | None:
    """A value-specific identity for one actual engineering claim.

    A newer comparison of the same element/property is **not** proof that an
    older numeric conclusion still holds. The signature therefore includes the
    real normalised readings, their canonical units, the datum, and the outcome,
    with orientation made deterministic by sorting the two sides by page uid.
    If any required component is missing the signature is ``None`` and the
    historical finding stays non-current rather than matching unrelated evidence.
    """

    element = _normalized_dependency_text(element_identifier)
    prop = _normalized_dependency_text(property_name)
    axis = _normalized_dependency_text(direction)
    outcome_key = _normalized_claim_outcome(outcome)
    if not element or not prop or not axis or outcome_key is None:
        return None
    if len(sides) != 2 or any(side is None for side in sides):
        return None
    if sides[0][0] == sides[1][0]:
        return None
    ordered = tuple(sorted(sides, key=lambda side: side[0]))
    return (
        tuple(sorted({side[0] for side in ordered})),
        element,
        prop,
        axis,
        outcome_key,
        ordered,
    )


_CHAIN_BASES = frozenset(
    {DIM_BASIS_NATIVE_TAGGED_CHAIN, DIM_BASIS_OCR_CORROBORATED_CHAIN}
)


def _rounded_sequence(value: Any, digits: int) -> tuple[float, ...] | None:
    if not isinstance(value, (list, tuple)) or not value:
        return None
    try:
        return tuple(round(float(item), digits) for item in value)
    except (TypeError, ValueError):
        return None


def _anchor_chain_identity(anchor: Mapping[str, Any]) -> str | None:
    """Durable ``chain_key`` recorded for the exact chain a side consumed.

    Current V2 anchors persist the extractor's canonical key inside
    ``evidence_geometry``. That is the strongest possible read-side identity. A
    missing key is not guessed by recomputing from rounded display geometry: a
    historical row instead uses the strict attribute/geometry match below, or
    fails closed.
    """

    geometry = anchor.get("evidence_geometry")
    if not isinstance(geometry, Mapping):
        return None
    key = str(geometry.get("chain_key") or "").strip()
    return key or None


def _anchor_geometry_identity(
    anchor: Mapping[str, Any],
    payload: Mapping[str, Any],
) -> dict[str, Any] | None:
    """The attribute/geometry identity of a chain recorded before ``chain_key``.

    The extractor's hash includes full-precision boundaries while the persisted
    chain payload rounds them, so the hash cannot always be recomputed from the
    stored geometry. Matching every recorded attribute plus the persisted
    footprint/boundary values is an exact evidence identity for those historical
    rows; an ambiguous match is refused.
    """

    geometry = anchor.get("evidence_geometry")
    if not isinstance(geometry, Mapping):
        return None
    chain = geometry.get("chain")
    if not isinstance(chain, Mapping):
        return None
    page = str(anchor.get("page_uid") or "").strip()
    mark = str(geometry.get("element_mark") or "").strip()
    property_name = str(
        anchor.get("property_name") or payload.get("property_name") or ""
    ).strip()
    direction = str(
        anchor.get("direction") or payload.get("direction") or ""
    ).strip()
    value = _normalized_claim_number(anchor.get("value"))
    if value is None:
        value = _normalized_claim_number(chain.get("value"))
    footprint = _rounded_sequence(geometry.get("footprint"), 2)
    boundaries = _rounded_sequence(chain.get("boundaries"), 3)
    if (
        not page
        or not mark
        or not property_name
        or not direction
        or value is None
        or footprint is None
        or boundaries is None
    ):
        return None
    return {
        "page_uid": page,
        "element_mark": mark,
        "property_name": property_name,
        "direction": direction,
        "value": value,
        "unit": str(anchor.get("unit") or ""),
        "footprint": footprint,
        "boundaries": boundaries,
        "scale": str(geometry.get("scale") or ""),
    }


def _consumed_chain_record(
    entry: Mapping[str, Any],
    anchor: Mapping[str, Any],
    payload: Mapping[str, Any],
) -> Mapping[str, Any] | None:
    """Resolve the exact current chain row a comparison side consumed."""

    chains = entry.get("chains")
    if not isinstance(chains, Mapping) or not chains:
        return None
    key = _anchor_chain_identity(anchor)
    if key:
        record = chains.get(key)
        return record if isinstance(record, Mapping) else None
    expected = _anchor_geometry_identity(anchor, payload)
    if expected is None:
        return None
    matches: list[Mapping[str, Any]] = []
    for record in chains.values():
        if not isinstance(record, Mapping):
            continue
        if (
            _normalized_dependency_text(record.get("element_mark"))
            != _normalized_dependency_text(expected["element_mark"])
            or _normalized_dependency_text(record.get("property_name"))
            != _normalized_dependency_text(expected["property_name"])
            or _normalized_dependency_text(record.get("direction"))
            != _normalized_dependency_text(expected["direction"])
            or _normalized_dependency_text(record.get("unit"))
            != _normalized_dependency_text(expected["unit"])
            or _normalized_claim_number(record.get("value"))
            != expected["value"]
            or _rounded_sequence(record.get("footprint"), 2)
            != expected["footprint"]
            or _rounded_sequence(record.get("boundaries"), 3)
            != expected["boundaries"]
        ):
            continue
        matches.append(record)
    return matches[0] if len(matches) == 1 else None


def _v2_chain_evidence_current(
    payload: Mapping[str, Any] | None,
    evidence_state: Mapping[str, Mapping[str, Any]],
    *,
    produced_at: Any = None,
    require_generation: bool = True,
    compare_generation: bool = False,
    check_identity: bool = True,
) -> tuple[bool, str]:
    """Whether the *exact* chain each chain-dependent side consumed is current.

    A page-level ``has_chains``/``chain_comparison_current`` flag only proves
    that *some* chain survives. It cannot prove that the chain a comparison
    actually consumed still exists, is compatible and is still
    comparison-eligible. Every consumed chain is therefore identified by its
    canonical key (page, element, property, direction, value and geometry) and
    checked against the current per-chain projection. A surviving depth chain
    never validates a missing width chain, and a matching value belonging to a
    different element or property never validates the old claim.
    """

    if not isinstance(payload, Mapping):
        return False, "source_dependency_unknown"
    for side in ("source", "target"):
        anchor = payload.get(side)
        if not isinstance(anchor, Mapping):
            return False, "source_dependency_unknown"
        basis = str(anchor.get("basis") or "").strip()
        # A side with an explicit non-chain basis did not consume a dimension
        # chain. A side with no basis is a legacy V2 payload: treat it as
        # chain-dependent (the conservative default) and require proof.
        if basis and basis not in _CHAIN_BASES:
            continue
        page = str(anchor.get("page_uid") or "").strip()
        if not page:
            return False, "source_dependency_page_missing"
        entry = evidence_state.get(page)
        if entry is None:
            return False, f"source_dependency_page_missing:{page}"
        record = _consumed_chain_record(entry, anchor, payload)
        if not isinstance(record, Mapping):
            return False, f"source_evidence_unproven:{page}"
        if not record.get("compatible"):
            return False, f"source_evidence_incompatible:{page}"
        if not record.get("comparison_current"):
            return False, f"source_evidence_not_comparable:{page}"
        if not record.get("validation_comparable"):
            return False, f"source_evidence_not_comparable:{page}"
        # Attribute cross-checks guard against a hash collision and make the
        # reason explicit if a similarly shaped row is not the consumed one.
        # A finding-level presence check deliberately skips them: whether the
        # claim itself is still current is proven by the current comparison
        # signature, not by a second, divergent claim comparison here.
        if check_identity:
            geometry = anchor.get("evidence_geometry")
            geometry = geometry if isinstance(geometry, Mapping) else {}
            chain = geometry.get("chain")
            chain = chain if isinstance(chain, Mapping) else {}
            expected_value = _normalized_claim_number(anchor.get("value"))
            if expected_value is None:
                expected_value = _normalized_claim_number(chain.get("value"))
            if (
                expected_value is None
                or _normalized_claim_number(record.get("value")) != expected_value
            ):
                return False, f"source_evidence_not_comparable:{page}"
            expected_mark = str(geometry.get("element_mark") or "").strip()
            if _normalized_dependency_text(record.get("element_mark")) != (
                _normalized_dependency_text(expected_mark)
            ):
                return False, f"source_evidence_not_comparable:{page}"
            expected_property = (
                anchor.get("property_name") or payload.get("property_name")
            )
            expected_direction = (
                anchor.get("direction") or payload.get("direction")
            )
            if (
                _normalized_dependency_text(record.get("property_name"))
                != _normalized_dependency_text(expected_property)
                or _normalized_dependency_text(record.get("direction"))
                != _normalized_dependency_text(expected_direction)
                or _normalized_dependency_text(record.get("unit"))
                != _normalized_dependency_text(anchor.get("unit"))
            ):
                return False, f"source_evidence_not_comparable:{page}"
            recorded_scale = str(geometry.get("scale") or "").strip()
            if recorded_scale and (
                _normalized_dependency_text(record.get("scale"))
                != _normalized_dependency_text(recorded_scale)
            ):
                return False, f"source_evidence_not_comparable:{page}"
        created_at = str(record.get("created_at") or "")
        if require_generation and not created_at:
            # The chain row exists but its own durable generation is absent. An
            # unrelated coverage-pass timestamp must not stand in for it.
            return False, f"source_evidence_unproven:{page}"
        if compare_generation:
            produced = _parse_contract_timestamp(produced_at)
            chain_at = _parse_contract_timestamp(created_at)
            if produced is None:
                return False, f"source_evidence_unproven:{page}"
            if chain_at is None:
                return False, f"source_evidence_unproven:{page}"
            if chain_at > produced:
                return False, f"source_evidence_revalidated_since_result:{page}"
    return True, "current"


def _finding_claim_signature(
    comparison: Mapping[str, Any] | None,
    *,
    source_page_uid: Any,
    target_page_uids: Any,
) -> tuple | None:
    """Canonical claim identity for a persisted V2 finding payload."""

    if not isinstance(comparison, Mapping):
        return None
    source = comparison.get("source")
    target = comparison.get("target")
    source = source if isinstance(source, Mapping) else {}
    target = target if isinstance(target, Mapping) else {}
    targets = (
        [str(page) for page in target_page_uids if page]
        if isinstance(target_page_uids, (list, tuple))
        else []
    )
    nested = comparison.get("comparison")
    nested = nested if isinstance(nested, Mapping) else {}
    source_normalized = _anchor_normalized(source)
    if source_normalized is None:
        source_normalized = nested.get("normalized_source")
    target_normalized = _anchor_normalized(target)
    if target_normalized is None:
        target_normalized = nested.get("normalized_target")
    return _claim_signature(
        sides=[
            _claim_side(
                source.get("page_uid") or source_page_uid,
                normalized=source_normalized,
                raw=_anchor_raw(source),
                unit=_anchor_unit(source),
                datum=source.get("datum"),
            ),
            _claim_side(
                target.get("page_uid") or (targets[0] if targets else None),
                normalized=target_normalized,
                raw=_anchor_raw(target),
                unit=_anchor_unit(target),
                datum=target.get("datum"),
            ),
        ],
        element_identifier=comparison.get("element_identifier"),
        property_name=comparison.get("property_name"),
        direction=comparison.get("direction"),
        outcome=(
            nested.get("outcome")
            or comparison.get("comparison_state")
            or comparison.get("outcome")
        ),
    )


def _comparison_claim_signature(item: Mapping[str, Any]) -> tuple | None:
    """Canonical claim identity for a projected V2 comparison record."""

    datum = item.get("datum")
    datum = datum if isinstance(datum, Mapping) else {}
    return _claim_signature(
        sides=[
            _claim_side(
                item.get("source_page_uid"),
                normalized=item.get("source_value_normalized"),
                raw=item.get("source_value_raw"),
                unit=item.get("source_unit"),
                datum=datum.get("source"),
            ),
            _claim_side(
                item.get("target_page_uid"),
                normalized=item.get("target_value_normalized"),
                raw=item.get("target_value_raw"),
                unit=item.get("target_unit"),
                datum=datum.get("target"),
            ),
        ],
        element_identifier=item.get("element_identifier"),
        property_name=item.get("property_name"),
        direction=item.get("direction"),
        outcome=item.get("outcome") or item.get("comparison_state"),
    )


def _subject_value_signature(
    *,
    base_identifier: Any,
    element_identifier: Any,
    property_name: Any,
    direction: Any,
    outcome: Any,
    source: Mapping[str, Any],
    target: Mapping[str, Any],
) -> tuple | None:
    """A base-drawing/subject/readings identity without the exact page pair.

    It is used only to recognise the *same* revision-scoped engineering claim
    computed by another producer on an equivalent pair of the same base drawing.
    It is never used to admit a comparison. Missing base identity or readings
    fails closed.
    """

    base = _normalized_dependency_text(base_identifier)
    element = _normalized_dependency_text(element_identifier)
    prop = _normalized_dependency_text(property_name)
    axis = _normalized_dependency_text(direction)
    outcome_key = _normalized_claim_outcome(outcome)
    source_number = _normalized_claim_number(source.get("value"))
    target_number = _normalized_claim_number(target.get("value"))
    if (
        not base
        or not element
        or not prop
        or not axis
        or outcome_key is None
        or source_number is None
        or target_number is None
    ):
        return None
    readings = tuple(
        sorted(
            [
                (
                    source_number,
                    _normalized_dependency_text(source.get("unit")),
                ),
                (
                    target_number,
                    _normalized_dependency_text(target.get("unit")),
                ),
            ]
        )
    )
    return (base, element, prop, axis, outcome_key, readings)


def _comparison_revision_group_key(item: Mapping[str, Any]) -> tuple | None:
    base = _normalized_dependency_text(
        item.get("source_identifier") or item.get("target_identifier")
    )
    element = _normalized_dependency_text(item.get("element_identifier"))
    prop = _normalized_dependency_text(item.get("property_name"))
    axis = _normalized_dependency_text(item.get("direction"))
    if not base or not element or not prop or not axis:
        return None
    return (base, element, prop, axis)


def _finding_revision_group_key(
    comparison: Mapping[str, Any] | None,
    *,
    drawing_identifier: Any,
) -> tuple | None:
    if not isinstance(comparison, Mapping):
        return None
    base = _normalized_dependency_text(drawing_identifier)
    element = _normalized_dependency_text(comparison.get("element_identifier"))
    prop = _normalized_dependency_text(comparison.get("property_name"))
    axis = _normalized_dependency_text(comparison.get("direction"))
    if not base or not element or not prop or not axis:
        return None
    return (base, element, prop, axis)


def _comparison_reading_set(item: Mapping[str, Any]) -> frozenset[tuple[float | None, str]]:
    source = item.get("source_evidence")
    target = item.get("target_evidence")
    source = source if isinstance(source, Mapping) else {}
    target = target if isinstance(target, Mapping) else {}
    return frozenset(
        {
            (
                _normalized_claim_number(
                    item.get("source_value_normalized")
                    if item.get("source_value_normalized") is not None
                    else source.get("value")
                ),
                _normalized_dependency_text(item.get("source_unit") or source.get("unit")),
            ),
            (
                _normalized_claim_number(
                    item.get("target_value_normalized")
                    if item.get("target_value_normalized") is not None
                    else target.get("value")
                ),
                _normalized_dependency_text(item.get("target_unit") or target.get("unit")),
            ),
        }
    )


def _finding_reading_set(
    comparison: Mapping[str, Any] | None,
) -> frozenset[tuple[float | None, str]]:
    if not isinstance(comparison, Mapping):
        return frozenset()
    source = comparison.get("source")
    target = comparison.get("target")
    source = source if isinstance(source, Mapping) else {}
    target = target if isinstance(target, Mapping) else {}
    return frozenset(
        {
            (
                _normalized_claim_number(source.get("value")),
                _normalized_dependency_text(source.get("unit")),
            ),
            (
                _normalized_claim_number(target.get("value")),
                _normalized_dependency_text(target.get("unit")),
            ),
        }
    )


def _comparison_subject_signature(item: Mapping[str, Any]) -> tuple | None:
    source = item.get("source_evidence")
    target = item.get("target_evidence")
    if not isinstance(source, Mapping) or not isinstance(target, Mapping):
        return None
    return _subject_value_signature(
        base_identifier=(
            item.get("source_identifier") or item.get("target_identifier")
        ),
        element_identifier=item.get("element_identifier"),
        property_name=item.get("property_name"),
        direction=item.get("direction"),
        outcome=item.get("outcome") or item.get("comparison_state"),
        source=source,
        target=target,
    )


def _finding_subject_signature(
    comparison: Mapping[str, Any] | None,
    *,
    drawing_identifier: Any,
) -> tuple | None:
    if not isinstance(comparison, Mapping):
        return None
    source = comparison.get("source")
    target = comparison.get("target")
    source = source if isinstance(source, Mapping) else {}
    target = target if isinstance(target, Mapping) else {}
    nested = comparison.get("comparison")
    nested = nested if isinstance(nested, Mapping) else {}
    return _subject_value_signature(
        base_identifier=drawing_identifier,
        element_identifier=comparison.get("element_identifier"),
        property_name=comparison.get("property_name"),
        direction=comparison.get("direction"),
        outcome=(
            nested.get("outcome")
            or comparison.get("comparison_state")
            or comparison.get("outcome")
        ),
        source=source,
        target=target,
    )


def _count_projection(items: list[dict], key: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for item in items:
        value = item.get(key)
        value = "" if value is None else str(value)
        out[value] = out.get(value, 0) + 1
    return out


def _comparison_value_claim_signature(item: Mapping[str, Any]) -> tuple | None:
    """A page-independent engineering claim identity for coverage accounting.

    Several admitted page pairs can restate one type-level claim (for example the
    same printed mark, property, direction and equal value on three sibling
    drawings). The pair records remain distinct evidence; this signature only
    prevents a coverage total from implying more distinct engineering claims
    than were actually checked. It is never used for comparison admission.
    """

    element = _normalized_dependency_text(item.get("element_identifier"))
    prop = _normalized_dependency_text(item.get("property_name"))
    axis = _normalized_dependency_text(item.get("direction"))
    outcome = _normalized_claim_outcome(
        item.get("outcome") or item.get("comparison_state")
    )
    source_number = _normalized_claim_number(
        item.get("source_value_normalized") or item.get("source_value_raw")
    )
    target_number = _normalized_claim_number(
        item.get("target_value_normalized") or item.get("target_value_raw")
    )
    if (
        not element
        or not prop
        or not axis
        or outcome is None
        or source_number is None
        or target_number is None
    ):
        return None
    readings = tuple(
        sorted(
            [
                (source_number, _normalized_dependency_text(item.get("source_unit"))),
                (target_number, _normalized_dependency_text(item.get("target_unit"))),
            ]
        )
    )
    return (element, prop, axis, outcome, readings)


def _refresh_comparison_counts(comparisons: dict) -> None:
    """Separate current comparisons from preserved historical rows.

    ``count``/``by_state`` remain the full durable projection for traceability.
    ``current_count``/``by_current_state`` are the operator-facing current
    totals: a superseded or source-stale comparison must not be counted as a
    current possible difference or revision change.
    """

    items = [
        item
        for item in (comparisons.get("items") or ())
        if isinstance(item, dict)
    ]
    current = [item for item in items if not item.get("machine_stale")]
    comparisons["current_count"] = len(current)
    comparisons["stale_count"] = len(items) - len(current)
    comparisons["by_current_state"] = _count_projection(
        current, "comparison_state"
    )
    comparisons["by_current_outcome"] = _count_projection(current, "outcome")
    comparisons["by_current_kind"] = _count_projection(current, "comparison_kind")
    comparisons["by_current_scope"] = _count_projection(current, "scope")
    authority_counts: dict[str, int] = {}
    for item in current:
        authority = str(
            item.get("provenance_class")
            or item.get("evidence_authority")
            or "unknown"
        )
        authority_counts[authority] = authority_counts.get(authority, 0) + 1
    comparisons["by_current_authority"] = dict(sorted(authority_counts.items()))
    claim_signatures = {
        signature
        for item in current
        for signature in (_comparison_value_claim_signature(item),)
        if signature is not None
    }
    comparisons["distinct_current_claims"] = len(claim_signatures)
    comparisons["current_revision_changes"] = sum(
        1
        for item in current
        if item.get("classification") == "revision_change"
    )


def _dedupe_v2_duplicate_comparisons(items: list[dict]) -> list[dict]:
    """Keep the revision-scoped claim canonical over the V2 duplicate.

    V2 and V1 can record the same value-specific page-pair comparison. When the
    V1 record additionally proves the explicit revision relationship, the V2
    row is the same engineering claim without revision context, not a second
    defect. It remains in the durable database and its provenance is attached to
    the canonical comparison; it is removed from the current comparison list and
    its counts so an ordinary revision does not inflate "possible difference".
    """

    canonical_by_signature: dict[tuple, dict] = {}
    canonical_by_subject: dict[tuple, dict] = {}
    canonical_all_by_signature: dict[tuple, dict] = {}
    canonical_all_by_subject: dict[tuple, dict] = {}
    for item in items:
        if item.get("machine_stale"):
            # A stale claim cannot absorb a current V2 observation.
            continue
        signature = _comparison_claim_signature(item)
        subject_signature = item.get("_subject_signature") or (
            _comparison_subject_signature(item)
        )
        is_v2 = str(item.get("comparison_kind") or "") == V2_COMPARISON_KIND
        if not is_v2:
            # The same logical pair must still collapse to one operator-facing
            # item when the V1 skill version moves ahead of the unchanged V2
            # policy. The value-specific signature prevents unrelated claims
            # from being merged.
            if signature is not None:
                canonical_all_by_signature.setdefault(signature, item)
            if subject_signature is not None:
                canonical_all_by_subject.setdefault(subject_signature, item)
        # Every admitted revision pair is canonical, including an equal pair.
        # The V1 record additionally carries the revision context; a V2 row with
        # the same value-specific claim is the same comparison, not a second
        # engineering subject.
        if item.get("classification") != "revision_change" and not item.get(
            "revision_pair"
        ):
            continue
        if signature is not None:
            canonical_by_signature.setdefault(signature, item)
        if subject_signature is not None:
            canonical_by_subject.setdefault(subject_signature, item)
    group_pages: dict[tuple, set[str]] = {}
    group_values: dict[tuple, set[tuple[float | None, str]]] = {}
    group_outcomes: dict[tuple, set[str]] = {}
    group_canonical: dict[tuple, dict] = {}
    for item in items:
        if not item.get("revision_pair") or item.get("machine_stale"):
            continue
        key = _comparison_revision_group_key(item)
        if key is None:
            continue
        pages = {
            str(item.get("source_page_uid") or ""),
            str(item.get("target_page_uid") or ""),
        }
        pages.discard("")
        group_pages.setdefault(key, set()).update(pages)
        group_values.setdefault(key, set()).update(
            _comparison_reading_set(item)
        )
        group_outcomes.setdefault(key, set()).add(
            _normalized_claim_outcome(
                item.get("outcome") or item.get("comparison_state")
            )
        )
        group_canonical.setdefault(key, item)
    if (
        not canonical_by_signature
        and not canonical_by_subject
        and not canonical_all_by_signature
        and not canonical_all_by_subject
    ):
        for item in items:
            item.pop("_subject_signature", None)
        return items
    out: list[dict] = []
    for item in items:
        if str(item.get("comparison_kind") or "") == V2_COMPARISON_KIND:
            signature = _comparison_claim_signature(item)
            subject_signature = item.get("_subject_signature") or (
                _comparison_subject_signature(item)
            )
            canonical = (
                canonical_by_signature.get(signature)
                if signature is not None
                else None
            )
            reason = "same_value_specific_cross_revision_claim"
            pair_scope = "same_pages"
            if canonical is None and subject_signature is not None:
                canonical = canonical_by_subject.get(subject_signature)
                reason = "same_value_specific_cross_revision_subject"
                pair_scope = "equivalent_revision_pair"
            if canonical is None and signature is not None:
                canonical = canonical_all_by_signature.get(signature)
                if canonical is not None:
                    reason = "same_value_specific_claim"
                    pair_scope = "same_pages"
            if canonical is None and subject_signature is not None:
                canonical = canonical_all_by_subject.get(subject_signature)
                if canonical is not None:
                    reason = "same_value_specific_claim"
                    pair_scope = "equivalent_subject"
            if canonical is None:
                group_key = _comparison_revision_group_key(item)
                if group_key in group_canonical:
                    pages = {
                        str(item.get("source_page_uid") or ""),
                        str(item.get("target_page_uid") or ""),
                    }
                    pages.discard("")
                    readings = _comparison_reading_set(item)
                    outcome_key = _normalized_claim_outcome(
                        item.get("outcome") or item.get("comparison_state")
                    )
                    if (
                        pages
                        and pages <= group_pages.get(group_key, set())
                        and readings
                        and all(number is not None for number, _unit in readings)
                        and readings <= group_values.get(group_key, set())
                        and outcome_key in group_outcomes.get(group_key, set())
                    ):
                        canonical = group_canonical[group_key]
                        reason = "same_revision_group_subject"
                        pair_scope = "same_revision_group"
            if canonical is not None:
                canonical.setdefault("duplicate_comparisons", []).append(
                    {
                        "comparison_id": item.get("comparison_id"),
                        "comparison_kind": item.get("comparison_kind"),
                        "comparison_state": item.get("comparison_state"),
                        "visual_run_id": item.get("visual_run_id"),
                        "machine_stale": bool(item.get("machine_stale")),
                        "reason": reason,
                        "pair_scope": pair_scope,
                    }
                )
                canonical["provenance_kinds"] = sorted(
                    set(canonical.get("provenance_kinds") or ())
                    | set(item.get("provenance_kinds") or ())
                )
                existing_variants = canonical.get("provenance_variants")
                if not isinstance(existing_variants, list):
                    existing_variants = []
                    canonical["provenance_variants"] = existing_variants
                for variant in item.get("provenance_variants") or ():
                    if variant not in existing_variants:
                        existing_variants.append(variant)
                continue
        item.pop("_subject_signature", None)
        out.append(item)
    return out


def _dedupe_v2_duplicate_findings(items: list[dict]) -> list[dict]:
    """Attach a duplicate V2 contradiction to the canonical revision change.

    A V2 ``conflicting_dimension`` finding that makes the exact same
    value-specific claim on the exact same pages as a proven revision change is
    the same machine observation, not an additional engineering defect. The V2
    row, including its human review, remains durable and is surfaced as a
    duplicate claim on the canonical finding. It is not counted as a separate
    current finding.
    """

    canonical_by_signature: dict[tuple, dict] = {}
    canonical_by_subject: dict[tuple, dict] = {}
    for item in items:
        if item.get("category") != VCAT_REVISION_CHANGE:
            continue
        if item.get("machine_stale"):
            continue
        signature = item.get("_claim_signature")
        if signature is not None:
            canonical_by_signature.setdefault(signature, item)
        subject_signature = item.get("_subject_signature")
        if subject_signature is not None:
            canonical_by_subject.setdefault(subject_signature, item)
    group_pages: dict[tuple, set[str]] = {}
    group_values: dict[tuple, set[tuple[float | None, str]]] = {}
    group_outcomes: dict[tuple, set[str]] = {}
    group_canonical: dict[tuple, dict] = {}
    for item in items:
        if item.get("category") != VCAT_REVISION_CHANGE:
            continue
        if item.get("machine_stale"):
            continue
        key = item.get("_revision_group_key")
        if key is None:
            continue
        group_pages.setdefault(key, set()).update(item.get("_pages") or ())
        group_values.setdefault(key, set()).update(
            item.get("_readings") or ()
        )
        group_outcomes.setdefault(key, set()).add(
            item.get("_outcome") or "different"
        )
        group_canonical.setdefault(key, item)
    if not canonical_by_signature and not canonical_by_subject:
        for item in items:
            item.pop("_claim_signature", None)
            item.pop("_subject_signature", None)
            item.pop("_revision_group_key", None)
            item.pop("_pages", None)
            item.pop("_readings", None)
            item.pop("_outcome", None)
        return items
    out: list[dict] = []
    for item in items:
        signature = item.pop("_claim_signature", None)
        subject_signature = item.pop("_subject_signature", None)
        revision_group_key = item.pop("_revision_group_key", None)
        item_pages = item.pop("_pages", None)
        item_readings = item.pop("_readings", None)
        item_outcome = item.pop("_outcome", None)
        if (
            item.get("producer") == "v2_deterministic"
            and item.get("category") == "conflicting_dimension"
        ):
            canonical = (
                canonical_by_signature.get(signature)
                if signature is not None
                else None
            )
            reason = "same_value_specific_cross_revision_claim"
            pair_scope = "same_pages"
            if canonical is None and subject_signature is not None:
                canonical = canonical_by_subject.get(subject_signature)
                reason = "same_value_specific_cross_revision_subject"
                pair_scope = "equivalent_revision_pair"
            if canonical is None and revision_group_key in group_canonical:
                pages = item_pages or frozenset()
                readings = item_readings or frozenset()
                if (
                    pages
                    and pages <= group_pages.get(revision_group_key, set())
                    and readings
                    and all(number is not None for number, _unit in readings)
                    and readings <= group_values.get(revision_group_key, set())
                    and item_outcome
                    in group_outcomes.get(revision_group_key, set())
                ):
                    canonical = group_canonical[revision_group_key]
                    reason = "same_revision_group_subject"
                    pair_scope = "same_revision_group"
            if canonical is not None:
                canonical.setdefault("duplicate_claims", []).append(
                    {
                        "finding_id": item.get("finding_id"),
                        "producer": item.get("producer"),
                        "origin": item.get("origin"),
                        "category": item.get("category"),
                        "confidence": item.get("confidence"),
                        "review_status": item.get("review_status"),
                        "review_note": item.get("review_note"),
                        "machine_stale": bool(item.get("machine_stale")),
                        "reason": reason,
                        "pair_scope": pair_scope,
                    }
                )
                continue
        out.append(item)
    return out


def _v2_pages_compatible(
    *,
    dependent_pages: tuple[str, ...],
    chain_dependent: bool,
    evidence_state: Mapping[str, Mapping[str, Any]],
) -> tuple[bool, str]:
    """Whether every page a V2 result consumes carries usable current evidence."""

    if not dependent_pages:
        return False, "source_dependency_unknown"
    for page_uid in dependent_pages:
        entry = evidence_state.get(page_uid)
        if entry is None:
            return False, f"source_dependency_page_missing:{page_uid}"
        if chain_dependent:
            if entry.get("chain_stale"):
                return False, f"source_evidence_incompatible:{page_uid}"
            # A chain-dependent comparison consumed a dimension chain on this
            # page. An unrelated coverage-pass timestamp is not proof that the
            # chain still exists: require demonstrable current chain evidence.
            if not entry.get("has_chains"):
                return False, f"source_evidence_unproven:{page_uid}"
            if not str(entry.get("chain_generation") or ""):
                # A chain row without a generation cannot prove which evidence
                # the result consumed; a coverage-pass timestamp is unrelated.
                return False, f"source_evidence_unproven:{page_uid}"
            if not entry.get("chain_comparison_current"):
                return False, f"source_evidence_not_comparable:{page_uid}"
        elif entry.get("annotation_stale") and not entry.get("chain_stale"):
            # A non-chain result does not consume OCR annotation admission, so a
            # stale OCR annotation alone is not its dependency. The generation
            # check below still catches a real re-index.
            pass
    return True, "current"


def _v2_dependency_current(
    db: Database,
    *,
    dependent_pages: tuple[str, ...],
    chain_dependent: bool,
    produced_at: Any,
    evidence_state: Mapping[str, Mapping[str, Any]],
    payload: Mapping[str, Any] | None = None,
    dependency_snapshot: Any = None,
) -> tuple[bool, str]:
    """Whether a V2 comparison still rests on current derived engineering evidence."""

    compatible, reason = _v2_pages_compatible(
        dependent_pages=dependent_pages,
        chain_dependent=chain_dependent,
        evidence_state=evidence_state,
    )
    if not compatible:
        return False, reason
    if chain_dependent:
        # Page-level presence is not enough: validate the exact chain each side
        # consumed, in both the legacy and snapshot persistence paths.
        chain_current, chain_reason = _v2_chain_evidence_current(
            payload,
            evidence_state,
            produced_at=produced_at,
            require_generation=True,
            # A recorded snapshot proves generation equality; the legacy path
            # must compare the consumed chain's own generation to the result.
            compare_generation=dependency_snapshot is None,
        )
        if not chain_current:
            return False, chain_reason
    store = IndexStore(db)
    if dependency_snapshot is not None:
        return store.evidence_dependency_is_current(
            dependency_snapshot, dict(evidence_state)
        )
    # Compatibility path for a comparison produced before dependency snapshots
    # existed. It can still be current when no re-index/revalidation happened
    # after it; a generation newer than the result is proof that it did.
    produced = _parse_contract_timestamp(produced_at)
    for page_uid in dependent_pages:
        entry = evidence_state.get(page_uid) or {}
        generation = store.dependency_generation(
            entry, chain_dependent=chain_dependent
        )
        generation_at = _parse_contract_timestamp(generation)
        if generation_at is not None and (
            produced is None or generation_at > produced
        ):
            return False, f"source_evidence_revalidated_since_result:{page_uid}"
    return True, "current"


def _cross_view_finding_projection(
    comparison: Mapping[str, Any],
    *,
    source_page_uid: str | None,
    index: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any] | None:
    """Project a CORE 3A cross-view claim into explicit side-by-side evidence.

    The authoritative values/coordinates are the finding's own comparator
    anchors (``comparison.source``/``comparison.target``). The view heading and
    chain identity are read from ``comparison.cross_view`` only when that record
    names the same view and chain as the anchor. A mismatch is reported as
    ``attribution_consistent=false`` rather than silently pairing the wrong
    heading with a value.
    """

    evidence = comparison.get("cross_view")
    if not isinstance(evidence, Mapping) or not evidence:
        return None
    if str(comparison.get("scope") or "") != CROSS_VIEW_SCOPE:
        return None

    def _anchor(value: Any) -> Mapping[str, Any]:
        return value if isinstance(value, Mapping) else {}

    source_anchor = _anchor(comparison.get("source"))
    target_anchor = _anchor(comparison.get("target"))
    source_view = _anchor(evidence.get("source_view"))
    target_view = _anchor(evidence.get("target_view"))

    def _side(
        view: Mapping[str, Any], anchor: Mapping[str, Any], chain_key: Any
    ) -> dict[str, Any]:
        anchor_geometry = _anchor(anchor.get("evidence_geometry"))
        anchor_chain = str(anchor_geometry.get("chain_key") or "")
        view_key = str(view.get("view_key") or "")
        evidence_chain = str(chain_key or "")
        return {
            "view_key": view_key or None,
            "view_heading": view.get("view_heading"),
            "view_region": view.get("view_region"),
            "view_heading_bbox": view.get("view_heading_bbox"),
            "chain_key": evidence_chain or None,
            "value": anchor.get("value"),
            "raw_value": anchor.get("raw_value"),
            "unit": anchor.get("unit"),
            "pdf_x": anchor.get("pdf_x"),
            "pdf_y": anchor.get("pdf_y"),
            "evidence_geometry_chain_key": anchor_chain or None,
            "attribution_consistent": bool(
                view_key
                and anchor.get("view_key") == view_key
                and evidence_chain
                and anchor_chain == evidence_chain
            ),
        }

    source = _side(
        source_view, source_anchor, evidence.get("source_chain_key")
    )
    target = _side(
        target_view, target_anchor, evidence.get("target_chain_key")
    )
    page_uid = str(
        evidence.get("page_uid")
        or source_page_uid
        or source_anchor.get("page_uid")
        or ""
    )
    meta = index.get(page_uid) or {}
    return {
        "scope": CROSS_VIEW_SCOPE,
        "version": evidence.get("version"),
        "advisory_authority": "advisory_type_level_cross_view",
        "attribution_consistent": bool(
            source["attribution_consistent"]
            and target["attribution_consistent"]
        ),
        "element_identifier": (
            evidence.get("element_identifier")
            or comparison.get("element_identifier")
            or source_anchor.get("element_identifier")
        ),
        "property_name": (
            evidence.get("property_name")
            or comparison.get("property_name")
            or source_anchor.get("property_name")
        ),
        "direction": evidence.get("direction") or comparison.get("direction"),
        "shared_element_mark": evidence.get("shared_element_mark"),
        "unit_basis": evidence.get("unit_basis"),
        "drawing_identifier": (
            source_anchor.get("source_identifier")
            or target_anchor.get("source_identifier")
        ),
        "page_uid": page_uid or None,
        "page_index": meta.get("page_index"),
        "rel_path": meta.get("rel_path"),
        "source": source,
        "target": target,
    }


def _revision_pair_finding_projection(
    comparison: Mapping[str, Any],
    *,
    source_page_uid: str | None,
    target_page_uid: str | None,
    index: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any] | None:
    """Project a CORE 3B revision-pair claim into explicit side-by-side evidence.

    Both sides are read from the persisted ``revision_pair`` proof and checked
    against the finding's own comparator anchors. A page/value/unit/chain
    mismatch is reported as ``attribution_consistent=false`` rather than pairing
    a revision label with a reading that did not come from that revision.
    """

    proof = comparison.get("revision_pair")
    if not isinstance(proof, Mapping) or not proof:
        return None
    if str(comparison.get("scope") or "") != CROSS_REVISION_SCOPE:
        return None

    def _anchor(value: Any) -> Mapping[str, Any]:
        return value if isinstance(value, Mapping) else {}

    source_anchor = _anchor(comparison.get("source"))
    target_anchor = _anchor(comparison.get("target"))
    proof_source = _anchor(proof.get("source"))
    proof_target = _anchor(proof.get("target"))

    def _side(
        side: Mapping[str, Any], anchor: Mapping[str, Any]
    ) -> dict[str, Any]:
        anchor_geometry = _anchor(anchor.get("evidence_geometry"))
        anchor_chain = str(anchor_geometry.get("chain_key") or "")
        side_chain = str(side.get("chain_key") or "")
        page_uid = str(side.get("page_uid") or "")
        meta = index.get(page_uid) or {}
        consistent = bool(
            page_uid
            and page_uid == str(anchor.get("page_uid") or "")
            and side.get("value") == anchor.get("value")
            and (side.get("unit") or "") == (anchor.get("unit") or "")
            and (not side_chain or not anchor_chain or side_chain == anchor_chain)
        )
        return {
            "page_uid": page_uid or None,
            "page_index": side.get("page_index", meta.get("page_index")),
            "rel_path": side.get("rel_path") or meta.get("rel_path"),
            "source_identifier": side.get("source_identifier"),
            "titleblock_identifier": side.get("titleblock_identifier"),
            "normalized_titleblock_identifier": side.get(
                "normalized_titleblock_identifier"
            ),
            "filename_identifier": side.get("filename_identifier"),
            "identity_agreement": side.get("identity_agreement"),
            "identity_ambiguity": side.get("identity_ambiguity"),
            "identifier_source": side.get("identifier_source"),
            "titleblock_evidence_origin": side.get(
                "titleblock_evidence_origin"
            ),
            "ocr_only_titleblock_identity": bool(
                side.get("ocr_only_titleblock_identity")
            ),
            "revision_evidence_origins": list(
                side.get("revision_evidence_origins") or []
            ),
            "project_evidence_origins": list(
                side.get("project_evidence_origins") or []
            ),
            "revision": side.get("revision"),
            "project": side.get("project"),
            "drawing_type": side.get("drawing_type"),
            "discipline": side.get("discipline"),
            "scale": side.get("scale"),
            "value": anchor.get("value"),
            "raw_value": anchor.get("raw_value"),
            "unit": anchor.get("unit"),
            "unit_basis": anchor.get("unit_basis"),
            "pdf_x": anchor.get("pdf_x"),
            "pdf_y": anchor.get("pdf_y"),
            "chain_key": side_chain or None,
            "evidence_geometry_chain_key": anchor_chain or None,
            "attribution_consistent": consistent,
        }

    source = _side(proof_source, source_anchor)
    target = _side(proof_target, target_anchor)
    source_page = str(source_anchor.get("page_uid") or source_page_uid or "")
    target_page = str(target_anchor.get("page_uid") or target_page_uid or "")
    return {
        "scope": CROSS_REVISION_SCOPE,
        "version": proof.get("version"),
        "advisory_authority": (
            proof.get("advisory_authority")
            or "advisory_type_level_revision_change"
        ),
        "base_identifier": proof.get("base_identifier"),
        "normalized_base_identifier": proof.get("normalized_base_identifier"),
        "admission_reason": proof.get("admission_reason"),
        "identity_evidence": proof.get("identity_evidence"),
        "revision_order_known": bool(proof.get("revision_order_known")),
        "revision_order_basis": proof.get("revision_order_basis"),
        "context_agreement": list(proof.get("context_agreement") or ()),
        "attribution_consistent": bool(
            source["attribution_consistent"]
            and target["attribution_consistent"]
            and (not source_page or source["page_uid"] == source_page)
            and (not target_page or target["page_uid"] == target_page)
        ),
        "element_identifier": (
            proof.get("element_identifier")
            or comparison.get("element_identifier")
            or source_anchor.get("element_identifier")
        ),
        "property_name": (
            proof.get("property_name")
            or comparison.get("property_name")
            or source_anchor.get("property_name")
        ),
        "direction": proof.get("direction") or comparison.get("direction"),
        # A legacy CORE 3B finding persisted before the additive delta field
        # still has the top-level comparator delta; never invent one when both
        # are absent.
        "delta": (
            proof.get("delta")
            if proof.get("delta") is not None
            else comparison.get("delta")
        ),
        "source": source,
        "target": target,
    }


def _visual_findings(
    db: Database, run_id: str, vrids: list[str], index,
    latest_visual_run_id: str | None = None,
    latest_comparison_visual_run_id: str | None = None,
    phases: Mapping[str, str] | None = None,
    evidence_state: Mapping[str, Mapping[str, Any]] | None = None,
    current_v2_signatures: set[tuple] | None = None,
) -> list[dict]:
    out: list[dict] = []
    phases = dict(phases or {})
    evidence_state = dict(evidence_state or {})
    v2_signatures = set(current_v2_signatures or ())
    scope_note_resolver = EnglishResolver(db.conn)
    for vrid in vrids:
        phase = phases.get(vrid, "")
        is_native_comparison = phase == NATIVE_DIMENSION_COMPARISON_PHASE
        for f in db.conn.execute(
            "SELECT * FROM visual_findings WHERE visual_run_id = ? ORDER BY visual_finding_id",
            (vrid,),
        ).fetchall():
            vfid = int(f["visual_finding_id"])
            try:
                comparison = json.loads(f["comparison_json"] or "{}")
            except (TypeError, ValueError):
                comparison = {}
            if not isinstance(comparison, Mapping):
                comparison = {}
            producer = str(comparison.get("projection_producer") or "")
            if not producer:
                # Legacy rows carry no explicit projection marker. Prefer the
                # persisted pipeline marker (which distinguishes OCR-assisted V1)
                # and use the container phase only when nothing else is known.
                inferred = producer_key(
                    comparison,
                    provider=f["provider"],
                    skill_id=f["skill_id"],
                )
                producer = (
                    inferred
                    if inferred != PRODUCER_UNKNOWN
                    else PRODUCER_V1_NATIVE
                    if is_native_comparison
                    else inferred
                )
            origin = origin_for_producer(
                producer,
                fallback=(
                    "native_dimension_comparison"
                    if is_native_comparison
                    else "visual_discovery"
                ),
            )
            # A finding from an older pass than the latest pass of the *same
            # provenance family* is superseded; its review is shown as stale
            # rather than erased. A row refreshed by another producer keeps its
            # own family's staleness rule, not the container's.
            if producer in (PRODUCER_V1_NATIVE, PRODUCER_V1_OCR_ASSISTED):
                # Both are V1 comparison producers and belong to the same
                # comparison-pass family. An OCR-assisted finding is not stale
                # merely because its producer was previously unrecognised.
                if is_native_comparison:
                    stale = bool(
                        latest_comparison_visual_run_id is None
                        or vrid != latest_comparison_visual_run_id
                    )
                else:
                    stale = latest_comparison_visual_run_id is None
            elif producer == PRODUCER_V2_DETERMINISTIC:
                if is_native_comparison:
                    stale = latest_visual_run_id is None
                else:
                    stale = bool(
                        latest_visual_run_id and vrid != latest_visual_run_id
                    )
            else:
                stale = bool(latest_visual_run_id and vrid != latest_visual_run_id)
            stale_reason = "superseded_by_newer_pass" if stale else None
            if producer == PRODUCER_V2_DETERMINISTIC:
                try:
                    target_pages = json.loads(f["target_page_uids_json"] or "[]")
                except (TypeError, ValueError):
                    target_pages = []
                if not isinstance(target_pages, list):
                    target_pages = []
                dependent_pages = _payload_page_uids(
                    comparison,
                    source_page_uid=f["source_page_uid"],
                    target_page_uids=target_pages,
                )
                chain_dependent = _payload_chain_dependent(comparison)
                dependency_current, dependency_reason = _v2_pages_compatible(
                    dependent_pages=dependent_pages,
                    chain_dependent=chain_dependent,
                    evidence_state=evidence_state,
                )
                if dependency_current and chain_dependent:
                    # The finding's own payload must still name an existing,
                    # compatible and comparison-eligible consumed chain. Its
                    # generation is proven by the current comparison signature
                    # below, so a historical finding does not become stale merely
                    # because a fresh comparison reused the same evidence.
                    chain_current, chain_reason = _v2_chain_evidence_current(
                        comparison,
                        evidence_state,
                        require_generation=False,
                        compare_generation=False,
                        check_identity=False,
                    )
                    if not chain_current:
                        dependency_current = False
                        dependency_reason = chain_reason
                signature = _finding_claim_signature(
                    comparison,
                    source_page_uid=f["source_page_uid"],
                    target_page_uids=target_pages,
                )
                comparison_current = bool(
                    signature is not None and signature in v2_signatures
                )
                if not dependency_current:
                    stale = True
                    stale_reason = dependency_reason
                elif signature is None:
                    stale = True
                    stale_reason = "comparison_dependency_unknown"
                elif not comparison_current:
                    stale = True
                    stale_reason = "comparison_claim_not_current"
            try:
                projected_target_pages = json.loads(
                    f["target_page_uids_json"] or "[]"
                )
            except (TypeError, ValueError):
                projected_target_pages = []
            if not isinstance(projected_target_pages, list):
                projected_target_pages = []
            ev = build_visual_finding_evidence(db, vfid, index=index)
            out.append({
                "finding_id": vfid,
                "kind": "visual_finding",
                "visual_run_id": vrid,
                "category": f["category"],
                "severity": f["severity"],
                "confidence": f["confidence"],
                "review_status": f["review_status"],
                "review_note": f["review_note"],
                "reviewed_by": f["reviewed_by"],
                "reviewed_at": f["reviewed_at"],
                "review_revision": int(f["review_revision"] or 0)
                if "review_revision" in f.keys() else 0,
                "machine_stale": stale,
                "machine_stale_reason": stale_reason,
                "origin": origin,
                "producer": producer,
                "provenance": provenance_summary(comparison),
                "cross_view": _cross_view_finding_projection(
                    comparison,
                    source_page_uid=f["source_page_uid"],
                    index=index,
                ),
                "revision_pair": _revision_pair_finding_projection(
                    comparison,
                    source_page_uid=f["source_page_uid"],
                    target_page_uid=(
                        str(projected_target_pages[0])
                        if projected_target_pages
                        else None
                    ),
                    index=index,
                ),
                "duplicate_submission": comparison.get("duplicate_submission"),
                "grid_correspondence": comparison.get("grid_correspondence"),
                # EV-15B-1c: the stored type-level scope note stays Icelandic in
                # comparison_json; this is its English sibling (None before 0.10.1).
                "type_level_scope_note_en": scope_note_resolver.english(
                    comparison.get("type_level_scope_note_is")
                ),
                "title_is": f["title_is"],
                "summary_is": f["summary_is"],
                "detail_is": f["detail_is"],
                "uncertainty_is": f["uncertainty_is"],
                "fingerprint": f["fingerprint"],
                "trust_level": "machine_inference_not_human_confirmed",
                "evidence": {"source": ev["source"], "target": ev["target"],
                             "source_locations": ev["source_locations"],
                             "target_locations": ev["target_locations"],
                             "target_references": ev.get("target_references", []),
                             "linked_drawings": ev["linked_drawings"]},
            })
            out[-1]["_claim_signature"] = _finding_claim_signature(
                comparison,
                source_page_uid=f["source_page_uid"],
                target_page_uids=(),
            )
            _drawing_identifier = (
                (ev.get("source") or {}).get("drawing_identifier")
                or (ev.get("target") or {}).get("drawing_identifier")
            )
            out[-1]["_subject_signature"] = _finding_subject_signature(
                comparison,
                drawing_identifier=_drawing_identifier,
            )
            out[-1]["_revision_group_key"] = _finding_revision_group_key(
                comparison,
                drawing_identifier=_drawing_identifier,
            )
            _source_anchor = (
                comparison.get("source")
                if isinstance(comparison, Mapping)
                else {}
            ) or {}
            _target_anchor = (
                comparison.get("target")
                if isinstance(comparison, Mapping)
                else {}
            ) or {}
            out[-1]["_pages"] = frozenset(
                str(page)
                for page in (
                    _source_anchor.get("page_uid"),
                    _target_anchor.get("page_uid"),
                )
                if page
            )
            out[-1]["_readings"] = _finding_reading_set(comparison)
            _nested_comparison = (
                comparison.get("comparison")
                if isinstance(comparison, Mapping)
                else None
            )
            _nested_comparison = (
                _nested_comparison
                if isinstance(_nested_comparison, Mapping)
                else {}
            )
            out[-1]["_outcome"] = _normalized_claim_outcome(
                _nested_comparison.get("outcome")
                or (
                    comparison.get("comparison_state")
                    if isinstance(comparison, Mapping)
                    else None
                )
                or (
                    comparison.get("outcome")
                    if isinstance(comparison, Mapping)
                    else None
                )
            )
    return _dedupe_v2_duplicate_findings(out)


def _coverage_and_uncertainty(db: Database, run_id: str, vrids: list[str]) -> tuple[dict, dict, dict]:
    if not vrids:
        return (
            {"available": False, "note": "no visual analysis pass for this run"},
            {"available": False},
            {},
        )
    from .visual_reporting import build_visual_report

    passes: list[dict] = []
    uncertainty_passes: list[dict] = []
    analysis: dict = {}
    for vrid in vrids:
        try:
            report = build_visual_report(db, run_id, vrid)
        except Exception as exc:  # pragma: no cover - defensive
            passes.append({"visual_run_id": vrid, "error": f"{type(exc).__name__}: {exc}"})
            continue
        passes.append({
            "visual_run_id": vrid,
            "phase": report["analysis"]["phase"],
            "coverage": report.get("coverage", {}),
        })
        uncertainty_passes.append({
            "visual_run_id": vrid,
            **(report.get("uncertainty_summary", {}) or {}),
        })
        if not analysis:
            analysis = {
                "provider": report["analysis"]["provider"],
                "model": report["analysis"]["model"],
                "is_live": report["analysis"]["is_live"],
                "prompt_version": report["analysis"]["prompt_version"],
            }
    return (
        {"available": True, "passes": passes,
         "note": "coverage is reported per analysis pass; it counts inspection work, "
                 "not every possible discrepancy"},
        {"available": True, "passes": uncertainty_passes},
        analysis,
    )


def _v2_materialization_run_id(db: Database, run_id: str) -> str | None:
    """The canonical V2 visual materialization run, if one exists.

    This deliberately remains ``None`` for a deterministic-only V2 pass. The
    run's provider/live provenance is reported separately (``provider_live``,
    ``live_requests``, ``provider_fixture``); the phase alone does not imply a
    live provider call. The deterministic comparison container is exposed by
    :func:`_v2_comparison_materialization`.
    """
    row = db.conn.execute(
        "SELECT visual_run_id FROM visual_runs WHERE run_id = ? "
        "AND phase = 'v2_canonical_materialization' "
        "ORDER BY started_at DESC, visual_run_id DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    return str(row["visual_run_id"]) if row is not None else None


def _v2_comparison_materialization(
    db: Database, run_id: str
) -> tuple[str | None, list[str], bool | None, list[str]]:
    """The container(s) that hold persisted *V2* comparison rows.

    Returns ``(primary, ids, deterministic, deterministic_ids)``. V1 comparison
    rows are excluded by ``comparison_kind`` so a legacy model comparison is
    never described as a deterministic V2 comparison. ``primary`` is the
    container holding the most rows (ties broken by id); ``ids`` keeps every
    container so a multi-container run is not misrepresented by the singular
    field. ``deterministic`` is ``True`` only when every container is the
    deterministic comparison container (or explicitly provider
    ``deterministic``); ``None`` when there are no V2 comparison rows.
    """
    try:
        rows = db.conn.execute(
            "SELECT visual_run_id, COUNT(*) AS n FROM visual_comparisons "
            "WHERE run_id = ? AND comparison_kind = ? "
            "GROUP BY visual_run_id ORDER BY n DESC, visual_run_id",
            (run_id, "v2_dimension_consistency"),
        ).fetchall()
    except sqlite3.OperationalError:
        return None, [], None, []
    ids = [str(row["visual_run_id"]) for row in rows if row["visual_run_id"]]
    if not ids:
        return None, [], None, []
    phases: dict[str, tuple[str, str | None]] = {}
    placeholders = ",".join("?" for _ in ids)
    for row in db.conn.execute(
        f"SELECT visual_run_id, phase, provider FROM visual_runs "
        f"WHERE visual_run_id IN ({placeholders})",
        tuple(ids),
    ):
        phases[str(row["visual_run_id"])] = (
            str(row["phase"] or ""),
            str(row["provider"] or "") or None,
        )
    deterministic_ids = [
        vrid
        for vrid in ids
        if phases.get(vrid, ("", None))[0] == "v2_engineering_comparison"
        or phases.get(vrid, ("", None))[1] == "deterministic"
    ]
    return (
        ids[0],
        ids,
        len(deterministic_ids) == len(ids),
        deterministic_ids,
    )


def _row_get(row: sqlite3.Row, key: str, default: Any = None) -> Any:
    """Read an optional column without breaking on a pre-migration database."""
    return row[key] if key in row.keys() else default


def _anchor_raw(anchor: Mapping[str, Any]) -> Any:
    """The printed reading of a V1 or V2 comparison anchor."""
    if not isinstance(anchor, Mapping):
        return None
    value = anchor.get("raw_value")
    if value is not None:
        return value
    return anchor.get("observed_label")


def _anchor_normalized(anchor: Mapping[str, Any]) -> Any:
    """The normalised reading, supporting V1's nested ``normalized_value``."""
    if not isinstance(anchor, Mapping):
        return None
    value = anchor.get("value")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    normalized = anchor.get("normalized_value")
    if isinstance(normalized, Mapping):
        nested = normalized.get("value")
        if isinstance(nested, (int, float)) and not isinstance(nested, bool):
            return nested
    if isinstance(normalized, (int, float)) and not isinstance(normalized, bool):
        return normalized
    return None


def _anchor_unit(anchor: Mapping[str, Any]) -> Any:
    if not isinstance(anchor, Mapping):
        return None
    if anchor.get("unit"):
        return anchor.get("unit")
    normalized = anchor.get("normalized_value")
    if isinstance(normalized, Mapping):
        return normalized.get("unit")
    return None


def _anchor_basis(anchor: Mapping[str, Any]) -> Any:
    if not isinstance(anchor, Mapping):
        return None
    return anchor.get("basis") or anchor.get("image_evidence")


def _anchor_approximate(anchor: Mapping[str, Any]) -> bool:
    """Honest *reading* approximation for V1 and V2 anchors.

    This is deliberately independent of coordinate validation: a native reading
    whose stored point is coordinate-approximate is still a verified reading,
    while the canonical evidence side reports its own location status
    (``exact``/``approximate``/``sheet_only``). V2 marks a model-localized
    reading explicitly; V1 stores its evidence level and native-corroboration
    flag.
    """
    if not isinstance(anchor, Mapping):
        return False
    if anchor.get("approximate"):
        return True
    if anchor.get("native_text_corroborated") is False:
        return True
    if str(anchor.get("evidence_level") or "") == "evidence_localized":
        return True
    return False


def _v2_anchor_region(
    region: dict, anchor: Mapping[str, Any], kind: str
) -> dict:
    """Wrap a deterministic anchor as a comparison region only for V2.

    A V1 ``deterministic_json`` side is a ``StructuredObservation`` with a
    different shape (``observed_label``/``normalized_value``); it must not be
    mistaken for a V2 point anchor. For V1 the persisted region (a reference
    bbox or anchor) is authoritative; when it is absent the side is honestly
    ``sheet_only``.
    """
    if region:
        return region
    if kind == "v2_dimension_consistency" or (
        anchor.get("raw_value") is not None and anchor.get("basis")
    ):
        return {"evidence": dict(anchor)}
    return {}


def _normalized_comparison_state(
    comparison_state: Any, deterministic_outcome: Any
) -> str:
    """Normalize the legacy deterministic-outcome fallback to comparison states."""
    state = str(comparison_state or "")
    if state:
        return state
    outcome = str(deterministic_outcome or "")
    return {
        "equal_comparable": "comparable_equal",
        "different_comparable": "comparable_different",
        "not_comparable": "not_comparable",
    }.get(outcome, outcome)


def _comparison_view_authority(deterministic: Mapping[str, Any]) -> dict[str, Any]:
    """Separate a reading's observed view from a validated view relationship.

    A stored ``source_view_key``/``target_view_key`` used to mean the view the
    reading itself was observed in, even when no view-to-view relationship had
    been established. CORE-Q7 reserves those names for validated relationship
    evidence and stores the observation location in explicit
    ``*_observation_view_key`` fields.

    Legacy rows still carry the old meaning. They are normalized on read: when
    the record has no explicit observation field, the old value is treated as
    the observation location as well as any independently validated
    relationship view (a reading may legitimately sit in the view it was
    compared across). Persisted evidence is never rewritten.

    The result is deliberately conservative. A refused or missing relationship
    yields no relationship view keys, so ``cross_view=null`` can never be read
    as confirmed cross-view correspondence.
    """

    scope = str(deterministic.get("scope") or "")
    cross_view = deterministic.get("cross_view")
    cross_view = cross_view if isinstance(cross_view, Mapping) else {}
    relationship = deterministic.get("relationship")
    relationship = relationship if isinstance(relationship, Mapping) else {}

    stored_source = str(deterministic.get("source_view_key") or "")
    stored_target = str(deterministic.get("target_view_key") or "")
    observed_source = str(
        deterministic.get("source_observation_view_key") or ""
    )
    observed_target = str(
        deterministic.get("target_observation_view_key") or ""
    )

    relationship_source = ""
    relationship_target = ""
    if scope == CROSS_VIEW_SCOPE and cross_view:
        source_view = cross_view.get("source_view")
        target_view = cross_view.get("target_view")
        relationship_source = str(
            (source_view if isinstance(source_view, Mapping) else {}).get(
                "view_key"
            )
            or ""
        )
        relationship_target = str(
            (target_view if isinstance(target_view, Mapping) else {}).get(
                "view_key"
            )
            or ""
        )
    elif (
        str(relationship.get("kind") or "") == VIEW_REFERENCE_SCOPE
        and str(relationship.get("binding_status") or "") == "admitted"
    ):
        relationship_source = str(relationship.get("source_view_key") or "")
        relationship_target = str(relationship.get("target_view_key") or "")

    if "source_observation_view_key" not in deterministic:
        # Legacy row: the old field carried the reading's own observed view.
        observed_source = stored_source
    if "target_observation_view_key" not in deterministic:
        observed_target = stored_target

    return {
        "scope": scope or None,
        "source_view_key": relationship_source or None,
        "target_view_key": relationship_target or None,
        "source_observation_view_key": observed_source or None,
        "target_observation_view_key": observed_target or None,
        "view_relationship_established": bool(
            relationship_source or relationship_target
        ),
    }


def _comparisons(
    db: Database, run_id: str, vrids: list[str], *, index: dict[str, dict] | None = None,
    stale_native_visual_run_ids: set[str] | None = None,
    evidence_state: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict:
    """Read-only projection of the durable comparison records.

    Both the V1 visual comparisons and the V2 deterministic dimension comparisons
    are surfaced; ``comparison_kind`` keeps them distinguishable. Equality is a
    completed comparison, not a finding, and is labelled as such.

    Each item carries the *same* evidence-location object the drawing workspace
    already uses (``source_side``/``target_side``), plus the raw and normalised
    readings, unit, unit basis and datum. An AI-localized anchor stays
    approximate; no coordinate or identity is invented.
    """
    if index is None:
        from .visual_store import page_file_index

        index = page_file_index(db, run_id)
    stale_native_ids = set(stale_native_visual_run_ids or ())
    evidence_state = dict(evidence_state or {})
    drawing_ids: dict[str, str] = {}
    try:
        from .identity_guard import effective_identity

        for row in db.conn.execute(
            "SELECT * FROM drawing_identities "
            "WHERE run_id = ? ORDER BY page_uid, confidence DESC, rowid",
            (run_id,),
        ):
            puid = str(row["page_uid"] or "")
            # EV-15B-8J: a guard-rejected sheet number is a comparison side with
            # no printed identifier, exactly like a page with no number.
            identifier = effective_identity(row)["full_identifier"]
            if puid and identifier:
                drawing_ids.setdefault(puid, str(identifier))
    except sqlite3.OperationalError:
        drawing_ids = {}
    if vrids:
        placeholders = ",".join("?" for _ in vrids)
        rows = db.conn.execute(
            f"SELECT * FROM visual_comparisons WHERE run_id = ? "
            f"AND visual_run_id IN ({placeholders}) ORDER BY comparison_id",
            (run_id, *vrids),
        ).fetchall()
    else:
        # A durable plan can exist without any visual run (cancelled/blocked
        # before the first record). Coverage is still a real projection of the
        # plan and must not be reported as all-zero.
        rows = []
    items: list[dict] = []
    by_outcome: dict[str, int] = {}
    by_state: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    # One logical evidence pair is one operator-facing comparison, regardless of
    # how many producers/runs stored a row for it. Keep every producer's full
    # durable record as an additive provenance variant and choose the canonical
    # row by evidence quality plus a stable tie-break, never by write order.
    groups: dict[str, list[tuple]] = {}
    group_order: list[str] = []
    for row in rows:
        deterministic = {}
        try:
            raw = _row_get(row, "deterministic_json")
            deterministic = json.loads(raw) if raw else {}
        except Exception:
            deterministic = {}
        if not isinstance(deterministic, dict):
            deterministic = {}
        source_region = {}
        target_region = {}
        completeness = {}
        try:
            source_region = (
                json.loads(_row_get(row, "source_region_json"))
                if _row_get(row, "source_region_json") else {}
            )
            target_region = (
                json.loads(_row_get(row, "target_region_json"))
                if _row_get(row, "target_region_json") else {}
            )
            completeness = (
                json.loads(_row_get(row, "completeness_json"))
                if _row_get(row, "completeness_json") else {}
            )
        except Exception:
            pass
        comparison_key = str(deterministic.get("comparison_key") or "")
        if not comparison_key:
            comparison_key = f"comparison-id:{int(row['comparison_id'])}"
        entry = (row, deterministic, source_region, target_region, completeness)
        if comparison_key not in groups:
            groups[comparison_key] = []
            group_order.append(comparison_key)
        groups[comparison_key].append(entry)

    def _comparison_rank(entry: tuple) -> tuple:
        row, deterministic, _source_region, _target_region, _completeness = entry
        authority = str(deterministic.get("evidence_authority") or "")
        authority_rank = {
            "verified_native": 3,
            "ocr_corroborated_candidate": 2,
            "ai_supported_candidate": 2,
            "no_source_evidence": 1,
        }.get(authority, 0)
        evidence_class = str(deterministic.get("evidence_class") or "").lower()
        class_rank = {
            "verified": 3,
            "ocr_geometry_corroborated": 2,
            "extracted": 2,
            "interpreted": 1,
            "unvalidated": 0,
        }.get(evidence_class, 0)
        completeness = 0
        for side in ("source", "target"):
            anchor = deterministic.get(side)
            if isinstance(anchor, Mapping):
                completeness += sum(
                    1 for key in (
                        "page_uid", "value", "raw_value", "unit", "basis",
                        "validation_status", "pdf_x", "pdf_y",
                    )
                    if anchor.get(key) not in (None, "")
                )
        return (
            authority_rank,
            class_rank,
            completeness,
            1 if deterministic.get("scope") else 0,
            str(_row_get(row, "comparison_kind") or ""),
            int(row["comparison_id"]),
        )

    resolver = EnglishResolver(db.conn)
    for comparison_key in group_order:
        group = groups[comparison_key]
        group.sort(key=_comparison_rank, reverse=True)
        row, deterministic, source_region, target_region, completeness = group[0]
        provenance_variants = [
            {
                "comparison_kind": str(_row_get(entry[0], "comparison_kind") or ""),
                "visual_run_id": _row_get(entry[0], "visual_run_id"),
                "outcome": str(entry[0]["outcome"] or ""),
                "comparison_state": _normalized_comparison_state(
                    _row_get(entry[0], "comparison_state"),
                    _row_get(entry[0], "deterministic_outcome"),
                ),
                "deterministic": entry[1],
            }
            for entry in sorted(
                group,
                key=lambda e: (
                    str(_row_get(e[0], "comparison_kind") or ""),
                    int(e[0]["comparison_id"]),
                ),
            )
        ]
        provenance_kinds = sorted(
            {str(v["comparison_kind"]) for v in provenance_variants if v["comparison_kind"]}
        )
        outcome = str(row["outcome"] or "")
        state = _normalized_comparison_state(
            _row_get(row, "comparison_state"),
            _row_get(row, "deterministic_outcome"),
        )
        kind = str(_row_get(row, "comparison_kind") or "")
        source_anchor = (
            deterministic.get("source")
            if isinstance(deterministic.get("source"), dict) else {}
        )
        target_anchor = (
            deterministic.get("target")
            if isinstance(deterministic.get("target"), dict) else {}
        )
        source_page_uid = _row_get(row, "source_page_uid")
        target_page_uid = _row_get(row, "target_page_uid")
        source_identifier = (
            source_anchor.get("source_identifier")
            or drawing_ids.get(str(source_page_uid or ""))
        )
        target_identifier = (
            target_anchor.get("source_identifier")
            or drawing_ids.get(str(target_page_uid or ""))
        )
        source_meta = index.get(str(source_page_uid or ""), {})
        target_meta = index.get(str(target_page_uid or ""), {})
        source_region_for_side = _v2_anchor_region(
            source_region, source_anchor, kind
        )
        target_region_for_side = _v2_anchor_region(
            target_region, target_anchor, kind
        )
        source_side = build_comparison_side(
            db,
            role="source",
            page_uid=str(source_page_uid or "") or None,
            region=source_region_for_side,
            drawing_identifier=source_identifier,
            index=index,
        )
        target_side = build_comparison_side(
            db,
            role="target",
            page_uid=str(target_page_uid or "") or None,
            region=target_region_for_side,
            drawing_identifier=target_identifier,
            index=index,
        )
        by_outcome[outcome] = by_outcome.get(outcome, 0) + 1
        by_state[state] = by_state.get(state, 0) + 1
        by_kind[kind] = by_kind.get(kind, 0) + 1
        machine_stale = str(_row_get(row, "visual_run_id") or "") in stale_native_ids
        stale_reason = "superseded_native_comparison" if machine_stale else None
        if kind == V2_COMPARISON_KIND:
            dependent_pages = _payload_page_uids(
                deterministic,
                source_page_uid=source_page_uid,
                target_page_uids=[target_page_uid] if target_page_uid else [],
            )
            chain_dependent = _payload_chain_dependent(deterministic)
            snapshot = (
                deterministic.get("evidence_dependencies")
                if isinstance(deterministic.get("evidence_dependencies"), Mapping)
                else None
            )
            dependency_current, dependency_reason = _v2_dependency_current(
                db,
                dependent_pages=dependent_pages,
                chain_dependent=chain_dependent,
                produced_at=_row_get(row, "created_at"),
                evidence_state=evidence_state,
                payload=deterministic,
                dependency_snapshot=snapshot,
            )
            if not dependency_current:
                machine_stale = True
                stale_reason = dependency_reason
        view_authority = _comparison_view_authority(deterministic)
        items.append(
            {
                "comparison_id": int(row["comparison_id"]),
                "comparison_key": comparison_key or None,
                "comparison_kind": kind,
                "visual_run_id": str(_row_get(row, "visual_run_id") or ""),
                "machine_stale": machine_stale,
                "machine_stale_reason": stale_reason,
                "comparison_type": _row_get(row, "comparison_type"),
                "skill_id": _row_get(row, "skill_id"),
                "skill_version": _row_get(row, "skill_version"),
                "rule_version": _row_get(row, "rule_version"),
                "outcome": outcome,
                "comparison_state": state,
                "reason": _row_get(row, "explanation_is"),
                "element_identifier": deterministic.get("element_identifier"),
                "property_name": deterministic.get("property_name"),
                "direction": deterministic.get("direction"),
                "element_type": (
                    deterministic.get("element_type")
                    or source_anchor.get("element_type")
                    or target_anchor.get("element_type")
                ),
                "matching_basis": (
                    deterministic.get("matching_basis")
                    or source_anchor.get("matching_basis")
                    or target_anchor.get("matching_basis")
                ),
                # Honest grouping identity: repeated pairwise evidence for one
                # element/property is one engineering subject, not N checks.
                "comparison_group": completeness.get("comparison_group"),
                "subject_key": completeness.get("subject_key"),
                "delta": deterministic.get("delta"),
                "evidence_authority": deterministic.get("evidence_authority"),
                "evidence_class": deterministic.get("evidence_class"),
                "provenance_class": deterministic.get("provenance_class"),
                "comparison_pipeline": deterministic.get("pipeline"),
                "classification": deterministic.get("classification"),
                # CORE-Q7 evidence-authority contract. ``scope`` is the subject
                # identity scope; the relationship block and the view fields
                # below say whether a view-to-view correspondence was actually
                # established. Observation location is never promoted to
                # relationship evidence.
                "scope": view_authority["scope"],
                "correspondence_basis": deterministic.get(
                    "correspondence_basis"
                ),
                "relationship": deterministic.get("relationship"),
                # CR20: page-level provenance that explains *why* two drawings
                # are comparable. It is not a view relationship and never
                # claims a physical-instance identity.
                "page_relationship": deterministic.get("page_relationship"),
                "source_view_key": view_authority["source_view_key"],
                "target_view_key": view_authority["target_view_key"],
                "source_observation_view_key": view_authority[
                    "source_observation_view_key"
                ],
                "target_observation_view_key": view_authority[
                    "target_observation_view_key"
                ],
                "view_relationship_established": view_authority[
                    "view_relationship_established"
                ],
                "revision_pair": deterministic.get("revision_pair"),
                "revision_pair_refusal": deterministic.get("revision_pair_refusal"),
                # CR24: a type-level comparison across two distinct, explicitly
                # cross-referenced drawings whose revision histories are
                # independent. This is never a revision claim.
                "revision_basis": deterministic.get("revision_basis"),
                "cross_drawing_revision": deterministic.get(
                    "cross_drawing_revision"
                ),
                "duplicate_submission": deterministic.get("duplicate_submission"),
                "grid_correspondence": deterministic.get("grid_correspondence"),
                "ocr_assisted": bool(deterministic.get("ocr_assisted")),
                "ocr_corroborated_sides": list(
                    deterministic.get("ocr_corroborated_sides") or ()
                ),
                "source_page_uid": source_page_uid,
                "target_page_uid": target_page_uid,
                "source_identifier": source_identifier,
                "target_identifier": target_identifier,
                "source_page_index": source_meta.get("page_index"),
                "target_page_index": target_meta.get("page_index"),
                "source_pdf_rel_path": source_meta.get("rel_path"),
                "target_pdf_rel_path": target_meta.get("rel_path"),
                "source_value": _row_get(row, "source_value"),
                "target_value": _row_get(row, "target_value"),
                # V2 anchors are the raw source-grounded readings. V1 stores the
                # same concepts as ``observed_label`` / nested ``normalized_value``;
                # both are projected to the same honest fields without inventing a
                # value. The stored display strings remain the final fallback.
                "source_value_raw": _anchor_raw(source_anchor) or _row_get(row, "source_value"),
                "target_value_raw": _anchor_raw(target_anchor) or _row_get(row, "target_value"),
                "source_value_normalized": _anchor_normalized(source_anchor),
                "target_value_normalized": _anchor_normalized(target_anchor),
                "unit": _anchor_unit(source_anchor) or _anchor_unit(target_anchor),
                "source_unit": _anchor_unit(source_anchor),
                "target_unit": _anchor_unit(target_anchor),
                "unit_basis": {
                    "source": source_anchor.get("unit_basis"),
                    "target": target_anchor.get("unit_basis"),
                },
                "datum": {
                    "source": source_anchor.get("datum"),
                    "target": target_anchor.get("datum"),
                },
                "basis": {
                    "source": _anchor_basis(source_anchor),
                    "target": _anchor_basis(target_anchor),
                },
                "approximate": {
                    "source": _anchor_approximate(source_anchor),
                    "target": _anchor_approximate(target_anchor),
                },
                "source_evidence": source_region.get("evidence") or source_anchor or None,
                "target_evidence": target_region.get("evidence") or target_anchor or None,
                "source_side": source_side,
                "target_side": target_side,
                "both_sides_examined": bool(_row_get(row, "both_sides_examined", False)),
                "attempted": bool(completeness.get("attempted", True)),
                "provenance_kinds": provenance_kinds,
                "provenance_variants": provenance_variants,
                # EV-15B-1c: the stored type-level scope note is Icelandic in the
                # comparison payload; its English sibling is resolved from the
                # message index (None for a comparison analysed before 0.10.1).
                "type_level_scope_note_en": resolver.english(
                    deterministic.get("type_level_scope_note_is")
                ),
            }
        )
    # Pair coverage is derived from *every* persisted comparison row, including a
    # V2 row that is later folded into the V1 canonical item as provenance. Using
    # the post-dedupe list would make a V2 pair disappear from the pair coverage
    # and report the V1 fallback pair set as if it were the V2 plan.
    all_items = list(items)
    pair_records: dict[frozenset[str], list[dict]] = {}
    for item in all_items:
        src, tgt = item.get("source_page_uid"), item.get("target_page_uid")
        if src and tgt and src != tgt:
            pair_records.setdefault(frozenset((src, tgt)), []).append(item)
    for item in items:
        item["_subject_signature"] = _comparison_subject_signature(item)
    items = _dedupe_v2_duplicate_comparisons(items)
    by_outcome = _count_projection(items, "outcome")
    by_state = _count_projection(items, "comparison_state")
    by_kind = _count_projection(items, "comparison_kind")
    pairs_compared = pairs_refused = pairs_unexamined_with_record = 0
    for recs in pair_records.values():
        states = {str(r.get("comparison_state") or "") for r in recs}
        if states & {"comparable_equal", "comparable_different"}:
            pairs_compared += 1
        elif any(bool(r.get("attempted", True)) for r in recs):
            pairs_refused += 1
        else:
            # The executor explicitly recorded "not attempted" for this pair
            # (fewer than two comparable endpoints); it is unexamined, not refused.
            pairs_unexamined_with_record += 1
    # The planned relationship requirements are the durable source of truth for
    # "was this pair scheduled?", not the presence of a comparison row. A planned
    # pair that was blocked/cancelled/skipped is unexamined, not "not eligible".
    planned_pairs: set[frozenset[str]] = set()
    planned_requirement_count = 0
    try:
        for row in db.conn.execute(
            "SELECT page_uid, target_page_uid, scope FROM v2_requirement_results "
            "WHERE run_id = ? AND skill_id = 'dimension_consistency'",
            (run_id,),
        ):
            if str(_row_get(row, "scope") or "") != "relationship":
                continue
            planned_requirement_count += 1
            src, tgt = _row_get(row, "page_uid"), _row_get(row, "target_page_uid")
            if src and tgt and src != tgt:
                planned_pairs.add(frozenset((str(src), str(tgt))))
    except sqlite3.OperationalError:
        planned_requirement_count = 0
    # The combined comparison projection contains both the V1 comparison work and
    # the V2 plan. A V2-planned pair that produced a record is already in
    # ``pair_records``; a pair that was planned but produced no record is added
    # here so it is reported as unexamined rather than "not eligible". A V1 pair
    # with a record remains visible even when it is outside the V2 plan.
    planned_pairs = set(planned_pairs) | set(pair_records)
    if not planned_requirement_count:
        # Legacy durable rows predate the explicit scope projection. Fall back to
        # the pairs that actually produced a comparison record; never invent an
        # eligibility classification for an unknown plan.
        planned_requirement_count = len(planned_pairs)
    pairs_unexamined = len(planned_pairs - set(pair_records)) + pairs_unexamined_with_record
    graph_pairs: set[frozenset[str]] = set()
    try:
        from .cross_drawing import build_cross_drawing_graph

        graph_pairs = {
            frozenset(pair)
            for pair in build_cross_drawing_graph(db, run_id).candidate_pairs()
        }
    except Exception:  # pragma: no cover - graph is an optional projection
        graph_pairs = set()
    # The V2 router also admits the independently derived, subject-bounded
    # shared-section sibling pairs. They are real candidate pairs even though the
    # stored graph does not contain an edge for them, so a planned sibling pair
    # must not be misreported as "not eligible".
    candidate_pairs_total = len(
        graph_pairs | {frozenset(pair) for pair in planned_pairs}
    )
    return {
        "count": len(items),
        "by_outcome": by_outcome,
        "by_state": by_state,
        "by_kind": by_kind,
        "items": items,
        # Honest pair coverage: a relationship edge only made a pair eligible for
        # investigation. Pairs with no shared comparable subject were never
        # planned and are reported as not eligible, never as "compared, no issue".
        "pair_coverage": {
            "candidate_pairs_total": candidate_pairs_total,
            "planned_pair_requirements": planned_requirement_count,
            "planned_pairs": len(planned_pairs),
            "pairs_compared": pairs_compared,
            "pairs_refused": pairs_refused,
            "pairs_unexamined": pairs_unexamined,
            "pairs_not_eligible": max(
                0, candidate_pairs_total - len(planned_pairs)
            ),
        },
    }


def _observation_summary(db: Database, vrids: list[str]) -> dict:
    """Count persisted model observations even when no finding was admitted."""
    if not vrids:
        return {
            "count": 0,
            "by_type": {},
            "by_validation_status": {},
            "requires_further_inspection": 0,
        }
    placeholders = ",".join("?" for _ in vrids)
    rows = db.conn.execute(
        f"SELECT observation_type, validation_status, COUNT(*) n "
        f"FROM visual_observations WHERE visual_run_id IN ({placeholders}) "
        f"GROUP BY observation_type, validation_status",
        tuple(vrids),
    ).fetchall()
    by_type: dict[str, int] = {}
    by_status: dict[str, int] = {}
    total = 0
    for row in rows:
        n = int(row["n"])
        total += n
        by_type[str(row["observation_type"])] = (
            by_type.get(str(row["observation_type"]), 0) + n
        )
        by_status[str(row["validation_status"])] = (
            by_status.get(str(row["validation_status"]), 0) + n
        )
    try:
        flagged = int(
            db.conn.execute(
                f"SELECT COUNT(*) n FROM visual_observations "
                f"WHERE visual_run_id IN ({placeholders}) "
                f"AND requires_further_inspection = 1",
                tuple(vrids),
            ).fetchone()["n"]
        )
    except sqlite3.OperationalError:
        # Pre-migration database: fall back to the status projection only.
        flagged = sum(
            n for status, n in by_status.items()
            if status not in {
                "validated",
                "validated_coordinate_approximate",
                "short_label_localized_supported",
            }
        )
    return {
        "count": total,
        "by_type": by_type,
        "by_validation_status": by_status,
        "requires_further_inspection": flagged,
    }


def _durable_questions(db: Database, run_id: str) -> dict:
    """The complete V2 question ledger (read-only; no row is invented)."""
    try:
        exists = db.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='v2_questions'"
        ).fetchone()
    except sqlite3.OperationalError:  # pragma: no cover - defensive
        exists = None
    if exists is None:
        return {"available": False, "total": 0, "items": []}
    items = [
        json.loads(row["payload_json"] or "{}")
        for row in db.conn.execute(
            "SELECT payload_json FROM v2_questions WHERE run_id = ? "
            "ORDER BY question_id",
            (run_id,),
        )
    ]
    return {"available": True, "total": len(items), "items": items}


def _inventory(db: Database, run_id: str) -> dict:
    """The complete input/page inventory for a run (read-only projection).

    Offline Core 2 adds occurrence-level accountability: every selected input
    (including duplicates, unsupported files, corrupt/encrypted PDFs and
    zero-page PDFs) is listed with its own disposition. The legacy content/page
    fields are preserved for existing consumers; the ``reconciliation`` object
    and per-input records are the authoritative occurrence-level projection.
    """
    from .input_accountability import reconcile_inputs

    # Deterministic pick: the primary identity row for the file's first page. The
    # index normally keeps one row per page; the explicit ORDER BY makes the
    # projection order-independent if a future migration ever stores more than one.
    from .identity_guard import effective_identity

    identities: dict[str, object] = {}
    for row in db.conn.execute(
        "SELECT * FROM drawing_identities WHERE run_id = ? "
        "ORDER BY page_uid, confidence DESC, rowid",
        (run_id,),
    ):
        identities.setdefault(row["page_uid"], effective_identity(row))

    reconciliation = reconcile_inputs(db, run_id)
    page_states = reconciliation["page_states"]
    unique_total = sum(page_states.values())
    unique_processed = sum(
        n for state, n in page_states.items() if state in _PROCESSED_PAGE_STATES
    )
    run_file_states = db.count_run_files_by_status(run_id)
    run_files = db.get_run_files(run_id)
    run_file_by_id = {int(row["run_file_id"]): row for row in run_files}
    evidence_status = {
        str(row["page_uid"]): str(row["status"])
        for row in db.get_run_pages(run_id)
    }

    if reconciliation["authoritative"]:
        files: list[dict] = []
        duplicate_by_input = {
            item["input_id"]: item.get("content_duplicate_of_input_id")
            for item in reconciliation["inputs"]
        }
        for item in reconciliation["inputs"]:
            pages = item["pages"]
            first_uid = pages[0]["page_uid"] if pages else None
            identity = identities.get(first_uid) if first_uid else None
            statuses = [
                evidence_status.get(str(page["page_uid"]), page["status"])
                for page in pages
            ]
            run_file = run_file_by_id.get(int(item.get("run_file_id") or -1))
            files.append({
                "input_id": item["input_id"],
                "rel_path": item["rel_path"],
                "kind": item["kind"],
                "input_status": item["status"],
                # Existing consumers read `status`; keep the registered-file state
                # for supported PDFs while `disposition` is the Core 2 authority.
                "status": (
                    str(run_file["status"]) if run_file is not None else item["status"]
                ),
                "disposition": item["disposition"],
                "reason": item["reason"],
                "content_duplicate_of_input_id": item.get(
                    "content_duplicate_of_input_id"
                ),
                "error": item["reason"],
                "page_count": int(item["page_count"]),
                "pages_discovered": int(item["pages_discovered"]),
                "pages_registered": int(item["pages_registered"]),
                "pages_processed": int(item["pages_processed"]),
                "pages_failed": int(item["pages_failed"]),
                "drawing_identifier": identity["full_identifier"] if identity else None,
                "identity_agreement": identity["agreement"] if identity else None,
                "needs_alternative": PAGE_ALTERNATIVE_REQUIRED in statuses,
                "pages": [
                    {
                        "page_index": int(page["page_index"]),
                        "page_uid": page["page_uid"],
                        "status": statuses[index],
                        "disposition": page["disposition"],
                        "reused": bool(page["reused"]),
                        "reason": page.get("reason"),
                    }
                    for index, page in enumerate(pages)
                ],
                "duplicate_of_known_input": bool(
                    duplicate_by_input.get(item["input_id"])
                ),
            })
        total_pages = int(reconciliation["discovered_pdf_pages"])
        processed_pages = int(reconciliation["input_processed_pages"])
        failed_pages = int(reconciliation["input_failed_pages"])
        alternative_pages = sum(
            1
            for file in files
            for page in file["pages"]
            if page["status"] == PAGE_ALTERNATIVE_REQUIRED
        )
        total_files = int(reconciliation["selected_occurrences"])
    else:
        # Explicit legacy fallback for a pre-v18 run. No occurrence row exists,
        # so no duplicate/unsupported disposition is invented.
        files = []
        for row in db.get_run_files(run_id):
            pages = db.get_run_pages_for_file(int(row["run_file_id"]))
            first_uid = pages[0]["page_uid"] if pages else None
            identity = identities.get(first_uid) if first_uid else None
            page_statuses = [p["status"] for p in pages]
            files.append({
                "input_id": f"legacy-{row['run_file_id']}",
                "rel_path": row["rel_path"],
                "kind": "pdf",
                "status": row["status"],
                "disposition": (
                    "processed" if row["status"] == "extracted" else "pending"
                ),
                "reason": row["first_error"],
                "content_duplicate_of_input_id": None,
                "error": row["first_error"],
                "page_count": int(row["page_count"] or len(pages)),
                "pages_discovered": int(row["page_count"] or len(pages)),
                "pages_registered": len(pages),
                "pages_processed": sum(
                    1 for s in page_statuses
                    if s in (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED)
                ),
                "pages_failed": page_statuses.count(PAGE_FAILED),
                "drawing_identifier": identity["full_identifier"] if identity else None,
                "identity_agreement": identity["agreement"] if identity else None,
                "needs_alternative": PAGE_ALTERNATIVE_REQUIRED in page_statuses,
                "pages": [
                    {
                        "page_index": int(p["page_index"]),
                        "page_uid": p["page_uid"],
                        "status": p["status"],
                        "disposition": (
                            "processed"
                            if p["status"] in (PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED)
                            else p["status"]
                        ),
                        "reused": bool(p["reused"]),
                        "reason": None,
                    }
                    for p in pages
                ],
                "duplicate_of_known_input": False,
            })
        total_files = len(files)
        total_pages = unique_total
        processed_pages = unique_processed
        failed_pages = int(page_states.get(PAGE_FAILED, 0))
        alternative_pages = int(page_states.get(PAGE_ALTERNATIVE_REQUIRED, 0))

    return {
        "inventory_version": "2.0.0",
        "occurrence_authoritative": bool(reconciliation["authoritative"]),
        "total_files": total_files,
        "total_pages": total_pages,
        "processed_pages": processed_pages,
        "incomplete_pages": max(0, total_pages - processed_pages),
        "alternative_required_pages": alternative_pages,
        "failed_pages": failed_pages,
        "unique_evidence_pages": unique_total,
        "unique_processed_pages": unique_processed,
        "page_states": page_states,
        "file_states": run_file_states,
        "files": files,
        "reconciliation": reconciliation,
    }


#: Page statuses whose extraction reached a terminal, accounted state. A page that
#: is pending/processing/failed is deliberately *not* counted as processed.
_PROCESSED_PAGE_STATES = frozenset({PAGE_EXTRACTED, PAGE_ALTERNATIVE_REQUIRED})


def _durable_v2_projection(db: Database, run_id: str) -> dict | None:
    """Read-only durable V2 facts used when the mode event is incomplete.

    The analysis-mode event is the *selection/outcome* record, but a failed pass
    historically left the earlier selection event as the latest row (no execution
    status, zero unresolved questions). The durable ledger is the authoritative
    task/question state and is read here without creating, migrating or writing
    anything. A missing ledger returns ``None`` (never an invented success).
    """
    try:
        row = db.conn.execute(
            "SELECT status, paused, stopped, last_error "
            "FROM v2_orchestration_runs WHERE run_id = ?",
            (run_id,),
        ).fetchone()
    except sqlite3.OperationalError:
        return None
    if row is None:
        return None
    status = str(row["status"] or "")
    paused = bool(row["paused"])
    stopped = bool(row["stopped"])
    task_states: dict[str, int] = {}
    plan_digest = None
    try:
        plan = db.conn.execute(
            "SELECT plan_digest FROM v2_orchestration_runs WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        plan_digest = str(plan["plan_digest"]) if plan is not None else None
        for count_row in db.conn.execute(
            "SELECT status, COUNT(*) n FROM v2_requirement_results "
            "WHERE run_id = ? AND plan_digest = ? GROUP BY status",
            (run_id, plan_digest),
        ):
            task_states[str(count_row["status"])] = int(count_row["n"] or 0)
    except sqlite3.OperationalError:
        task_states = {}
    open_questions: list[dict] = []
    unresolved_mandatory = 0
    unresolved_advisory = 0
    try:
        for q_row in db.conn.execute(
            "SELECT payload_json FROM v2_questions WHERE run_id = ? "
            "AND status = 'open' ORDER BY question_id LIMIT 200",
            (run_id,),
        ):
            try:
                payload = json.loads(q_row["payload_json"] or "{}")
            except (TypeError, ValueError):
                payload = {}
            if not isinstance(payload, dict):
                payload = {}
            payload.setdefault("status", "open")
            open_questions.append(payload)
            origin = str(payload.get("origin") or "")
            if origin in ADVISORY_QUESTION_ORIGINS:
                unresolved_advisory += 1
            else:
                unresolved_mandatory += 1
    except sqlite3.OperationalError:
        pass
    return {
        "status": status,
        "paused": paused,
        "stopped": stopped,
        "last_error": str(row["last_error"] or "") or None,
        "task_states": task_states,
        "open_questions": open_questions,
        "unresolved_mandatory": unresolved_mandatory,
        "unresolved_advisory": unresolved_advisory,
    }


#: Provider names that are local-only by construction. A row from one of these
#: is never evidence of external transmission.
_V1_LOCAL_PROVIDERS = frozenset({"", "null", "none", "deterministic"})
#: Local scripted test doubles (DEV-only). They are local and never live.
_V1_SCRIPTED_PROVIDERS = frozenset({"scripted_fixture", "scripted"})


def _v1_visual_projection(db: Database, run_id: str) -> dict:
    """Read-only V1 visual-execution and provider-accounting projection.

    The persisted ``visual_runs``/``visual_tasks``/``visual_coverage`` and
    ``visual_model_responses`` rows are the authority. A configured provider name
    is never treated as proof of use, and a completed detection stage is never
    treated as proof that the later full visual pass succeeded.

    The projection is additive and is exposed under ``analysis_mode.v1`` so the
    Results view and both PDF reports read one source instead of re-deriving
    status. It adds no table, migration or provider call.
    """
    empty_accounting = {
        "available": False,
        "scope": "v1_visual_runs",
        "provider_rows": [],
        "provider_names": [],
        "configured": False,
        "attempted_external": False,
        "used_external": False,
        "external_provider_responses": 0,
        "external_ok_responses": 0,
        "external_parsed_ok_responses": 0,
        "http_status_counts": {},
        "local_refused_provider_responses": 0,
        "scripted_provider_responses": 0,
        "unclassified_provider_responses": 0,
        "total_provider_responses": 0,
    }
    try:
        visual_rows = db.conn.execute(
            "SELECT * FROM visual_runs WHERE run_id = ? "
            "ORDER BY COALESCE(started_at, ''), visual_run_id",
            (run_id,),
        ).fetchall()
    except sqlite3.OperationalError:
        return {
            "available": False,
            "execution_status": "unknown",
            "full_visual": {"available": False},
            "provider_state": "unknown",
            "provider_accounting": dict(empty_accounting),
        }

    full_rows = [
        row
        for row in visual_rows
        if str(_row_get(row, "phase") or "").strip().lower() == "full"
    ]
    latest_full = full_rows[-1] if full_rows else None

    accounting_available = True
    try:
        provider_rows = [
            dict(row)
            for row in db.conn.execute(
                "SELECT r.provider AS provider, r.transport_status AS transport_status, "
                "r.http_status AS http_status, r.ok AS ok, r.parsed_ok AS parsed_ok, "
                "COUNT(*) AS count FROM visual_model_responses r "
                "JOIN visual_runs v ON v.visual_run_id = r.visual_run_id "
                "WHERE v.run_id = ? "
                "GROUP BY r.provider, r.transport_status, r.http_status, r.ok, r.parsed_ok "
                "ORDER BY r.provider, r.transport_status, r.http_status, r.ok, r.parsed_ok",
                (run_id,),
            ).fetchall()
        ]
    except sqlite3.OperationalError:
        provider_rows = []
        accounting_available = False

    def _provider_name(row: Mapping[str, Any]) -> str:
        return str(row.get("provider") or "").strip().lower()

    def _is_scripted(row: Mapping[str, Any]) -> bool:
        return _provider_name(row) in _V1_SCRIPTED_PROVIDERS

    def _is_local_refusal(row: Mapping[str, Any]) -> bool:
        return (
            _provider_name(row) not in _V1_LOCAL_PROVIDERS
            and not _is_scripted(row)
            and row.get("http_status") is None
            and str(row.get("transport_status") or "").strip().lower() == "refused"
        )

    def _is_external(row: Mapping[str, Any]) -> bool:
        return (
            _provider_name(row) not in _V1_LOCAL_PROVIDERS
            and not _is_scripted(row)
            and not _is_local_refusal(row)
            and (
                row.get("http_status") is not None
                or str(row.get("transport_status") or "").strip().lower()
                not in ("refused", "")
            )
        )

    external_responses = 0
    local_refusals = 0
    scripted_responses = 0
    external_ok = 0
    external_parsed_ok = 0
    http_status_counts: dict[str, int] = {}
    for row in provider_rows:
        count = int(row.get("count") or 0)
        if _is_external(row):
            external_responses += count
            if row.get("ok"):
                external_ok += count
            if row.get("parsed_ok"):
                external_parsed_ok += count
            if row.get("http_status") is not None:
                key = str(row.get("http_status"))
                http_status_counts[key] = http_status_counts.get(key, 0) + count
        elif _is_local_refusal(row):
            local_refusals += count
        elif _is_scripted(row):
            scripted_responses += count
    total_responses = sum(int(row.get("count") or 0) for row in provider_rows)
    unclassified_responses = max(
        0, total_responses - external_responses - local_refusals - scripted_responses
    )
    provider_names = sorted(
        {
            str(row.get("provider") or "")
            for row in provider_rows
            if str(row.get("provider") or "").strip()
        }
    )
    configured = any(
        bool(_row_get(row, "is_live"))
        or str(_row_get(row, "provider") or "").strip().lower()
        not in (_V1_LOCAL_PROVIDERS | _V1_SCRIPTED_PROVIDERS)
        for row in visual_rows
    )

    task_counts: dict[str, int] = {}
    coverage_counts: dict[str, int] = {}
    failure_reasons: list[str] = []
    if latest_full is not None:
        vrid = str(_row_get(latest_full, "visual_run_id") or "")
        try:
            task_counts = {
                str(row["status"]): int(row["n"])
                for row in db.conn.execute(
                    "SELECT status, COUNT(*) AS n FROM visual_tasks "
                    "WHERE visual_run_id = ? GROUP BY status",
                    (vrid,),
                ).fetchall()
            }
        except sqlite3.OperationalError:
            task_counts = {}
        try:
            coverage_counts = {
                str(row["status"]): int(row["n"])
                for row in db.conn.execute(
                    "SELECT status, COUNT(*) AS n FROM visual_coverage "
                    "WHERE visual_run_id = ? AND scope_kind = 'page' GROUP BY status",
                    (vrid,),
                ).fetchall()
            }
        except sqlite3.OperationalError:
            coverage_counts = {}
        try:
            for row in db.conn.execute(
                "SELECT DISTINCT error_type, message FROM visual_task_errors "
                "WHERE visual_run_id = ? ORDER BY error_type, message LIMIT 5",
                (vrid,),
            ).fetchall():
                error_type = str(row["error_type"] or "").strip()
                message = str(row["message"] or "").strip()
                label = ": ".join(part for part in (error_type, message) if part)
                if label:
                    failure_reasons.append(label)
        except sqlite3.OperationalError:
            failure_reasons = []

    tasks_total = sum(task_counts.values())
    tasks_completed = int(task_counts.get("completed") or 0)
    tasks_failed = int(task_counts.get("failed") or 0)
    tasks_skipped = int(task_counts.get("skipped") or 0)
    tasks_cancelled = int(task_counts.get("cancelled") or 0)
    tasks_pending = int(task_counts.get("pending") or 0)
    tasks_running = int(task_counts.get("running") or 0)
    pages_total = sum(coverage_counts.values())
    pages_full = int(coverage_counts.get("full") or 0)
    pages_partial = int(coverage_counts.get("partial") or 0)
    pages_failed = int(coverage_counts.get("failed") or 0) + int(
        coverage_counts.get("incomplete_unreadable") or 0
    )
    pages_not_covered = int(coverage_counts.get("not_covered") or 0)
    pages_not_full = max(0, pages_total - pages_full)

    execution_status = "not_started"
    if latest_full is not None:
        raw_status = str(_row_get(latest_full, "status") or "").strip().lower()
        if raw_status == "completed":
            if tasks_failed or pages_failed:
                execution_status = "completed_with_failures"
            elif tasks_total == 0 and pages_total == 0:
                # A completed pass with no task and no page coverage is not
                # evidence of success. Report it as unconfirmable instead.
                execution_status = "unknown"
            elif pages_total == 0 or pages_not_full:
                execution_status = "completed_with_limits"
            else:
                execution_status = "completed"
        elif raw_status == "completed_with_failures":
            execution_status = "completed_with_failures"
        elif raw_status in ("failed", "error"):
            execution_status = "failed"
        elif raw_status in ("stopped", "cancelled"):
            execution_status = "stopped"
        elif raw_status == "interrupted":
            execution_status = "interrupted"
        elif raw_status in ("paused", "pausing", "pause_requested"):
            execution_status = "paused"
        elif raw_status in ("running", "queued"):
            execution_status = "running"
        else:
            execution_status = "unknown"

    latest_provider = (
        str(_row_get(latest_full, "provider") or "").strip().lower()
        if latest_full is not None
        else ""
    )
    if external_responses > 0:
        provider_state = "external_confirmed"
    elif local_refusals > 0:
        provider_state = "attempted_refused_locally"
    elif scripted_responses > 0:
        provider_state = "scripted_local"
    elif unclassified_responses > 0:
        provider_state = "unknown"
    elif latest_full is None:
        provider_state = "no_visual_pass"
    elif latest_provider in _V1_LOCAL_PROVIDERS:
        provider_state = "offline_local"
    elif latest_provider in _V1_SCRIPTED_PROVIDERS:
        provider_state = "offline_local"
    elif not accounting_available:
        provider_state = "unknown"
    elif configured:
        provider_state = "configured_not_invoked"
    else:
        provider_state = "unknown"

    full_visual = {
        "available": latest_full is not None,
        "visual_run_id": (
            str(_row_get(latest_full, "visual_run_id") or "")
            if latest_full is not None
            else None
        ),
        "phase": "full",
        "status": (
            str(_row_get(latest_full, "status") or "").strip().lower()
            if latest_full is not None
            else "not_started"
        ),
        "provider": (
            str(_row_get(latest_full, "provider") or "")
            if latest_full is not None
            else None
        ),
        "model": (
            str(_row_get(latest_full, "model") or "")
            if latest_full is not None
            else None
        ),
        "is_live": bool(_row_get(latest_full, "is_live"))
        if latest_full is not None
        else False,
        "started_at": (
            _row_get(latest_full, "started_at") if latest_full is not None else None
        ),
        "completed_at": (
            _row_get(latest_full, "completed_at") if latest_full is not None else None
        ),
        "task_counts": dict(sorted(task_counts.items())),
        "tasks_total": tasks_total,
        "tasks_completed": tasks_completed,
        "tasks_failed": tasks_failed,
        "tasks_skipped": tasks_skipped,
        "tasks_cancelled": tasks_cancelled,
        "tasks_pending": tasks_pending,
        "tasks_running": tasks_running,
        "page_coverage": dict(sorted(coverage_counts.items())),
        "pages_total": pages_total,
        "pages_full": pages_full,
        "pages_partial": pages_partial,
        "pages_failed": pages_failed,
        "pages_not_covered": pages_not_covered,
        "pages_not_full": pages_not_full,
        "failure_reasons": failure_reasons,
    }
    accounting = dict(empty_accounting)
    accounting.update(
        {
            "available": bool(accounting_available and (provider_rows or visual_rows)),
            "provider_rows": provider_rows,
            "provider_names": provider_names,
            "configured": bool(configured),
            "attempted_external": bool(external_responses or local_refusals),
            "used_external": bool(external_responses),
            "external_provider_responses": int(external_responses),
            "external_ok_responses": int(external_ok),
            "external_parsed_ok_responses": int(external_parsed_ok),
            "http_status_counts": dict(sorted(http_status_counts.items())),
            "local_refused_provider_responses": int(local_refusals),
            "scripted_provider_responses": int(scripted_responses),
            "unclassified_provider_responses": int(unclassified_responses),
            "total_provider_responses": int(total_responses),
        }
    )
    return {
        "available": bool(visual_rows),
        "execution_status": execution_status,
        "full_visual": full_visual,
        "provider_state": provider_state,
        "provider_accounting": accounting,
    }


def _v1_visual_coverage_limitations(v1: Mapping[str, Any] | None) -> tuple[str, ...]:
    """Explicit engineering-gap text for a failed/incomplete V1 visual pass.

    Only a *recorded full visual pass that is not complete* produces a gap. A run
    with no full visual pass keeps its existing detection coverage; a successful
    full pass adds nothing. This is the contract-level reason the Results coverage
    card and the PDFs cannot claim full coverage for a failed visual scope.
    """
    if not isinstance(v1, Mapping):
        return ()
    full = v1.get("full_visual")
    if not isinstance(full, Mapping) or not full.get("available"):
        return ()
    status = str(v1.get("execution_status") or "")
    tasks_total = int(full.get("tasks_total") or 0)
    tasks_failed = int(full.get("tasks_failed") or 0)
    pages_total = int(full.get("pages_total") or 0)
    pages_failed = int(full.get("pages_failed") or 0)
    pages_not_full = int(full.get("pages_not_full") or 0)
    if status == "completed_with_failures":
        detail = f"{tasks_failed} of {tasks_total} task(s) failed"
        if pages_failed:
            detail += f" and {pages_failed} page(s) failed"
        elif pages_not_full:
            detail += f" and {pages_not_full} page(s) were not fully analyzed"
        return (
            "Visual analysis pass completed with failures: "
            + detail
            + "; engineering coverage is partial for that scope",
        )
    if status == "failed":
        return (
            "Visual analysis pass failed before a complete result; engineering "
            "coverage is partial for that scope",
        )
    if status == "stopped":
        return (
            "Visual analysis pass was stopped; engineering coverage is partial "
            "until it is resumed and completed",
        )
    if status == "interrupted":
        return (
            "Visual analysis pass was interrupted; engineering coverage is partial "
            "until it is resumed and completed",
        )
    if status == "paused":
        return (
            "Visual analysis pass is paused; engineering coverage is partial until "
            "it is resumed and completed.",
        )
    if status == "running":
        return (
            "Visual analysis pass is still running; engineering coverage is partial",
        )
    if status == "completed_with_limits":
        return (
            "Visual analysis pass did not analyze every page ("
            f"{pages_not_full} of {pages_total} page(s) not fully analyzed); "
            "engineering coverage is partial for that scope",
        )
    if status == "unknown":
        return (
            "Visual analysis execution state cannot be confirmed from persisted "
            "records; engineering coverage cannot be reported as complete",
        )
    return ()


def _v2_uncertain_external_requests(v2_record: Mapping[str, Any]) -> int:
    """Count only *external provider* requests whose dispatch is uncertain.

    A deferred V2 task (for example missing local visual evidence) is local
    work, never a possibly-transmitted external request. The durable provider
    accounting is authoritative when present; a legacy record without it falls
    back to the explicit ``uncertain`` task state, which the V2 ledger defines as
    an external paid request whose outcome is unknown.
    """

    usage = v2_record.get("provider_usage")
    if isinstance(usage, Mapping) and "unresolved_uncertain_requests" in usage:
        try:
            return max(0, int(usage.get("unresolved_uncertain_requests") or 0))
        except (TypeError, ValueError):
            return 0
    states = v2_record.get("task_states")
    if isinstance(states, Mapping):
        try:
            return max(0, int(states.get("uncertain") or 0))
        except (TypeError, ValueError):
            return 0
    return 0


def _analysis_mode_projection(db: Database, run_id: str) -> dict:
    """The run's explicit analysis mode and (for V2) its honest coverage.

    A run with no recorded mode is V1 and reports ``recorded=False`` â€” the
    default is never presented as if the operator had selected it. For a V2 run
    the recorded coverage/completeness and unresolved question count are surfaced
    so the workspace can present a *partial* engineering review truthfully. This
    is a read-only projection over the append-only ``run_events`` record; it adds
    no new source of truth.
    """
    from .v2_analysis_mode import (
        ANALYSIS_MODE_V1,
        normalize_analysis_mode,
        recorded_analysis_mode,
        recorded_provider_authorization,
        recorded_provider_fixture,
    )

    record = recorded_analysis_mode(db, run_id)
    if record is None:
        return {
            "mode": ANALYSIS_MODE_V1,
            "recorded": False,
            "pipeline_versions": {},
            "v2": None,
            "v1": _v1_visual_projection(db, run_id),
        }
    # Derive the mode from the record already fetched (no second run_events scan).
    try:
        mode = normalize_analysis_mode(record.get("mode"))
    except Exception:  # pragma: no cover - defensive
        mode = str(record.get("mode") or ANALYSIS_MODE_V1)
    v2 = None
    if mode != ANALYSIS_MODE_V1:
        # Durable across a fixture-less replay: see ``recorded_provider_fixture``.
        fixture = recorded_provider_fixture(db, run_id)
        authorization = recorded_provider_authorization(db, run_id)
        durable = _durable_v2_projection(db, run_id)
        durable_status = str((durable or {}).get("status") or "") or None
        mapped_durable = {
            "planned": "not_started",
            "running": "running",
            "pausing": "pause_requested",
            "paused": "paused",
            "stopped": "stopped",
            "cancelled": "stopped",
            "error": "failed",
            "completed": "completed",
            "insufficient": "completed",
        }.get(durable_status or "")
        record_status = str(record.get("execution_status") or "") or None
        # A recorded failure/stop is an explicit operator outcome and wins. A
        # *terminal durable* state then wins over a stale `paused`/`running` mode
        # event left behind when a resumed pass was terminated: the ledger is the
        # authoritative task state, so a resumed-and-finished run must not keep
        # showing the pause that preceded it.
        durable_terminal = durable_status in {
            "completed", "insufficient", "error", "stopped", "cancelled",
        }
        explicit_outcome = record_status in {"failed", "stopped"}
        if explicit_outcome:
            execution_status = record_status
        elif durable_status == "error":
            execution_status = "failed"
        elif durable_terminal:
            execution_status = mapped_durable
        else:
            execution_status = record_status or mapped_durable
        stale_record = bool(durable_terminal and not explicit_outcome)
        durable_mandatory = int((durable or {}).get("unresolved_mandatory") or 0)
        durable_advisory = int((durable or {}).get("unresolved_advisory") or 0)
        record_mandatory = int(record.get("unresolved_mandatory") or 0)
        if stale_record:
            unresolved_mandatory = durable_mandatory
            unresolved_advisory = durable_advisory
        else:
            unresolved_mandatory = max(record_mandatory, durable_mandatory)
            unresolved_advisory = max(
                int(record.get("unresolved_advisory") or 0), durable_advisory
            )
        record_questions = [dict(q) for q in (record.get("open_questions") or [])]
        open_questions = record_questions or list((durable or {}).get("open_questions") or [])
        task_states = dict((durable or {}).get("task_states") or {})
        pending_tasks = int(task_states.get("pending", 0) or 0)
        running_tasks = int(task_states.get("running", 0) or 0)
        failed_tasks = int(task_states.get("failed", 0) or 0)
        if record.get("engineering_complete") is not None and not stale_record:
            engineering_complete = bool(record.get("engineering_complete"))
        else:
            engineering_complete = bool(
                durable_status == "completed"
                and unresolved_mandatory == 0
                and pending_tasks == 0
                and running_tasks == 0
                and failed_tasks == 0
            )
        if execution_status == "failed":
            engineering_complete = False
        if record.get("partial_coverage") is not None and not stale_record:
            partial_coverage = bool(record.get("partial_coverage"))
        else:
            partial_coverage = not engineering_complete
        v2 = {
            "execution_status": execution_status,
            "engineering_complete": engineering_complete,
            "partial_coverage": partial_coverage,
            "failure_reason": (
                record.get("failure_reason")
                or (durable or {}).get("last_error")
            ),
            "durable_status": durable_status,
            "durable_paused": bool((durable or {}).get("paused")),
            "durable_stopped": bool((durable or {}).get("stopped")),
            "task_states": task_states,
            "pending_tasks": pending_tasks,
            "running_tasks": running_tasks,
            "failed_tasks": failed_tasks,
            # The V2 pass's own comparison accounting (records inserted /
            # deduplicated and their outcomes). This is the V2 execution record,
            # distinct from the combined current-comparison projection below:
            # a V2 row that restates a V1 claim is attached to the canonical row
            # as provenance and is never counted twice.
            "comparisons": dict(record.get("comparisons") or {}),
            "provider_live": bool(record.get("provider_live")),
            "live_requests": int(record.get("live_requests") or 0),
            "provider_usage": dict(record.get("provider_usage") or {}),
            # Provider-reported cost of the measured reads, distinct from the
            # conservative peak upper bound below. Both cover *all* executed
            # passes (a ready-only replay of the last pass would under-report).
            "measured_cost_usd": record.get("measured_cost_usd"),
            "estimated_cost_usd": record.get("estimated_cost_usd"),
            "unresolved_mandatory": unresolved_mandatory,
            "unresolved_advisory": unresolved_advisory,
            "open_questions": open_questions,
            # Honest provenance: a DEV offline fixture (no external request) versus
            # a live provider. A synthetic-fixture finding must never be mistaken
            # for a real provider finding in a normal user project.
            "provider_fixture": dict(fixture) if isinstance(fixture, dict) else None,
            # The content-bound live authorization that admitted any external
            # transmission (None when the run transmitted nothing).
            "provider_authorization": (
                dict(authorization) if isinstance(authorization, dict) else None
            ),
        }
    return {
        "mode": mode,
        "recorded": True,
        "pipeline_versions": dict(record.get("pipeline_versions") or {}),
        "v2": v2,
        # V1 visual execution/provider accounting. It is never mixed into the V2
        # ledger projection; a V2 run keeps its own durable authority.
        "v1": _v1_visual_projection(db, run_id) if mode == ANALYSIS_MODE_V1 else None,
    }


def _detection_coverage_projection(
    db: Database,
    run_id: str,
    *,
    native_comparison: Mapping[str, Any] | None,
    native_stale: bool,
    phase3_findings: int,
    evidence_incompatible: bool = False,
    results_stale: bool = False,
    visual_gap_limitations: tuple[str, ...] = (),
    locale: str = "is",
) -> dict:
    """Read-only projection of the genuine detection coverage.

    This reuses :func:`analysis_coverage.build_coverage_summary` rather than
    inventing a second coverage model. A refused/deferred native comparison is an
    explicit engineering gap and makes the projected rules ``partial``; a failed
    detection pass or missing native check can never be reported as complete.

    ``results_stale`` extends the same rule to the V2 projection: a stored
    comparison or finding that cannot be confirmed against current, matching
    evidence is an engineering gap, not a completed result.

    ``visual_gap_limitations`` carries a recorded *full visual pass* that did not
    complete. It is a coverage gap even when the deterministic detection stage
    completed, so a V1 run with three failed visual tasks can never retain a
    "complete engineering rules" claim.
    """
    try:
        from .analysis_coverage import build_coverage_summary
    except Exception:  # pragma: no cover - defensive
        return {"available": False, "reason": "coverage module unavailable"}
    det = db.conn.execute(
        "SELECT status FROM detection_runs WHERE run_id = ? "
        "ORDER BY COALESCE(completed_at, started_at, '') DESC, rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    task_complete = bool(det is not None and str(det["status"]) == DET_COMPLETED)
    status = str((native_comparison or {}).get("status") or "")
    if native_comparison is not None:
        has_comparison = (
            int(native_comparison.get("pairs_considered") or 0) > 0
            or int(native_comparison.get("cross_view_pairs_admitted") or 0) > 0
            or int(native_comparison.get("cross_revision_pairs_admitted") or 0) > 0
            or int(
                native_comparison.get("duplicate_submission_pairs_admitted") or 0
            )
            > 0
            or int(
                native_comparison.get("grid_correspondence_pairs_admitted") or 0
            )
            > 0
            or int(
                native_comparison.get("project_property_pairs_admitted") or 0
            )
            > 0
        )
        no_subject_gap = (
            not has_comparison
            and int(
                native_comparison.get("related_page_pairs_without_subject") or 0
            )
            > 0
        )
        rules_complete = bool(
            not native_stale
            and not evidence_incompatible
            and not results_stale
            and status == "completed"
            and not no_subject_gap
            and int(native_comparison.get("pairs_refused") or 0) == 0
            # A failed, stopped or interrupted same-sheet cross-view pass is an
            # explicit engineering gap. The page-level pass may have completed,
            # but complete native engineering coverage cannot be claimed.
            and cross_view_engineering_gap(native_comparison) is None
            and int(native_comparison.get("cross_view_pairs_refused") or 0) == 0
            and int(native_comparison.get("cross_view_refusal_events") or 0) == 0
            and int(native_comparison.get("cross_view_quarantined_candidates") or 0)
            == 0
            and cross_revision_engineering_gap(native_comparison) is None
            and int(
                native_comparison.get("cross_revision_quarantined_candidates") or 0
            )
            == 0
            # A failed duplicate-submission pass or a refused duplicate pair
            # leaves a genuine correspondence unproven. It is an engineering gap,
            # not agreement.
            and duplicate_submission_engineering_gap(native_comparison) is None
            and int(
                native_comparison.get("duplicate_submission_pairs_refused") or 0
            )
            == 0
            # A failed grid-correspondence pass or a refused grid candidate is a
            # genuine coverage gap, not agreement.
            and grid_correspondence_engineering_gap(native_comparison) is None
            and int(
                native_comparison.get("grid_correspondence_pairs_refused") or 0
            )
            == 0
            # A project-scope conflict or an incompatible explicit-property
            # candidate is a coverage gap, not agreement.
            and project_property_engineering_gap(native_comparison) is None
            and int(native_comparison.get("project_property_incompatible_comparisons") or 0)
            == 0
        )
        additional = (
            int(native_comparison.get("advisory_candidates") or 0)
            + int(native_comparison.get("cross_view_findings_inserted") or 0)
            + int(native_comparison.get("cross_view_findings_refreshed") or 0)
            + int(
                native_comparison.get("duplicate_submission_findings_inserted") or 0
            )
            + int(
                native_comparison.get("duplicate_submission_findings_refreshed") or 0
            )
            + int(
                native_comparison.get("project_property_findings_inserted") or 0
            )
            + int(
                native_comparison.get("project_property_findings_refreshed") or 0
            )
            if not native_stale and status == "completed"
            else 0
        )
    else:
        # The feature was disabled for this run: no native comparison gap exists,
        # but stale derived evidence or an unconfirmable V2 result still prevents
        # a completed engineering claim.
        rules_complete = not evidence_incompatible and not results_stale
        additional = 0
    visual_gap = bool(visual_gap_limitations)
    engineering_complete = bool(task_complete and rules_complete and not visual_gap)
    try:
        from .detection import (
            _cross_revision_coverage_limitations,
            _cross_view_coverage_limitations,
            _duplicate_submission_coverage_limitations,
            _grid_correspondence_coverage_limitations,
            _project_property_coverage_limitations,
            _view_reference_coverage_limitations,
        )
    except Exception:  # pragma: no cover - defensive
        def _cross_view_coverage_limitations(_status):
            return ()

        def _cross_revision_coverage_limitations(_status):
            return ()

        def _duplicate_submission_coverage_limitations(_status):
            return ()

        def _view_reference_coverage_limitations(_status):
            return ()

        def _grid_correspondence_coverage_limitations(_status):
            return ()

        def _project_property_coverage_limitations(_status):
            return ()
    summary = build_coverage_summary(
        db,
        run_id,
        task_complete=task_complete,
        engineering_rules="complete" if engineering_complete else "partial",
        findings_total=int(phase3_findings),
        additional_reportable_findings=additional,
        extra_limitations=(
            _cross_view_coverage_limitations(
                dict(native_comparison) if native_comparison is not None else None
            )
            + _cross_revision_coverage_limitations(
                dict(native_comparison) if native_comparison is not None else None
            )
            + _view_reference_coverage_limitations(
                dict(native_comparison) if native_comparison is not None else None
            )
            + _duplicate_submission_coverage_limitations(
                dict(native_comparison) if native_comparison is not None else None
            )
            + _grid_correspondence_coverage_limitations(
                dict(native_comparison) if native_comparison is not None else None
            )
            + _project_property_coverage_limitations(
                dict(native_comparison) if native_comparison is not None else None
            )
            + tuple(str(text) for text in visual_gap_limitations if str(text).strip())
        ),
        locale=locale,
    )
    payload = summary.to_dict()
    payload["native_comparison_considered"] = native_comparison is not None
    payload["native_comparison_complete"] = rules_complete
    payload["visual_pass_complete"] = not visual_gap
    payload["visual_pass_limitations"] = [
        str(text) for text in visual_gap_limitations if str(text).strip()
    ]
    payload["v2_results_stale"] = bool(results_stale)
    return payload


def _collect_page_uids(value: Any) -> set[str]:
    """Collect every explicitly recorded ``page_uid`` from a finding payload."""

    found: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, Mapping):
            for key, item in node.items():
                if key == "page_uid" and item:
                    text = str(item)
                    if text:
                        found.add(text)
                else:
                    walk(item)
        elif isinstance(node, (list, tuple)):
            for item in node:
                walk(item)

    walk(value)
    return found


def _finding_is_ocr_assisted(f: Mapping[str, Any]) -> bool:
    """A local, deterministic OCR-corroborated finding (never a provider call)."""
    return (
        f.get("producer") == PRODUCER_V1_OCR_ASSISTED
        or f.get("origin") == "v1_ocr_assisted_comparison"
    )


def _finding_is_native_deterministic(f: Mapping[str, Any]) -> bool:
    return (
        f.get("producer") == PRODUCER_V1_NATIVE
        or f.get("origin") == "native_dimension_comparison"
    )


def _finding_is_v2_deterministic(f: Mapping[str, Any]) -> bool:
    return (
        f.get("producer") == PRODUCER_V2_DETERMINISTIC
        or f.get("origin") == "v2_deterministic_comparison"
    )


def _finding_is_provider_visual(f: Mapping[str, Any]) -> bool:
    """A genuinely external/provider-origin visual finding.

    Deterministic native, deterministic V2 and local OCR-assisted findings are
    never counted here: the offline workflow must report zero provider-origin
    findings even when a local OCR chain contributed to a deterministic claim.
    """
    if (
        _finding_is_native_deterministic(f)
        or _finding_is_v2_deterministic(f)
        or _finding_is_ocr_assisted(f)
    ):
        return False
    return (
        f.get("producer") == PRODUCER_VISUAL_DISCOVERY
        or f.get("origin") == "visual_discovery"
    )


def _source_freshness(
    db: Database,
    run_id: str,
    run: Mapping[str, Any],
    index: Mapping[str, Mapping[str, Any]],
    *,
    locale: str = "is",
) -> dict:
    """Reconcile the registered source snapshot with the files on disk (read-only).

    The run's ``run_files.sha256`` is the verified snapshot taken at discovery /
    extraction. This guard re-hashes the current files and compares the content,
    not only a timestamp or size. A changed, replaced, removed or unreadable file
    means the stored engineering evidence can no longer be presented as *current*
    confirmation; historical human review is preserved, but is labelled
    historical. Exact page dependencies are derived from the run's own page/file
    index; when no page identity can be established the caller applies a
    conservative all-findings invalidation.
    """
    root_text = str(run["source_root"] or "")
    root = Path(root_text)
    root_available = bool(root_text) and root.is_dir()
    page_by_rel: dict[str, set[str]] = {}
    for page_uid, row in index.items():
        rel = str(row.get("rel_path") or "")
        if rel:
            page_by_rel.setdefault(rel, set()).add(str(page_uid))
    entries: list[dict] = []
    changed: set[str] = set()
    missing: set[str] = set()
    unreadable: set[str] = set()
    #: Registered files whose current content cannot be verified for a reason
    #: other than a confirmed content change (no stored hash, or the root is
    #: inaccessible). These withhold current confirmation but never masquerade
    #: as "changed".
    unverifiable: set[str] = set()
    try:
        run_files = list(db.get_run_files(run_id))
    except sqlite3.OperationalError:
        run_files = []
    for row in run_files:
        rel = str(row["rel_path"] or "")
        expected = str(row["sha256"] or "").upper()
        actual = None
        reason = None
        if not rel:
            status = "unverified"
            reason = "missing_rel_path"
            unverifiable.add(rel)
        elif not root_available:
            # A historical/synthetic run may have no resolvable source root. That
            # is not proof of a content change: report it as unverifiable instead
            # of staling every stored result. A real root with a missing file is
            # still detected below.
            status = "unverified"
            reason = "source_root_unavailable"
            unverifiable.add(rel)
        else:
            path = root / rel
            if not path.exists():
                status = "missing"
                missing.add(rel)
            elif not path.is_file():
                status = "unreadable"
                unreadable.add(rel)
            else:
                try:
                    actual = sha256_file(path).upper()
                except OSError:
                    status = "unreadable"
                    unreadable.add(rel)
                else:
                    if not expected:
                        status = "unverified"
                        reason = "missing_stored_hash"
                        unverifiable.add(rel)
                    elif actual == expected:
                        status = "current"
                    else:
                        status = "changed"
                        changed.add(rel)
        entries.append({
            "rel_path": rel,
            "status": status,
            "reason": reason,
            "expected_sha256": expected or None,
            "actual_sha256": actual,
        })
    affected_pages: set[str] = set()
    for rel in changed | missing | unreadable:
        affected_pages.update(page_by_rel.get(rel, ()))
    is_current = bool(
        root_available
        and not (changed or missing or unreadable or unverifiable)
    )
    # "Stale" is reserved for verified evidence of changed/missing/unreadable
    # content. Inaccessibility is an inability to verify, not proof of change.
    stale = bool(changed or missing or unreadable)
    verification_limited = bool(not is_current and not stale)
    limitations: list[str] = []
    if not root_available:
        limitations.append(CTM.SOURCE_ROOT_UNAVAILABLE().render(locale))
    if changed:
        limitations.append(CTM.SOURCE_CHANGED(n=len(changed)).render(locale))
    if missing:
        limitations.append(CTM.SOURCE_MISSING(n=len(missing)).render(locale))
    if unreadable:
        limitations.append(CTM.SOURCE_UNREADABLE(n=len(unreadable)).render(locale))
    missing_hash = sorted(
        rel for rel in unverifiable
        if any(
            entry["rel_path"] == rel and entry.get("reason") == "missing_stored_hash"
            for entry in entries
        )
    )
    if missing_hash:
        limitations.append(CTM.SOURCE_MISSING_HASH(n=len(missing_hash)).render(locale))
    if verification_limited and root_available:
        limitations.append(CTM.SOURCE_UNVERIFIED(n=len(unverifiable)).render(locale))
    status = (
        "current" if is_current
        else "changed" if changed
        else "missing" if missing
        else "unreadable" if unreadable
        else "unavailable" if not root_available
        else "unverified"
    )
    return {
        "version": "1.1.0",
        "status": status,
        "current": bool(is_current),
        "stale": stale,
        "verification_limited": verification_limited,
        "source_root_available": bool(root_available),
        "checked_files": len(entries),
        "changed_files": sorted(changed),
        "missing_files": sorted(missing),
        "unreadable_files": sorted(unreadable),
        "unverifiable_files": sorted(unverifiable),
        "affected_page_uids": sorted(affected_pages),
        "entries": entries,
        "limitations": limitations,
    }


def _apply_source_freshness_stale(
    items: list[dict],
    freshness: Mapping[str, Any],
) -> int:
    """Mark source-dependent results stale without touching human review state.

    A result is affected when any explicit page identity it carries belongs to a
    changed/missing/unreadable source. A result with no page identity at all is
    conservatively treated as affected while the source is not current, because
    the exact dependency cannot be established.
    """
    if not freshness.get("stale"):
        return 0
    affected = {str(p) for p in freshness.get("affected_page_uids") or ()}
    reason = (
        "source_content_changed"
        if freshness.get("changed_files")
        else "source_missing"
        if freshness.get("missing_files")
        else "source_unreadable"
    )
    marked = 0
    for item in items:
        pages = _collect_page_uids(item.get("evidence"))
        if pages and not (pages & affected):
            continue
        if item.get("machine_stale"):
            # Preserve the earlier machine reason but make the source change
            # explicit: an operator must not see only an abstract comparison
            # claim when the actual cause is a modified drawing.
            item.setdefault(
                "machine_stale_reason_previous", item.get("machine_stale_reason")
            )
        else:
            marked += 1
        item["machine_stale"] = True
        item["machine_stale_reason"] = reason
        item["source_freshness_stale"] = True
        item["current_confirmation"] = False
    return marked


def _apply_source_verification_limit(
    items: list[dict], freshness: Mapping[str, Any]
) -> int:
    """Withhold *current* machine confirmation while verification is impossible.

    This deliberately does not set ``machine_stale``: inaccessibility is not
    evidence that the drawing changed. Human review status and notes are
    untouched, and a later successful verification (same unchanged bytes)
    restores current confirmation because these flags are recomputed, not
    persisted.
    """
    if not freshness.get("verification_limited"):
        return 0
    reason = (
        "source_unavailable"
        if not freshness.get("source_root_available", True)
        else "source_unverified"
    )
    limited = 0
    for item in items:
        item["current_confirmation"] = False
        item["source_verification_limited"] = True
        item["source_verification_reason"] = reason
        limited += 1
    return limited


def build_review_contract(
    db: Database, run_id: str, visual_run_id: str | None = None, *, locale: str = "is"
) -> dict:
    """The complete, versioned Drawing Review workspace data contract.

    ``locale`` (``"is"`` default, ``"en"``) selects the language of texts that are computed on
    demand (coverage sentences, notes, labels) as EV-15B converts them; stored finding text is
    always delivered in Icelandic (`*_is`) with English siblings (`*_en`) when a message exists.
    """
    locale = normalize_locale(locale)
    run = db.get_run(run_id)
    if run is None:
        raise KeyError(f"run not found: {run_id}")
    # CONSTRUCTION REVIEW-5: read-only advisory OCR drawing-body documentary
    # candidates. Computed lazily so this module never imports the OCR runtime at
    # import time, and a legacy/incomplete database yields an explicit limited
    # projection rather than an exception.
    try:
        from .ocr_documentary_evidence import build_ocr_documentary_evidence

        ocr_documentary_evidence = build_ocr_documentary_evidence(
            db, run_id, include_candidates=True
        )
    except Exception:
        ocr_documentary_evidence = None
    # CONSTRUCTION REVIEW-6: the stricter repeat-observation qualification over
    # the advisory candidates. This stays a read-only projection; the actionable
    # reviewer item is the R-D2 finding in the ordinary findings lifecycle.
    try:
        from .ocr_documentary_qualification import (
            build_ocr_documentary_qualification,
        )

        ocr_documentary_qualification = build_ocr_documentary_qualification(
            db, run_id
        )
    except Exception:
        ocr_documentary_qualification = None
    index = page_file_index(db, run_id)
    # One resolver per contract build serves stored finding text and computed group
    # text (EV-15B-2); it never writes and never invents a translation.
    text_resolver = EnglishResolver(db.conn)
    source_freshness = _source_freshness(db, run_id, run, index, locale=locale)
    phase3 = _phase3_findings(db, run_id, index, _latest_detection_id(db, run_id))
    vrids = _visual_run_ids(db, run_id, visual_run_id)
    all_vrids = _all_visual_run_ids(db, run_id, visual_run_id)
    phases = _visual_run_phases(db, run_id, vrids)
    native_comparison = latest_native_dimension_comparison(db, run_id)
    evidence_state = IndexStore(db).evidence_revalidation_state(run_id)
    evidence_revalidation_pages = sorted(
        page for page, entry in evidence_state.items() if entry["stale"]
    )
    evidence_incompatible = bool(evidence_revalidation_pages)
    current_index_row = db.conn.execute(
        "SELECT digest FROM index_run_meta WHERE run_id = ?", (run_id,)
    ).fetchone()
    current_index_digest = (
        str(current_index_row["digest"] or "") if current_index_row is not None else ""
    )
    native_stale_index = bool(
        native_comparison
        and current_index_digest
        and native_comparison.get("index_digest") != current_index_digest
    )
    native_stale_version = bool(
        native_comparison
        and native_comparison.get("version") != NATIVE_DIMENSION_COMPARISON_VERSION
    )
    native_stale = native_stale_index or native_stale_version or evidence_incompatible
    native_projection = (
        dict(native_comparison) if isinstance(native_comparison, Mapping) else None
    )
    if native_projection is not None:
        native_projection["current_index_digest"] = current_index_digest or None
        native_projection["stale_index"] = native_stale_index
        native_projection["stale_version"] = native_stale_version
        native_projection["stale_evidence"] = evidence_incompatible
        native_projection["evidence_revalidation_pages"] = len(
            evidence_revalidation_pages
        )
        native_projection["cross_view_engineering_gap"] = (
            cross_view_engineering_gap(native_projection)
        )
    provider_vrids = [
        v
        for v in vrids
        if phases.get(v)
        not in (V2_COMPARISON_PHASE, NATIVE_DIMENSION_COMPARISON_PHASE)
    ]
    latest_visual_run_id = provider_vrids[-1] if provider_vrids else None
    native_vrids = _native_comparison_run_ids(db, run_id, visual_run_id)
    finding_vrids = vrids + native_vrids
    if evidence_incompatible:
        # No stored V1 comparison container can confirm a current engineering
        # result while its derived evidence is awaiting revalidation, even if no
        # comparison event was recorded by the old application.
        latest_native_visual_run_id = None
    elif native_comparison is None:
        latest_native_visual_run_id = native_vrids[-1] if native_vrids else None
    elif native_stale:
        # The stored pass predates the current index or integration version; it
        # confirms nothing about the current evidence.
        latest_native_visual_run_id = None
    elif (
        native_comparison.get("status")
        == NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED
    ):
        latest_native_visual_run_id = (
            str(native_comparison.get("visual_run_id") or "")
            or (native_vrids[-1] if native_vrids else None)
        )
    else:
        # A deferred/failed pass confirms nothing from an older comparison run.
        latest_native_visual_run_id = None
    finding_phases = _visual_run_phases(db, run_id, finding_vrids)
    coverage, uncertainty, analysis = _coverage_and_uncertainty(
        db, run_id, provider_vrids
    )
    inventory = _inventory(db, run_id)
    schema_version, audit_available = _review_schema_state(db)
    notes = [
        "Phase 3 deterministic findings and Phase 4 visual findings are kept "
        "distinct; a visual finding is a machine inference, not human approval.",
        "Evidence locations are exact only when their geometry is from the "
        "native PDF text layer; model-estimated positions are approximate.",
        "Coverage counts inspection work completed, not every possible discrepancy.",
    ]
    if not audit_available:
        notes.append(
            "This database predates schema v8: the append-only review_events audit "
            "table does not exist. Persisted review status/note values are shown, "
            "but no historical event history is available and none is fabricated. "
            "Run the explicit 'upgrade-database' operation to enable audit history."
        )
    analysis_mode = _analysis_mode_projection(db, run_id)
    v1_projection = analysis_mode.get("v1")
    v1_visual_gap_limitations = _v1_visual_coverage_limitations(v1_projection)
    v2_visual_run_id = _v2_materialization_run_id(db, run_id)
    (
        comparison_run_id,
        comparison_run_ids,
        comparison_deterministic,
        comparison_deterministic_ids,
    ) = _v2_comparison_materialization(db, run_id)
    if analysis_mode.get("v2") is not None:
        analysis_mode["v2"]["visual_run_id"] = v2_visual_run_id
        analysis_mode["v2"]["comparison_run_id"] = comparison_run_id
        analysis_mode["v2"]["comparison_run_ids"] = comparison_run_ids
    comparisons = _comparisons(
        db,
        run_id,
        all_vrids,
        index=index,
        stale_native_visual_run_ids=(
            set(native_vrids)
            - ({latest_native_visual_run_id} if latest_native_visual_run_id else set())
        ),
        evidence_state=evidence_state,
    )
    # A changed/removed source invalidates derived results that depend on it. This
    # is applied before the current-signature set is computed so a stale compare
    # can never corroborate a finding as current.
    source_stale_comparisons = _apply_source_freshness_stale(
        comparisons["items"], source_freshness
    )
    source_verification_limited_comparisons = _apply_source_verification_limit(
        comparisons["items"], source_freshness
    )
    for item in comparisons["items"]:
        item["reason_en"] = _computed_english(item.get("reason"), text_resolver)
    _refresh_comparison_counts(comparisons)
    current_v2_signatures: set[tuple] = set()
    for item in comparisons["items"]:
        if (
            item.get("comparison_kind") != V2_COMPARISON_KIND
            or item.get("machine_stale")
        ):
            continue
        signature = _comparison_claim_signature(item)
        if signature is not None:
            current_v2_signatures.add(signature)
    visual = _visual_findings(
        db,
        run_id,
        finding_vrids,
        index,
        latest_visual_run_id,
        latest_native_visual_run_id,
        finding_phases,
        evidence_state=evidence_state,
        current_v2_signatures=current_v2_signatures,
    )
    findings = phase3 + visual
    english_text = _attach_english_text(db, findings, resolver=text_resolver)
    source_stale_findings = _apply_source_freshness_stale(findings, source_freshness)
    source_verification_limited_findings = _apply_source_verification_limit(
        findings, source_freshness
    )
    # PHASE 3A: read-only previous-decision projection. It is computed once per
    # contract build, never writes a review row, and the contract passes its
    # already-projected findings so this projection shares the exact
    # `machine_stale`/`review_status` semantics of the rest of the contract.
    carry_plan = plan_previous_decisions(
        db,
        run_id,
        current_findings=findings,
        source_freshness=source_freshness,
    )
    for finding in findings:
        finding["previous_decision"] = carry_plan.decision_for(
            finding.get("kind"), finding.get("fingerprint")
        )
    # Occurrence traceability: a finding is tied to every selected occurrence
    # whose shared page evidence carries it. Identical-content duplicates remain
    # distinct inputs while the evidence itself is reused.
    page_to_inputs: dict[str, set[str]] = {}
    for file in inventory.get("files") or []:
        for page in file.get("pages") or []:
            uid = str(page.get("page_uid") or "")
            if uid:
                page_to_inputs.setdefault(uid, set()).add(str(file["input_id"]))
    for finding in findings:
        ids: set[str] = set()
        for uid in _collect_page_uids(finding.get("evidence")):
            ids.update(page_to_inputs.get(uid, ()))
        finding["input_occurrences"] = sorted(ids)
        finding["source_input_ids"] = sorted(ids)
    # CONSTRUCTION REVIEW-9: a read-only distinct-issue projection and a
    # source-document role classification. Neither changes any finding, review
    # event, evidence row, comparison or rule; no source file is excluded.
    document_roles = build_document_roles(db, run_id)
    inventory["document_roles"] = document_roles.get("files", [])
    inventory["document_role_summary"] = document_roles.get("summary", {})
    inventory["document_role_limitations"] = document_roles.get("limitations", [])
    inventory["document_role_version"] = SOURCE_DOCUMENT_ROLE_VERSION
    inventory["limitations"] = list(inventory.get("limitations") or []) + list(
        document_roles.get("limitations") or []
    )
    issue_projection = build_issue_groups(db, run_id, findings, document_roles)
    # EV-15B-2: additive English siblings for the read-time group text. The group
    # title/summary may be a stored finding text or a message rendered during this
    # build; ``_computed_english`` resolves both and leaves None where neither
    # exists (never a fabricated sentence).
    for group in issue_projection.get("groups") or []:
        if not isinstance(group, dict):
            continue
        group["title_en"] = _computed_english(group.get("title_is"), text_resolver)
        group["summary_en"] = _computed_english(
            group.get("summary_is"), text_resolver
        )
        group["subject_en"] = _computed_english(
            group.get("subject_is"), text_resolver
        )
        group["package_context_en"] = _computed_english(
            group.get("package_context_is"), text_resolver
        )
        scope = group.get("scope")
        if isinstance(scope, dict) and scope.get("note_is"):
            scope["note_en"] = _computed_english(scope.get("note_is"), text_resolver)
    v2_comparisons_stale = any(
        item.get("machine_stale")
        for item in comparisons["items"]
        if item.get("comparison_kind") == V2_COMPARISON_KIND
    )
    v2_findings_stale = any(
        f.get("producer") == PRODUCER_V2_DETERMINISTIC and f.get("machine_stale")
        for f in visual
    )
    v2_results_stale = bool(v2_comparisons_stale or v2_findings_stale)
    if analysis_mode.get("v2") is not None:
        if evidence_incompatible or v2_results_stale:
            # The recorded V2 pass may have completed historically, but its
            # current projected results are not a completed engineering result.
            analysis_mode["v2"]["engineering_complete"] = False
            analysis_mode["v2"]["partial_coverage"] = True
            analysis_mode["v2"]["stale_evidence"] = evidence_incompatible
            analysis_mode["v2"]["stale_results"] = True
    if source_freshness.get("stale"):
        notes.append(CTM.SOURCE_STALE_WARNING().render(locale))
        notes.extend(source_freshness.get("limitations") or [])
    elif source_freshness.get("verification_limited"):
        notes.append(CTM.SOURCE_VERIFICATION_WARNING().render(locale))
        notes.extend(source_freshness.get("limitations") or [])
    detection_coverage = _detection_coverage_projection(
        db,
        run_id,
        native_comparison=native_comparison,
        native_stale=native_stale,
        phase3_findings=len(phase3),
        evidence_incompatible=evidence_incompatible,
        results_stale=v2_results_stale or bool(source_freshness.get("stale")),
        visual_gap_limitations=v1_visual_gap_limitations,
        locale=locale,
    )
    # Adaptive Engine-1: the persisted plan/outcome is a read-only projection.
    # A run that predates the layer has no plan and says so explicitly; a missing
    # plan is never presented as a complete adaptive review.
    persisted_adaptive_plan = latest_adaptive_plan(db, run_id)
    adaptive_projection = adaptive_contract_projection(persisted_adaptive_plan)
    adaptive_limitations = plan_limitations_for_contract(
        persisted_adaptive_plan, locale=locale, english_resolver=text_resolver
    )
    detection_coverage = dict(detection_coverage)
    detection_coverage["adaptive_analysis"] = adaptive_projection
    if adaptive_limitations:
        cov_limitations = list(detection_coverage.get("limitations") or [])
        cov_limitations.extend(adaptive_limitations)
        detection_coverage["limitations"] = list(dict.fromkeys(cov_limitations))
    if not adaptive_projection.get("available"):
        notes.append(CTM.ADAPTIVE_NO_PLAN().render(locale))
    if source_freshness.get("stale"):
        detection_coverage = dict(detection_coverage)
        detection_coverage["overall_status"] = "partially_analyzed"
        detection_coverage["source_freshness_stale"] = True
        cov_limitations = list(detection_coverage.get("limitations") or [])
        cov_limitations.append(CTM.SOURCE_STALE_COVERAGE().render(locale))
        detection_coverage["limitations"] = list(dict.fromkeys(cov_limitations))
    elif source_freshness.get("verification_limited"):
        detection_coverage = dict(detection_coverage)
        detection_coverage["source_verification_limited"] = True
        cov_limitations = list(detection_coverage.get("limitations") or [])
        cov_limitations.append(CTM.SOURCE_VERIFICATION_COVERAGE().render(locale))
        detection_coverage["limitations"] = list(dict.fromkeys(cov_limitations))
    if native_comparison is not None:
        coverage = dict(coverage)
        cross_view_findings = int(
            native_comparison.get("cross_view_findings_inserted") or 0
        ) + int(native_comparison.get("cross_view_findings_refreshed") or 0)
        cross_view_refusal_events = int(
            native_comparison.get("cross_view_refusal_events") or 0
        )
        cross_view_refused = int(
            native_comparison.get("cross_view_pairs_refused") or 0
        )
        coverage["native_dimension_comparison"] = {
            "status": native_comparison.get("status"),
            "version": native_comparison.get("version"),
            "engineering_complete": bool(
                not native_stale
                and native_comparison.get("status") == "completed"
                and not (
                    int(native_comparison.get("pairs_considered") or 0) <= 0
                    and int(
                        native_comparison.get("cross_view_pairs_admitted") or 0
                    )
                    <= 0
                    and int(
                        native_comparison.get("cross_revision_pairs_admitted") or 0
                    )
                    <= 0
                    and int(
                        native_comparison.get(
                            "related_page_pairs_without_subject"
                        )
                        or 0
                    )
                    > 0
                )
                and int(native_comparison.get("pairs_refused") or 0) == 0
                and cross_view_engineering_gap(native_comparison) is None
                and cross_view_refused == 0
                and cross_view_refusal_events == 0
                and cross_revision_engineering_gap(native_comparison) is None
                and int(
                    native_comparison.get("cross_revision_quarantined_candidates")
                    or 0
                )
                == 0
                and int(
                    native_comparison.get(
                        "view_reference_subject_pairs_refused"
                    )
                    or 0
                )
                == 0
                and native_comparison.get("view_reference_status")
                not in ("failed", "evidence_stale")
                and grid_correspondence_engineering_gap(native_comparison) is None
                and int(
                    native_comparison.get("grid_correspondence_pairs_refused")
                    or 0
                )
                == 0
                and project_property_engineering_gap(native_comparison) is None
            ),
            "stale_index": native_stale_index,
            "stale_version": native_stale_version,
            "stale_evidence": evidence_incompatible,
            "pairs_considered": int(
                native_comparison.get("pairs_considered") or 0
            ),
            "engineering_gap_reason": native_comparison.get(
                "engineering_gap_reason"
            )
            or (
                "no_comparable_subjects"
                if native_comparison.get("status") == "completed"
                and int(native_comparison.get("pairs_considered") or 0) <= 0
                and int(
                    native_comparison.get("cross_view_pairs_admitted") or 0
                )
                <= 0
                and int(
                    native_comparison.get("cross_revision_pairs_admitted") or 0
                )
                <= 0
                and int(
                    native_comparison.get(
                        "related_page_pairs_without_subject"
                    )
                    or 0
                )
                > 0
                else None
            ),
            "pairs_admitted": int(native_comparison.get("pairs_admitted") or 0),
            "pairs_refused": int(native_comparison.get("pairs_refused") or 0),
            "pairs_suppressed_by_subject_anchor": int(
                native_comparison.get("pairs_suppressed_by_subject_anchor") or 0
            ),
            "subject_pages_covered": int(
                native_comparison.get("subject_pages_covered") or 0
            ),
            "pair_selection": native_comparison.get("pair_selection"),
            "refusal_counts": dict(
                native_comparison.get("refusal_counts") or {}
            ),
            "advisory_candidates": int(
                native_comparison.get("advisory_candidates") or 0
            ),
            "cross_view_status": native_comparison.get("cross_view_status"),
            "cross_view_engineering_gap": cross_view_engineering_gap(
                native_comparison
            ),
            "cross_view_version": native_comparison.get("cross_view_version"),
            "cross_view_pages_considered": int(
                native_comparison.get("cross_view_pages_considered") or 0
            ),
            "cross_view_pairs_considered": int(
                native_comparison.get("cross_view_pairs_considered") or 0
            ),
            "cross_view_pairs_admitted": int(
                native_comparison.get("cross_view_pairs_admitted") or 0
            ),
            "cross_view_pairs_refused": cross_view_refused,
            "cross_view_refusal_events": cross_view_refusal_events,
            "cross_view_distinct_views": int(
                native_comparison.get("cross_view_distinct_views") or 0
            ),
            "cross_view_view_pairs_considered": int(
                native_comparison.get("cross_view_view_pairs_considered") or 0
            ),
            "cross_view_view_pairs_admitted": int(
                native_comparison.get("cross_view_view_pairs_admitted") or 0
            ),
            "cross_view_property_comparisons_considered": int(
                native_comparison.get("cross_view_property_comparisons_considered")
                or 0
            ),
            "cross_view_property_comparisons_admitted": int(
                native_comparison.get("cross_view_property_comparisons_admitted")
                or 0
            ),
            "cross_view_quarantined_candidates": int(
                native_comparison.get("cross_view_quarantined_candidates") or 0
            ),
            "cross_view_limited": bool(
                cross_view_engineering_gap(native_comparison) is not None
                or cross_view_refused
                or cross_view_refusal_events
                or int(
                    native_comparison.get("cross_view_quarantined_candidates") or 0
                )
            ),
            "cross_view_equal_comparisons": int(
                native_comparison.get("cross_view_equal_comparisons") or 0
            ),
            "cross_view_different_comparisons": int(
                native_comparison.get("cross_view_different_comparisons") or 0
            ),
            "cross_view_incompatible_comparisons": int(
                native_comparison.get("cross_view_incompatible_comparisons") or 0
            ),
            "cross_view_findings": cross_view_findings,
            "cross_view_refusal_counts": dict(
                native_comparison.get("cross_view_refusal_counts") or {}
            ),
            "cross_view_reason": native_comparison.get("cross_view_reason"),
            "cross_revision_status": native_comparison.get("cross_revision_status"),
            "cross_revision_engineering_gap": cross_revision_engineering_gap(
                native_comparison
            ),
            "cross_revision_version": native_comparison.get(
                "cross_revision_version"
            ),
            "cross_revision_pairs_considered": int(
                native_comparison.get("cross_revision_pairs_considered") or 0
            ),
            "cross_revision_pairs_admitted": int(
                native_comparison.get("cross_revision_pairs_admitted") or 0
            ),
            "cross_revision_pairs_refused": int(
                native_comparison.get("cross_revision_pairs_refused") or 0
            ),
            "cross_revision_pairs_suppressed_by_subject_anchor": int(
                native_comparison.get(
                    "cross_revision_pairs_suppressed_by_subject_anchor"
                )
                or 0
            ),
            "cross_revision_equal_comparisons": int(
                native_comparison.get("cross_revision_equal_comparisons") or 0
            ),
            "cross_revision_different_comparisons": int(
                native_comparison.get("cross_revision_different_comparisons") or 0
            ),
            "cross_revision_incompatible_comparisons": int(
                native_comparison.get("cross_revision_incompatible_comparisons")
                or 0
            ),
            "cross_revision_findings": int(
                native_comparison.get("cross_revision_findings_inserted") or 0
            )
            + int(native_comparison.get("cross_revision_findings_refreshed") or 0),
            "cross_revision_quarantined_candidates": int(
                native_comparison.get("cross_revision_quarantined_candidates") or 0
            ),
            "cross_revision_refusal_counts": dict(
                native_comparison.get("cross_revision_refusal_counts") or {}
            ),
            "cross_revision_reason": native_comparison.get(
                "cross_revision_reason"
            ),
            "cross_revision_limited": bool(
                cross_revision_engineering_gap(native_comparison) is not None
                or int(native_comparison.get("cross_revision_pairs_refused") or 0)
                or int(
                    native_comparison.get("cross_revision_quarantined_candidates")
                    or 0
                )
            ),
            "view_reference_status": native_comparison.get(
                "view_reference_status"
            ),
            "view_reference_version": native_comparison.get(
                "view_reference_version"
            ),
            "view_reference_reason": native_comparison.get(
                "view_reference_reason"
            ),
            "view_reference_subject_pairs_considered": int(
                native_comparison.get(
                    "view_reference_subject_pairs_considered"
                )
                or 0
            ),
            "view_reference_subject_pairs_admitted": int(
                native_comparison.get("view_reference_subject_pairs_admitted")
                or 0
            ),
            "view_reference_subject_pairs_refused": int(
                native_comparison.get("view_reference_subject_pairs_refused")
                or 0
            ),
            "view_reference_refusal_counts": dict(
                native_comparison.get("view_reference_refusal_counts") or {}
            ),
            "view_reference_limited": bool(
                native_comparison.get("view_reference_status")
                not in ("completed", "not_applicable")
                or int(
                    native_comparison.get(
                        "view_reference_subject_pairs_refused"
                    )
                    or 0
                )
            ),
            # CONSTRUCTION REVIEW-1: cross-page grid-axis-span correspondence.
            # A confirmed correspondence is type-level evidence, not a physical
            # grid-line instance and not engineering sign-off.
            "grid_correspondence_status": native_comparison.get(
                "grid_correspondence_status"
            ),
            "grid_correspondence_engineering_gap": (
                grid_correspondence_engineering_gap(native_comparison)
            ),
            "grid_correspondence_version": native_comparison.get(
                "grid_correspondence_version"
            ),
            "grid_correspondence_reason": native_comparison.get(
                "grid_correspondence_reason"
            ),
            "grid_correspondence_systems_confirmed": int(
                native_comparison.get("grid_correspondence_systems_confirmed") or 0
            ),
            "grid_correspondence_value_agreement_systems_confirmed": int(
                native_comparison.get(
                    "grid_correspondence_value_agreement_systems_confirmed"
                )
                or 0
            ),
            "grid_correspondence_value_independent_systems_confirmed": int(
                native_comparison.get(
                    "grid_correspondence_value_independent_systems_confirmed"
                )
                or 0
            ),
            "grid_correspondence_value_independent": bool(
                int(
                    native_comparison.get(
                        "grid_correspondence_value_independent_systems_confirmed"
                    )
                    or 0
                )
                > 0
            ),
            "grid_correspondence_page_pairs_confirmed": int(
                native_comparison.get("grid_correspondence_page_pairs_confirmed")
                or 0
            ),
            "grid_correspondence_pairs_considered": int(
                native_comparison.get("grid_correspondence_pairs_considered") or 0
            ),
            "grid_correspondence_pairs_admitted": int(
                native_comparison.get("grid_correspondence_pairs_admitted") or 0
            ),
            "grid_correspondence_value_independent_pairs_admitted": int(
                native_comparison.get(
                    "grid_correspondence_value_independent_pairs_admitted"
                )
                or 0
            ),
            "grid_correspondence_pairs_with_value_difference": int(
                native_comparison.get(
                    "grid_correspondence_pairs_with_value_difference"
                )
                or 0
            ),
            "grid_correspondence_pairs_refused": int(
                native_comparison.get("grid_correspondence_pairs_refused") or 0
            ),
            "grid_correspondence_distinct_axis_pairs": int(
                native_comparison.get("grid_correspondence_distinct_axis_pairs")
                or 0
            ),
            "grid_correspondence_equal_comparisons": int(
                native_comparison.get("grid_correspondence_equal_comparisons") or 0
            ),
            "grid_correspondence_different_comparisons": int(
                native_comparison.get(
                    "grid_correspondence_different_comparisons"
                )
                or 0
            ),
            "grid_correspondence_incompatible_comparisons": int(
                native_comparison.get(
                    "grid_correspondence_incompatible_comparisons"
                )
                or 0
            ),
            "grid_correspondence_findings": int(
                native_comparison.get("grid_correspondence_findings_inserted")
                or 0
            )
            + int(
                native_comparison.get("grid_correspondence_findings_refreshed")
                or 0
            ),
            "grid_correspondence_refusal_counts": dict(
                native_comparison.get("grid_correspondence_refusal_counts") or {}
            ),
            "grid_correspondence_correspondence_contract_version": (
                native_comparison.get(
                    "grid_correspondence_correspondence_contract_version"
                )
            ),
            "grid_correspondence_limited": bool(
                grid_correspondence_engineering_gap(native_comparison) is not None
                or int(
                    native_comparison.get("grid_correspondence_pairs_refused")
                    or 0
                )
            ),
            "project_property_status": native_comparison.get(
                "project_property_status"
            ),
            "project_property_version": native_comparison.get(
                "project_property_version"
            ),
            "project_property_reason": native_comparison.get(
                "project_property_reason"
            ),
            "project_property_engineering_gap": (
                project_property_engineering_gap(native_comparison)
            ),
            "project_property_limited": bool(
                project_property_engineering_gap(native_comparison) is not None
                or native_comparison.get("project_property_limited")
            ),
            "project_property_pages_total": int(
                native_comparison.get("project_property_pages_total") or 0
            ),
            "project_property_pages_resolved": int(
                native_comparison.get("project_property_pages_resolved") or 0
            ),
            "project_property_pages_unresolved": int(
                native_comparison.get("project_property_pages_unresolved") or 0
            ),
            "project_property_pages_conflict": int(
                native_comparison.get("project_property_pages_conflict") or 0
            ),
            "project_property_scopes": int(
                native_comparison.get("project_property_scopes") or 0
            ),
            "project_property_project_numbers": list(
                native_comparison.get("project_property_project_numbers") or []
            ),
            "project_property_identity_conflicts": int(
                native_comparison.get("project_property_identity_conflicts") or 0
            ),
            "project_property_candidate_pages": int(
                native_comparison.get("project_property_candidate_pages") or 0
            ),
            "project_property_pages_read": int(
                native_comparison.get("project_property_pages_read") or 0
            ),
            "project_property_readings": int(
                native_comparison.get("project_property_readings") or 0
            ),
            "project_property_subjects": int(
                native_comparison.get("project_property_subjects") or 0
            ),
            "project_property_pairs_considered": int(
                native_comparison.get("project_property_pairs_considered") or 0
            ),
            "project_property_pairs_admitted": int(
                native_comparison.get("project_property_pairs_admitted") or 0
            ),
            "project_property_equal_comparisons": int(
                native_comparison.get("project_property_equal_comparisons") or 0
            ),
            "project_property_different_comparisons": int(
                native_comparison.get("project_property_different_comparisons")
                or 0
            ),
            "project_property_incompatible_comparisons": int(
                native_comparison.get("project_property_incompatible_comparisons")
                or 0
            ),
            "project_property_unpaired_subjects": int(
                native_comparison.get("project_property_unpaired_subjects") or 0
            ),
            "project_property_findings": int(
                native_comparison.get("project_property_findings") or 0
            ),
            "project_property_same_page_conflicts": int(
                native_comparison.get("project_property_same_page_conflicts") or 0
            ),
            "project_property_identity_findings": int(
                native_comparison.get("project_property_identity_findings") or 0
            ),
            "project_property_findings_inserted": int(
                native_comparison.get("project_property_findings_inserted") or 0
            ),
            "project_property_findings_refreshed": int(
                native_comparison.get("project_property_findings_refreshed") or 0
            ),
            "project_property_refusal_counts": dict(
                native_comparison.get("project_property_refusal_counts") or {}
            ),
            "reason": native_comparison.get("reason"),
        }
    observation_summary = _observation_summary(db, provider_vrids)
    durable_questions = _durable_questions(db, run_id)
    if analysis_mode.get("v2") and not analysis_mode["v2"]["engineering_complete"]:
        notes.append(
            "This run used the opt-in V2 engineering analysis mode and its coverage "
            "is PARTIAL: mandatory questions remain unresolved. That is not a "
            "completed engineering review; each finding still requires human review."
        )
    if analysis_mode.get("v2") and analysis_mode["v2"].get("provider_fixture"):
        notes.append(
            "This run was produced with a DEV offline provider fixture (synthetic "
            "responses; no external provider was contacted). Its findings are "
            "test/synthetic in provenance and must not be read as findings from a "
            "live model."
        )
    if analysis_mode.get("v2") and analysis_mode["v2"].get("provider_authorization"):
        notes.append(
            "This run performed a live V2 provider analysis under an explicit, "
            "content-bound operator authorization recorded on the run "
            "(provider_authorization). The authorization binds the transmitted "
            "source identities; the original PDFs and project database remain local."
        )
    if comparisons["count"]:
        notes.append(
            "Completed cross-drawing comparisons are reported separately from "
            "findings: an equal outcome is a performed comparison, not an "
            "inconsistency finding, and a different outcome remains an advisory "
            "candidate requiring human review."
        )
        if comparison_run_ids:
            if comparison_deterministic:
                notes.append(
                    "The persisted V2 comparisons were materialized "
                    "deterministically in visual run(s) "
                    f"{', '.join(comparison_run_ids)}; no external AI visual "
                    "read or provider dispatch is implied by that comparison-run "
                    "identity."
                )
            elif comparison_deterministic_ids:
                notes.append(
                    "The persisted V2 comparisons are stored in visual run(s) "
                    f"{', '.join(comparison_run_ids)}. Deterministic comparison "
                    "container(s) "
                    f"{', '.join(comparison_deterministic_ids)} imply no external "
                    "AI visual read; provider/live provenance for the remaining "
                    "container(s) is reported separately."
                )
            elif (
                comparison_run_id
                and comparison_run_id != v2_visual_run_id
            ) or len(comparison_run_ids) > 1:
                notes.append(
                    "The persisted V2 comparisons are stored in visual run(s) "
                    f"{', '.join(comparison_run_ids)}; provider/live provenance "
                    "is reported separately and this comparison-run identity does "
                    "not by itself imply a provider call."
                )
    elif observation_summary["count"]:
        notes.append(
            "Model observations are persisted and visible, but no supported "
            "cross-drawing comparison was admitted from them. This is not evidence "
            "that the drawings agree."
        )
    if native_comparison is not None:
        native_status = str(native_comparison.get("status") or "")
        if native_stale:
            if evidence_incompatible:
                notes.append(
                    f"{len(evidence_revalidation_pages)} page(s) carry derived "
                    "engineering evidence from an older evidence-admission "
                    "interpretation. Those findings are shown stale and the stored "
                    "comparison is not a current engineering check until the pages "
                    "are revalidated."
                )
            else:
                notes.append(
                    "The stored native type-level comparison predates the current "
                    "index or integration version. Its findings are shown stale and "
                    "it is not treated as a current engineering check."
                )
        elif native_status == NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED:
            cross_view_gap = cross_view_engineering_gap(native_comparison)
            if cross_view_gap:
                cross_view_reason = str(
                    native_comparison.get("cross_view_reason") or ""
                ).strip()
                if cross_view_gap == "failed":
                    notes.append(
                        "Same-sheet cross-view comparison FAILED"
                        + (
                            f" ({cross_view_reason})"
                            if cross_view_reason
                            else ""
                        )
                        + ". Complete native engineering coverage cannot be "
                        "claimed for this run. Comparisons and findings persisted "
                        "before the failure remain visible and require human "
                        "review; re-run the analysis to complete the cross-view "
                        "review."
                    )
                else:
                    notes.append(
                        "Same-sheet cross-view comparison did not complete "
                        f"(status {cross_view_gap})"
                        + (f": {cross_view_reason}" if cross_view_reason else "")
                        + ". Engineering coverage is partial; the pass must be "
                        "resumed or re-run before it can be considered complete."
                    )
            if int(native_comparison.get("pairs_considered") or 0) == 0:
                notes.append(
                    "No explicitly marked type-level column subject with a "
                    "persisted shared-mark relationship was present, so no native "
                    "type-level comparison was admitted. This is not evidence that "
                    "the drawings agree."
                )
            else:
                notes.append(
                    "Native type-level dimension comparisons were performed "
                    "deterministically by ordinary V1 analysis over already-indexed "
                    "native evidence (no provider, OCR or visual job). The subject is "
                    "the explicitly printed element mark, property and measurement "
                    "direction; a type is not a physical instance. Equality is a "
                    "completed comparison, not a finding; a difference is an advisory "
                    "candidate requiring human review and is not a confirmed design "
                    "defect."
                )
            refused = sum(
                int(v) for v in (native_comparison.get("refusal_counts") or {}).values()
            )
            if refused:
                notes.append(
                    f"{refused} native type-level candidate comparison(s) were "
                    "refused because revision, project or current-source evidence "
                    "was missing, ambiguous or different. A refusal is not "
                    "agreement, produced no finding, and leaves engineering "
                    "coverage partial."
                )
            cross_view_admitted = int(
                native_comparison.get("cross_view_pairs_admitted") or 0
            )
            cross_view_different = int(
                native_comparison.get("cross_view_different_comparisons") or 0
            )
            cross_view_refusals = int(
                native_comparison.get("cross_view_refusal_events") or 0
            )
            cross_view_quarantined = int(
                native_comparison.get("cross_view_quarantined_candidates") or 0
            )
            if cross_view_admitted:
                notes.append(
                    f"{cross_view_admitted} same-sheet cross-view pair(s) were "
                    "compared deterministically because one explicit element mark "
                    "resolved to two independently identified views on the same "
                    "drawing. This is a type-level comparison, not a physical "
                    "instance match; "
                    + (
                        f"{cross_view_different} difference(s) were reported as "
                        "advisory candidates requiring human review."
                        if cross_view_different
                        else "no difference was found in the admitted pairs."
                    )
                )
            other_cross_view_refusals = max(
                0, cross_view_refusals - cross_view_quarantined
            )
            if other_cross_view_refusals:
                notes.append(
                    f"{other_cross_view_refusals} same-sheet cross-view "
                    "candidate(s) were refused because the view membership, "
                    "scale or reading was missing or ambiguous. A refusal "
                    "produced no finding and leaves the native engineering "
                    "coverage partial."
                )
            if cross_view_quarantined:
                notes.append(
                    f"{cross_view_quarantined} same-sheet cross-view candidate(s) "
                    "were preserved but quarantined by the chain extractor "
                    "(for example a missing printed column-class note or a "
                    "missing explicit millimetre declaration). Quarantined "
                    "evidence is not compared and produced no finding, but it is "
                    "not absent evidence: the affected engineering coverage is "
                    "partial and requires review."
                )
            cross_revision_gap = cross_revision_engineering_gap(native_comparison)
            if cross_revision_gap:
                notes.append(
                    "Cross-revision comparison did not complete "
                    f"(status {cross_revision_gap}). Engineering coverage is "
                    "partial; no completed cross-revision review is claimed."
                )
            cross_revision_admitted = int(
                native_comparison.get("cross_revision_pairs_admitted") or 0
            )
            cross_revision_different = int(
                native_comparison.get("cross_revision_different_comparisons") or 0
            )
            if cross_revision_admitted:
                notes.append(
                    f"{cross_revision_admitted} cross-revision type-level pair(s) "
                    "were compared because both pages carry the same explicit "
                    "printed drawing number, distinct explicit revisions and the "
                    "same value-independent shared-mark subject. A different "
                    "value is reported as a revision change, not as a confirmed "
                    "design error or a physical-instance contradiction; "
                    + (
                        f"{cross_revision_different} revision change(s) require "
                        "human review."
                        if cross_revision_different
                        else "no changed value was found in the admitted pairs."
                    )
                )
            cross_revision_refused = int(
                native_comparison.get("cross_revision_pairs_refused") or 0
            )
            if cross_revision_refused:
                notes.append(
                    f"{cross_revision_refused} possible cross-revision "
                    "comparison(s) were refused because the base drawing number, "
                    "revision identity, project, drawing context or current "
                    "source could not be proven. A refusal is not agreement, "
                    "produced no finding, and leaves engineering coverage "
                    "partial."
                )
            refusal_counts = (
                native_comparison.get("cross_revision_refusal_counts") or {}
            )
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
                    notes.append(
                        f"Of these, {ocr_or_unproven} possible cross-revision "
                        "comparison(s) were refused because the printed drawing "
                        "identity was OCR-only, its evidence origin was not proven "
                        "native/fused, or a required revision/project field was "
                        "not proven native. Filename agreement is not "
                        "corroboration and an OCR-only identity cannot authorize "
                        "a revision claim; engineering coverage is partial."
                    )
            cross_revision_quarantined = int(
                native_comparison.get("cross_revision_quarantined_candidates") or 0
            )
            if cross_revision_quarantined:
                notes.append(
                    f"{cross_revision_quarantined} cross-revision candidate(s) "
                    "were preserved but quarantined by the chain extractor "
                    "(for example a missing printed column-class note or a "
                    "missing explicit millimetre declaration). They were not "
                    "compared and produced no finding, but they are not absent "
                    "evidence: the affected engineering coverage is partial."
                )
        else:
            notes.append(
                "Native type-level dimension comparison did not complete for this "
                f"run (status {native_status or 'unknown'}). Engineering coverage "
                "is partial; a skipped or deferred comparison is not a successful "
                "engineering check."
            )
            cross_revision_gap = cross_revision_engineering_gap(native_comparison)
            if cross_revision_gap:
                notes.append(
                    "Cross-revision comparison did not complete "
                    f"(status {cross_revision_gap}). Engineering coverage is "
                    "partial; no completed cross-revision review is claimed."
                )
    elif evidence_incompatible:
        notes.append(
            f"{len(evidence_revalidation_pages)} page(s) carry derived engineering "
            "evidence from an older evidence-admission interpretation. Machine "
            "findings from that evidence are shown stale and no completed "
            "engineering comparison is claimed until the pages are revalidated."
        )
    # Core 2: merge the persisted V2 completeness into the occurrence
    # reconciliation so the Results view and the PDF report agree with the
    # progress poll. A partial V2 pass is never presented as complete.
    if analysis_mode.get("v2") is not None:
        from .input_accountability import merge_visual_completeness

        v2_record = analysis_mode["v2"]
        v2_complete = bool(v2_record.get("engineering_complete"))
        merged = merge_visual_completeness(
            inventory.get("reconciliation") or {},
            {
                # The durable ledger exists even when the visual-run id is not
                # separately exposed. Task state and open questions are distinct:
                # an unresolved mandatory question is never a pending task.
                "available": bool(
                    v2_visual_run_id or v2_record.get("durable_status")
                ),
                "visual_run_id": v2_visual_run_id,
                "status": (
                    "completed"
                    if v2_complete
                    else (
                        v2_record.get("durable_status")
                        or v2_record.get("execution_status")
                        or "partial"
                    )
                ),
                "engineering_complete": v2_record.get("engineering_complete"),
                "partial_coverage": v2_record.get("partial_coverage"),
                "task_states": dict(v2_record.get("task_states") or {}),
                "unresolved_mandatory": int(
                    v2_record.get("unresolved_mandatory") or 0
                ),
                "unresolved_advisory": int(
                    v2_record.get("unresolved_advisory") or 0
                ),
                "uncertain_tasks": int(
                    (v2_record.get("task_states") or {}).get("uncertain") or 0
                ),
                "uncertain_external_requests": _v2_uncertain_external_requests(
                    v2_record
                ),
            },
        )
        inventory = dict(inventory)
        inventory["reconciliation"] = merged
        inventory["engineering_complete"] = merged.get("engineering_complete")
        inventory["complete"] = merged.get("complete")
    return {
        "contract": CONTRACT_TYPE,
        "contract_version": CONTRACT_VERSION,
        "evidence_contract_version": EVIDENCE_CONTRACT_VERSION,
        "evidence_semantics": EVIDENCE_SEMANTICS,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run": {
            "run_id": run_id,
            "source_root": run["source_root"],
            "status": run["status"],
            "total_files": run["total_files"],
            "total_pages": run["total_pages"],
        },
        "visual_run_id": visual_run_id or v2_visual_run_id,
        "visual_run_ids": vrids,
        "comparison_run_ids": [
            v for v in all_vrids if v not in vrids and v not in native_vrids
        ],
        "v2_visual_run_id": v2_visual_run_id,
        "comparison_materialization_run_id": comparison_run_id,
        "comparison_materialization_run_ids": comparison_run_ids,
        "comparison_materialization_deterministic": comparison_deterministic,
        "comparison_materialization_deterministic_run_ids": (
            comparison_deterministic_ids
        ),
        "native_dimension_comparison": native_projection,
        "native_dimension_comparison_run_ids": native_vrids,
        "local_vlm": _local_vlm_projection(db, run_id),
        "analysis": analysis,
        "viewer": VIEWER_CONTRACT,
        "review_history": {
            "schema_version": schema_version,
            "audit_events_available": audit_available,
            "note": None if audit_available else (
                "Legacy (pre-v8) database read without migration; review history is "
                "unavailable and no historical event is invented."
            ),
        },
        "findings": findings,
        "locale": locale,
        "english_text": english_text,
        # PHASE 3A read-only previous-decision projection. Candidates remain
        # `unreviewed`; this section is informational and never a decision.
        "review_carry": carry_plan.contract(),
        # Distinct review issues vs their finding occurrences. The flat
        # ``findings`` list remains authoritative and complete; this projection
        # never replaces or suppresses it.
        "finding_issue_groups": issue_projection.get("groups", []),
        "issue_grouping": {
            "version": FINDING_ISSUE_GROUPING_VERSION,
            "method": issue_projection.get("method"),
            **dict(issue_projection.get("summary") or {}),
        },
        "comparisons": comparisons,
        "observations": observation_summary,
        "questions": durable_questions,
        "counts": {
            "total": len(findings),
            "phase3": len(phase3),
            "visual": len(visual),
            "native_dimension_comparison_findings": sum(
                1 for f in visual if _finding_is_native_deterministic(f)
            ),
            # A revision change is a documented engineering change, not an
            # inconsistency. It is counted separately so a report never inflates
            # the contradiction/defect count with ordinary design evolution.
            "revision_change_findings": sum(
                1
                for f in visual
                if f.get("category") == VCAT_REVISION_CHANGE
            ),
            "v2_deterministic_comparison_findings": sum(
                1 for f in visual if _finding_is_v2_deterministic(f)
            ),
            # Local OCR-corroborated deterministic findings. They are not
            # provider-origin findings: no external model or network was used.
            "ocr_assisted_findings": sum(
                1 for f in visual if _finding_is_ocr_assisted(f)
            ),
            "deterministic_dimension_findings": sum(
                1
                for f in visual
                if (
                    _finding_is_native_deterministic(f)
                    or _finding_is_v2_deterministic(f)
                    or _finding_is_ocr_assisted(f)
                )
            ),
            "provider_visual_findings": sum(
                1 for f in visual if _finding_is_provider_visual(f)
            ),
            "comparisons": comparisons["count"],
            "observations": observation_summary["count"],
            "declared_questions": durable_questions["total"],
            "by_review_status": _counts(findings, "review_status"),
            "by_severity": _counts(findings, "severity"),
            # Occurrences remain ``total``; this is the grouped-issue count and
            # is never a replacement for the raw finding count.
            "distinct_issue_groups": int(
                (issue_projection.get("summary") or {}).get("distinct_issues") or 0
            ),
            "finding_occurrences": int(
                (issue_projection.get("summary") or {}).get("occurrences") or 0
            ),
            "distinct_issue_groups_by_class": dict(
                (issue_projection.get("summary") or {}).get("by_issue_class") or {}
            ),
            # Current (non-stale) counts are the only ones that may be read as
            # validated engineering results. Historical review state remains in
            # ``by_review_status`` and in the full finding list for traceability.
            "current": sum(1 for f in findings if not f.get("machine_stale")),
            "stale": sum(1 for f in findings if f.get("machine_stale")),
            "current_by_review_status": _counts(
                [f for f in findings if not f.get("machine_stale")],
                "review_status",
            ),
            "confirmed_current": sum(
                1
                for f in findings
                if not f.get("machine_stale")
                and f.get("current_confirmation") is not False
                and f.get("review_status") == "accepted"
            ),
            #: Accepted findings whose current confirmation is withheld because
            #: the source cannot be verified (never counted as content-changed).
            "verification_limited": sum(
                1 for f in findings if f.get("source_verification_limited")
            ),
        },
        "coverage": coverage,
        "analysis_coverage": detection_coverage,
        "adaptive_analysis": adaptive_projection,
        # Additive, read-only advisory evidence. Nothing in this section is an
        # admitted reference, relationship, finding or comparison.
        "ocr_documentary_evidence": ocr_documentary_evidence,
        "ocr_documentary_qualification": ocr_documentary_qualification,
        "uncertainty": uncertainty,
        "inventory": inventory,
        "analysis_mode": analysis_mode,
        # Additive V1 projection. It is ``None`` for a V2 run, whose durable
        # ledger remains the provider/execution authority.
        "v1_visual": v1_projection,
        "provider_accounting": (
            (v1_projection or {}).get("provider_accounting")
            if isinstance(v1_projection, Mapping)
            else None
        ),
        "source_freshness": source_freshness,
        "source_stale_results": {
            "comparisons": int(source_stale_comparisons),
            "findings": int(source_stale_findings),
        },
        "source_verification_limited_results": {
            "comparisons": int(source_verification_limited_comparisons),
            "findings": int(source_verification_limited_findings),
        },
        "notes": notes,
    }


def _counts(items: list[dict], key: str) -> dict:
    out: dict[str, int] = {}
    for it in items:
        value = it.get(key) or "unset"
        out[value] = out.get(value, 0) + 1
    return out


__all__ = [
    "CONTRACT_TYPE",
    "CONTRACT_VERSION",
    "VIEWER_CONTRACT",
    "build_review_contract",
]

