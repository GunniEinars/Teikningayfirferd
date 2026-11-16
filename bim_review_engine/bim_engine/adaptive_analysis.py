"""Adaptive Engine-1 — evidence-driven analysis planning and coordination.

The engine already contains many bounded *methods*: native extraction, local OCR,
title-block identity recovery, view-local scale resolution, printed-reference
resolution, cross-drawing comparison, same-sheet cross-view comparison, explicit
revision comparison, duplicate-submission comparison, native geometric subject
binding and the deterministic documentary rules. What it did not have was one
explicit, versioned artefact that answers, for the *actual* drawing set:

* what evidence is present on this page;
* which supported checks can use that evidence;
* which checks were selected, skipped, deferred or are unsupported;
* why a check could not run;
* which existing escalation route could recover the missing evidence, and
  whether it was applied, deferred or unavailable.

This module is that artefact. It is a **read-only planner**: it never parses a
PDF, never calls a model, never writes a comparison or finding and never
upgrades evidence. It reports the real state of the persisted evidence and the
real supported-check registry. The planner's selections are what the adaptive
run records; the individual checks keep their own fail-closed admission gates.

The plan is persisted as an append-only ``run_events`` row (no schema change) so
a report can show what the application attempted, skipped and why. A missing
event means the run predates the adaptive layer; it is never interpreted as a
complete plan.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from .dimension_chain import (
    DIMENSION_CHAIN_RULE_ID,
    candidate_pages as dimension_chain_candidate_pages,
)
from .dimension_chain_member import CHAIN_MEMBER_RULE_ID
from .duplicate_dimension import DUPLICATE_DIMENSION_RULE_ID, candidate_pages
from .foundation_pads import (
    FOUNDATION_PAD_RULE_ID,
    candidate_pages as foundation_pad_candidate_pages,
)
from .index_store import stable_hash
from .opening_schedule import (
    OPENING_SCHEDULE_RULE_ID,
    candidate_pages as opening_schedule_candidate_pages,
)
from .opening_property_consistency import OPENING_PROPERTY_RULE_ID
from .level_consistency import (
    LEVEL_CONSISTENCY_RULE_ID,
    candidate_pages as level_consistency_candidate_pages,
)
from .messages import cat_adaptive as ADM
from .messages import known, normalize_locale
from .skill_dimension import classify_level_text

ADAPTIVE_ANALYSIS_VERSION = "1.0.0"
ADAPTIVE_PLAN_EVENT_KIND = "adaptive_analysis_plan"

PLAN_STATE_PLANNED = "planned"
PLAN_STATE_OUTCOME_RECORDED = "outcome_recorded"

#: Per-page evidence strategy. These are *facts about the page's evidence*, not
#: claims that an arbitrary drawing can be fully understood.
STRATEGY_NATIVE_GEOMETRY = "native_geometry"
STRATEGY_NATIVE_DOCUMENTARY = "native_text_documentary"
STRATEGY_MIXED = "mixed_native_and_raster"
STRATEGY_RASTER_OCR = "raster_ocr"
STRATEGY_UNREADABLE = "unreadable"
STRATEGY_UNSUPPORTED = "unsupported_input"

#: Check decision vocabulary (fail closed).
DECISION_SELECTED = "selected"
DECISION_ELIGIBLE = "eligible"
DECISION_NOT_APPLICABLE = "not_applicable"
DECISION_DEFERRED = "deferred_missing_evidence"
DECISION_UNSUPPORTED = "unsupported"

#: Escalation status vocabulary.
ESCALATION_APPLIED = "applied"
ESCALATION_AVAILABLE = "available"
ESCALATION_DISABLED = "disabled"
ESCALATION_UNAVAILABLE = "unavailable"
ESCALATION_FAILED = "failed"
ESCALATION_NOT_APPLICABLE = "not_applicable"
ESCALATION_NOT_IMPLEMENTED = "not_implemented"


#: The explicit supported-check registry. Every entry names a real owner in the
#: current engine. A check is never listed as supported merely because a future
#: design describes it.
CHECK_REGISTRY: tuple[dict[str, Any], ...] = (
    {
        "check_id": "R-A1",
        "title_is": "Ósamræmi í auðkenni teikningar (skráarnafn á móti titilblokkar)",
        "scope": "drawing",
        "implemented": True,
        "owner": "bim_engine.rules.IdentitySourceDisagreement",
        "required_evidence": ("drawing identity", "filename or title-block source"),
        "supported_conditions": ("a printed filename/title-block identity is present",),
        "alternative_routes": ("adaptive title-block inspection", "local OCR recovery"),
        "discipline_specific": False,
    },
    {
        "check_id": "R-B1",
        "title_is": "Sama merki vísar á fleiri en eina markteikningu",
        "scope": "drawing",
        "implemented": True,
        "owner": "bim_engine.rules.MarkerTargetConflict",
        "required_evidence": ("marker", "resolved target reference"),
        "supported_conditions": ("a printed callout marker and target are present",),
        "alternative_routes": ("printed reference resolution",),
        "discipline_specific": False,
    },
    {
        "check_id": "R-C1",
        "title_is": "Samanburður merkis og séð/sniðs á markteikningu",
        "scope": "drawing",
        "implemented": False,
        "owner": "bim_engine.rules.ViewMarkerIdentity",
        "required_evidence": ("source marker identity", "target view identity"),
        "supported_conditions": (),
        "alternative_routes": (
            "an independently admitted value-independent marker/view binding",
        ),
        "discipline_specific": False,
        "unsupported_reason": (
            "the engine has no independent marker-to-view identity correspondence "
            "that would let different labels be compared without circular reasoning"
        ),
    },
    {
        "check_id": "R-D1",
        "title_is": "Óleyst eða ytri tilvísun í markteikningu",
        "scope": "reference",
        "implemented": True,
        "owner": "bim_engine.rules.UnresolvedReference",
        "required_evidence": ("printed reference",),
        "supported_conditions": ("a printed reference was extracted",),
        "alternative_routes": ("printed reference resolution", "drawing-set review"),
        "discipline_specific": False,
    },
    {
        "check_id": "R-D2",
        "title_is": "Staðfesta þarf OCR-tilvísun úr skönnuðu blaði",
        "scope": "reference",
        "implemented": True,
        "owner": "bim_engine.rules.OcrDocumentaryReferenceConfirmation",
        "required_evidence": (
            "current OCR body lines",
            "repeat explicit observations of one printed code",
            "unique imported target identity",
        ),
        "supported_conditions": (
            "the page has completed OCR body/documentary lines",
            "at least two distinct source pages agree on one imported target",
        ),
        "alternative_routes": ("printed reference resolution", "drawing-set review"),
        "discipline_specific": False,
    },
    {
        "check_id": "R-E1",
        "title_is": "Tvö blöð bera sama auðkenni teikningar",
        "scope": "drawing",
        "implemented": True,
        "owner": "bim_engine.rules.DuplicateDrawingIdentity",
        "required_evidence": ("drawing identity",),
        "supported_conditions": ("at least one printed identity is present",),
        "alternative_routes": ("adaptive title-block inspection",),
        "discipline_specific": False,
    },
    {
        "check_id": "R-E2",
        "title_is": "Tilvísun leysist í fleiri en eina nákvæma markteikningu",
        "scope": "reference",
        "implemented": True,
        "owner": "bim_engine.rules.ConflictingTargetIdentification",
        "required_evidence": ("printed reference", "reference candidates"),
        "supported_conditions": ("a printed reference resolves ambiguously",),
        "alternative_routes": ("drawing-set review",),
        "discipline_specific": False,
    },
    {
        "check_id": "R-F1",
        "title_is": "Gagnkvæmt sniðmerki vísar á aðra teikningu",
        "scope": "relationship",
        "implemented": True,
        "owner": "bim_engine.rules.ReciprocalMarkerMismatch",
        "required_evidence": ("typed marker", "reciprocal resolved reference"),
        "supported_conditions": ("a plan/elevation section marker pair is typed",),
        "alternative_routes": ("printed reference resolution",),
        "discipline_specific": False,
    },
    {
        "check_id": "R-G1",
        "title_is": "Samræmi númera og tilvísana milli tengdra blaða",
        "scope": "relationship",
        "implemented": False,
        "owner": "bim_engine.rules.NumberingConsistency",
        "required_evidence": ("resolved inter-sheet references",),
        "supported_conditions": (),
        "alternative_routes": ("drawing-set review", "R-B1/R-F1 deterministic checks"),
        "discipline_specific": False,
        "unsupported_reason": (
            "the deferred rule requires individual view identification or geometry "
            "the Phase 2 layer does not record; the deterministic subset is already "
            "evaluated by R-B1/R-F1"
        ),
    },
    {
        "check_id": "R-H1",
        "title_is": "Ósamræmi í auðkennavenju innan safns",
        "scope": "collection",
        "implemented": True,
        "owner": "bim_engine.rules.DrawingSetIdentityConvention",
        "required_evidence": ("drawing identities",),
        "supported_conditions": ("at least two identified sheets are present",),
        "alternative_routes": ("adaptive title-block inspection",),
        "discipline_specific": False,
    },
    {
        "check_id": DUPLICATE_DIMENSION_RULE_ID,
        "title_is": "Sama mælda bil er víddarmerkt með ólíkum gildum",
        "scope": "drawing",
        "implemented": True,
        "owner": "bim_engine.duplicate_dimension.DuplicateDimensionConsistency",
        "required_evidence": (
            "supported printed dimension",
            "real dimension line and both terminations",
            "closed native footprint",
            "explicit local/page scale",
            "established millimetre unit",
        ),
        "supported_conditions": (
            "the same footprint, view, orientation and scale is dimensioned at "
            "least twice",
        ),
        "alternative_routes": (
            "termination/extension-line geometric association",
            "view-local scale investigation",
        ),
        "discipline_specific": False,
    },
    {
        "check_id": DIMENSION_CHAIN_RULE_ID,
        "title_is": "Samfelld víddarkeðja stenst ekki samlagningu",
        "scope": "drawing",
        "implemented": True,
        "owner": "bim_engine.dimension_chain.DimensionChainClosure",
        "required_evidence": (
            "supported native printed dimensions",
            "real dimension lines and both terminations",
            "same grounded view and explicit scale",
            "a parallel overall dimension over the same extent",
            "established millimetre unit",
        ),
        "supported_conditions": (
            "two or more consecutive segments share one dimension line and one "
            "parallel overall dimension bounds exactly the same extent",
        ),
        "alternative_routes": (
            "termination/extension-line geometric association",
            "view-local scale investigation",
        ),
        "discipline_specific": False,
    },
    {
        "check_id": FOUNDATION_PAD_RULE_ID,
        "title_is": "Undirstaða á grunnmynd passar ekki við gerðarteikningu",
        "scope": "collection",
        "implemented": True,
        "owner": "bim_engine.foundation_pads.FoundationPadTypeConsistency",
        "required_evidence": (
            "dedicated foundation type view with a native printed class and mark",
            "explicit view-local plan scale",
            "closed native footprint corroborated by plan dimensions",
            "native printed project number on both the type and the plan sheet",
            "a single page-scope foundation plan with one explicit scale",
        ),
        "supported_conditions": (
            "one printed foundation type mark appears next to exactly one "
            "pad-like closed native footprint",
        ),
        "alternative_routes": (
            "foundation schedule / type-detail review",
            "marked element footprint comparison",
        ),
        "discipline_specific": True,
    },
    {
        "check_id": OPENING_SCHEDULE_RULE_ID,
        "title_is": "Opnunartákn vísar í tegund sem hurða- og gluggateikning skilgreinir ekki",
        "scope": "drawing",
        "implemented": True,
        "owner": "bim_engine.opening_schedule.OpeningScheduleCoverage",
        "required_evidence": (
            "positively identified door/window schedule drawing",
            "printed native H (door) / G (window) type marks",
            "architectural plan/elevation in the same drawing series",
            "printed drawing numbers for schedule and occurrence",
        ),
        "supported_conditions": (
            "a printed opening type mark on a plan/elevation shares the "
            "schedule's drawing series",
        ),
        "alternative_routes": (
            "door/window type-designation review",
            "architectural schedule cross-check",
        ),
        "discipline_specific": True,
    },
    {
        "check_id": OPENING_PROPERTY_RULE_ID,
        "title_is": "Hurða- eða gluggategund ber ekki sama eiginleika í tveimur sýnum",
        "scope": "collection",
        "implemented": True,
        "owner": "bim_engine.opening_property_consistency.OpeningPropertyConsistency",
        "required_evidence": (
            "positively identified door/window schedule with an explicit "
            "fabrication-dimension basis statement",
            "elevation page explicitly titled GATMÁL / hole dimensions",
            "native printed H (door) / G (window) type mark",
            "closed native opening rectangle and two native dimension texts",
            "declared millimetre scale on the same page",
        ),
        "supported_conditions": (
            "the same type mark carries two independent readings in one "
            "compatible measurement basis",
        ),
        "alternative_routes": (
            "documented fabrication-to-hole transformation (not present in the "
            "reference corpus; never inferred from the numeric difference)",
            "human review of the schedule and elevation",
        ),
        "discipline_specific": True,
    },
    {
        "check_id": LEVEL_CONSISTENCY_RULE_ID,
        "title_is": "Hæðarkóti sömu hæðar er ólíkur á tveimur teikningum",
        "scope": "collection",
        "implemented": True,
        "owner": "bim_engine.level_consistency.LevelElevationConsistency",
        "required_evidence": (
            "explicit native GK finished-floor level markers",
            "native printed drawing identity on each page",
            "the same native drawing-set/series scope",
            "rank-aligned level sets with at least three distinct levels",
            "all but one level agreeing within the documented tolerance",
        ),
        "supported_conditions": (
            "two independently identified drawings print the same number of "
            "GK levels and their rank-aligned sets differ in exactly one level",
        ),
        "alternative_routes": (
            "storey-level schedule review",
            "elevation/section datum investigation",
        ),
        "discipline_specific": False,
    },
    {
        "check_id": CHAIN_MEMBER_RULE_ID,
        "title_is": "Hlutmál í víddarkeðju stemmir ekki við teiknaða lengd sína",
        "scope": "drawing",
        "implemented": True,
        "owner": "bim_engine.dimension_chain_member.ChainMemberContradiction",
        "required_evidence": (
            "a reconstructed consecutive dimension chain",
            "two real extension-line terminations per member",
            "one explicit view scale and millimetres",
            "the persisted measured extent and corroboration per member",
            "one contradicted member and an agreeing overall",
        ),
        "supported_conditions": (
            "exactly one member's printed value contradicts its own drawn "
            "length while every other member and the overall agree; the "
            "member passes the recorded selection gate",
        ),
        "alternative_routes": (
            "human review of the chain and its extension lines",
            "dimension-line/termination investigation",
        ),
        "discipline_specific": False,
    },
    {
        "check_id": "v1_native_frame_comparison",
        "title_is": "V1 deterministic type-level dimension comparison",
        "scope": "relationship",
        "implemented": True,
        "owner": "bim_engine.native_dimension_comparison.run_native_dimension_comparison",
        "required_evidence": (
            "admitted native tagged dimension chain",
            "shared explicit element mark",
            "resolved drawing relationship",
        ),
        "supported_conditions": ("a shared explicit subject and current source exist",),
        "alternative_routes": ("duplicate-submission correspondence",),
        "discipline_specific": False,
    },
    {
        "check_id": "v1_cross_view_comparison",
        "title_is": "CORE 3A same-sheet cross-view comparison",
        "scope": "drawing",
        "implemented": True,
        "owner": "bim_engine.cross_view_comparison.compare_cross_view",
        "required_evidence": (
            "two closed-frame views with printed headings",
            "explicit compatible view scales",
            "an admitted same-mark chain in each view",
        ),
        "supported_conditions": ("both views independently identify the same subject",),
        "alternative_routes": ("native view segmentation",),
        "discipline_specific": False,
    },
    {
        "check_id": "v1_cross_revision_comparison",
        "title_is": "CORE 3B cross-revision comparison",
        "scope": "relationship",
        "implemented": True,
        "owner": "bim_engine.native_dimension_comparison (cross-revision pass)",
        "required_evidence": (
            "same printed title-block base drawing",
            "distinct explicit current revisions",
            "native revision/project field authority",
            "shared explicit element mark",
        ),
        "supported_conditions": ("both revisions and the shared subject are proven",),
        "alternative_routes": ("explicit revision evidence in the title block",),
        "discipline_specific": False,
    },
    {
        "check_id": "v1_duplicate_submission_comparison",
        "title_is": "GENERALIZATION-4A duplicate-submission comparison",
        "scope": "collection",
        "implemented": True,
        "owner": "bim_engine.duplicate_submission.find_duplicate_submission_correspondences",
        "required_evidence": (
            "two different source documents",
            "native printed project/title/scale",
            "distinct submission dates",
            "page-structure and exact native dimension geometry agreement",
        ),
        "supported_conditions": ("two submissions of one sheet are independently proven",),
        "alternative_routes": ("printed identity and page-structure evidence",),
        "discipline_specific": False,
    },
    {
        "check_id": "v1_view_reference_binding",
        "title_is": "CORE-Q5 printed view-reference subject scope",
        "scope": "relationship",
        "implemented": True,
        "owner": "bim_engine.view_references.build_view_reference_graph",
        "required_evidence": ("printed callout", "unique target view heading"),
        "supported_conditions": ("a printed reference resolves to one target view",),
        "alternative_routes": ("printed reference resolution",),
        "discipline_specific": False,
    },
    {
        "check_id": "v1_project_identity_coherence",
        "title_is": "CONSTRUCTION REVIEW-3 project identity coherence",
        "scope": "collection",
        "implemented": True,
        "owner": (
            "bim_engine.project_property_consistency."
            "find_project_property_correspondences"
        ),
        "required_evidence": (
            "native printed project number",
            "drawing-number series",
            "at least two identified sheets",
        ),
        "supported_conditions": (
            "native title-block project numbers and a recognizable drawing series",
        ),
        "alternative_routes": ("title-block project identity",),
        "discipline_specific": False,
    },
    {
        "check_id": "v1_project_property_consistency",
        "title_is": "CONSTRUCTION REVIEW-3 project-scoped explicit-property consistency",
        "scope": "collection",
        "implemented": True,
        "owner": (
            "bim_engine.project_property_consistency."
            "find_project_property_correspondences"
        ),
        "required_evidence": (
            "native printed project number",
            "drawing-number series",
            "native tagged level or concrete-cover declaration",
        ),
        "supported_conditions": (
            "at least one page carries an explicit printed property identity",
        ),
        "alternative_routes": (
            "title-block project identity",
            "native level/cover extraction",
        ),
        "discipline_specific": False,
    },
)

CHECK_BY_ID: Mapping[str, Mapping[str, Any]] = {
    str(item["check_id"]): item for item in CHECK_REGISTRY
}

#: Discipline-specific checks that the current engine genuinely implements. The
#: vocabulary is deliberately narrow: structural cover and tagged level
#: annotations are the only engineering properties beyond generic dimensional
#: geometry. No architectural/plumbing/electrical code check is claimed.
IMPLEMENTED_DISCIPLINE_CHECKS: Mapping[str, tuple[str, ...]] = {
    "structural": (
        "native concrete-cover specification comparison",
        "native tagged level comparison",
        "native tagged element dimension chain comparison",
    ),
}

DISCIPLINE_GENERIC_ALIASES = {
    "burðarvirki": "structural",
    "burdarvirki": "structural",
    "structure": "structural",
    "structural": "structural",
}


@dataclass(frozen=True)
class PageEvidenceProfile:
    page_uid: str
    page_index: int | None
    rel_path: str | None
    drawing_identifier: str | None
    discipline: str | None
    drawing_type: str | None
    drawing_category: str | None
    identity_authority: str
    identity_agreement: str | None
    extraction_status: str
    requires_alternative: bool
    char_count: int
    span_count: int
    image_block_count: int
    primitive_count: int
    rotation: int | None
    view_count: int
    explicit_view_scales: int
    annotation_total: int
    annotation_supported: int
    annotation_associated: int
    reference_count: int
    marker_count: int
    relationship_count: int
    titleblock_field_count: int
    explicit_property_evidence: bool
    ocr_status: str | None
    strategy: str
    #: CR6: completed OCR body/documentary lines persisted for this page. Used
    #: only to select the OCR documentary-confirmation check; the rule itself
    #: re-scopes to the current coverage-pass generation.
    ocr_body_line_count: int = 0
    checks: dict[str, str] = field(default_factory=dict)
    escalations: tuple[dict[str, Any], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "page_uid": self.page_uid,
            "page_index": self.page_index,
            "rel_path": self.rel_path,
            "drawing_identifier": self.drawing_identifier,
            "discipline": self.discipline,
            "drawing_type": self.drawing_type,
            "drawing_category": self.drawing_category,
            "identity_authority": self.identity_authority,
            "identity_agreement": self.identity_agreement,
            "extraction_status": self.extraction_status,
            "requires_alternative": self.requires_alternative,
            "char_count": self.char_count,
            "span_count": self.span_count,
            "image_block_count": self.image_block_count,
            "primitive_count": self.primitive_count,
            "rotation": self.rotation,
            "view_count": self.view_count,
            "explicit_view_scales": self.explicit_view_scales,
            "annotation_total": self.annotation_total,
            "annotation_supported": self.annotation_supported,
            "annotation_associated": self.annotation_associated,
            "reference_count": self.reference_count,
            "marker_count": self.marker_count,
            "relationship_count": self.relationship_count,
            "titleblock_field_count": self.titleblock_field_count,
            "explicit_property_evidence": bool(self.explicit_property_evidence),
            "ocr_status": self.ocr_status,
            "strategy": self.strategy,
            "ocr_body_line_count": int(self.ocr_body_line_count),
            "checks": dict(self.checks),
            "escalations": [dict(e) for e in self.escalations],
        }


@dataclass(frozen=True)
class AdaptiveAnalysisPlan:
    version: str
    run_id: str
    generated_at: str
    state: str
    engine_version: str
    duplicate_dimension_version: str
    pages: tuple[PageEvidenceProfile, ...]
    selection: Mapping[str, Any]
    outcome: Mapping[str, Any] | None = None
    limitations: tuple[str, ...] = ()

    def fingerprint(self) -> str:
        return stable_hash(
            "adaptive-plan",
            self.version,
            self.run_id,
            json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "run_id": self.run_id,
            "generated_at": self.generated_at,
            "state": self.state,
            "engine_version": self.engine_version,
            "duplicate_dimension_version": self.duplicate_dimension_version,
            "pages": [p.to_dict() for p in self.pages],
            "selection": dict(self.selection),
            "outcome": dict(self.outcome) if self.outcome is not None else None,
            "limitations": list(self.limitations),
        }


# ---------------------------------------------------------------------------
# Read-only evidence queries
# ---------------------------------------------------------------------------


def _table_exists(db: Any, name: str) -> bool:
    return (
        db.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        ).fetchone()
        is not None
    )


def _json_object(raw: Any) -> dict[str, Any]:
    if isinstance(raw, Mapping):
        return dict(raw)
    if not isinstance(raw, str) or not raw.strip():
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return dict(value) if isinstance(value, Mapping) else {}


def _normalized_discipline(value: Any) -> str | None:
    text = str(value or "").strip().casefold()
    if not text:
        return None
    return DISCIPLINE_GENERIC_ALIASES.get(text, text)


def _identity_authority(row: Mapping[str, Any] | None) -> str:
    if row is None:
        return "unresolved"
    evidence = _json_object(row.get("evidence_json"))
    authority = str(evidence.get("identifier_authority") or "").strip()
    if authority:
        return authority
    source = str(row.get("identifier_source") or "").strip().lower()
    if source.startswith("titleblock"):
        return "native_printed"
    if source.startswith("ocr"):
        return "ocr_supported"
    if source == "filename":
        return "filename_suggestion"
    return "unresolved"


def _ocr_status_by_page(db: Any, run_id: str) -> dict[str, str]:
    if not _table_exists(db, "ocr_runs"):
        return {}
    try:
        rows = db.conn.execute(
            """
            SELECT page_uid, status, started_at, completed_at
            FROM ocr_runs
            WHERE analysis_run_id = ?
            ORDER BY COALESCE(completed_at, started_at, '') ASC
            """,
            (run_id,),
        ).fetchall()
    except Exception:
        # A legacy schema without analysis_run_id must not let an unrelated
        # OCR run be attributed to this analysis.
        return {}
    out: dict[str, str] = {}
    for row in rows:
        page_uid = str(row["page_uid"])
        status = str(row["status"] or "").strip().lower()
        if status:
            out[page_uid] = status
    return out


def _explicit_property_pages(db: Any, run_id: str) -> set[str]:
    """Pages that carry a native tagged level or a concrete-cover heading.

    This is a cheap planning probe, not the comparison itself.  It never treats
    the mere presence of a number as an explicit property identity; the production
    pass still applies the native extractor's admission rules.
    """

    pages: set[str] = set()
    try:
        rows = db.conn.execute(
            "SELECT page_uid, text FROM text_spans "
            "WHERE page_uid IN (SELECT page_uid FROM run_pages WHERE run_id = ?)",
            (run_id,),
        ).fetchall()
    except Exception:
        return pages
    for row in rows:
        text = str(row["text"] or "").strip()
        if not text:
            continue
        if classify_level_text(text) is not None:
            pages.add(str(row["page_uid"]))
        elif "steypuhulur" in text.casefold():
            pages.add(str(row["page_uid"]))
    return pages


def _group_count(
    db: Any, sql: str, args: tuple[Any, ...]
) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in db.conn.execute(sql, args).fetchall():
        out[str(row[0])] = int(row[1])
    return out


def _page_rows(db: Any, run_id: str) -> list[Mapping[str, Any]]:
    rows = db.conn.execute(
        """
        SELECT rp.page_uid, rp.page_index, rp.run_file_id, rf.rel_path,
               p.extraction_status, p.requires_alternative, p.char_count,
               p.span_count, p.image_block_count, p.rotation,
               di.full_identifier, di.identifier_source, di.agreement,
               di.discipline, di.drawing_type, di.drawing_category,
               di.scale, di.evidence_json
        FROM run_pages rp
        JOIN pages p ON p.page_uid = rp.page_uid
        LEFT JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        LEFT JOIN drawing_identities di
               ON di.run_id = rp.run_id AND di.page_uid = rp.page_uid
        WHERE rp.run_id = ?
        ORDER BY rp.page_index, rp.page_uid
        """,
        (run_id,),
    ).fetchall()
    # A page may have more than one identity row; keep the one with a full
    # identifier, otherwise the first deterministic row.
    by_page: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        page_uid = str(row["page_uid"])
        existing = by_page.get(page_uid)
        if existing is None or (
            row["full_identifier"] and not existing["full_identifier"]
        ):
            by_page[page_uid] = row
    return [by_page[k] for k in sorted(by_page, key=lambda p: (by_page[p]["page_index"], p))]


def _per_page_counts(
    db: Any, run_id: str
) -> tuple[
    dict[str, int],
    dict[str, int],
    dict[str, int],
    dict[str, int],
    dict[str, int],
    dict[str, int],
    dict[str, int],
    dict[str, int],
    dict[str, int],
    dict[str, int],
    dict[str, int],
]:
    primitive = (
        _group_count(
            db,
            "SELECT page_uid, primitive_count FROM page_geometry "
            "WHERE page_uid IN (SELECT page_uid FROM run_pages WHERE run_id = ?)",
            (run_id,),
        )
        if _table_exists(db, "page_geometry")
        else {}
    )
    views = (
        _group_count(
            db,
            "SELECT page_uid, COUNT(*) FROM drawing_views WHERE run_id = ? GROUP BY page_uid",
            (run_id,),
        )
        if _table_exists(db, "drawing_views")
        else {}
    )
    explicit_views = (
        _group_count(
            db,
            "SELECT page_uid, COUNT(*) FROM drawing_views "
            "WHERE run_id = ? AND scale_status = 'explicit' GROUP BY page_uid",
            (run_id,),
        )
        if _table_exists(db, "drawing_views")
        else {}
    )
    annotation_total: dict[str, int] = {}
    annotation_supported: dict[str, int] = {}
    annotation_associated: dict[str, int] = {}
    if _table_exists(db, "dimension_annotations"):
        for row in db.conn.execute(
            """
            SELECT page_uid, COUNT(*) AS total,
                   SUM(CASE WHEN status = 'supported' THEN 1 ELSE 0 END) AS supported,
                   SUM(CASE WHEN status = 'supported'
                             AND association_json IS NOT NULL
                             AND association_json != 'null'
                            THEN 1 ELSE 0 END) AS associated
            FROM dimension_annotations
            WHERE run_id = ?
            GROUP BY page_uid
            """,
            (run_id,),
        ).fetchall():
            page = str(row["page_uid"])
            annotation_total[page] = int(row["total"] or 0)
            annotation_supported[page] = int(row["supported"] or 0)
            annotation_associated[page] = int(row["associated"] or 0)
    references = (
        _group_count(
            db,
            'SELECT page_uid, COUNT(*) FROM "references" WHERE run_id = ? GROUP BY page_uid',
            (run_id,),
        )
        if _table_exists(db, "references")
        else {}
    )
    markers = (
        _group_count(
            db,
            "SELECT page_uid, COUNT(*) FROM markers WHERE run_id = ? GROUP BY page_uid",
            (run_id,),
        )
        if _table_exists(db, "markers")
        else {}
    )
    titleblock_fields = (
        _group_count(
            db,
            "SELECT page_uid, COUNT(*) FROM titleblock_fields WHERE run_id = ? GROUP BY page_uid",
            (run_id,),
        )
        if _table_exists(db, "titleblock_fields")
        else {}
    )
    # Relationship edges are node-based. Map a page node to its incident edges.
    relationships: dict[str, int] = {}
    if (
        _table_exists(db, "relationship_edges")
        and _table_exists(db, "relationship_nodes")
    ):
        for row in db.conn.execute(
            """
            SELECT n.page_uid AS page_uid, COUNT(DISTINCT e.edge_key) AS n
            FROM relationship_nodes n
            JOIN relationship_edges e
              ON (e.src_node_id = n.node_id OR e.dst_node_id = n.node_id)
            WHERE n.run_id = ? AND n.node_type = 'page'
            GROUP BY n.page_uid
            """,
            (run_id,),
        ).fetchall():
            relationships[str(row["page_uid"])] = int(row["n"] or 0)
    # CR6: completed OCR body/documentary lines per page. This is the evidence
    # that lets the plan select the OCR documentary-confirmation check. The rule
    # re-validates the current pass generation; the plan is observational only.
    ocr_body_lines: dict[str, int] = {}
    if _table_exists(db, "ocr_lines") and _table_exists(db, "ocr_regions"):
        ocr_body_lines = _group_count(
            db,
            """
            SELECT l.page_uid, COUNT(*)
            FROM ocr_lines l
            JOIN ocr_regions r ON r.region_id = l.region_id
            JOIN run_pages rp ON rp.page_uid = l.page_uid AND rp.run_id = ?
            WHERE r.status = 'completed'
              AND r.role IN ('body', 'notes', 'references', 'callouts', 'unknown', '')
            GROUP BY l.page_uid
            """,
            (run_id,),
        )
    return (
        primitive,
        views,
        explicit_views,
        annotation_total,
        annotation_supported,
        annotation_associated,
        references,
        markers,
    ) + (titleblock_fields, relationships, ocr_body_lines)  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Decision helpers
# ---------------------------------------------------------------------------


def _escalation(
    route: str,
    *,
    status: str,
    reason: str,
    evidence: str | None = None,
    missing: Sequence[str] = (),
) -> dict[str, Any]:
    return {
        "route": route,
        "status": status,
        "reason": reason,
        "evidence": evidence,
        "missing": list(missing),
    }


def _page_checks(
    profile: PageEvidenceProfile,
    *,
    is_duplicate_page: bool,
    is_chain_page: bool,
    is_foundation_page: bool,
    is_opening_page: bool = False,
    is_level_page: bool = False,
    run_page_count: int = 0,
) -> dict[str, str]:
    """Select the supported checks whose required evidence is present."""

    checks: dict[str, str] = {}
    agreement = str(profile.identity_agreement or "").strip().lower()
    has_any_identity = bool(profile.drawing_identifier) or agreement not in (
        "",
        "none",
    )
    # R-A1 can only compare two identity sources. A page with a single source is
    # explicitly not applicable, not silently clean.
    checks["R-A1"] = (
        DECISION_SELECTED
        if agreement in ("agree", "disagree")
        else DECISION_NOT_APPLICABLE
    )
    if has_any_identity:
        checks["R-E1"] = DECISION_SELECTED
        checks["R-H1"] = DECISION_SELECTED
    else:
        checks["R-E1"] = DECISION_NOT_APPLICABLE
        checks["R-H1"] = DECISION_NOT_APPLICABLE
    if profile.reference_count:
        checks["R-D1"] = DECISION_SELECTED
        checks["R-E2"] = DECISION_SELECTED
        if profile.marker_count:
            checks["R-B1"] = DECISION_SELECTED
            checks["R-F1"] = DECISION_SELECTED
        else:
            checks["R-B1"] = DECISION_NOT_APPLICABLE
            checks["R-F1"] = DECISION_NOT_APPLICABLE
    else:
        for check_id in ("R-B1", "R-D1", "R-E2", "R-F1"):
            checks[check_id] = DECISION_NOT_APPLICABLE
    checks["R-C1"] = DECISION_UNSUPPORTED
    checks["R-G1"] = DECISION_UNSUPPORTED
    # CR6: the OCR documentary-confirmation check is selected only where current
    # OCR body/documentary text actually exists. It is not applicable on a page
    # that produced no OCR text; that is an explicit decision, not a silent skip.
    checks["R-D2"] = (
        DECISION_SELECTED
        if int(getattr(profile, "ocr_body_line_count", 0) or 0) > 0
        else DECISION_NOT_APPLICABLE
    )
    checks[DUPLICATE_DIMENSION_RULE_ID] = (
        DECISION_SELECTED if is_duplicate_page else DECISION_NOT_APPLICABLE
    )
    # CR7: consecutive dimension-chain arithmetic integrity is selected only
    # where at least two supported dimensions share one dimension line. The rule
    # re-validates the chain, overall, view and scale; this plan selection is
    # never evidence by itself.
    checks[DIMENSION_CHAIN_RULE_ID] = (
        DECISION_SELECTED if is_chain_page else DECISION_NOT_APPLICABLE
    )
    # EV-3C: the chain-member contradiction check reads the same reconstructed
    # chains as R-J1, so it is selected on the same evidence shape. The rule
    # re-reads and re-qualifies every chain; this selection is never evidence.
    checks[CHAIN_MEMBER_RULE_ID] = (
        DECISION_SELECTED if is_chain_page else DECISION_NOT_APPLICABLE
    )
    # CR8: foundation type/plan consistency is selected where a foundation type
    # heading or a foundation-plan mark exists. The rule re-reads the view,
    # scale, project scope and closed footprints; the plan is never evidence.
    checks[FOUNDATION_PAD_RULE_ID] = (
        DECISION_SELECTED if is_foundation_page else DECISION_NOT_APPLICABLE
    )
    # CR10: door/window type-schedule coverage is selected where a native H/G
    # type mark exists. The rule re-reads the schedule title, the drawing
    # series, the architectural view role and the discipline; this selection is
    # never evidence by itself.
    checks[OPENING_SCHEDULE_RULE_ID] = (
        DECISION_SELECTED if is_opening_page else DECISION_NOT_APPLICABLE
    )
    # CR11: opening-property consistency needs the schedule/GATMÁL evidence that
    # the opening-schedule selection already identifies. The rule re-reads the
    # source geometry, basis statement and scale; this selection is never
    # evidence by itself.
    checks[OPENING_PROPERTY_RULE_ID] = (
        DECISION_SELECTED if is_opening_page else DECISION_NOT_APPLICABLE
    )
    # CR30: cross-drawing storey-level consistency is selected where a page
    # carries at least three explicit native GK level markers. The rule
    # re-reads the set/series scope, the level rank alignment and every
    # corroborating level; this selection is never evidence by itself.
    checks[LEVEL_CONSISTENCY_RULE_ID] = (
        DECISION_SELECTED if is_level_page else DECISION_NOT_APPLICABLE
    )

    # V1 engineering passes are run-level. A page is eligible when it can
    # contribute evidence; the pass itself still applies every admission gate.
    if profile.annotation_supported and profile.relationship_count:
        checks["v1_native_frame_comparison"] = DECISION_ELIGIBLE
    else:
        checks["v1_native_frame_comparison"] = DECISION_NOT_APPLICABLE
    if profile.view_count >= 2 and profile.explicit_view_scales >= 2:
        checks["v1_cross_view_comparison"] = DECISION_ELIGIBLE
    else:
        checks["v1_cross_view_comparison"] = DECISION_NOT_APPLICABLE
    if (
        profile.annotation_supported
        and profile.relationship_count
        and profile.identity_authority in ("native_printed", "fused")
    ):
        checks["v1_cross_revision_comparison"] = DECISION_ELIGIBLE
    else:
        checks["v1_cross_revision_comparison"] = DECISION_NOT_APPLICABLE
    if profile.reference_count and profile.marker_count:
        checks["v1_view_reference_binding"] = DECISION_ELIGIBLE
    else:
        checks["v1_view_reference_binding"] = DECISION_NOT_APPLICABLE
    # Duplicate submission is collection-scoped and evaluated once; a page is
    # eligible when it has a native printed identity and at least one source
    # document peer (the pass decides the rest).
    checks["v1_duplicate_submission_comparison"] = (
        DECISION_ELIGIBLE
        if profile.identity_authority in ("native_printed", "fused")
        else DECISION_NOT_APPLICABLE
    )
    # Project identity coherence is a documentary, collection-scoped check: it
    # needs a native printed project number and at least one peer sheet.  The
    # pass itself resolves the series and refuses a tie.
    checks["v1_project_identity_coherence"] = (
        DECISION_ELIGIBLE
        if (
            run_page_count >= 2
            and profile.identity_authority in ("native_printed", "fused")
            and profile.titleblock_field_count > 0
        )
        else DECISION_NOT_APPLICABLE
    )
    # Project-scoped explicit properties additionally need at least one explicit
    # printed property identity on the page.  The pass still re-validates every
    # reading and resolves the project scope.
    checks["v1_project_property_consistency"] = (
        DECISION_ELIGIBLE
        if (
            profile.explicit_property_evidence
            and profile.identity_authority in ("native_printed", "fused")
            and profile.titleblock_field_count > 0
        )
        else DECISION_NOT_APPLICABLE
    )
    return checks


def _page_escalations(
    profile: PageEvidenceProfile,
    *,
    ocr_requested: bool,
    ocr_feature_requested: bool,
) -> tuple[dict[str, Any], ...]:
    out: list[dict[str, Any]] = []
    needs_alternative = (
        profile.requires_alternative
        or profile.extraction_status == "alternative_required"
        or (
            profile.char_count < 20
            and profile.span_count == 0
            and profile.image_block_count > 0
        )
    )
    if needs_alternative:
        if profile.ocr_status in ("completed", "ok", "success"):
            status = ESCALATION_APPLIED
            reason = "a local OCR read completed for this page"
        elif profile.ocr_status in ("failed", "error"):
            status = ESCALATION_FAILED
            reason = "a local OCR read was attempted and failed"
        elif not ocr_requested:
            status = ESCALATION_DISABLED
            reason = "the page needs an alternative read but local OCR is not enabled"
        elif ocr_feature_requested:
            status = ESCALATION_AVAILABLE
            reason = "the page needs an alternative read; local OCR is enabled but no completed read is recorded"
        else:
            status = ESCALATION_UNAVAILABLE
            reason = "the page needs an alternative read; the build cannot run local OCR"
        out.append(
            _escalation(
                "local_ocr_recovery",
                status=status,
                reason=reason,
                missing=["reliable native text or a completed local OCR read"],
            )
        )
    if (
        profile.identity_authority in ("unresolved", "ambiguous")
        and (profile.span_count > 0 or profile.image_block_count > 0)
    ):
        out.append(
            _escalation(
                "adaptive_titleblock_inspection",
                status=(
                    ESCALATION_APPLIED
                    if profile.titleblock_field_count > 0
                    else ESCALATION_AVAILABLE
                ),
                reason=(
                    "title-block fields were inspected but no authoritative printed "
                    "identity was established"
                    if profile.titleblock_field_count > 0
                    else "the page carries text/raster evidence; the title block has "
                    "not yet been read"
                ),
                missing=["authoritative printed drawing identity"],
            )
        )
    ambiguous_annotations = max(
        0, profile.annotation_total - profile.annotation_supported
    )
    if ambiguous_annotations and profile.view_count > 1:
        out.append(
            _escalation(
                "view_local_scale_investigation",
                status=(
                    ESCALATION_APPLIED
                    if profile.explicit_view_scales
                    else ESCALATION_AVAILABLE
                ),
                reason=(
                    "the page carries more than one printed scale and unresolved "
                    "annotation(s); view-local scale evidence was evaluated"
                ),
                missing=["a unique applicable view-local scale"],
            )
        )
    unassociated = max(
        0, profile.annotation_supported - profile.annotation_associated
    )
    if unassociated:
        out.append(
            _escalation(
                "termination_geometric_association",
                status=ESCALATION_APPLIED,
                reason=(
                    f"{unassociated} supported printed dimension(s) had no closed "
                    "footprint association; the measured line and terminations are "
                    "still available as located evidence"
                ),
                missing=["a closed native footprint for the measured extent"],
            )
        )
    if profile.reference_count and not profile.relationship_count:
        out.append(
            _escalation(
                "printed_reference_resolution",
                status=ESCALATION_APPLIED,
                reason="printed references were extracted but none resolved to a related page",
                missing=["a uniquely resolved target drawing/view"],
            )
        )
    discipline = _normalized_discipline(profile.discipline)
    if discipline not in IMPLEMENTED_DISCIPLINE_CHECKS:
        out.append(
            _escalation(
                "discipline_specific_checks",
                status=ESCALATION_NOT_IMPLEMENTED,
                reason=(
                    "no discipline-specific engineering check is implemented for "
                    f"discipline {discipline or 'unknown'}; generic documentary and "
                    "deterministic geometry checks still apply"
                ),
                missing=["a discipline-specific implemented check"],
            )
        )
    return tuple(out)


# ---------------------------------------------------------------------------
# Planner
# ---------------------------------------------------------------------------


def build_adaptive_plan(
    db: Any,
    run_id: str,
    *,
    engine_version: str = "",
    min_native_text_chars: int = 20,
    ocr_requested: bool = False,
    ocr_feature_requested: bool = False,
) -> AdaptiveAnalysisPlan:
    """Classify the run's real evidence and select the supported checks.

    This function is read-only and deterministic for a fixed database.
    """

    from .storage import utcnow

    rows = _page_rows(db, run_id)
    (
        primitive,
        views,
        explicit_views,
        annotation_total,
        annotation_supported,
        annotation_associated,
        references,
        markers,
        titleblock_fields,
        relationships,
        ocr_body_lines,
    ) = _per_page_counts(db, run_id)
    duplicate_pages = set(candidate_pages(db, run_id))
    chain_pages = set(dimension_chain_candidate_pages(db, run_id))
    foundation_pages = set(foundation_pad_candidate_pages(db, run_id))
    opening_pages = set(opening_schedule_candidate_pages(db, run_id))
    level_pages = set(level_consistency_candidate_pages(db, run_id))
    ocr_status = _ocr_status_by_page(db, run_id)
    explicit_property_pages = _explicit_property_pages(db, run_id)

    profiles: list[PageEvidenceProfile] = []
    for row in rows:
        page_uid = str(row["page_uid"])
        identity_authority = _identity_authority(dict(row))
        char_count = int(row["char_count"] or 0)
        span_count = int(row["span_count"] or 0)
        image_count = int(row["image_block_count"] or 0)
        requires_alternative = bool(int(row["requires_alternative"] or 0))
        extraction_status = str(row["extraction_status"] or "")
        primitive_count = int(primitive.get(page_uid, 0) or 0)
        view_count = int(views.get(page_uid, 0) or 0)
        explicit_scale_count = int(explicit_views.get(page_uid, 0) or 0)
        ann_total = int(annotation_total.get(page_uid, 0) or 0)
        ann_supported = int(annotation_supported.get(page_uid, 0) or 0)
        ann_associated = int(annotation_associated.get(page_uid, 0) or 0)
        if requires_alternative or extraction_status == "alternative_required":
            strategy = (
                STRATEGY_MIXED
                if (span_count or primitive_count)
                else STRATEGY_RASTER_OCR
            )
        elif primitive_count:
            strategy = STRATEGY_NATIVE_GEOMETRY
        elif span_count:
            strategy = STRATEGY_NATIVE_DOCUMENTARY
        elif char_count >= max(1, int(min_native_text_chars)):
            strategy = STRATEGY_NATIVE_DOCUMENTARY
        elif image_count:
            strategy = STRATEGY_RASTER_OCR
        else:
            strategy = STRATEGY_UNREADABLE
        profile = PageEvidenceProfile(
            page_uid=page_uid,
            page_index=int(row["page_index"]) if row["page_index"] is not None else None,
            rel_path=str(row["rel_path"]) if row["rel_path"] else None,
            drawing_identifier=str(row["full_identifier"]) if row["full_identifier"] else None,
            discipline=_normalized_discipline(row["discipline"]),
            drawing_type=str(row["drawing_type"]) if row["drawing_type"] else None,
            drawing_category=str(row["drawing_category"]) if row["drawing_category"] else None,
            identity_authority=identity_authority,
            identity_agreement=str(row["agreement"]) if row["agreement"] else None,
            extraction_status=extraction_status,
            requires_alternative=requires_alternative,
            char_count=char_count,
            span_count=span_count,
            image_block_count=image_count,
            primitive_count=primitive_count,
            rotation=int(row["rotation"]) if row["rotation"] is not None else None,
            view_count=view_count,
            explicit_view_scales=explicit_scale_count,
            annotation_total=ann_total,
            annotation_supported=ann_supported,
            annotation_associated=ann_associated,
            reference_count=int(references.get(page_uid, 0) or 0),
            marker_count=int(markers.get(page_uid, 0) or 0),
            relationship_count=int(relationships.get(page_uid, 0) or 0),
            titleblock_field_count=int(titleblock_fields.get(page_uid, 0) or 0),
            explicit_property_evidence=page_uid in explicit_property_pages,
            ocr_status=ocr_status.get(page_uid),
            strategy=strategy,
            ocr_body_line_count=int(ocr_body_lines.get(page_uid, 0) or 0),
        )
        checks = _page_checks(
            profile,
            is_duplicate_page=page_uid in duplicate_pages,
            is_chain_page=page_uid in chain_pages,
            is_foundation_page=page_uid in foundation_pages,
            is_opening_page=page_uid in opening_pages,
            is_level_page=page_uid in level_pages,
            run_page_count=len(rows),
        )
        escalations = _page_escalations(
            profile,
            ocr_requested=ocr_requested,
            ocr_feature_requested=ocr_feature_requested,
        )
        profiles.append(
            PageEvidenceProfile(
                **{
                    **profile.__dict__,
                    "checks": checks,
                    "escalations": escalations,
                }
            )
        )

    profiles.sort(key=lambda p: (p.page_index if p.page_index is not None else 0, p.page_uid))
    selection = _selection_summary(
        profiles, duplicate_pages, chain_pages, foundation_pages, opening_pages, level_pages
    )
    limitations = _plan_limitations(profiles)
    return AdaptiveAnalysisPlan(
        version=ADAPTIVE_ANALYSIS_VERSION,
        run_id=run_id,
        generated_at=utcnow(),
        state=PLAN_STATE_PLANNED,
        engine_version=str(engine_version or ""),
        duplicate_dimension_version=_duplicate_version(),
        pages=tuple(profiles),
        selection=selection,
        limitations=limitations,
    )


def _duplicate_version() -> str:
    from .duplicate_dimension import DUPLICATE_DIMENSION_VERSION

    return DUPLICATE_DIMENSION_VERSION


def _selection_summary(
    profiles: Sequence[PageEvidenceProfile],
    duplicate_pages: Iterable[str],
    chain_pages: Iterable[str] = (),
    foundation_pages: Iterable[str] = (),
    opening_pages: Iterable[str] = (),
    level_pages: Iterable[str] = (),
) -> dict[str, Any]:
    by_check: dict[str, dict[str, Any]] = {}
    for profile in profiles:
        for check_id, decision in profile.checks.items():
            entry = by_check.setdefault(
                check_id,
                {
                    "check_id": check_id,
                    "title_is": CHECK_BY_ID.get(check_id, {}).get("title_is", check_id),
                    "implemented": bool(CHECK_BY_ID.get(check_id, {}).get("implemented", False)),
                    "selected": 0,
                    "eligible": 0,
                    "not_applicable": 0,
                    "deferred": 0,
                    "unsupported": 0,
                    "selected_pages": [],
                },
            )
            key = {
                DECISION_SELECTED: "selected",
                DECISION_ELIGIBLE: "eligible",
                DECISION_NOT_APPLICABLE: "not_applicable",
                DECISION_DEFERRED: "deferred",
                DECISION_UNSUPPORTED: "unsupported",
            }.get(decision, "not_applicable")
            entry[key] += 1
            if decision in (DECISION_SELECTED, DECISION_ELIGIBLE) and len(
                entry["selected_pages"]
            ) < 20:
                entry["selected_pages"].append(profile.page_uid)
    strategies: dict[str, int] = {}
    for profile in profiles:
        strategies[profile.strategy] = strategies.get(profile.strategy, 0) + 1
    return {
        "checks": [by_check[k] for k in sorted(by_check)],
        "strategies": strategies,
        "pages_total": len(profiles),
        "pages_selected_for_duplicate_check": len(set(duplicate_pages)),
        "pages_selected_for_dimension_chain_check": len(set(chain_pages)),
        "pages_selected_for_chain_member_check": len(set(chain_pages)),
        "pages_selected_for_foundation_check": len(set(foundation_pages)),
        "pages_selected_for_opening_schedule_check": len(set(opening_pages)),
        "pages_selected_for_level_consistency_check": len(set(level_pages)),
        "pages_with_supported_annotations": sum(
            1 for p in profiles if p.annotation_supported
        ),
        "pages_with_associated_annotations": sum(
            1 for p in profiles if p.annotation_associated
        ),
        "pages_with_explicit_property_evidence": sum(
            1 for p in profiles if p.explicit_property_evidence
        ),
        "pages_with_relationships": sum(1 for p in profiles if p.relationship_count),
        "pages_with_references": sum(1 for p in profiles if p.reference_count),
        "unsupported_checks": sorted(
            k for k, v in CHECK_BY_ID.items() if not v.get("implemented")
        ),
    }


def _plan_limitations(profiles: Sequence[PageEvidenceProfile]) -> tuple[str, ...]:
    out: list[str] = []
    raster = sum(
        1
        for p in profiles
        if p.strategy in (STRATEGY_RASTER_OCR, STRATEGY_MIXED)
    )
    if raster:
        # EV-15B-2b: the Icelandic text is byte-identical to the former f-string;
        # ``icelandic()`` also records the message so the stored limitation can be
        # rendered in English at read time (message_index).
        out.append(ADM.PLAN_RASTER(n=raster).icelandic())
    unassociated = sum(
        1 for p in profiles if p.annotation_supported > p.annotation_associated
    )
    if unassociated:
        out.append(ADM.PLAN_UNASSOCIATED(n=unassociated).icelandic())
    unknown_discipline = sum(1 for p in profiles if not p.discipline)
    if unknown_discipline:
        out.append(ADM.PLAN_UNKNOWN_DISCIPLINE(n=unknown_discipline).icelandic())
    callout_pages = sum(1 for p in profiles if p.reference_count and p.marker_count)
    if callout_pages:
        out.append(ADM.PLAN_UNSUPPORTED().icelandic())
    return tuple(out)


# ---------------------------------------------------------------------------
# Persistence and read-back
# ---------------------------------------------------------------------------


def record_adaptive_plan(
    db: Any,
    plan: AdaptiveAnalysisPlan,
    *,
    state: str | None = None,
    outcome: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Append one plan/outcome record. No schema change; append-only."""

    payload = plan.to_dict()
    if state is not None:
        payload["state"] = str(state)
    if outcome is not None:
        payload["outcome"] = dict(outcome)
    payload["fingerprint"] = plan.fingerprint()
    db.add_event(
        plan.run_id,
        ADAPTIVE_PLAN_EVENT_KIND,
        json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str),
    )
    # EV-15B-2b: the stored limitation sentences are catalogue messages registered
    # by ``_plan_limitations``; persist them now (append-only ``message_index``), so
    # a run with no findings still exposes English at read time. The stored plan
    # JSON is unchanged, and a pre-v19 database simply keeps them buffered.
    from .messages import flush_pending

    with db.transaction() as cursor:
        flush_pending(cursor, db)
    return payload


def latest_adaptive_plan(db: Any, run_id: str) -> dict[str, Any] | None:
    """The latest persisted adaptive plan for ``run_id``, or ``None``.

    A run that predates the adaptive layer returns ``None``. That is not the
    same as "no checks were needed"; the caller must state the absence
    explicitly.
    """

    if not _table_exists(db, "run_events"):
        return None
    row = db.conn.execute(
        "SELECT detail FROM run_events WHERE run_id = ? AND kind = ? "
        "ORDER BY event_id DESC LIMIT 1",
        (run_id, ADAPTIVE_PLAN_EVENT_KIND),
    ).fetchone()
    if row is None or not row["detail"]:
        return None
    value = _json_object(row["detail"])
    return value or None


def outcome_summary(
    db: Any, run_id: str, detection_id: str | None
) -> dict[str, Any]:
    """Summarise the actual per-check outcomes for one detection pass."""

    if not detection_id or not _table_exists(db, "rule_evaluations"):
        return {}
    corroborated = 0
    conflicting = 0
    readings = 0
    pages_examined = 0
    pages_applicable = 0
    for row in db.conn.execute(
        "SELECT outcome, records_examined, records_applicable, details_json "
        "FROM rule_evaluations WHERE detection_id = ? AND rule_id = ?",
        (detection_id, DUPLICATE_DIMENSION_RULE_ID),
    ).fetchall():
        pages_examined += 1
        detail = _json_object(row["details_json"])
        corroborated += int(detail.get("corroborated_groups") or 0)
        conflicting += int(detail.get("conflicting_groups") or 0)
        readings += int(detail.get("readings_examined") or 0)
        if int(row["records_applicable"] or 0) > 0:
            pages_applicable += 1
    return {
        "duplicate_dimension": {
            "version": _duplicate_version(),
            "pages_examined": pages_examined,
            "pages_applicable": pages_applicable,
            "corroborated_groups": corroborated,
            "conflicting_groups": conflicting,
            "readings_examined": readings,
            "findings": conflicting,
        }
    }


def contract_projection(plan: Mapping[str, Any] | None) -> dict[str, Any]:
    """A bounded, read-only projection of the persisted plan for the UI/PDF.

    The full per-page plan remains in the append-only event. The contract keeps
    the check selection and a bounded set of exemplar pages so a reviewer can
    see the strategy without the contract becoming an unbounded document.
    """

    if not isinstance(plan, Mapping):
        return {
            "available": False,
            "version": ADAPTIVE_ANALYSIS_VERSION,
            "reason": "no persisted adaptive plan exists for this run",
        }
    selection = plan.get("selection") if isinstance(plan.get("selection"), Mapping) else {}
    pages = plan.get("pages") if isinstance(plan.get("pages"), list) else []
    interesting: list[dict[str, Any]] = []
    for page in pages:
        if not isinstance(page, Mapping):
            continue
        checks = page.get("checks") if isinstance(page.get("checks"), Mapping) else {}
        if any(
            checks.get(check_id) != DECISION_NOT_APPLICABLE
            for check_id in (DUPLICATE_DIMENSION_RULE_ID,)
        ) or page.get("escalations"):
            interesting.append(
                {
                    "page_uid": page.get("page_uid"),
                    "page_index": page.get("page_index"),
                    "rel_path": page.get("rel_path"),
                    "drawing_identifier": page.get("drawing_identifier"),
                    "strategy": page.get("strategy"),
                    "identity_authority": page.get("identity_authority"),
                    "discipline": page.get("discipline"),
                    "checks": dict(checks),
                    "escalations": list(page.get("escalations") or ()),
                }
            )
        if len(interesting) >= 20:
            break
    return {
        "available": True,
        "version": str(plan.get("version") or ADAPTIVE_ANALYSIS_VERSION),
        "state": plan.get("state"),
        "generated_at": plan.get("generated_at"),
        "engine_version": plan.get("engine_version"),
        "duplicate_dimension_version": plan.get("duplicate_dimension_version"),
        "selection": dict(selection),
        "outcome": dict(plan.get("outcome") or {})
        if isinstance(plan.get("outcome"), Mapping)
        else None,
        "limitations": list(plan.get("limitations") or ()),
        "exemplar_pages": interesting,
    }


def _stored_limitation_english(text: str, resolver: Any = None) -> str | None:
    """English for a STORED limitation sentence, or ``None`` (never guessed).

    A plan written by 0.10.1 registered its limitation messages when the plan was
    persisted, so the message index (or this process's registry) can render them.
    A plan written before 0.10.1 has no message and stays Icelandic.
    """
    if not text:
        return None
    message = known(text)
    if not message.untranslated_texts():
        english = message.render("en")
        if english and english != text:
            return english
    if resolver is not None:
        return resolver.english(text)
    return None


def plan_limitations_for_contract(
    plan: Mapping[str, Any] | None,
    locale: str = "is",
    english_resolver: Any = None,
) -> tuple[str, ...]:
    """Bounded, truthful limitation lines derived from a persisted plan.

    ``locale`` (``"is"`` default) renders the two computed sentences in the
    requested language. The stored ``_plan_limitations`` sentences render English
    only when their stored message is available; otherwise they stay the stored
    Icelandic text (a plan written before 0.10.1, or no message row).
    """

    locale = normalize_locale(locale)
    if not isinstance(plan, Mapping):
        return ()
    selection = plan.get("selection") if isinstance(plan.get("selection"), Mapping) else {}
    strategies = selection.get("strategies") if isinstance(selection.get("strategies"), Mapping) else {}
    pages = int(selection.get("pages_total") or 0)
    native = int(strategies.get(STRATEGY_NATIVE_GEOMETRY, 0) or 0)
    documentary = int(strategies.get(STRATEGY_NATIVE_DOCUMENTARY, 0) or 0)
    raster = int(strategies.get(STRATEGY_RASTER_OCR, 0) or 0)
    mixed = int(strategies.get(STRATEGY_MIXED, 0) or 0)
    unsupported = selection.get("unsupported_checks") or []
    outcome = plan.get("outcome") if isinstance(plan.get("outcome"), Mapping) else {}
    duplicate = outcome.get("duplicate_dimension") if isinstance(outcome.get("duplicate_dimension"), Mapping) else {}
    out: list[str] = [
        ADM.SUMMARY_PLAN(
            pages=pages,
            native=native,
            documentary=documentary,
            raster=raster,
            mixed=mixed,
            unsupported=len(unsupported),
        ).render(locale)
    ]
    if duplicate:
        out.append(
            ADM.SUMMARY_DUPLICATE(
                corroborated=int(duplicate.get("corroborated_groups") or 0),
                conflicting=int(duplicate.get("conflicting_groups") or 0),
                pages=int(duplicate.get("pages_applicable") or 0),
            ).render(locale)
        )
    for item in plan.get("limitations") or []:
        text = str(item)
        if locale == "en":
            text = _stored_limitation_english(text, english_resolver) or text
        out.append(text)
    # Keep the card bounded; duplicate lines are removed.
    deduped: list[str] = []
    for line in out:
        text = str(line).strip()
        if text and text not in deduped:
            deduped.append(text)
    return tuple(deduped[:6])


__all__ = [
    "ADAPTIVE_ANALYSIS_VERSION",
    "ADAPTIVE_PLAN_EVENT_KIND",
    "PLAN_STATE_OUTCOME_RECORDED",
    "PLAN_STATE_PLANNED",
    "CHECK_BY_ID",
    "CHECK_REGISTRY",
    "IMPLEMENTED_DISCIPLINE_CHECKS",
    "PageEvidenceProfile",
    "AdaptiveAnalysisPlan",
    "build_adaptive_plan",
    "contract_projection",
    "latest_adaptive_plan",
    "outcome_summary",
    "plan_limitations_for_contract",
    "record_adaptive_plan",
]
