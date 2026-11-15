"""Phase 5D — professional Icelandic engineering review report (PDF).

This module turns the persisted, human-reviewed project data (the Phase 5C.1
review contract + the Phase 4E.4 drawing-evidence contract + the append-only
review history) into a real, self-contained A4 PDF that an engineer can inspect,
retain and share.

Design guarantees
-----------------
* **Read-only.** It never writes to the database and never modifies a source
  PDF. It is built entirely from the existing read-only contracts, so a
  historical (pre-v8) project is reported honestly and no migration is run.
* **No external model.** Report generation is completely local; no PDF content
  is ever sent to a model, and no credential or secret can enter the report.
* **No invented content.** A drawing excerpt is rendered only from a recorded
  ``exact``/``approximate`` evidence location using the original registered PDF
  (re-verified by the safe resolver). Where no reliable location exists the
  report degrades to a text-only reference.
* **Trust is preserved.** A finding is grouped by its *human* review status. An
  unreviewed AI candidate is never presented as a confirmed engineering error,
  and the report never claims formal engineering approval or certification.
* **Atomic export.** The PDF is written to a temporary file and renamed into
  place only after it is complete, so a failed export never leaves a misleading
  partial report.
"""

from __future__ import annotations

import hashlib
import math
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath

from .constants import (
    CONF_INSUFFICIENT,
    CONF_POSSIBLE,
    CONF_REVISION_CHANGE,
    CONF_STRONG,
    CONF_VERIFIED,
    CONF_VISUAL,
    DIM_BASIS_NATIVE_SPECIFICATION,
    REVIEW_ACCEPTED,
    REVIEW_DEFERRED,
    REVIEW_OPEN,
    REVIEW_REJECTED,
    REVIEW_RESOLVED,
    REVIEW_UNREVIEWED,
    SEV_CRITICAL,
    SEV_INQUIRY,
    SEV_WARNING,
    VCAT_REVISION_CHANGE,
)
from . import presentation_is
from .messages import normalize_locale
from .native_dimension_comparison import (
    CROSS_DRAWING_REFUSAL_SUBJECT_LOCAL_UNPROVEN,
    CROSS_REVISION_REFUSAL_EVIDENCE_AUTHORITY_UNPROVEN,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_AUTHORITY_UNPROVEN,
    CROSS_REVISION_REFUSAL_PRINTED_IDENTITY_OCR_SUPPORTED,
    cross_revision_engineering_gap,
    cross_view_engineering_gap,
)
from .review_contract import build_review_contract
from .storage import Database

REPORT_TYPE = "bim_review_engine.engineering_review_report"
#: 1.5.37 (EV-9A) carries the R-D2 "could not check" coverage limitation and the
#: EV-9A rule versions; no finding, comparison or counter changes.
#: 1.5.38 (EV-9A-F) keys that limitation on the contract `could_not_check` state
#: (native-only runs emit no line) and carries the EV-9A-F rule versions.
#: 1.5.39 (EV-11A) carries the `identity_low` coverage limitation, keyed on the
#: contract identity state, into both report kinds.
REPORT_VERSION = "1.5.41"

#: Two deliberately different reporting experiences over the *same* persisted
#: evidence. ``management`` is a concise executive overview; ``detailed`` keeps
#: the full technical appendix. Neither can change a finding or its review state.
REPORT_KIND_MANAGEMENT = "management"
REPORT_KIND_DETAILED = "detailed"
REPORT_KINDS = (REPORT_KIND_MANAGEMENT, REPORT_KIND_DETAILED)
REPORT_KIND_TITLES_IS = {
    REPORT_KIND_MANAGEMENT: "Teikningayfirferð — Yfirlit greiningar",
    REPORT_KIND_DETAILED: "Teikningayfirferð — Ítarleg greinargerð",
}
REPORT_KIND_SUBTITLES_IS = {
    REPORT_KIND_MANAGEMENT: "Stjórnendayfirlit yfir staðbundna greiningu teikningasafns",
    REPORT_KIND_DETAILED: "Verkfræðileg greinargerð með sönnunargögnum úr PDF-teikningum",
}


def normalize_report_kind(value: str | None) -> str:
    """Map an arbitrary report kind to a supported one (fail-safe → detailed)."""
    v = str(value or "").strip().lower()
    return v if v in REPORT_KINDS else REPORT_KIND_DETAILED

#: Report templates. ``default`` is the neutral layout (unchanged); ``verkis``
#: applies the Verkís-branded header/footer. Company presentation is kept separate
#: from the engineering content, which is identical for every template — so changing
#: the template can never change a finding, an evidence reference or the coverage
#: statement.
TEMPLATE_DEFAULT = "default"
TEMPLATE_VERKIS = "verkis"
REPORT_TEMPLATES = (TEMPLATE_DEFAULT, TEMPLATE_VERKIS)

#: The authentic Verkís asset supplied by the operator on 2026-10-19. The
#: packaged file is verified byte-for-byte before it is drawn; a missing or
#: modified asset fails the export instead of silently substituting the old
#: re-drawn approximation.
VERKIS_LOGO_FILENAME = "verkis-logo.png"
VERKIS_LOGO_SHA256 = "f2969ea6f5a042fbd0a636850890eb8d87e0eef48ce9dd80170e3d3cdbd38e19"
VERKIS_LOGO_HEIGHT_PT = 24.0


class ReportBrandingError(RuntimeError):
    """The authentic approved branding could not be verified for export."""


def normalize_template(value: str | None) -> str:
    """Map an arbitrary template name to a supported one (fail-safe → default)."""
    v = str(value or "").strip().lower()
    return v if v in REPORT_TEMPLATES else TEMPLATE_DEFAULT


# ---------------------------------------------------------------------------
# Vocabulary (Icelandic labels; the persisted keys remain the source of truth)
# ---------------------------------------------------------------------------

SEVERITY_IS = {
    SEV_CRITICAL: "Alvarlegt",
    SEV_WARNING: "Viðvörun",
    SEV_INQUIRY: "Fyrirspurn",
}
CONFIDENCE_IS = {
    CONF_VERIFIED: "Staðfest mótsögn",
    CONF_STRONG: "Sterkt tilfelli",
    CONF_POSSIBLE: "Mögulegt ósamræmi",
    CONF_INSUFFICIENT: "Ófullnægjandi gögn",
    CONF_VISUAL: "Þarf myndræna yfirferð",
    CONF_REVISION_CHANGE: "Greind breyting milli útgáfa",
}
REVIEW_STATUS_IS = {
    REVIEW_UNREVIEWED: "Óyfirfarin",
    REVIEW_OPEN: "Opin",
    REVIEW_ACCEPTED: "Staðfest",
    REVIEW_REJECTED: "Hafnað",
    REVIEW_RESOLVED: "Leyst",
    REVIEW_DEFERRED: "Frestað",
}
CATEGORY_IS = {
    "conflicting_drawing_identity": "Ósamræmi í auðkenni teikningar",
    "conflicting_marker_target": "Ósamræmi í merki/vísum",
    "inconsistent_section_detail_identity": "Ósamræmi í snið- eða deili-auðkenni",
    "missing_or_unresolved_target": "Vantar eða óleysta vísum",
    "unexpected_duplicate_identifier": "Óvænt tvítekning auðkennis",
    "broken_or_conflicting_relationship": "Rofin eða ósamræmd tengsl",
    "numbering_reference_consistency": "Samræmi númera og vísana",
    "drawing_set_consistency": "Samræmi teikningasafns",
    "ocr_documentary_coordination": "OCR-tilvísun úr skönnuðu blaði",
    "conflicting_dimension": "Misræmi í vídd",
    "conflicting_explicit_property": "Mismunandi gildi fyrir sama skýrta eiginleika",
    "conflicting_project_identity": "Prentað verkefnisnúmer víkur frá safninu",
    "conflicting_technical_note": "Misræmi í tækniskýringu",
    "revision_dimension_change": "Breyting á málsetningu milli teikningaútgáfa",
    "inconsistent_representation": "Ósamræmd framsetning",
    "visual_other": "Önnur sjónræn athugun",
    "foundation_type_consistency": "Undirstaða á grunnmynd passar ekki við gerðarteikningu",
    "opening_property_consistency": "Hurða-/gluggategund ber ekki sama eiginleika í tveimur sýnum",
    "level_elevation_consistency": "GK-hæðarsamræmi milli teikninga",
    "dimension_chain_member_contradiction": "Hlutmál í víddarkeðju stemmir ekki við teiknaða lengd",
}
EVIDENCE_STATUS_IS = {
    "exact": "Nákvæm staðsetning - textalag PDF",
    "approximate": "Áætluð staðsetning - ekki nákvæm",
    "sheet_only": "Aðeins teikningin - engin staðsetning skráð",
}

# Per-file extraction outcome, shown in the drawing-set table so a reader can
# distinguish a fully extracted sheet from one that failed or is still pending.
_FILE_STATUS_IS = {
    "extracted": "Útdráttur lokið",
    "alternative_required": "Krefst sjónræns lestrar",
    "failed": "Mistókst",
    "pending": "Í bið",
    "processing": "Í vinnslu",
    "changed": "Breytt eftir skráningu",
    "unreadable": "Ólæsileg",
}

# Human-readable bucket definitions, in report order.
GROUP_ORDER = ("confirmed", "investigation", "unreviewed", "rejected", "stale")
GROUP_TITLES_IS = {
    "confirmed": "Staðfestar niðurstöður - yfirfarnar af manni",
    "investigation": "Niðurstöður sem þarfnast frekari rannsóknar",
    # Covers *both* deterministic rule findings and AI-supported candidates, so a
    # deterministic finding is never mis-described as an AI proposal.
    "unreviewed": "Óyfirfarnar niðurstöður greiningarvélarinnar",
    "rejected": "Hafnaðar eða leystar niðurstöður",
    "stale": "Úreltar niðurstöður - ekki staðfestar í nýjustu greiningu",
}
GROUP_NOTE_IS = {
    "confirmed": "Niðurstöður sem yfirferðarmaður hefur samþykkt sem raunverulegar.",
    "investigation": "Niðurstöður sem yfirferðarmaður hefur merkt opin eða frestað.",
    "unreviewed": "Niðurstöður greiningarvélarinnar sem engin mannleg ákvörðun "
                  "liggur fyrir um. Þær eru EKKI staðfestar staðreyndir. Uppruni "
                  "einstakra niðurstaðna kemur fram í upprunahluta skýrslunnar.",
    "rejected": "Niðurstöður sem yfirferðarmaður hefur hafnað eða merkt leystar.",
    "stale": "Niðurstöður sem nýjasta greiningin staðfesti ekki. Söguleg yfirferð er varðveitt "
             "en á ekki við núverandi gögn.",
}

DISCLAIMER_IS = (
    "Þessi skýrsla er vinnugagn sem byggir á skráðum greiningargögnum og mannlegri yfirferð. "
    "Hún er ekki formleg verkfræðileg samþykkt, vottun eða hönnunaryfirlýsing."
)


# ---------------------------------------------------------------------------
# Options
# ---------------------------------------------------------------------------


@dataclass
class ReportOptions:
    """What to include in the report and how to identify it."""

    scope: str = "confirmed"
    include_confirmed: bool | None = None
    include_investigation: bool | None = None
    include_unreviewed: bool | None = None
    include_rejected: bool | None = None
    include_stale: bool | None = None
    include_history: bool = False
    include_evidence: bool = True
    include_approximate_evidence: bool = True
    max_evidence_images: int = 160
    project_name: str | None = None
    project_number: str | None = None
    discipline: str | None = None
    client: str | None = None
    stage: str | None = None
    work_package: str | None = None
    report_revision: str | None = None
    generated_by: str | None = None
    generated_at: str | None = None
    project_root: str | None = None
    visual_run_id: str | None = None
    company_name: str | None = None
    logo_path: str | None = None
    #: Presentation template: ``"default"`` (neutral) or ``"verkis"`` (branded).
    #: It affects only header/footer/cover chrome, never the engineering content.
    template: str = TEMPLATE_DEFAULT
    #: Reporting experience: ``"management"`` (concise executive overview) or
    #: ``"detailed"`` (full technical appendix). The persisted evidence is the
    #: same; only selection/detail changes.
    report_kind: str = REPORT_KIND_DETAILED
    #: Optional explicit title override. Empty means the kind's standard title.
    report_title: str | None = None
    #: Report language, ``"is"`` (default and authority) or ``"en"`` (EV-15B).
    locale: str = "is"

    _SCOPE_DEFAULTS = {
        "confirmed": {"confirmed": True, "investigation": False,
                      "unreviewed": False, "rejected": False, "stale": False},
        "reviewed": {"confirmed": True, "investigation": True,
                     "unreviewed": False, "rejected": True, "stale": False},
        "reviewed_incl_stale": {"confirmed": True, "investigation": True,
                                "unreviewed": False, "rejected": True, "stale": True},
        "all": {"confirmed": True, "investigation": True,
                "unreviewed": True, "rejected": True, "stale": True},
    }

    def resolved_groups(self) -> dict[str, bool]:
        scope = self.scope if self.scope in self._SCOPE_DEFAULTS else "confirmed"
        base = dict(self._SCOPE_DEFAULTS[scope])
        for key, override in (
            ("confirmed", self.include_confirmed),
            ("investigation", self.include_investigation),
            ("unreviewed", self.include_unreviewed),
            ("rejected", self.include_rejected),
            ("stale", self.include_stale),
        ):
            if override is not None:
                base[key] = bool(override)
        return base

    def to_dict(self) -> dict:
        return {
            "scope": self.scope,
            "groups": self.resolved_groups(),
            "include_history": self.include_history,
            "include_evidence": self.include_evidence,
            "include_approximate_evidence": self.include_approximate_evidence,
            "project_name": self.project_name,
            "project_number": self.project_number,
            "discipline": self.discipline,
            "client": self.client,
            "stage": self.stage,
            "work_package": self.work_package,
            "report_revision": self.report_revision,
            "generated_by": self.generated_by,
            "visual_run_id": self.visual_run_id,
            "company_name": self.company_name,
            "logo": bool(self.logo_path),
            "template": normalize_template(self.template),
            "report_kind": normalize_report_kind(self.report_kind),
            "report_title": self.report_title,
            "locale": normalize_locale(self.locale),
        }


@dataclass
class ReportResult:
    output_path: str
    page_count: int
    included_findings: int
    excluded_findings: int
    evidence_images: int
    evidence_unavailable: int
    sha256: str
    size_bytes: int
    generated_at: str
    buckets: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    template: str = TEMPLATE_DEFAULT
    report_kind: str = REPORT_KIND_DETAILED

    def to_dict(self) -> dict:
        return {
            "output_path": self.output_path,
            "page_count": self.page_count,
            "included_findings": self.included_findings,
            "excluded_findings": self.excluded_findings,
            "evidence_images": self.evidence_images,
            "evidence_unavailable": self.evidence_unavailable,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
            "generated_at": self.generated_at,
            "buckets": self.buckets,
            "warnings": self.warnings,
            "report_type": REPORT_TYPE,
            "report_version": REPORT_VERSION,
            "template": normalize_template(self.template),
            "report_kind": normalize_report_kind(self.report_kind),
        }


# ---------------------------------------------------------------------------
# Data collection (deterministic; JSON-serializable)
# ---------------------------------------------------------------------------


def _bucket_for(finding: dict) -> str:
    """Assign a finding to exactly one report bucket.

    A superseded/stale finding is its own bucket regardless of status (so a
    review that no longer matches current evidence is never presented as a
    current confirmation). Otherwise the human review status decides.
    """
    if finding.get("machine_stale"):
        return "stale"
    status = finding.get("review_status") or REVIEW_UNREVIEWED
    if status == REVIEW_ACCEPTED:
        return "confirmed"
    if status in (REVIEW_OPEN, REVIEW_DEFERRED):
        return "investigation"
    if status in (REVIEW_REJECTED, REVIEW_RESOLVED):
        return "rejected"
    return "unreviewed"


def _source_drawing_label(finding: dict) -> str | None:
    ev = finding.get("evidence") or {}
    ids: list[str] = []
    for side in ev.get("source_locations") or []:
        ident = side.get("drawing_identifier") or (side.get("pdf") or {}).get("rel_path")
        if ident and ident not in ids:
            ids.append(ident)
    if ids:
        return "; ".join(ids)
    src = ev.get("source") or {}
    return src.get("drawing_identifier") or (src.get("pdf") or {}).get("rel_path")


def _drawing_set_review(db: Database, run_id: str) -> dict:
    """Derive the Phase 22 package review from persisted evidence (read-only).

    This is the same deterministic projection the Results inspector uses. It
    never opens a PDF for extraction, never writes a comparison and never calls
    a provider. A pre-v13 database or stale evidence is reported honestly as
    unavailable rather than being presented as a current package result.
    """
    try:
        from .drawing_set_review import load_drawing_set_review

        return load_drawing_set_review(db, run_id)
    except Exception as exc:  # noqa: BLE001 - the report must still be produced
        # The report must still be produced from the findings/comparisons that
        # do exist, but the failure is named instead of hidden behind a generic
        # "unavailable": a real defect must remain diagnosable.
        return {
            "available": False,
            "reason": (
                "Teikningasafnsyfirferð tókst ekki úr þeim gögnum sem eru "
                f"vistuð í þessum gagnagrunni ({exc.__class__.__name__}: {exc})."
            ),
        }


def collect_report_data(db: Database, run_id: str, options: ReportOptions) -> dict:
    """Assemble the complete, deterministic report model from persisted data."""
    contract = build_review_contract(db, run_id, options.visual_run_id)
    run = contract["run"]
    findings = contract.get("findings", [])
    group_by_key = {
        group.get("issue_key"): group
        for group in contract.get("finding_issue_groups") or []
        if isinstance(group, dict)
    }
    history_meta = contract.get("review_history", {})
    audit_available = bool(history_meta.get("audit_events_available"))

    buckets: dict[str, list[dict]] = {key: [] for key in GROUP_ORDER}
    history_by_key: dict[str, list[dict]] = {}

    for f in findings:
        bucket = _bucket_for(f)
        item = {
            "finding_id": f["finding_id"],
            "kind": f["kind"],
            "origin": f.get("origin"),
            "group": bucket,
            "rule_id": f.get("rule_id"),
            "category": f.get("category"),
            "severity": f.get("severity"),
            "confidence": f.get("confidence"),
            "machine_status": f.get("machine_status"),
            "review_status": f.get("review_status") or REVIEW_UNREVIEWED,
            "review_note": f.get("review_note"),
            "reviewed_by": f.get("reviewed_by"),
            "reviewed_at": f.get("reviewed_at"),
            "review_revision": f.get("review_revision"),
            "machine_stale": bool(f.get("machine_stale")),
            "trust_level": f.get("trust_level"),
            "title_is": f.get("title_is"),
            "summary_is": f.get("summary_is"),
            "detail_is": f.get("detail_is"),
            "uncertainty_is": f.get("uncertainty_is"),
            "fingerprint": f.get("fingerprint"),
            "source_identifier": _source_drawing_label(f),
            "issue_key": f.get("issue_key"),
            "issue_occurrence_count": int(
                (group_by_key.get(f.get("issue_key")) or {}).get("occurrence_count")
                or 1
            ),
            "evidence": f.get("evidence") or {},
            # CORE 3A-R: explicit same-sheet cross-view side-by-side evidence.
            # This is the contract projection; the PDF never re-derives it.
            "cross_view": f.get("cross_view"),
            # CORE 3B: explicit cross-revision side-by-side evidence and any
            # lower-authority duplicate claim retained for provenance/review.
            "revision_pair": f.get("revision_pair"),
            "chain_member": f.get("chain_member"),
            "duplicate_claims": f.get("duplicate_claims"),
        }
        buckets[bucket].append(item)
        key = f"{f['kind']}:{f['finding_id']}"
        if options.include_history and audit_available:
            try:
                from .review_mutation import list_review_events

                history_by_key[key] = list_review_events(
                    db, run_id, f["kind"], int(f["finding_id"])
                )
            except Exception:  # pragma: no cover - defensive
                history_by_key[key] = []

    groups = options.resolved_groups()
    included: list[dict] = []
    for key in GROUP_ORDER:
        if groups.get(key):
            included.extend(buckets[key])
    included_issue_counts: dict[str, int] = {}
    for item in included:
        issue_key = str(item.get("issue_key") or "")
        if issue_key:
            included_issue_counts[issue_key] = (
                included_issue_counts.get(issue_key, 0) + 1
            )
    for item in included:
        issue_key = str(item.get("issue_key") or "")
        item["issue_included_count"] = included_issue_counts.get(issue_key, 1)

    counts = contract.get("counts", {})
    run_detail = dict(db.get_run(run_id) or {})
    drawing_set_review = _drawing_set_review(db, run_id)
    analysis_mode = contract.get("analysis_mode", {}) or {}
    observations = contract.get("observations", {}) or {}
    v2 = analysis_mode.get("v2") or {}
    v1 = analysis_mode.get("v1") or {}
    v1_accounting = v1.get("provider_accounting") or {}
    # Provider truth is accounted explicitly. A configured provider name is not
    # evidence of use; a local refusal is not an external transmission; a
    # scripted fixture is not a live model. V2 keeps its durable ledger
    # projection; V1 uses the persisted visual-run provider responses.
    if v2:
        if v2.get("provider_fixture"):
            provider_state = "scripted_local"
        elif v2.get("provider_live") and int(v2.get("live_requests") or 0) > 0:
            provider_state = "external_confirmed"
        elif v2.get("provider_live"):
            provider_state = "configured_not_invoked"
        else:
            provider_state = "offline_local"
        provider_accounting = {
            "available": True,
            "scope": "v2_durable",
            "configured": bool(v2.get("provider_live") or v2.get("provider_fixture")),
            "attempted_external": bool(v2.get("provider_live")),
            "used_external": bool(
                v2.get("provider_live") and int(v2.get("live_requests") or 0) > 0
            ),
            "external_provider_requests": int(v2.get("live_requests") or 0),
            # The durable V2 ledger records requests, not a response count. Do
            # not invent a response total.
            "external_provider_responses": None,
            "local_refused_provider_responses": None,
            "scripted_provider_responses": None,
            "provider_rows": [],
            "provider_names": [],
        }
    else:
        provider_state = str(v1.get("provider_state") or "unknown")
        provider_accounting = dict(v1_accounting)
    provider_used = bool(provider_accounting.get("used_external"))
    provider_configured = bool(provider_accounting.get("configured"))
    provider_attempted = bool(provider_accounting.get("attempted_external"))
    provider_fixture = (
        v2.get("provider_fixture")
        if v2
        else ({"kind": "scripted_fixture"} if provider_state == "scripted_local" else None)
    )
    ai = {
        "mode": analysis_mode.get("mode"),
        "recorded": bool(analysis_mode.get("recorded")),
        # ``provider_live`` now means *confirmed* external provider activity, not
        # the configured visual-run flag.
        "provider_live": provider_used,
        "live_requests": (
            int(v2.get("live_requests") or 0)
            if v2
            else int(provider_accounting.get("external_provider_responses") or 0)
        ),
        "provider_fixture": provider_fixture,
        "provider_authorization": v2.get("provider_authorization"),
        "provider_usage": dict(v2.get("provider_usage") or {}),
        "measured_cost_usd": v2.get("measured_cost_usd"),
        "estimated_cost_usd": v2.get("estimated_cost_usd"),
        "provider_state": provider_state,
        "provider_accounting": provider_accounting,
        "provider_configured": provider_configured,
        "provider_attempted": provider_attempted,
        "provider_used": provider_used,
        "provider_unknown": provider_state == "unknown",
        "provider_names": list(provider_accounting.get("provider_names") or []),
        "external_provider_responses": provider_accounting.get(
            "external_provider_responses"
        ),
        "external_ok_responses": provider_accounting.get("external_ok_responses"),
        "external_parsed_ok_responses": provider_accounting.get(
            "external_parsed_ok_responses"
        ),
        "http_status_counts": dict(
            provider_accounting.get("http_status_counts") or {}
        ),
        "local_refused_provider_responses": provider_accounting.get(
            "local_refused_provider_responses"
        ),
        "scripted_provider_responses": provider_accounting.get(
            "scripted_provider_responses"
        ),
        "visual_findings": int(counts.get("provider_visual_findings") or 0),
        # Local OCR-corroborated deterministic findings are not provider
        # findings. They are reported separately so a fully offline report never
        # implies that local OCR required a remote model.
        "ocr_assisted_findings": int(counts.get("ocr_assisted_findings") or 0),
        "model_observations": int(observations.get("count") or 0),
        # Incremental engineering value is only *measured* when confirmed
        # external provider activity exists; a configured-but-unused AI feature
        # and a locally refused attempt are never counted.
        "incremental_value_measured": provider_used,
    }
    data = {
        "report_type": REPORT_TYPE,
        "report_version": REPORT_VERSION,
        "generated_at": options.generated_at or datetime.now(timezone.utc).isoformat(),
        "run": run,
        "run_detail": run_detail,
        "run_id": run_id,
        "drawing_set_review": drawing_set_review,
        "ai": ai,
        "analysis": contract.get("analysis", {}),
        # The run's explicit analysis mode and, for a V2 run, its honest coverage
        # (partial + unresolved mandatory questions). A worked report of a run that
        # did not obtain required evidence/comparisons must say so.
        "analysis_mode": contract.get("analysis_mode", {}),
        # Additive provider accounting for the report surfaces. V1 is scoped to
        # this run's visual provider responses; V2 remains the durable ledger.
        "provider_accounting": contract.get("provider_accounting"),
        "source_freshness": contract.get("source_freshness", {}),
        "native_dimension_comparison": contract.get("native_dimension_comparison"),
        "coverage": contract.get("coverage", {}),
        "analysis_coverage": contract.get("analysis_coverage", {}),
        "uncertainty": contract.get("uncertainty", {}),
        "comparisons": contract.get("comparisons", {}),
        "observations": contract.get("observations", {}),
        "review_history": {
            "audit_events_available": audit_available,
            "schema_version": history_meta.get("schema_version"),
        },
        "counts": counts,
        "issue_grouping": contract.get("issue_grouping", {}),
        "finding_issue_groups": contract.get("finding_issue_groups", []),
        "issue_group_by_key": group_by_key,
        "scope": options.to_dict(),
        "groups": {key: buckets[key] for key in GROUP_ORDER},
        "included": included,
        "history_by_key": history_by_key,
        "drawing_set": _drawing_set(db, run_id),
        "inventory": contract.get("inventory", {}),
        "project": {
            "name": options.project_name,
            "number": options.project_number,
            "discipline": options.discipline,
            "client": options.client,
            "stage": options.stage,
            "work_package": options.work_package,
            "origin": run.get("source_root"),
        },
    }
    data["limitations"] = _limitations(data)
    return data


def _drawing_set(db: Database, run_id: str) -> dict:
    """The analyzed drawing set: files with drawing numbers, revisions, scale."""
    files: dict[str, dict] = {}
    try:
        rows = db.conn.execute(
            """
            SELECT rf.rel_path AS rel_path, rf.sha256 AS sha256, rf.page_count AS page_count,
                   rf.status AS status,
                   EXISTS(
                       SELECT 1 FROM run_pages rp_alt
                       WHERE rp_alt.run_file_id = rf.run_file_id
                         AND rp_alt.status = 'alternative_required'
                   ) AS needs_alternative,
                   rp.page_index AS page_index,
                   di.full_identifier AS identifier, di.revision_issue AS revision,
                   di.scale AS scale, di.drawing_category AS category
            FROM run_files rf
            JOIN run_pages rp ON rp.run_file_id = rf.run_file_id
            LEFT JOIN drawing_identities di
                ON di.page_uid = rp.page_uid AND di.run_id = rf.run_id
            WHERE rf.run_id = ?
            ORDER BY rf.rel_path, rp.page_index
            """,
            (run_id,),
        ).fetchall()
    except Exception:  # pragma: no cover - defensive
        rows = []
    for r in rows:
        rel = r["rel_path"]
        entry = files.setdefault(rel, {
            "rel_path": rel,
            "sha256": r["sha256"],
            "page_count": r["page_count"],
            "status": r["status"],
            "needs_alternative": bool(r["needs_alternative"]),
            "identifiers": [],
            "revisions": [],
            "scales": [],
            "categories": [],
        })
        for bucket, value in (
            ("identifiers", r["identifier"]),
            ("revisions", r["revision"]),
            ("scales", r["scale"]),
            ("categories", r["category"]),
        ):
            if value and value not in entry[bucket]:
                entry[bucket].append(value)
    ordered = sorted(files.values(), key=lambda e: e["rel_path"])
    total_pages = sum(int(e["page_count"] or 0) for e in ordered)
    return {"files": ordered, "file_count": len(ordered), "page_count": total_pages}


def _v1_visual_limitation_lines(data: dict) -> list[str]:
    """Icelandic engineering-gap lines for a failed/incomplete V1 visual pass."""
    v1 = (data.get("analysis_mode") or {}).get("v1") or {}
    full = v1.get("full_visual") or {}
    if not full.get("available"):
        return []
    status = str(v1.get("execution_status") or "")
    tasks_total = int(full.get("tasks_total") or 0)
    tasks_failed = int(full.get("tasks_failed") or 0)
    pages_total = int(full.get("pages_total") or 0)
    pages_failed = int(full.get("pages_failed") or 0)
    pages_not_full = int(full.get("pages_not_full") or 0)
    if status == "completed_with_failures":
        detail = f"{tasks_failed} af {tasks_total} sjónrænum verkum mistókust"
        if pages_failed:
            detail += f" og {pages_failed} af {pages_total} blaðsíðum mistókust"
        elif pages_not_full:
            detail += (
                f" og {pages_not_full} af {pages_total} blaðsíðum eru ekki "
                "fullgreindar"
            )
        return [
            "VIÐVÖRUN: Sjónræn greining lauk með villum: "
            + detail
            + ". Verkfræðileg þekja er ekki full fyrir það umfang; fyrirliggjandi "
            "V1 samanburðarniðurstöður haldast sýnilegar en krefjast mannlegrar "
            "yfirferðar."
        ]
    if status == "failed":
        return [
            "VIÐVÖRUN: Sjónræn greining mistókst. Verkfræðileg þekja er ekki full; "
            "fyrirliggjandi V1 samanburðarniðurstöður haldast sýnilegar en krefjast "
            "mannlegrar yfirferðar."
        ]
    if status == "stopped":
        return [
            "VIÐVÖRUN: Sjónræn greining stöðvaðist og er ekki full. Verkfræðileg "
            "þekja er ekki full; hægt er að halda áfram og ljúka henni."
        ]
    if status == "interrupted":
        return [
            "VIÐVÖRUN: Sjónræn greining rofnaði og er ekki full. Verkfræðileg "
            "þekja er ekki full; hægt er að halda áfram og ljúka henni."
        ]
    if status == "paused":
        return [
            "VIÐVÖRUN: Sjónræn greining er í bið og er ekki full. Verkfræðileg "
            "þekja er ekki full fyrr en henni er haldið áfram og henni lokið."
        ]
    if status == "running":
        return [
            "VIÐVÖRUN: Sjónræn greining er enn í vinnslu. Verkfræðileg þekja er "
            "ekki full fyrr en henni lýkur."
        ]
    if status == "completed_with_limits":
        return [
            "VIÐVÖRUN: Sjónræn greining kláraði ekki allar blaðsíður "
            f"({pages_not_full} af {pages_total} eru ekki fullgreindar). "
            "Verkfræðileg þekja er ekki full fyrir það umfang."
        ]
    if status == "unknown":
        return [
            "VIÐVÖRUN: Staða sjónrænnar greiningar er ekki staðfest í vistuðum "
            "gögnum; ekki er hægt að fullyrða fulla verkfræðilega þekju."
        ]
    return []


def _provider_limitation_lines(data: dict) -> list[str]:
    """Honest provider-usage statement: configured, attempted, used or unknown."""
    ai = data.get("ai") or {}
    analysis = data.get("analysis") or {}
    state = str(ai.get("provider_state") or "unknown")
    model = str(analysis.get("model") or "").strip()
    names = ", ".join(str(name) for name in (ai.get("provider_names") or []) if name)
    if state == "external_confirmed":
        responses = ai.get("external_provider_responses")
        if responses is None:
            live = int(ai.get("live_requests") or 0)
            lines = [
                "Staðfest utanaðkomandi gervigreindarnotkun: "
                f"{live} lifandi beiðni/beiðnir eru skráðar. Ekki er fullyrt að "
                "hver beiðni hafi skilað nothæfri verkfræðiniðurstöðu."
            ]
        else:
            lines = [
                "Staðfest utanaðkomandi gervigreindarnotkun: "
                f"{int(responses)} svar/svör bárust frá "
                + (names or "utanaðkomandi þjónustu")
                + ". Það staðfestir samskipti; ekki er fullyrt að hvert svar hafi "
                "skilað nothæfri verkfræðiniðurstöðu."
            ]
        if model:
            lines.append(f"Líkan: {model} (utanaðkomandi sjónræn greining).")
        return lines
    if state == "attempted_refused_locally":
        refusals = int(ai.get("local_refused_provider_responses") or 0)
        lines = [
            "Tilraun var gerð að utanaðkomandi gervigreind en henni var hafnað "
            f"staðbundið ({refusals} tilraun(ir)); ekkert utanaðkomandi svar barst."
        ]
        if model:
            lines.append(f"Uppsett líkan: {model} (notkun ekki staðfest).")
        return lines
    if state == "scripted_local":
        return [
            "Þessi keyrsla notaði prófunarsvör (offline fixture); engin "
            "raunveruleg sending átti sér stað og ekki er um líkan í beinni "
            "notkun að ræða."
        ]
    if state == "offline_local":
        lines = [
            "Engin utanaðkomandi gervigreindargreining var keyrð í þessari lotu; "
            "allar niðurstöður koma úr staðbundinni greiningu eða eru óstuddar "
            "tillögur sem skráðar eru sem slíkar."
        ]
        if model:
            lines.append(f"Líkan: {model} (uppsett en ekki notað).")
        return lines
    if state == "configured_not_invoked":
        lines = [
            "Uppsett gervigreindarþjónusta var ekki kölluð: engin beiðni og ekkert "
            "svar er skráð. Ekki er hægt að staðfesta að greiningin hafi verið "
            "alfarið staðbundin."
        ]
        if model:
            lines.append(f"Uppsett líkan: {model} (notkun ekki staðfest).")
        return lines
    if state == "no_visual_pass":
        return [
            "Engin sjónræn gervigreindarkeyrsla er skráð í þessari lotu; skýrslan "
            "fullyrðir hvorki notkun né útilokun utanaðkomandi þjónustu."
        ]
    return [
        "Ekki er hægt að staðfesta hvort utanaðkomandi gervigreind var notuð; "
        "bókhald um beiðnir/svör vantar eða er óljóst. Skýrslan fullyrðir ekki að "
        "greiningin sé staðbundin."
    ]


def _limitations(data: dict) -> list[str]:
    ai = data.get("ai") or {}
    provider_origin = bool(ai.get("provider_used")) or int(
        ai.get("visual_findings") or 0
    ) > 0
    if provider_origin:
        # A provider-origin finding is a recorded model proposal, not a local
        # dimension calculation. Say both, and point to the origin section; do
        # not flatten every finding into one origin.
        origin_line = (
            "Niðurstöður greiningarvélarinnar eru tillögur byggðar á staðbundnum "
            "málsetningargögnum, skráðum samböndum og skráðum líkantillögum þar "
            "sem utanaðkomandi þjónusta var notuð; uppruni hverrar niðurstöðu "
            "kemur fram í upprunahluta skýrslunnar. Þær verða aðeins staðfestar "
            "mótsagnir eftir mannlega yfirferð."
        )
    else:
        origin_line = (
            "Niðurstöður greiningarvélarinnar eru tillögur byggðar á staðbundnum "
            "málsetningargögnum og skráðum samböndum; þær verða aðeins staðfestar "
            "mótsagnir eftir mannlega yfirferð."
        )
    out: list[str] = [
        "Skýrslan endurspeglar eingöngu það sem skráð er í gagnagrunni verkefnisins; hún er "
        "ekki óháð endurskoðun teikninganna.",
        origin_line,
        "Þekja greiningarinnar er ekki jöfn því að finna allar mögulegar mótsagnir.",
        "Staðsetning sönnunargagna er „nákvæm“ aðeins þegar hún kemur úr textalagi PDF; "
        "aðrar staðsetningar eru merktar „áætlaðar“ og eru ekki nákvæmar.",
    ]
    # CR29: a hard OCR inference timeout is a first-class reporting limitation.
    # The concise coverage section shows only its leading items; without this
    # explicit carry-through a timeout page can be partial in Results but the
    # exact boundary reason is omitted from both PDF kinds. Prefer the aggregate
    # sentence; the per-region IDs/worker PIDs remain available in the review UI
    # and database without cluttering a management report.
    timeout_limitations = [
        str(item).strip()
        for item in (data.get("analysis_coverage") or {}).get("limitations") or []
        if "hard wall-clock" in str(item) or "OCR inference exceeded" in str(item)
    ]
    aggregate = next(
        (
            text
            for text in timeout_limitations
            if "local OCR inference(s) exceeded" in text
        ),
        timeout_limitations[0] if timeout_limitations else None,
    )
    if aggregate and aggregate not in out:
        out.append(aggregate)
    # EV-9A-F: the R-D2 "could not check" coverage limitation is a truthfulness
    # boundary, not one of the routine engineering-gap notes. The concise
    # coverage section keeps only its leading items, so carry this one into the
    # final limitations section explicitly (the same pattern as CR29 above).
    # The trigger is the contract state, never a translated substring; the
    # limitation text itself is carried by the same coverage object.
    doc_qual = (data.get("analysis_coverage") or {}).get(
        "ocr_documentary_qualification"
    ) or {}
    if str(doc_qual.get("state") or "") == "could_not_check":
        r_d2_unchecked = str(doc_qual.get("limitation") or "").strip()
        if r_d2_unchecked and r_d2_unchecked not in out:
            out.append(r_d2_unchecked)
    # EV-11A: the identity-coverage honesty statement is also a truthfulness
    # boundary, not a routine gap note. The trigger is the contract
    # `identity_low` state; the limitation text is carried by the same coverage
    # object. This affects both report kinds because they share this function.
    identity_cov = (data.get("analysis_coverage") or {}).get(
        "identity_coverage"
    ) or {}
    if str(identity_cov.get("state") or "") == "identity_low":
        identity_unchecked = str(identity_cov.get("limitation") or "").strip()
        if identity_unchecked and identity_unchecked not in out:
            out.append(identity_unchecked)
    # EV-14F: the concise coverage section shows only its leading items, so a
    # coverage limitation beyond that cut (including a state-ok guard-rejection
    # sentence) could otherwise disappear from the report entirely. Every
    # coverage limitation the contract carries is repeated in the final
    # limitations section, deduplicated against the promoted statements above.
    for item in (data.get("analysis_coverage") or {}).get("limitations") or []:
        coverage_line = str(item).strip()
        if coverage_line and coverage_line not in out:
            out.append(coverage_line)
    native_cmp = data.get("native_dimension_comparison") or {}
    if native_cmp:
        cross_view_status = str(
            native_cmp.get("cross_view_status") or ""
        ).strip().lower()
        cross_view_reason = str(native_cmp.get("cross_view_reason") or "").strip()
        if cross_view_status and cross_view_status not in (
            "completed",
            "not_applicable",
        ):
            if cross_view_status == "failed":
                out.append(
                    "VIÐVÖRUN: Samanburður milli sjónarhorna á sömu teikningu "
                    "mistókst"
                    + (f" ({cross_view_reason})" if cross_view_reason else "")
                    + ". Verkfræðileg þekja er ekki full; samanburðir og "
                    "niðurstöður sem vistaðar voru fyrir mistökin haldast sýnilegar "
                    "en krefjast mannlegrar yfirferðar. Keyra þarf greininguna að "
                    "nýju til að ljúka samanburðinum milli sjónarhorna."
                )
            else:
                status_label = {
                    "stopped": "stöðvaðist",
                    "interrupted": "rofnaði",
                }.get(cross_view_status, f"lauk ekki (staða {cross_view_status})")
                out.append(
                    "VIÐVÖRUN: Samanburður milli sjónarhorna á sömu teikningu "
                    + status_label
                    + (f" ({cross_view_reason})" if cross_view_reason else "")
                    + ". Verkfræðileg þekja er að hluta; halda þarf áfram eða "
                    "endurkeyra greininguna áður en samanburðurinn telst lokinn."
                )
        if native_cmp.get("status") == "completed":
            out.append(
                "V1 samanburður á skilgreindri gerð er vélrænn og byggir á "
                "prentuðum texta og skráðum samböndum; hann staðfestir ekki "
                "einstaka líkamlega einingu og munur er aðeins vísbending."
            )
            refused = sum(
                int(v)
                for v in (native_cmp.get("refusal_counts") or {}).values()
            )
            if refused:
                out.append(
                    f"{refused} möguleg samanburðarpör á skilgreindri gerð voru "
                    "hafnað (vantar, óskýrt eða misræmi í útgáfu, verkefni eða "
                    "gildandi uppruna). Hafnun er ekki samþykki og skilur "
                    "verkfræðilega þekju óklára."
                )
            quarantined = int(
                native_cmp.get("cross_view_quarantined_candidates") or 0
            )
            if quarantined:
                out.append(
                    f"{quarantined} möguleg samanburðarpör milli sjónarhorna á "
                    "sömu teikningu voru varðveitt en einangruð af keðjulesaranum "
                    "(t.d. vantar prentaða flokksathugasemd eða skýra "
                    "millimetratilkynningu). Einangruð gögn eru ekki borin saman "
                    "og búa ekki til niðurstöðu; þau eru samt ekki fjarvera gagna "
                    "og verkfræðileg þekja er ófull."
                )
            if int(native_cmp.get("cross_view_refusal_events") or 0):
                refusal_events = int(
                    native_cmp.get("cross_view_refusal_events") or 0
                )
                other_refusals = max(0, refusal_events - quarantined)
                if other_refusals:
                    out.append(
                        f"{other_refusals} "
                        "samanburðartilvik milli sjónarhorna á sömu teikningu gátu "
                        "ekki verið staðfest (sjónarhorn, mælikvarði eða lestur "
                        "vantaði eða var óskýr). Þau búa ekki til niðurstöðu og "
                        "skilja verkfræðilega þekju óklára."
                    )
            suppressed = int(
                native_cmp.get("pairs_suppressed_by_subject_anchor") or 0
            )
            if suppressed:
                out.append(
                    "Samanburður á skilgreindri gerð notar eitt ákvarðað "
                    "viðmiðunarblað fyrir hvert viðfang til að koma í veg fyrir "
                    f"endurteknar spurningar; {suppressed} óbeinum pörum var "
                    "sleppt en öll greinanleg gildi viðfangsins eru varðveitt."
                )
            cross_revision_gap = cross_revision_engineering_gap(native_cmp)
            if cross_revision_gap:
                out.append(
                    "VIÐVÖRUN: Samanburður milli teikningaútgáfa lauk ekki "
                    f"(staða: {cross_revision_gap}). Verkfræðileg þekja er ekki "
                    "full; ekki er hægt að fullyrða að allar skýrt aðgreindar "
                    "útgáfur hafi verið bornar saman."
                )
            cross_revision_admitted = int(
                native_cmp.get("cross_revision_pairs_admitted") or 0
            )
            cross_revision_different = int(
                native_cmp.get("cross_revision_different_comparisons") or 0
            )
            if cross_revision_admitted:
                out.append(
                    f"{cross_revision_admitted} samanburðarpör milli skýrt "
                    "aðgreindra útgáfa sömu grunnteikningar voru metin. "
                    "Mismunandi gildi er flokkað sem breyting milli útgáfa, "
                    "ekki sem staðfest hönnunarvilla; "
                    + (
                        f"{cross_revision_different} breyting(ar) krefjast "
                        "mannlegrar yfirferðar."
                        if cross_revision_different
                        else "ekki fannst breyting í viðurkenndum pörum."
                    )
                )
            cross_revision_refused = int(
                native_cmp.get("cross_revision_pairs_refused") or 0
            )
            if cross_revision_refused:
                out.append(
                    f"{cross_revision_refused} möguleg samanburðarpör milli "
                    "teikningaútgáfa voru hafnað vegna óstaðfestrar grunnteikningar,"
                    " útgáfuauðkennis, verkefnis, teikningarsamhengis eða "
                    "gildandi uppruna. Hafnun er ekki samþykki og skilur "
                    "verkfræðilega þekju óklára."
                )
            refusal_counts = native_cmp.get("cross_revision_refusal_counts") or {}
            if isinstance(refusal_counts, dict):
                subject_local_unproven = int(
                    refusal_counts.get(
                        CROSS_DRAWING_REFUSAL_SUBJECT_LOCAL_UNPROVEN
                    )
                    or 0
                )
                if subject_local_unproven:
                    out.append(
                        f"Þar af voru {subject_local_unproven} möguleg "
                        "samanburðarpör hafnað vegna þess að aðeins lá fyrir "
                        "síðutengd prentuð tilvísun milli teikninga, en ekki "
                        "staðbundin prentuð kallmerking sem bendir á eina "
                        "skilgreinda skoðun og sannar að sama merkingaratriðið "
                        "sé í báðum skoðunum. Síðutilvísun ein og sér er ekki "
                        "auðkenni verkfræðilegs viðfangs og getur ekki heimilað "
                        "samanburð; verkfræðileg þekja er ófull."
                    )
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
                        f"Þar af voru {ocr_or_unproven} möguleg samanburðarpör "
                        "milli teikningaútgáfa hafnað vegna þess að prentað "
                        "teikningarauðkenni var aðeins lesið með OCR, uppruni "
                        "auðkennis var ekki staðfestur sem native/fused, eða "
                        "nauðsynlegt útgáfu-/verkefnasvið var ekki staðfest sem "
                        "native. Skráarnafn er ekki sönnun og OCR-eingöngu "
                        "auðkenni getur ekki heimilað útgáfubreytingu; "
                        "verkfræðileg þekja er ófull."
                    )
            cross_revision_quarantined = int(
                native_cmp.get("cross_revision_quarantined_candidates") or 0
            )
            if cross_revision_quarantined:
                out.append(
                    f"{cross_revision_quarantined} möguleg samanburðarpör milli "
                    "teikningaútgáfa voru varðveitt en einangruð af "
                    "keðjulesaranum. Þau voru ekki borin saman og búa ekki til "
                    "niðurstöðu, en eru ekki fjarvera gagna; verkfræðileg þekja "
                    "er ófull."
                )
        else:
            status = native_cmp.get("status") or "óþekkt"
            reason = native_cmp.get("reason")
            out.append(
                "V1 samanburður á skilgreindri gerð lauk ekki fyrir þessa "
                f"greiningu (staða: {status}"
                + (f", ástæða: {reason}" if reason else "")
                + "); þekja verkfræðilegrar yfirferðar er því ekki full."
            )
    out.extend(_v1_visual_limitation_lines(data))
    analysis_cov = data.get("analysis_coverage") or {}
    if analysis_cov.get("overall_status") in ("partially_analyzed", "not_analyzed"):
        out.append(
            "Heildarþekja greiningarinnar er ekki full eftir þessa lotu; "
            "fjarvera niðurstaðna er ekki sönnun um hreina teikningu."
        )
    if not data["review_history"].get("audit_events_available"):
        out.append(
            "Gagnagrunnurinn er eldri en v8 og var opnaður án uppfærslu; söguskrá yfirferðar "
            "liggur ekki fyrir og engri sögulegri ákvörðun er búin til. Núverandi yfirferðarstaða "
            "og skýring eru þó varðveitt."
        )
    freshness = data.get("source_freshness") or {}
    if freshness and freshness.get("stale"):
        changed = len(freshness.get("changed_files") or [])
        missing = len(freshness.get("missing_files") or [])
        unreadable = len(freshness.get("unreadable_files") or [])
        out.append(
            "VIÐVÖRUN: Upprunateikningar hafa breyst eftir greiningu "
            f"({changed} breyttar, {missing} horfnar, {unreadable} ólæsilegar). "
            "Niðurstöður sem byggja á þeim eru ekki staðfestar fyrir núverandi "
            "skrár og eru sýndar sem úreltar. Mannleg yfirferð er varðveitt sem "
            "söguleg ákvörðun; ný greining þarf að staðfesta núverandi gildi."
        )
        for item in freshness.get("limitations") or []:
            out.append(str(item))
    elif freshness and freshness.get("verification_limited"):
        out.append(
            "VIÐVÖRUN: Ekki tókst að sannreyna að upprunateikningar séu óbreyttar "
            "(t.d. vegna þess að upprunamappa er ekki aðgengileg). Núverandi "
            "vélræn staðfesting er felld niður þar til sannreyning tekst; þetta "
            "er ekki fullyrðing um að skrárnar hafi breyst. Mannleg yfirferð er "
            "varðveitt."
        )
        for item in freshness.get("limitations") or []:
            out.append(str(item))
    v2 = (data.get("analysis_mode") or {}).get("v2")
    if v2 and not v2.get("engineering_complete"):
        unresolved = int(v2.get("unresolved_mandatory") or 0)
        out.append(
            "Greiningin er ÓLOKIN verkfræðileg yfirferð: nauðsynleg sönnunargögn eða "
            f"samanburðir lágu ekki fyrir ({unresolved} óleyst atriði). Niðurstöður "
            "endurspegla ekki heildstæða yfirferð."
        )
    comparison_data = data.get("comparisons") or {}
    comparison_states = _comparison_state_counts(comparison_data)
    comparable_count = int(comparison_states.get("comparable_equal", 0)) + int(
        comparison_states.get("comparable_different", 0)
    )
    if v2 and not comparable_count:
        out.append(
            "Enginn sambærilegur samanburður milli teikninga var vistaður. Það er "
            "skortsstaða í yfirferðinni, ekki staðfesting á því að teikningarnar séu "
            "samhljóða."
        )
    review = data.get("drawing_set_review") or {}
    inventory = data.get("inventory") or {}
    total_pages = int(inventory.get("total_pages") or 0)
    processed_pages = int(inventory.get("processed_pages") or 0)
    incomplete_pages = int(inventory.get("incomplete_pages") or 0)
    failed_pages = int(inventory.get("failed_pages") or 0)
    alternative_pages = int(inventory.get("alternative_required_pages") or 0)
    if total_pages and (incomplete_pages or failed_pages):
        out.append(
            f"Útdráttur: {processed_pages} af {total_pages} blaðsíðum náðu tölfræðilegu "
            f"lokastigi; {incomplete_pages} eru ókláraðar eða í bið "
            f"(þar af {failed_pages} mistókust). Niðurstöður og pakkaathuganir ber að "
            "lesa með þeim fyrirvara."
        )
    if alternative_pages:
        out.append(
            f"{alternative_pages} blaðsíður bera ekkert textalag og krefjast sjónræns "
            "lestrar. Þær eru skráðar sem útdráttur lokið í tölfræðinni en eru ekki "
            "fullgreindar fyrr en sjónræna lestrinum er lokið."
        )
    inventory_files = inventory.get("files") or []
    occurrence_authoritative = bool(inventory.get("occurrence_authoritative"))
    if occurrence_authoritative:
        unaccounted = [
            f
            for f in inventory_files
            if str(f.get("disposition") or "") != "processed"
        ]
    else:
        unaccounted = [
            f
            for f in inventory_files
            if str(f.get("status") or "") != "extracted"
            or not f.get("drawing_identifier")
            or f.get("needs_alternative")
        ]
    if inventory_files and unaccounted:
        out.append(
            f"{len(unaccounted)} af {len(inventory_files)} skráðum inntökum luku ekki "
            "fullri vinnslu, bera ekkert skráð teikningarauðkenni, eru óstudd eða "
            "krefjast sjónræns lestrar; pakkaathuganir ber að lesa í því ljósi."
        )
    if occurrence_authoritative:
        unsupported = int(inventory.get("reconciliation", {}).get("unsupported_inputs") or 0)
        corrupt = int(
            inventory.get("reconciliation", {}).get("corrupted_unreadable_inputs") or 0
        )
        duplicates = int(
            inventory.get("reconciliation", {}).get("duplicate_content_inputs") or 0
        )
        if unsupported:
            out.append(
                f"{unsupported} valin inntök eru ekki studdar PDF-teikningar og voru "
                "ekki greind. Þau eru skráð með skýrri stöðu en ekki sem unnar teikningar."
            )
        if corrupt:
            out.append(
                f"{corrupt} valin PDF-inntök eru gölluð, ólæsileg, dulrituð eða án síðna. "
                "Þau dragast ekki úr upptalningunni og eru ekki talin greind."
            )
        if duplicates:
            out.append(
                f"{duplicates} valin inntök endurnýta sama efnissönnun og annað inntak. "
                "Hvert tilvik heldur eigin auðkenni og stöðu; sönnunin er sameiginleg."
            )
    if review.get("available"):
        out.append(
            "Teikningasafnsyfirferð sýnir prentaðar tilvísanir og hvort markteikning "
            "finnist í því safni sem var lagt fram. Hún fullyrðir ekki að tilvísun "
            "sé skilyrt afhending, hönnunarvilla eða að útdráttur hafi mistekist."
        )
        if int(review.get("counts", {}).get("review_groups") or 0):
            out.append(
                "Þegar markteikning finnst ekki í safninu er það skráð sem "
                "pakkaathugun; teikningalisti eða skilaskrá þarf til að staðfesta "
                "hvort henni eigi að fylgja."
            )
    elif review.get("reason"):
        out.append(str(review["reason"]))
    out.extend(_provider_limitation_lines(data))
    return out


# ---------------------------------------------------------------------------
# Font handling
# ---------------------------------------------------------------------------

# Typographic characters a base-14 PDF font (Latin-1) cannot represent.
_TYPO_REPLACEMENTS = {
    "\u2014": "-", "\u2013": "-", "\u201c": '"', "\u201d": '"',
    "\u201e": '"', "\u201a": "'",
    "\u2018": "'", "\u2019": "'", "\u2026": "...", "\u00a0": " ",
    "\u2022": "-", "\u00b7": "-", "\u2192": "->", "\u2264": "<=", "\u2265": ">=",
}


class Fonts:
    """Resolved report fonts with measurement, plus a Latin-1 safe fallback."""

    def __init__(self) -> None:
        import fitz

        # Reliability first: the base-14 Helvetica/Times fonts use a standard
        # encoding, so Icelandic letters, parentheses and hyphens round-trip
        # exactly through text extraction (important for verification and for a
        # machine-readable report). A company font may be supplied explicitly via
        # BIM_REPORT_FONT / BIM_REPORT_FONT_BOLD for branded output.
        reg = None
        bold = None
        env_reg = os.environ.get("BIM_REPORT_FONT")
        env_bold = os.environ.get("BIM_REPORT_FONT_BOLD")
        if env_reg and os.path.isfile(env_reg):
            reg = env_reg
        if env_bold and os.path.isfile(env_bold):
            bold = env_bold
        if reg and not bold:
            bold = reg

        self.regular_path = reg
        self.bold_path = bold or reg
        self.reg_name = "BIMR" if reg else "helv"
        self.bold_name = "BIMB" if (bold or reg) else "hebo"
        self.reg = fitz.Font(fontfile=reg) if reg else fitz.Font("helv")
        self.bold = fitz.Font(fontfile=self.bold_path) if self.bold_path else fitz.Font("hebo")
        self.unicode_safe = bool(reg)
        # ``Font.text_length`` is authoritative but very slow (~0.3 ms/call):
        # the detailed report measures text tens of thousands of times while
        # wrapping. A glyph's advance is layout-independent, so cache the
        # per-code-point advance once and sum it. ``sum(advances) * fontsize``
        # is exactly what ``text_length`` computes (verified over every BMP
        # code point, astral samples, randomized mixed strings and long strings
        # by the committed equivalence probe), so line breaking is unchanged.
        self._advances: dict[tuple[bool, int], float] = {}

    def apply(self, page) -> None:
        if self.regular_path:
            page.insert_font(fontname=self.reg_name, fontfile=self.regular_path)
        if self.bold_path:
            page.insert_font(fontname=self.bold_name, fontfile=self.bold_path)

    def sanitize(self, text: str) -> str:
        if text is None:
            return ""
        text = str(text)
        if self.unicode_safe:
            return text
        for src, dst in _TYPO_REPLACEMENTS.items():
            text = text.replace(src, dst)
        return text

    def _needs_unicode_text(self, text: str, bold: bool = False) -> bool:
        """True when the base-14 font has glyphs that insert_text cannot encode.

        The base-14 fonts contain em dash, en dash, curly quotes and similar
        typographic glyphs, but ``insert_text`` writes Latin-1 and substitutes
        unsupported code points. ``TextWriter`` uses the font's glyph mapping and
        preserves the approved typography (for example the em dash in
        ``Samanburði lokið — gildi samsvara``).
        """
        if self.unicode_safe:
            return False
        font = self.bold if bold else self.reg
        return any(
            ch in _TYPO_REPLACEMENTS and bool(font.has_glyph(ord(ch)))
            for ch in text
        )

    def insert(self, page, point, text: str, *, fontname: str | None = None,
               fontsize: float = 11.0, color=None, bold: bool = False) -> None:
        """Insert text, preserving typographic glyphs with the base-14 fonts."""
        raw = "" if text is None else str(text)
        name = fontname or (self.bold_name if bold else self.reg_name)
        is_bold = bold or name == self.bold_name
        if not self._needs_unicode_text(raw, is_bold):
            kwargs = {"fontname": name, "fontsize": fontsize}
            if color is not None:
                kwargs["color"] = color
            page.insert_text(point, self.sanitize(raw), **kwargs)
            return
        import fitz

        font = self.bold if is_bold else self.reg
        writer = fitz.TextWriter(page.rect)
        writer.append(point, raw, font=font, fontsize=fontsize)
        if color is None:
            writer.write_text(page)
        else:
            writer.write_text(page, color=color)

    def width(self, text: str, size: float, bold: bool = False) -> float:
        raw = "" if text is None else str(text)
        font = self.bold if bold else self.reg
        measured = raw if self._needs_unicode_text(raw, bold) else self.sanitize(raw)
        total = 0.0
        advances = self._advances
        for ch in measured:
            key = (bold, ord(ch))
            advance = advances.get(key)
            if advance is None:
                # Em-relative advance, exactly the quantity ``text_length``
                # scales by ``fontsize``. Fall back to the authoritative call
                # for any code point PyMuPDF refuses to report directly.
                try:
                    advance = float(font.glyph_advance(ord(ch)))
                except Exception:
                    advance = float(font.text_length(ch, fontsize=1.0))
                advances[key] = advance
            total += advance
        return float(total * size)


# ---------------------------------------------------------------------------
# Layout writer
# ---------------------------------------------------------------------------

PAGE_W = 595.0
PAGE_H = 842.0
MARGIN_L = 48.0
MARGIN_R = 48.0
MARGIN_T = 64.0
MARGIN_B = 58.0
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R

INK = (0.11, 0.13, 0.16)
MUTED = (0.42, 0.46, 0.52)
ACCENT = (0.13, 0.28, 0.45)
RULE = (0.80, 0.83, 0.87)
ZEBRA = (0.955, 0.965, 0.98)
HEADER_BG = (0.13, 0.28, 0.45)

# Verkís brand palette, sampled from the supplied header/footer reference. These
# are used only by the opt-in ``verkis`` template.
VERKIS_NAVY = (0.09, 0.16, 0.29)   # headings / rule / wordmark
VERKIS_RED = (0.87, 0.05, 0.11)    # logo chevron
VERKIS_GREY = (0.36, 0.42, 0.50)   # logo mark / subtitle
VERKIS_RULE = (0.10, 0.17, 0.30)   # header rule
VERKIS_FOOT = (0.42, 0.45, 0.50)   # footer text

#: Height (pt) of the branded header band; content starts below it.
VERKIS_HEADER_RULE_Y = 68.0
VERKIS_CONTENT_TOP = 86.0


class _Writer:
    def __init__(self, fonts: Fonts, *, template: str = TEMPLATE_DEFAULT) -> None:
        import fitz

        self.fitz = fitz
        self.fonts = fonts
        self.template = normalize_template(template)
        self.doc = fitz.open()
        self.page = None
        self._content_top = (
            VERKIS_CONTENT_TOP if self.template == TEMPLATE_VERKIS else MARGIN_T
        )
        self.y = self._content_top

    # -- pages --------------------------------------------------------------
    def new_page(self) -> None:
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        self.fonts.apply(self.page)
        self.y = self._content_top

    def ensure(self, height: float) -> None:
        if self.page is None:
            self.new_page()
        if self.y + height > PAGE_H - MARGIN_B:
            self.new_page()

    # -- primitives ---------------------------------------------------------
    def wrap(self, text: str, width: float, size: float, bold: bool = False) -> list[str]:
        lines: list[str] = []
        for para in str(text).split("\n"):
            words = para.split(" ")
            cur = ""
            for word in words:
                if not word:
                    if not cur:
                        cur = ""
                    continue
                trial = word if not cur else cur + " " + word
                if self.fonts.width(trial, size, bold) <= width or not cur:
                    cur = trial
                else:
                    lines.append(cur)
                    cur = word
                # hard-break a single word wider than the column
                while self.fonts.width(cur, size, bold) > width and len(cur) > 1:
                    cut = len(cur)
                    while cut > 1 and self.fonts.width(cur[:cut], size, bold) > width:
                        cut -= 1
                    lines.append(cur[:cut])
                    cur = cur[cut:]
            lines.append(cur)
        return lines or [""]

    def text(self, s: str, *, size: float = 10.0, bold: bool = False,
             color=INK, x: float | None = None, width: float | None = None,
             line_gap: float = 1.30, gap: float = 3.0) -> None:
        if not s:
            return
        x = MARGIN_L if x is None else x
        width = CONTENT_W if width is None else width
        for line in self.wrap(s, width, size, bold):
            self.ensure(size * line_gap)
            self.fonts.insert(
                self.page, (x, self.y + size), line,
                fontname=self.fonts.bold_name if bold else self.fonts.reg_name,
                fontsize=size, color=color,
            )
            self.y += size * line_gap
        self.y += gap

    def heading(self, s: str, *, size: float = 13.0, space_before: float = 12.0,
                gap: float = 6.0) -> None:
        self.y += space_before
        self.ensure(size * 1.6)
        self.fonts.insert(self.page, (MARGIN_L, self.y + size), s,
                          fontname=self.fonts.bold_name, fontsize=size, color=ACCENT)
        self.y += size * 1.35
        self.page.draw_line((MARGIN_L, self.y), (PAGE_W - MARGIN_R, self.y), color=RULE, width=0.8)
        self.y += gap

    def key_values(self, pairs: list[tuple[str, str]]) -> None:
        size = 9.2
        # Adapt the label column to the longest label (capped) so a long label
        # can never overlap the value column.
        needed = max((self.fonts.width(label, size, True) for label, _ in pairs), default=0.0)
        label_w = min(max(130.0, needed + 10.0), CONTENT_W * 0.5)
        for label, value in pairs:
            lines = self.wrap(label, label_w - 6.0, size, bold=True)
            value_lines = self.wrap(value or "—", CONTENT_W - label_w, size)
            # Keep one label/value pair together on a page. Without this, a long
            # value can wrap across a page break and leave an unlabeled
            # continuation line at the top of the next page.
            self.ensure(max(len(lines), len(value_lines), 1) * size * 1.4)
            for i in range(max(len(lines), len(value_lines), 1)):
                self.ensure(size * 1.4)
                if i < len(lines):
                    self.fonts.insert(self.page, (MARGIN_L, self.y + size), lines[i],
                                      fontname=self.fonts.bold_name, fontsize=size, color=MUTED)
                if i < len(value_lines):
                    self.fonts.insert(self.page, (MARGIN_L + label_w, self.y + size), value_lines[i],
                                      fontname=self.fonts.reg_name, fontsize=size, color=INK)
                self.y += size * 1.4
        self.y += 4

    def table(self, headers: list[str], rows: list[list[str]], widths: list[float],
              *, size: float = 8.4, padding: float = 4.0) -> None:
        cols = [MARGIN_L]
        acc = MARGIN_L
        for w in widths:
            acc += w * CONTENT_W
            cols.append(acc)

        def row_height(cells: list[str], bold: bool) -> float:
            max_lines = 1
            for i, cell in enumerate(cells):
                avail = widths[i] * CONTENT_W - 2 * padding
                max_lines = max(max_lines, len(self.wrap(str(cell), avail, size, bold)))
            return max_lines * size * 1.28 + 2 * padding

        def draw_header() -> None:
            h = row_height(headers, True)
            self.ensure(h + size * 1.5)
            y0 = self.y
            self.page.draw_rect(self.fitz.Rect(cols[0], y0, cols[-1], y0 + h),
                                color=None, fill=HEADER_BG)
            for i, cell in enumerate(headers):
                self._cell(cell, cols[i] + padding, cols[i + 1] - padding, y0, size,
                           bold=True, color=(1, 1, 1))
            self.y += h

        draw_header()
        for r_i, row in enumerate(rows):
            h = row_height([str(c) for c in row], False)
            if self.y + h > PAGE_H - MARGIN_B:
                self.new_page()
                draw_header()
            y0 = self.y
            if r_i % 2 == 1:
                self.page.draw_rect(self.fitz.Rect(cols[0], y0, cols[-1], y0 + h),
                                    color=None, fill=ZEBRA)
            for i, cell in enumerate(row):
                self._cell(str(cell), cols[i] + padding, cols[i + 1] - padding, y0, size)
            self.page.draw_line((cols[0], y0 + h), (cols[-1], y0 + h), color=RULE, width=0.4)
            self.y += h
        self.y += 6

    def _cell(self, s: str, x: float, x1: float, y0: float, size: float,
              bold: bool = False, color=INK) -> None:
        line_h = size * 1.28
        y = y0 + 4.0 + size * 0.85
        for line in self.wrap(str(s), x1 - x, size, bold):
            self.fonts.insert(self.page, (x, y), line,
                              fontname=self.fonts.bold_name if bold else self.fonts.reg_name,
                              fontsize=size, color=color)
            y += line_h

    def callout(self, text: str, *, color=(0.98, 0.94, 0.85), size: float = 8.8) -> None:
        lines = self.wrap(text, CONTENT_W - 16, size)
        h = len(lines) * size * 1.35 + 10
        self.ensure(h + 4)
        y0 = self.y
        self.page.draw_rect(self.fitz.Rect(MARGIN_L, y0, PAGE_W - MARGIN_R, y0 + h),
                            color=(0.85, 0.78, 0.6), fill=color, width=0.6)
        yy = y0 + 6
        for line in lines:
            self.fonts.insert(self.page, (MARGIN_L + 8, yy + size), line,
                              fontname=self.fonts.reg_name, fontsize=size, color=INK)
            yy += size * 1.35
        self.y = y0 + h + 4

    def image(self, png: bytes, img_w: int, img_h: int, caption: str,
              *, max_h: float = 300.0) -> tuple[float, float, float, float]:
        """Place an image, scaled to the content width, and return its page rect."""
        if img_w <= 0 or img_h <= 0:
            return (0, 0, 0, 0)
        w = CONTENT_W
        h = w * img_h / img_w
        if h > max_h:
            h = max_h
            w = h * img_w / img_h
        self.ensure(h + 22)
        x0 = MARGIN_L
        y0 = self.y
        rect = self.fitz.Rect(x0, y0, x0 + w, y0 + h)
        self.page.insert_image(rect, stream=png)
        self.y += h + 2
        self.text(caption, size=7.6, color=MUTED, gap=6)
        return (x0, y0, x0 + w, y0 + h)

    # -- header / footer ----------------------------------------------------
    def finish(self, banner: str, footer_left: str, footer_right: str,
               *, header: dict | None = None) -> None:
        if self.template == TEMPLATE_VERKIS:
            self._finish_verkis(header or {}, footer_left, footer_right)
        else:
            self._finish_default(banner, footer_left, footer_right)

    def _finish_default(self, banner: str, footer_left: str, footer_right: str) -> None:
        total = self.doc.page_count
        for i in range(total):
            page = self.doc[i]
            self.fonts.apply(page)
            # header on every page after the cover
            if i > 0:
                self.fonts.insert(page, (MARGIN_L, 40), banner,
                                  fontname=self.fonts.bold_name, fontsize=7.6, color=MUTED)
                page.draw_line((MARGIN_L, 46), (PAGE_W - MARGIN_R, 46), color=RULE, width=0.6)
            page.draw_line((MARGIN_L, PAGE_H - 42), (PAGE_W - MARGIN_R, PAGE_H - 42),
                           color=RULE, width=0.6)
            self.fonts.insert(page, (MARGIN_L, PAGE_H - 30), footer_left,
                              fontname=self.fonts.reg_name, fontsize=7.6, color=MUTED)
            self.fonts.insert(page, (MARGIN_L + CONTENT_W / 2 - 28, PAGE_H - 30),
                              f"Bls. {i + 1} af {total}",
                              fontname=self.fonts.bold_name, fontsize=7.6, color=INK)
            self.fonts.insert(page, (PAGE_W - MARGIN_R - 150, PAGE_H - 30), footer_right,
                              fontname=self.fonts.reg_name, fontsize=7.6, color=MUTED)

    def _finish_verkis(self, header: dict, footer_left: str, footer_right: str) -> None:
        total = self.doc.page_count
        title = str(header.get("title") or "Yfirferðarskýrsla")
        subtitle = str(header.get("subtitle") or "")
        meta = list(header.get("meta") or [])
        for i in range(total):
            page = self.doc[i]
            self.fonts.apply(page)
            self._verkis_header(page, title, subtitle, meta)
            self._verkis_footer(page, i, total, footer_left, footer_right)

    def _fit(self, text: str, size: float, bold: bool, max_w: float) -> str:
        """Truncate ``text`` with an ellipsis so it cannot exceed ``max_w``.

        Keeps a long project number / footer value from overlapping the centred
        chrome; the value is shortened, never allowed to collide.
        """
        text = str(text)
        if max_w <= 0:
            return ""
        if self.fonts.width(text, size, bold) <= max_w:
            return text
        ell = "..."
        if self.fonts.width(ell, size, bold) > max_w:
            return ""
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.fonts.width(text[:mid] + ell, size, bold) <= max_w:
                lo = mid
            else:
                hi = mid - 1
        return text[:lo] + ell

    def _verkis_header(self, page, title: str, subtitle: str, meta: list) -> None:
        # The exact approved asset on the left; the header never substitutes a
        # caller logo or a re-drawn approximation for Verkís branding.
        _draw_verkis_brand(page, self.fitz, MARGIN_L, 22.0, VERKIS_LOGO_HEIGHT_PT)
        tw = self.fonts.width(title, 13.0, True)
        # Keep the right-aligned metadata clear of the centred title.
        max_meta_w = (PAGE_W - MARGIN_R) - (PAGE_W / 2.0 + tw / 2.0 + 8.0)
        y = 31.0
        for label, value in meta:
            line = self._fit(f"{label}: {value}", 8.2, True, max_meta_w)
            wid = self.fonts.width(line, 8.2, True)
            self.fonts.insert(page, (PAGE_W - MARGIN_R - wid, y), line,
                              fontname=self.fonts.bold_name, fontsize=8.2,
                              color=VERKIS_NAVY)
            y += 12.0
        # Centered document title + subtitle.
        self.fonts.insert(page, (PAGE_W / 2.0 - tw / 2.0, 42.0), title,
                          fontname=self.fonts.bold_name, fontsize=13.0, color=VERKIS_NAVY)
        if subtitle:
            sw = self.fonts.width(subtitle, 8.4)
            self.fonts.insert(page, (PAGE_W / 2.0 - sw / 2.0, 58.0), subtitle,
                              fontname=self.fonts.reg_name, fontsize=8.4,
                              color=VERKIS_GREY)
        page.draw_line((MARGIN_L, VERKIS_HEADER_RULE_Y),
                       (PAGE_W - MARGIN_R, VERKIS_HEADER_RULE_Y),
                       color=VERKIS_RULE, width=1.6)

    def _verkis_footer(self, page, i: int, total: int,
                       footer_left: str, footer_right: str) -> None:
        page.draw_line((MARGIN_L, PAGE_H - 44.0), (PAGE_W - MARGIN_R, PAGE_H - 44.0),
                       color=RULE, width=0.6)
        y = PAGE_H - 32.0
        pg = f"Bls. {i + 1} af {total}"
        pw = self.fonts.width(pg, 7.6)
        gap = 10.0
        # Left and right footer text must not run into the centred page number.
        left = self._fit(footer_left, 7.6, False,
                         (PAGE_W / 2.0 - pw / 2.0 - gap) - MARGIN_L)
        self.fonts.insert(page, (MARGIN_L, y), left,
                          fontname=self.fonts.reg_name, fontsize=7.6, color=VERKIS_FOOT)
        self.fonts.insert(page, (PAGE_W / 2.0 - pw / 2.0, y), pg,
                          fontname=self.fonts.bold_name, fontsize=7.6, color=VERKIS_NAVY)
        right = self._fit(footer_right, 7.6, False,
                          (PAGE_W - MARGIN_R) - (PAGE_W / 2.0 + pw / 2.0 + gap))
        rw = self.fonts.width(right, 7.6)
        self.fonts.insert(page, (PAGE_W - MARGIN_R - rw, y), right,
                          fontname=self.fonts.reg_name, fontsize=7.6, color=VERKIS_FOOT)


def _verify_verkis_logo(path: str) -> None:
    with open(path, "rb") as handle:
        digest = hashlib.sha256(handle.read()).hexdigest()
    if digest.lower() != VERKIS_LOGO_SHA256:
        raise ReportBrandingError(
            "The packaged Verkís logo failed SHA-256 integrity verification."
        )


def verkis_logo_path() -> str:
    """Return the packaged authentic Verkís asset, or raise.

    The frozen engine carries the asset at ``bim_engine/assets/verkis-logo.png``.
    The source checkout uses the same path. No developer-only absolute path is
    consulted and no redrawn fallback exists.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(here, "assets", VERKIS_LOGO_FILENAME),
    ]
    meipass = getattr(__import__("sys"), "_MEIPASS", None)
    if meipass:
        candidates.append(
            os.path.join(meipass, "bim_engine", "assets", VERKIS_LOGO_FILENAME)
        )
    for path in candidates:
        if os.path.isfile(path):
            _verify_verkis_logo(path)
            return path
    raise ReportBrandingError(
        "The authentic Verkís logo is missing from the application package. "
        "The report was not generated; a substitute mark is not acceptable."
    )


def _draw_verkis_brand(page, fitz, x: float, y: float, h: float) -> None:
    """Draw the exact approved Verkís asset, preserving its aspect ratio."""
    logo_path = verkis_logo_path()
    pix = fitz.Pixmap(logo_path)
    if not pix.width or not pix.height:
        raise ReportBrandingError("The packaged Verkís logo has invalid dimensions.")
    scale = h / float(pix.height)
    iw = float(pix.width) * scale
    ih = h
    if iw > 150.0:
        scale = 150.0 / float(pix.width)
        iw = 150.0
        ih = float(pix.height) * scale
    page.insert_image(fitz.Rect(x, y, x + iw, y + ih), filename=logo_path)


# ---------------------------------------------------------------------------
# Evidence excerpt rendering
# ---------------------------------------------------------------------------


class _EvidenceRenderer:
    """Renders recorded evidence locations from the original registered PDFs."""

    def __init__(self, db: Database, run_id: str, options: ReportOptions) -> None:
        self.db = db
        self.run_id = run_id
        self.project_root = options.project_root
        self.include_approx = options.include_approximate_evidence
        self.max_images = options.max_evidence_images if options.max_evidence_images > 0 else None
        self._resolved: dict[str, object] = {}
        self._docs: dict[str, object] = {}
        self.images_emitted = 0
        self.unavailable = 0

    def close(self) -> None:
        for doc in self._docs.values():
            try:
                doc.close()
            except Exception:  # pragma: no cover
                pass
        self._docs.clear()

    def _resolve(self, rel_path: str):
        if rel_path in self._resolved:
            return self._resolved[rel_path]
        from . import project_files

        try:
            result = project_files.resolve_source(
                self.db, self.run_id, rel_path, project_root=self.project_root
            )
        except Exception:
            result = None
        self._resolved[rel_path] = result
        return result

    def _doc_for(self, rel_path: str):
        result = self._resolve(rel_path)
        if result is None or not getattr(result, "ok", False):
            return None
        abs_path = getattr(result, "abs_path", None)
        if not abs_path:
            return None
        if abs_path in self._docs:
            return self._docs[abs_path]
        from .visual_rendering import RenderError, open_document

        try:
            doc = open_document(abs_path)
        except RenderError:
            return None
        self._docs[abs_path] = doc
        return doc

    def render_side(self, side: dict) -> dict | None:
        """Return the render info for one evidence side, or None if unavailable.

        Never invents a location: only a recorded ``exact``/``approximate``
        location with coordinates is rendered.
        """
        if not side:
            return None
        if self.max_images is not None and self.images_emitted >= self.max_images:
            return None
        loc = side.get("location") or {}
        status = loc.get("status")
        if status not in ("exact", "approximate"):
            return None
        if status == "approximate" and not self.include_approx:
            return None
        pdf = side.get("pdf") or {}
        rel_path = pdf.get("rel_path")
        page_index = side.get("page_index")
        if not rel_path or page_index is None or not pdf.get("available"):
            self.unavailable += 1
            return None
        rect = loc.get("rect")
        point = loc.get("point")
        if rect:
            ax = (rect["x0"] + rect["x1"]) / 2.0
            ay = (rect["y0"] + rect["y1"]) / 2.0
        elif point:
            ax, ay = float(point["x"]), float(point["y"])
        else:
            return None
        doc = self._doc_for(rel_path)
        if doc is None:
            self.unavailable += 1
            return None
        from .visual_rendering import RenderError, render_around_anchor

        try:
            rendered = render_around_anchor(
                doc, int(page_index), side.get("page_uid") or "",
                float(ax), float(ay), context_pt=170.0, dpi=170.0,
                render_kind="report_evidence",
                approximate=(status == "approximate"),
            )
        except (RenderError, Exception):  # pragma: no cover - defensive
            self.unavailable += 1
            return None
        self.images_emitted += 1
        return {
            "rendered": rendered,
            "status": status,
            "rect": rect,
            "point": point,
            "anchor": (float(ax), float(ay)),
        }


# ---------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------

def _comparison_state_counts(comparisons: dict) -> dict:
    """Current comparison states, never the legacy all-history bucket by mistake.

    ``by_current_state`` may legitimately be an empty mapping when every stored
    comparison is stale. Falling back on truthiness would then substitute the
    legacy ``by_state`` totals and present historical rows as current evidence.
    The key's presence, not its truthiness, decides which projection is used.
    """
    counts = comparisons.get("by_current_state")
    if counts is None:
        counts = comparisons.get("by_state")
    return counts or {}


def _comparison_group_key(state: str) -> str:
    """Collapse an engine state into a report section without losing meaning."""
    group = presentation_is.comparison_group_key(state)
    return {
        "equal": "comparable_equal",
        "different": "comparable_different",
        "notComparable": "not_comparable",
        "unresolved": "unresolved",
        "incomplete": "incomplete",
    }.get(group, "other")


#: Explicit enumeration caps. If a future run exceeds the applicable cap the
#: report states the total and the omitted count; it never truncates silently.
#: V1 comparison runs can contain hundreds of model-claim rows, so they keep the
#: historical compact cap; V2 run records are compact and enumerated in full up
#: to a higher bound.
MAX_COMPARISON_DETAILS_V2 = 500
MAX_COMPARISON_DETAILS_LEGACY = 80


def _cmp_text(value) -> str:
    return "" if value is None else str(value)


def _coverage_page_text(analysis_cov: dict) -> str:
    """Truthful page coverage text for modern and legacy runs.

    A legacy run can predate pass-scoped coverage rows. "0 of N" would falsely
    suggest the pages were never read; report the unrecorded coverage instead.
    """

    status = str(
        analysis_cov.get("overall_status") or analysis_cov.get("status") or ""
    )
    total = int(analysis_cov.get("pages_total") or 0)
    evaluated = int(analysis_cov.get("pages_evaluated") or 0)
    if total > 0 and evaluated == 0 and status == "not_evaluated":
        return (
            f"{total} blaðsíður skráðar; lestrarþekja þessarar keyrslu er ekki "
            "metin"
        )
    return f"{evaluated} af {total} blaðsíðum metnar"


def _cmp_number(value) -> str | None:
    if value is None or value == "":
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return str(value)
    if num.is_integer():
        return f"{int(num)}"
    return f"{num:g}"


def _numeric(value) -> float | int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def _cmp_reading(anchor: dict, stored_raw, stored_normalized) -> str:
    """One side's raw and normalised reading with its unit."""
    anchor = anchor or {}
    raw = anchor.get("raw_value")
    if raw is None:
        raw = anchor.get("observed_label")
    if raw is None:
        raw = stored_raw
    normalized = _numeric(anchor.get("value"))
    if normalized is None:
        nested = anchor.get("normalized_value")
        if isinstance(nested, dict):
            normalized = _numeric(nested.get("value"))
        else:
            normalized = _numeric(nested)
    if normalized is None:
        normalized = _numeric(stored_normalized)
    unit = _cmp_text(anchor.get("unit"))
    if not unit:
        nested = anchor.get("normalized_value")
        if isinstance(nested, dict):
            unit = _cmp_text(nested.get("unit"))
    raw_text = _cmp_text(raw) or "—"
    norm_text = _cmp_number(normalized)
    if norm_text is None:
        norm_text = "—"
    if unit:
        return f"hrá {raw_text} · staðlað {norm_text} {unit}"
    return f"hrá {raw_text} · staðlað {norm_text}"


def _cmp_side_label(item: dict, side: str) -> str:
    duplicate = item.get("duplicate_submission") or {}
    if duplicate:
        submission = duplicate.get(side) or {}
        rel_path = submission.get("rel_path")
        file_name = _basename(rel_path) if rel_path else "óþekkt skrá"
        date = str(submission.get("submission_date") or "").strip()
        page_index = submission.get("page_index")
        page = (
            f"bls. {int(page_index) + 1}"
            if isinstance(page_index, int)
            else "blaðsíða óþekkt"
        )
        date_text = f" · innsending {date}" if date else ""
        return _cmp_text(f"{file_name} · {page}{date_text}")
    ident = item.get(f"{side}_identifier")
    if not ident:
        ident = item.get(f"{side}_page_uid") or "óþekkt teikning"
    return _cmp_text(ident)


def _cmp_duplicate_submission(item: dict) -> str | None:
    duplicate = item.get("duplicate_submission") or {}
    if not duplicate:
        return None
    identity = duplicate.get("identity") or {}
    source = duplicate.get("source") or {}
    target = duplicate.get("target") or {}
    jaccard = identity.get("page_structure_jaccard")
    floor = identity.get("structural_floor")
    jaccard_text = (
        f"Blaðbyggingarlíking {float(jaccard):.4f} (viðmið {float(floor):.2f})."
        if isinstance(jaccard, (int, float)) and isinstance(floor, (int, float))
        else "Blaðbyggingarlíking er ekki skráð."
    )
    source_date = str(source.get("submission_date") or "").strip() or "óþekkt"
    target_date = str(target.get("submission_date") or "").strip() or "óþekkt"
    scale = identity.get("scale") or "óþekktur"
    printed = str(duplicate.get("printed_sheet_identifier") or "").strip()
    identity_text = (
        f"Prentað teikninganúmer {printed} er þegar staðfest native á báðum "
        "skjölum; samsvörunin er samt skráð sem tvítekin innsending og bætir "
        "ekki nýju teikninganúmeri."
        if duplicate.get("authoritative_drawing_number") and printed
        else "Prentað teikninganúmer er ekki staðfest; þetta er tvítekin "
        "innsending, ekki teikninganúmer."
    )
    return (
        "Tvítekin innsending sama teikningshluta. Verkefni, teikningaheiti og "
        f"mælikvarði ({scale}) eru prentuð native-gögn; innsendingardagsetningar "
        f"({source_date} og {target_date}) og upprunaskrár eru ólíkar. "
        f"{jaccard_text} Samsvörunin byggir á nákvæmlega sömu native "
        "málsetningarlínu og afmörkun, ekki á tölugildinu. "
        f"{identity_text} Þetta er ekki staðfest hönnunarvilla."
    )


def _cmp_grid_correspondence(item: dict) -> str | None:
    grid = item.get("grid_correspondence") or {}
    if not grid:
        return None
    axis = grid.get("axis_pair") or []
    axis_text = "-".join(str(value) for value in axis) if axis else "óþekkt ásapör"
    orientation = str(grid.get("orientation") or "").strip().upper()
    orientation_text = (
        "lárétt" if orientation == "H" else "lóðrétt" if orientation == "V" else "óskráð stefna"
    )
    source = grid.get("source") or {}
    target = grid.get("target") or {}

    def _value(side: dict, key: str) -> str:
        value = side.get(key)
        if isinstance(value, (int, float)):
            return f"{float(value):.1f}"
        return "óskráð"

    return (
        "Hnitnetssamsvörun tveggja blaða í sama staðfesta hnitneti. "
        f"Ásapör {axis_text} ({orientation_text}); prentuð gildi "
        f"{_value(source, 'printed_value_mm')} mm og "
        f"{_value(target, 'printed_value_mm')} mm; mæld hnitlínubil "
        f"{_value(source, 'grid_line_span_mm')} mm og "
        f"{_value(target, 'grid_line_span_mm')} mm. "
        "Þetta er tegundarlegt samræmi innan staðfestrar hnitnetssamsvörunar, "
        "ekki staðfest líkamleg hnitlína og ekki verkfræðilegt samþykki."
    )


def _cmp_location(item: dict, side: str) -> str:
    side_obj = item.get(f"{side}_side") or {}
    rel_path = item.get(f"{side}_pdf_rel_path") or (side_obj.get("pdf") or {}).get("rel_path")
    page_index = item.get(f"{side}_page_index")
    if page_index is None:
        page_index = side_obj.get("page_index")
    location = side_obj.get("location") or {}
    point = location.get("point")
    rect = location.get("rect")
    if point is None and rect:
        point = {
            "x": (rect.get("x0", 0) + rect.get("x1", 0)) / 2.0,
            "y": (rect.get("y0", 0) + rect.get("y1", 0)) / 2.0,
        }
    # No anchor fallback: a canonical sheet_only side means the exact point was
    # not stored, even when the underlying observation carries an anchor.
    drawing = _cmp_side_label(item, side)
    page = (
        f"bls. {int(page_index) + 1}"
        if page_index is not None else "blaðsíða óþekkt"
    )
    if point is None:
        coords = "engin hnit skráð"
    else:
        try:
            coords = f"({float(point['x']):.1f}, {float(point['y']):.1f}) pt"
        except (KeyError, TypeError, ValueError):
            coords = "hnit ógilt"
    status = _cmp_text(location.get("status"))
    status_label = {
        "exact": "nákvæm",
        "approximate": "áætluð",
        "sheet_only": "aðeins teikning",
    }.get(status, status or "óþekkt")
    pdf = _basename(rel_path) if rel_path else "PDF óþekkt"
    return f"{drawing} · {pdf} · {page} · {coords} · staðsetning: {status_label}"


def _cmp_basis(item: dict) -> str:
    parts = []
    for side, label in (("source", "Frá"), ("target", "Til")):
        anchor = item.get(f"{side}_evidence") or {}
        basis = (item.get("basis") or {}).get(side) or anchor.get("basis")
        unit_basis = (item.get("unit_basis") or {}).get(side) or anchor.get("unit_basis")
        datum = (item.get("datum") or {}).get(side) or anchor.get("datum")
        parts.append(
            f"{label}: {presentation_is.comparison_value_label(basis) if basis else 'óskráð'} · "
            f"eining: {presentation_is.comparison_value_label(unit_basis) if unit_basis else 'óskráð'} · "
            f"viðmið: {presentation_is.comparison_value_label(datum) if datum else 'ekki skráð'}"
        )
    return " · ".join(parts)


def _cmp_detail_pairs(item: dict) -> list[tuple[str, str]]:
    state = _cmp_text(item.get("comparison_state"))
    outcome = _cmp_text(item.get("outcome"))
    authority = _cmp_text(item.get("evidence_authority"))
    source_anchor = item.get("source_evidence") or {}
    element_id = (
        item.get("element_identifier")
        or source_anchor.get("element_identifier")
    )
    property_name = (
        item.get("property_name")
        or source_anchor.get("property_name")
    )
    property_label = presentation_is.property_label(_cmp_text(property_name))
    # Keep the canonical stored identifiers in the technical appendix; the
    # localized label is shown alongside them, never instead of them.
    element = (
        _cmp_text(element_id)
        or _cmp_text(property_name)
        or presentation_is.comparison_type_label(_cmp_text(item.get("comparison_type")))
        or "—"
    )
    # A scalar specification (concrete cover) has an element-class identity and
    # a named property but no measurement direction; show both so the report is
    # not read as a dimensional span.
    specification = any(
        ((item.get(f"{side}_evidence") or {}).get("basis"))
        == DIM_BASIS_NATIVE_SPECIFICATION
        for side in ("source", "target")
    )
    if specification and element_id and property_name:
        element = f"{element_id} / {property_label}"
    direction = _cmp_text(item.get("direction"))
    has_direction = bool(direction and direction not in ("not_applicable", "none"))
    if has_direction:
        element = f"{element} ({presentation_is.direction_label(direction)})"
    group = _comparison_group_key(state)
    comparison_type = _cmp_text(item.get("comparison_type"))
    measurement = presentation_is.is_measurement_comparison(comparison_type, _cmp_text(property_name))
    approximate = [
        side for side, label in (("source", "frá"), ("target", "til"))
        if (item.get("approximate") or {}).get(side)
        or ((item.get(f"{side}_evidence") or {}).get("approximate"))
    ]
    caveat = presentation_is.comparison_note(state, measurement=measurement)
    mechanical = {
        "conflicting_source_observations": "Upprunagögnin gefa misvísandi mynd af sama viðfangi.",
        "model_verdict_conflicts_with_evidence": "Niðurstaða líkans og vélræn sönnun stangast á.",
        "incomplete_or_failed": "Vinnsla var ófullnægjandi eða mistókst.",
        "insufficient_evidence": "Ekki liggja næg gögn til að meta samræmi.",
        "model_claim_unsupported": "Fullyrðing líkans uppfyllti ekki skilyrði vélrænnar sönnunar.",
    }.get(state)
    rows = [
        ("Samanburður", f"{_cmp_side_label(item, 'source')} → {_cmp_side_label(item, 'target')}"),
        ("Eining / þáttur", _cmp_text(element)),
        (
            "Gildi",
            f"{_cmp_reading(item.get('source_evidence') or {}, item.get('source_value_raw'), item.get('source_value_normalized'))}"
            "  →  "
            f"{_cmp_reading(item.get('target_evidence') or {}, item.get('target_value_raw'), item.get('target_value_normalized'))}",
        ),
        ("Grundvöllur og viðmið", _cmp_basis(item)),
        *(
            [("Tvítekin innsending", _cmp_duplicate_submission(item))]
            if _cmp_duplicate_submission(item)
            else []
        ),
        *(
            [("Hnitnetssamsvörun", _cmp_grid_correspondence(item))]
            if _cmp_grid_correspondence(item)
            else []
        ),
        ("Staðsetning frá", _cmp_location(item, "source")),
        ("Staðsetning til", _cmp_location(item, "target")),
        (
            "Niðurstaða og heimild",
            f"{presentation_is.comparison_state_label(state)}"
            f" · {presentation_is.comparison_outcome_label(outcome)}"
            f" · heimild: {presentation_is.comparison_authority_label(authority)}",
        ),
        (
            "Vélræn skýring",
            mechanical
            or (
                "Sama eining, eiginleiki og stefna innan sambærilegs einingar- og viðmiðsgrunns."
                if group == "comparable_equal" and measurement and has_direction
                else "Sama eining og eiginleiki innan sambærilegs einingar- og viðmiðsgrunns."
                if group == "comparable_equal" and measurement
                else "Sama skráða auðkenni innan sambærilegs samanburðargrunns."
                if group == "comparable_equal"
                else "Gildin eru ekki eins innan sambærilegs grunns; tillaga að misræmi."
                if group == "comparable_different" and measurement
                else "Skráð auðkenni víkja frá hvoru öðru innan samanburðargrunns; tillaga að misræmi."
                if group == "comparable_different"
                else "Ekki var hægt að bera saman með skráðum gögnum."
            ),
        ),
        (
            "Skráð skýring",
            presentation_is.localize_reason(_cmp_text(item.get("reason"))),
        ),
        (
            presentation_is.human_review_heading(),
            caveat
            + (
                f" · Lesningin er að hluta líkanstudd ({', '.join(approximate)}) og "
                "ekki staðfest með staðbundnum texta; hún krefst yfirferðar verkfræðings."
                if approximate else ""
            ),
        ),
        (
            presentation_is.technical_label(),
            " · ".join(
                f"{label}={value}"
                for label, value in (
                    ("property_name", _cmp_text(property_name)),
                    ("comparison_type", comparison_type),
                    ("comparison_state", state),
                    ("outcome", outcome),
                    ("evidence_authority", authority),
                    (
                        "reason",
                        _cmp_text(item.get("reason"))
                        if presentation_is.localize_reason_or_none(
                            _cmp_text(item.get("reason"))
                        )
                        is None
                        else None,
                    ),
                )
                if value
            ),
        ),
    ]
    if property_label and property_label != _cmp_text(property_name):
        rows.insert(2, ("Skýring einingar", property_label))
    if item.get("machine_stale"):
        reason = _cmp_text(item.get("machine_stale_reason")) or _cmp_text(
            item.get("reason")
        )
        result_index = next(
            (
                index
                for index, (label, _value) in enumerate(rows)
                if label == "Niðurstaða og heimild"
            ),
            len(rows) - 1,
        )
        rows.insert(
            result_index + 1,
            (
                "Staða gagnanna",
                "ÚRELDT — ekki staðfest í núverandi greiningu"
                + (f" ({reason})" if reason else ""),
            ),
        )
    return rows


def _execution_status_projection(
    data: dict, run: dict, run_detail: dict
) -> dict:
    """One authoritative execution/coverage projection for every PDF surface.

    V2 failure takes precedence over an extraction-stage ``completed`` status.
    Engineering incompleteness on a successful execution remains a coverage
    limitation, not an execution failure. The management and detailed reports
    both read this function so their labels cannot disagree.
    """
    v2 = (data.get("analysis_mode") or {}).get("v2") or {}
    v1 = (data.get("analysis_mode") or {}).get("v1") or {}
    v1_full = v1.get("full_visual") or {}
    v1_available = bool(v1_full.get("available"))
    reconciliation = (data.get("inventory") or {}).get("reconciliation") or {}
    raw_run_status = str(
        run_detail.get("status") or run.get("status") or ""
    ).lower()
    v2_execution = str(v2.get("execution_status") or "").lower()
    v2_durable = str(v2.get("durable_status") or "").lower()
    v2_failed = bool(v2_execution == "failed" or v2_durable == "error")
    v2_interrupted = bool(
        v2_execution == "interrupted" or v2_durable == "interrupted"
    )
    v2_stopped = bool(
        v2_execution == "stopped" or v2_durable in {"stopped", "cancelled"}
    )
    v2_paused = bool(
        v2_execution in {"paused", "pause_requested"}
        or v2_durable in {"paused", "pausing"}
    )
    v2_running = bool(
        v2_execution == "running" or v2_durable in {"running", "planned"}
    )
    v1_execution = str(v1.get("execution_status") or "").lower()
    v1_failed = bool(v1_available and v1_execution == "failed")
    v1_interrupted = bool(v1_available and v1_execution == "interrupted")
    v1_stopped = bool(v1_available and v1_execution == "stopped")
    v1_paused = bool(v1_available and v1_execution == "paused")
    v1_running = bool(v1_available and v1_execution == "running")
    v1_completed_with_failures = bool(
        v1_available and v1_execution == "completed_with_failures"
    )
    v1_completed_with_limits = bool(
        v1_available and v1_execution == "completed_with_limits"
    )
    v1_unknown = bool(v1_available and v1_execution == "unknown")
    v1_tasks_total = int(v1_full.get("tasks_total") or 0)
    v1_tasks_failed = int(v1_full.get("tasks_failed") or 0)
    v1_pages_total = int(v1_full.get("pages_total") or 0)
    v1_pages_failed = int(v1_full.get("pages_failed") or 0)
    v1_pages_not_full = int(v1_full.get("pages_not_full") or 0)
    v1_visual_gap = bool(
        v1_failed
        or v1_interrupted
        or v1_stopped
        or v1_paused
        or v1_running
        or v1_completed_with_failures
        or v1_completed_with_limits
        or v1_unknown
    )
    engineering_complete = bool(reconciliation.get("engineering_complete"))
    completed = bool(
        raw_run_status in {"completed", "complete"}
        and not v2_failed
        and not v2_interrupted
        and not v2_stopped
        and not v2_paused
        and not v2_running
        and not v1_failed
        and not v1_interrupted
        and not v1_stopped
        and not v1_paused
        and not v1_running
        and not v1_completed_with_failures
        and not v1_completed_with_limits
        and not v1_unknown
    )
    if v2_failed:
        execution_status = "failed"
        execution_label = "Mistókst - verkfræðilegri yfirferð lauk ekki"
    elif v2_interrupted:
        execution_status = "interrupted"
        execution_label = "Rofið - hægt að halda áfram"
    elif v2_stopped:
        execution_status = "stopped"
        execution_label = "Stöðvað - hægt að halda áfram"
    elif v2_paused:
        execution_status = "paused"
        execution_label = "Í bið - hægt að halda áfram"
    elif v2_running:
        execution_status = "running"
        execution_label = "Í vinnslu"
    elif raw_run_status in {"failed", "error"}:
        execution_status = "failed"
        execution_label = "Mistókst"
    elif raw_run_status == "interrupted":
        execution_status = "interrupted"
        execution_label = "Rofið - hægt að halda áfram"
    elif raw_run_status in {"stopped", "cancelled"}:
        execution_status = "stopped"
        execution_label = "Stöðvað - hægt að halda áfram"
    elif raw_run_status in {"paused", "pausing"}:
        execution_status = "paused"
        execution_label = "Í bið - hægt að halda áfram"
    elif raw_run_status in {"running", "queued"}:
        execution_status = "running"
        execution_label = "Í vinnslu"
    elif v1_failed:
        execution_status = "failed"
        execution_label = "Mistókst - sjónræn greining tókst ekki"
    elif v1_interrupted:
        execution_status = "interrupted"
        execution_label = "Rofið - hægt að halda áfram"
    elif v1_stopped:
        execution_status = "stopped"
        execution_label = "Stöðvað - hægt að halda áfram"
    elif v1_paused:
        execution_status = "paused"
        execution_label = "Í bið - hægt að halda áfram"
    elif v1_running:
        execution_status = "running"
        execution_label = "Í vinnslu"
    elif v1_completed_with_failures:
        execution_status = "completed_with_failures"
        detail = f"{v1_tasks_failed} af {v1_tasks_total} sjónrænum verkum mistókust"
        if v1_pages_failed:
            detail += f"; {v1_pages_failed} blaðsíður mistókust"
        elif v1_pages_not_full:
            detail += f"; {v1_pages_not_full} blaðsíður ekki fullgreindar"
        execution_label = "Lokið með villum - " + detail
    elif v1_unknown:
        execution_status = "unknown"
        execution_label = "Óvíst - staða sjónrænnar greiningar ekki staðfest"
    elif raw_run_status not in {"completed", "complete"}:
        execution_status = "incomplete"
        execution_label = "Ólokið eða hluta"
    elif v1_completed_with_limits:
        execution_status = "completed_with_limits"
        execution_label = "Tölvuvinnslu lokið; verkfræðileg yfirferð er hluta"
    elif engineering_complete or not v2:
        execution_status = "completed"
        execution_label = "Lokið"
    else:
        execution_status = "completed_with_limits"
        execution_label = "Tölvuvinnslu lokið; verkfræðileg yfirferð er hluta"
    analysis_cov = data.get("analysis_coverage") or {}
    coverage_status = str(analysis_cov.get("overall_status") or "")
    coverage_labels = {
        # These describe the *applicable engineering rule set*, not a claim that
        # every possible construction check was performed. A package can have
        # complete reading coverage and still have very limited engineering
        # coverage (for example no comparable subject), so the label must not say
        # "full engineering coverage" for an ordinary V1 completion.
        "fully_analyzed": "Lesþekja og auðkenning full; verkfræðireglur keyrðar",
        "analyzed_with_findings": "Verkfræðireglur keyrðar; niðurstöður til yfirferðar",
        "analyzed_with_no_reportable_findings": "Verkfræðireglur keyrðar; engar tillögur",
        "partially_analyzed": "Hlutaþekja; verkfræðilegri yfirferð er ekki lokið",
        "not_analyzed": "Ógreint; engin verkfræðileg þekja",
        "not_evaluated": "Þekja ekki metin",
    }
    if v2.get("engineering_complete"):
        coverage = "Full verkfræðileg þekja"
    elif v2_failed:
        coverage = "Hlutaþekja - V2 keyrsla mistókst"
    elif v2_interrupted:
        coverage = "Hlutaþekja - V2 keyrsla rofnaði"
    elif v2_stopped:
        coverage = "Hlutaþekja - V2 keyrsla stöðvuð"
    elif v2_paused:
        coverage = "Hlutaþekja - V2 keyrsla í bið"
    elif v2:
        coverage = (
            f"Hlutaþekja - {int(v2.get('unresolved_mandatory') or 0)} óleyst atriði"
        )
    elif v1_failed:
        coverage = "Hlutaþekja - sjónræn greining mistókst"
    elif v1_interrupted:
        coverage = "Hlutaþekja - sjónræn greining rofnaði"
    elif v1_stopped:
        coverage = "Hlutaþekja - sjónræn greining stöðvaðist"
    elif v1_paused:
        coverage = "Hlutaþekja - sjónræn greining í bið"
    elif v1_running:
        coverage = "Hlutaþekja - sjónræn greining í vinnslu"
    elif v1_completed_with_failures:
        coverage = (
            f"Hlutaþekja - {v1_tasks_failed} af {v1_tasks_total} sjónrænum "
            "verkum mistókust"
        )
        if v1_pages_failed:
            coverage += f"; {v1_pages_failed} blaðsíður mistókust"
    elif v1_completed_with_limits:
        coverage = (
            f"Hlutaþekja - {v1_pages_not_full} af {v1_pages_total} blaðsíðum "
            "ekki fullgreindar"
        )
    elif v1_unknown:
        coverage = "Hlutaþekja - staða sjónrænnar greiningar óþekkt"
    else:
        coverage = coverage_labels.get(
            coverage_status,
            "Staðbundin greining; verkfræðileg þekja ekki mæld",
        )
    # CORE 3A-F: a completed V2/V1 pass does not repair a failed/stopped same-sheet
    # cross-view pass. The cross-view gap takes precedence over any "complete"
    # claim on every PDF surface; when a V1 visual gap already explains partial
    # coverage, both reasons are named instead of hiding one.
    cross_view_gap = cross_view_engineering_gap(
        data.get("native_dimension_comparison") or {}
    )
    if cross_view_gap:
        gap_label = {
            "failed": "samanburður milli sjónarhorna mistókst",
            "stopped": "samanburður milli sjónarhorna stöðvaðist",
            "interrupted": "samanburður milli sjónarhorna rofnaði",
        }.get(
            cross_view_gap,
            f"samanburður milli sjónarhorna lauk ekki (staða {cross_view_gap})",
        )
        if v1_visual_gap and coverage.startswith("Hlutaþekja"):
            coverage = f"{coverage}; {gap_label}"
        else:
            coverage = f"Hlutaþekja - {gap_label}"
    return {
        "execution_status": execution_status,
        "execution_label": execution_label,
        "coverage": coverage,
        "completed": completed,
        "engineering_complete": engineering_complete,
        "v1": v1,
        "v1_visual_gap": v1_visual_gap,
        "v2": v2,
        "v2_execution": v2_execution,
        "v2_durable": v2_durable,
        "v2_failed": v2_failed,
        "v2_interrupted": v2_interrupted,
        "v2_stopped": v2_stopped,
        "v2_paused": v2_paused,
        "v2_running": v2_running,
    }


def _v1_visual_callout(execution: dict) -> str | None:
    """Explicit V1 visual-execution statement for both report kinds."""
    v1 = execution.get("v1") or {}
    full = v1.get("full_visual") or {}
    if not full.get("available"):
        return None
    status = str(execution.get("execution_status") or "")
    tasks_total = int(full.get("tasks_total") or 0)
    tasks_failed = int(full.get("tasks_failed") or 0)
    pages_total = int(full.get("pages_total") or 0)
    pages_failed = int(full.get("pages_failed") or 0)
    pages_not_full = int(full.get("pages_not_full") or 0)
    preserve = (
        "Fyrirliggjandi V1 samanburðarniðurstöður haldast sýnilegar en krefjast "
        "mannlegrar yfirferðar."
    )
    if status == "completed_with_failures":
        detail = f"{tasks_failed} af {tasks_total} sjónrænum verkum mistókust"
        if pages_failed:
            detail += f" og {pages_failed} af {pages_total} blaðsíðum mistókust"
        elif pages_not_full:
            detail += (
                f" og {pages_not_full} af {pages_total} blaðsíðum eru ekki "
                "fullgreindar"
            )
        return "V1 SJÓNRÆN GREINING: Lokið með villum - " + detail + ". " + preserve
    if status == "failed":
        return (
            "V1 SJÓNRÆN GREINING: Mistókst. Verkfræðileg þekja er ekki full. "
            + preserve
        )
    if status == "stopped":
        return (
            "V1 SJÓNRÆN GREINING: Stöðvað. Verkfræðileg þekja er ekki full og hægt "
            "er að halda áfram."
        )
    if status == "interrupted":
        return (
            "V1 SJÓNRÆN GREINING: Rofið. Verkfræðileg þekja er ekki full og hægt er "
            "að halda áfram."
        )
    if status == "paused":
        return (
            "V1 SJÓNRÆN GREINING: Í bið. Verkfræðileg þekja er ekki full fyrr en "
            "henni er haldið áfram og henni lokið."
        )
    if status == "running":
        return (
            "V1 SJÓNRÆN GREINING: Enn í vinnslu. Verkfræðileg þekja er ekki full "
            "fyrr en henni lýkur."
        )
    if status == "completed_with_limits":
        return (
            "V1 SJÓNRÆN GREINING: "
            f"{pages_not_full} af {pages_total} blaðsíðum eru ekki fullgreindar. "
            "Verkfræðileg þekja er ekki full fyrir það umfang."
        )
    if status == "unknown":
        return (
            "V1 SJÓNRÆN GREINING: Staða er ekki staðfest í vistuðum gögnum; ekki er "
            "hægt að fullyrða fulla verkfræðilega þekju."
        )
    return None


def _provider_mode_label(ai: dict) -> str:
    """One Icelandic configured/attempted/used/unknown provider label."""
    state = str(ai.get("provider_state") or "unknown")
    responses = ai.get("external_provider_responses")
    if state == "external_confirmed":
        count = (
            int(responses)
            if responses is not None
            else int(ai.get("live_requests") or 0)
        )
        return f"Staðbundin greining + staðfest utanaðkomandi AI ({count})"
    if state == "attempted_refused_locally":
        count = int(ai.get("local_refused_provider_responses") or 0)
        return (
            "Staðbundin greining; utanaðkomandi AI-tilraun hafnað staðbundið "
            f"({count})"
        )
    if state == "scripted_local":
        return "Staðbundin greining (prófunarsvör)"
    if state == "offline_local":
        return "Staðbundin greining (engin AI-sending)"
    if state == "configured_not_invoked":
        return "Staðbundin greining; AI uppsett en engin köllun skráð"
    if state == "no_visual_pass":
        return "Staðbundin greining; engin sjónræn AI-keyrsla skráð"
    return "Óvíst hvort utanaðkomandi AI var notuð"


def _source_verification_callout(freshness: dict) -> str | None:
    """Truthful warning when current source content cannot be verified.

    Never describes unavailability as proof that the drawing changed. The
    historical result and human review remain visible; only current machine
    confirmation is withheld.
    """
    if not freshness or not freshness.get("verification_limited"):
        return None
    if not freshness.get("source_root_available", True):
        detail = "Upprunamappa greiningarinnar er ekki aðgengileg."
    else:
        detail = "Sumar upprunaskrár er ekki hægt að sannreyna í núverandi stöðu."
    return (
        "VIÐVÖRUN — UPPRUNAGÖGN EKKI STAÐFEST: "
        + detail
        + " Ekki er hægt að staðfesta að skrárnar séu óbreyttar, svo núverandi "
        "vélræn staðfesting er felld niður þar til sannreyning tekst. Þetta er "
        "ekki fullyrðing um að skrárnar hafi breyst; mannleg yfirferð og "
        "sögulegar niðurstöður eru varðveittar."
    )


def render_report(data: dict, options: ReportOptions, fonts: Fonts,
                  renderer: _EvidenceRenderer | None) -> "object":
    w = _Writer(fonts, template=options.template)
    run = data["run"]
    project = data["project"]
    generated_at = _format_date(data["generated_at"])
    revision = options.report_revision or "01"
    total_included = len(data["included"])
    report_kind = normalize_report_kind(options.report_kind)
    title = options.report_title or REPORT_KIND_TITLES_IS[report_kind]
    subtitle = REPORT_KIND_SUBTITLES_IS[report_kind]
    execution = _execution_status_projection(
        data, run, data.get("run_detail") or {}
    )

    _cover(w, data, options, generated_at, revision, title=title, subtitle=subtitle)

    if report_kind == REPORT_KIND_MANAGEMENT:
        _management_body(w, data, options, renderer, fonts)
        _finish_report(w, data, options, generated_at, revision, report_kind)
        return w.doc

    # Samantekt
    w.new_page()
    w.heading("Samantekt", space_before=0)
    w.callout(DISCLAIMER_IS)
    freshness = data.get("source_freshness") or {}
    if freshness and freshness.get("stale"):
        w.callout(
            "VIÐVÖRUN — UPPRUNAGÖGN BREYTT: Upprunateikningar hafa breyst, horfið "
            "eða eru ekki læsilegar eftir að greiningin var gerð. Niðurstöður í "
            "þessari skýrslu eru sögulegar og ekki staðfestar fyrir núverandi "
            "skrár. Keyra þarf nýja greiningu á breyttum skrám."
        )
    unavailable_warning = _source_verification_callout(freshness)
    if unavailable_warning:
        w.callout(unavailable_warning)
    v2_detail = execution["v2"]
    if execution["v2_failed"]:
        w.callout(
            "V2 VERKFRÆÐILEG KEYRSLA MISTÓKST: "
            + str(v2_detail.get("failure_reason") or "ástæða ekki skráð")
            + f". Opin skilyrðisatriði: {int(v2_detail.get('unresolved_mandatory') or 0)}. "
            "Þessi skýrsla er ekki staðfesting á fullri verkfræðilegri yfirferð."
        )
    buckets = data["groups"]
    counts = data["counts"] or {}
    summary_rows = [
        ["Staðfestar - samþykktar", str(len(buckets["confirmed"])), "Yfirfarnar af manni"],
        ["Þarfnast frekari rannsóknar", str(len(buckets["investigation"])), "Opin/frestuð"],
        ["Óyfirfarnar niðurstöður", str(len(buckets["unreviewed"])), "Engin mannleg ákvörðun"],
        ["Hafnaðar eða leystar", str(len(buckets["rejected"])), "Hafnað/leyst"],
        ["Úreltar - ekki staðfestar", str(len(buckets["stale"])), "Ekki staðfest í nýjustu greiningu"],
        ["Samtals í skýrslu", str(total_included), "Valið umfang"],
        ["Allar skráðar niðurstöður", str(counts.get("total", total_included)), "Gagnagrunnur"],
    ]
    w.table(["Flokkur", "Fjöldi", "Athugasemd"], summary_rows, [0.42, 0.12, 0.46])
    w.text(
        "Eftirfarandi töflur sýna niðurstöður eftir yfirferðarstöðu. "
        "Óyfirfarnar niðurstöður eru aðeins vísbendingar og eru ekki staðfestar; "
        "uppruni þeirra kemur fram í upprunahluta skýrslunnar.",
        size=8.6, color=MUTED, gap=6,
    )
    _input_accountability_section(w, data)
    analysis_cov = data.get("analysis_coverage") or {}
    engineering_cov = analysis_cov.get("engineering_evidence") or {}
    identity_cov = analysis_cov.get("identity_coverage") or {}
    extraction_cov = analysis_cov.get("extraction") or {}
    if analysis_cov:
        w.heading("Lesþekja og verkfræðileg mæligögn", size=11)
        w.text(
            f"Metnar síður: {_coverage_page_text(analysis_cov)}. "
            f"Innbyggður native-texti: "
            f"{max(0, int(extraction_cov.get('extracted') or 0) - int(extraction_cov.get('alternative_required') or 0))} "
            f"síður; aðra lestur þurftu "
            f"{int(extraction_cov.get('alternative_required') or 0)} síður. "
            f"Auðkenning: {int(identity_cov.get('resolved_pages') or 0)} leyst, "
            f"{int(identity_cov.get('ambiguous_pages') or 0)} tvíræð, "
            f"{int(identity_cov.get('unresolved_pages') or 0)} óleyst. "
            f"Víddarákvarðanir: {int(engineering_cov.get('annotations_total') or 0)} "
            f"skráðar; {int(engineering_cov.get('annotations_supported') or 0)} studdar, "
            f"{int(engineering_cov.get('annotations_ambiguous') or 0)} tvíræðar, "
            f"{int(engineering_cov.get('annotations_observed') or 0)} áhorfsgögn, "
            f"{int(engineering_cov.get('annotations_refused') or 0)} hafnaðar og "
            f"{int(engineering_cov.get('annotations_partial') or 0)} að hluta. "
            f"Rúmfræðileg viðföng stigs D eða hærra: "
            f"{int(engineering_cov.get('qualified_geometric_spans') or 0)} á "
            f"{int(engineering_cov.get('pages_with_qualified_geometric_span') or 0)} síðum; "
            f"merkingarleg viðföng stigs E: "
            f"{int(engineering_cov.get('qualified_semantic_subjects') or 0)}. "
            f"Þar af grid-ásviðföng: "
            f"{int(((analysis_cov.get('measurement_subject_coverage') or {}).get('subject_class_counts') or {}).get('grid_axis_span') or 0)}; "
            "samanburðir úr þeim eru ekki skráðir þar sem milli-síðna grid-auðkenning er ekki staðfest. "
            f"{_measurement_subject_note(analysis_cov)} "
            "Núll tillögur er ekki hrein verkfræðileg yfirferð.",
            size=8.6, color=MUTED, gap=6,
        )
        doc_cov = analysis_cov.get("ocr_documentary_coverage") or {}
        if int(doc_cov.get("candidates_total") or 0):
            w.text(
                "OCR-ráðgefandi tilvísanir í teikningatexta: "
                f"{int(doc_cov.get('candidates_total') or 0)} á "
                f"{int(doc_cov.get('pages_with_candidates') or 0)} síðum; "
                f"{int(doc_cov.get('corroborated_total') or 0)} passa við þekkt "
                "auðkenni í safninu og "
                f"{int(doc_cov.get('not_present_total') or 0)} passa ekki við "
                "innflutt auðkenni. Þær eru ráðgefandi og búa ekki til tilvísanir, "
                "niðurstöður eða staðfesta vöntun.",
                size=8.6, color=MUTED, gap=6,
            )
        doc_qual = analysis_cov.get("ocr_documentary_qualification") or {}
        if int(doc_qual.get("qualified_total") or 0):
            w.text(
                "OCR-tilvísanir sem uppfylla endurtekna athugun: "
                f"{int(doc_qual.get('qualified_total') or 0)} á "
                f"{int(doc_qual.get('qualified_observations') or 0)} athugunum. "
                "Þær eru aðeins yfirferðarbeiðnir (R-D2) og staðfesta hvorki "
                "villu né vantaða teikningu.",
                size=8.6, color=MUTED, gap=6,
            )
        chain_cov = analysis_cov.get("dimension_chain_coverage") or {}
        if int(chain_cov.get("qualified_chains") or 0):
            w.text(
                "Samfelld víddarkeðja: "
                f"{int(chain_cov.get('qualified_chains') or 0)} keðja athuguð á "
                f"{int(chain_cov.get('pages_applicable') or 0)} blaðsíðum; "
                f"{int(chain_cov.get('consistent_exact') or 0)} samsvara nákvæmlega, "
                f"{int(chain_cov.get('consistent_within_rounding') or 0)} innan "
                f"námundunarmarka og "
                f"{int(chain_cov.get('arithmetic_disagreements') or 0)} með "
                "samlagningarmun. Keðjutengslin eru staðfest af víddarlínum, "
                "endamörkum, sýn og mælikvarða án notkunar prentaðra gilda; "
                "mismunur er vélræn ábending, ekki staðfest hönnunarvilla.",
                size=8.6, color=MUTED, gap=6,
            )
            if int(chain_cov.get("raster_qualified_chains") or 0):
                w.text(
                    "Þar af eru "
                    f"{int(chain_cov.get('raster_qualified_chains') or 0)} keðjur "
                    "rasterhæfðar úr skönnuðum teikningum: OCR-texti studdur af "
                    "raunverulegum víddarlínum, endamörkum, skráðum mælikvarða og "
                    "einingu. Þær eru aðskildar frá native PDF-vektorheimild og eru "
                    "ábendingar, ekki staðfesting.",
                    size=8.6, color=MUTED, gap=6,
                )
        elif str(chain_cov.get("status") or "") == "not_applicable":
            w.text(
                "Samfelld víddarkeðja: engin hæf samfelld keðja með samsíða "
                "heildarmáli fannst í þessari keyrslu; það er ekki jákvæð "
                "staðfesting á að víddir séu réttar.",
                size=8.6, color=MUTED, gap=6,
            )
        foundation_cov = analysis_cov.get("foundation_pad_coverage") or {}
        if int(foundation_cov.get("completed_checks") or 0):
            w.text(
                "Undirstöðugerð á grunnmynd: "
                f"{int(foundation_cov.get('type_definitions') or 0)} gerðir og "
                f"{int(foundation_cov.get('occurrences') or 0)} staðsetningar "
                f"skilgreindar; {int(foundation_cov.get('completed_checks') or 0)} "
                f"samanburðir, {int(foundation_cov.get('consistent') or 0)} "
                f"samræmast og {int(foundation_cov.get('inconsistent') or 0)} "
                "víkja frá gerð. Pörun byggir á prentuðu gerðarmerki og lokuðu "
                "rúmfræðilegu þversniði, ekki á jöfnum prentuðum gildum; "
                "mismunur er vélræn ábending, ekki staðfest hönnunarvilla og "
                "ekki fullyrðing um sama líkamlega undirstöðu.",
                size=8.6, color=MUTED, gap=6,
            )
        elif str(foundation_cov.get("status") or "") == "partial":
            w.text(
                "Undirstöðugerð á grunnmynd: gerðar- eða grunnmyndargögn fundust "
                "en enginn samanburður var samþykktur; það er ekki staðfesting á "
                "að stærðir séu réttar.",
                size=8.6, color=MUTED, gap=6,
            )
        opening_cov = analysis_cov.get("opening_schedule_coverage") or {}
        if int(opening_cov.get("completed_checks") or 0):
            w.text(
                "Hurða- og gluggategundir: "
                f"{int(opening_cov.get('schedule_pages') or 0)} skráningarsíða og "
                f"{int(opening_cov.get('types_defined') or 0)} skráðar tegundir; "
                f"{int(opening_cov.get('completed_checks') or 0)} prentuð "
                "opnunartákn athuguð, "
                f"{int(opening_cov.get('consistent') or 0)} skráð og "
                f"{int(opening_cov.get('inconsistent') or 0)} ekki skráð. "
                "Samsvörun byggir á prentuðu merki og teikningaseríu, ekki á "
                "jöfnum mældum gildum; óskráð merki er rannsóknarathugun um "
                "skráningarvöntun, ekki staðfest hönnunarvilla og ekki fullyrðing "
                "um eina líkamlega hurð eða glugga.",
                size=8.6, color=MUTED, gap=6,
            )
        elif str(opening_cov.get("status") or "") == "partial":
            w.text(
                "Hurða- og gluggategundir: skráning fannst en engin hæf "
                "opnunartákn voru borin saman; það er ekki staðfesting á að "
                "merkingar séu réttar.",
                size=8.6, color=MUTED, gap=6,
            )
        property_cov = analysis_cov.get("opening_property_coverage") or {}
        if int(property_cov.get("completed_checks") or 0) or int(
            property_cov.get("incompatible_basis_pairs") or 0
        ):
            w.text(
                "Hurða- og gluggaeiginleikar: "
                f"{int(property_cov.get('observations') or 0)} mælingar á "
                f"{int(property_cov.get('schedule_pages') or 0)} skráningarsíðu og "
                f"{int(property_cov.get('hole_pages') or 0)} gatmálsblaði; "
                f"{int(property_cov.get('completed_checks') or 0)} samanburðir á sama "
                f"mæligrunni ({int(property_cov.get('distinct_claims') or 0)} ólík "
                f"tegund/eiginleiki), {int(property_cov.get('consistent') or 0)} samræmast og "
                f"{int(property_cov.get('inconsistent') or 0)} víkja frá. "
                f"{int(property_cov.get('incompatible_basis_pairs') or 0)} pör "
                "smíðamála og gatmála voru hafnað sem ósamrýmanlegum mæligrunni "
                f"({int(property_cov.get('incompatible_basis_claims') or 0)} ólík "
                "tegund/eiginleiki); "
                "engin skjalfest umreikningsheimild var notuð og tölulegur munur "
                "er ekki staðfest ósamræmi.",
                size=8.6, color=MUTED, gap=6,
            )
        elif str(property_cov.get("status") or "") == "partial":
            w.text(
                "Hurða- og gluggaeiginleikar: opnunargögn fundust en enginn "
                "samanburður var samþykktur á sama mæligrunni; það er ekki "
                "staðfesting á að stærðir séu réttar.",
                size=8.6, color=MUTED, gap=6,
            )
        level_cov = analysis_cov.get("level_consistency_coverage") or {}
        if int(level_cov.get("completed_checks") or 0):
            w.text(
                "GK-hæðarsamræmi milli teikninga: "
                f"{int(level_cov.get('pages_with_level_sets') or 0)} blaðsíður "
                "með GK-hæðarsett; "
                f"{int(level_cov.get('completed_checks') or 0)} samanburðir, "
                f"{int(level_cov.get('consistent') or 0)} samræmast og "
                f"{int(level_cov.get('inconsistent') or 0)} víkja frá. "
                "Hæðir eru paraðar eftir hækkandi röð innan settsins, ekki eftir "
                "tölugildinu; mismunur er vélræn ábending milli teikninga, ekki "
                "staðfest hönnunarvilla, ekki útgáfuröð og ekki fullyrðing um "
                "sama líkamlega ástand.",
                size=8.6, color=MUTED, gap=6,
            )
        elif int(level_cov.get("pages_with_level_sets") or 0):
            w.text(
                "GK-hæðarsamræmi milli teikninga: hæðarsett fundust en enginn "
                "samanburður var samþykktur; það er ekki staðfesting á að hæðir "
                "séu réttar.",
                size=8.6, color=MUTED, gap=6,
            )
        cov_limitations = analysis_cov.get("limitations") or []
        if cov_limitations:
            shown = "; ".join(
                str(item).strip().rstrip(".") for item in cov_limitations[:5]
            )
            extra = max(0, len(cov_limitations) - 5)
            note = f" og {extra} til viðbótar" if extra else ""
            w.text(
                f"Takmarkanir greiningar: {shown}{note}.",
                size=8.6, color=MUTED, gap=6,
            )

    # Skýrslugerð og afmörkun
    w.heading("Skýrslugerð og afmörkun")
    groups = options.resolved_groups()
    scope_rows = [
        ["Staðfestar niðurstöður", _incl(groups["confirmed"])],
        ["Niðurstöður til frekari rannsóknar", _incl(groups["investigation"])],
        ["Óyfirfarnar niðurstöður greiningarvélarinnar", _incl(groups["unreviewed"])],
        ["Hafnaðar/leystar niðurstöður", _incl(groups["rejected"])],
        ["Úreltar niðurstöður", _incl(groups["stale"])],
        ["Söguskrá yfirferðar - review history", _incl(options.include_history)],
        ["Myndræn sönnunargögn - úrklippur", _incl(options.include_evidence)],
    ]
    w.table(["Þáttur", "Innifalið"], scope_rows, [0.72, 0.28])
    w.text(f"Umfang: {_scope_label(options)}. {DISCLAIMER_IS}", size=8.6, color=MUTED, gap=6)

    # Verkefna- og greiningarupplýsingar
    w.heading("Verkefni og greining")
    w.key_values([
        ("Verkefni", project.get("name") or "—"),
        ("Verknúmer", project.get("number") or "—"),
        ("Fagsvið", project.get("discipline") or "—"),
        ("Verkkaupi", project.get("client") or "—"),
        ("Verkefnastig", project.get("stage") or "—"),
        ("Verkhluti", project.get("work_package") or "—"),
        ("Skýrsluútgáfa", revision),
        ("Skýrsludagur", generated_at),
        ("Skýrslugerðaraðili", options.generated_by or "—"),
        ("Greiningarauðkenni (keyrsla)", run.get("run_id") or "—"),
        ("Greiningarstaða", execution["execution_label"]),
        ("Vélarútgáfa", (data.get("run_detail") or {}).get("engine_version") or "—"),
        ("Heimildamappa", _source_folder_label(project.get("origin")) or "—"),
    ])
    analysis = data.get("analysis") or {}
    ai = data.get("ai") or {}
    if analysis:
        provider_state = str(ai.get("provider_state") or "")
        if ai.get("provider_used"):
            live_label = "já"
        elif provider_state == "unknown":
            live_label = "óvíst"
        elif provider_state == "attempted_refused_locally":
            live_label = "nei (tilraun hafnað staðbundið)"
        elif provider_state == "scripted_local":
            live_label = "nei (prófunarsvör)"
        elif provider_state == "configured_not_invoked":
            live_label = "nei (engin köllun skráð)"
        else:
            live_label = "nei"
        w.key_values([
            ("Greiningarlíkan", analysis.get("model") or "—"),
            ("Líkan í beinni notkun", live_label),
        ])
    ds = data["drawing_set"]
    w.key_values([
        ("Fjöldi skráa", str(ds["file_count"])),
        ("Fjöldi blaðsíðna", str(ds["page_count"])),
    ])
    v2_detail = execution["v2"]
    if v2_detail:
        w.key_values([
            ("Tölvuvinnsla", execution["execution_label"]),
            ("Verkfræðileg þekja", execution["coverage"]),
            ("Opinna fyrirspurna", str(len(v2_detail.get("open_questions") or []))),
        ])
    v1_detail = execution["v1"]
    v1_full = v1_detail.get("full_visual") or {}
    if v1_full.get("available"):
        w.key_values([
            ("V1 sjónræn greining", execution["execution_label"]),
            ("Verkfræðileg þekja", execution["coverage"]),
            (
                "Sjónræn verk",
                f"{int(v1_full.get('tasks_completed') or 0)} lokið · "
                f"{int(v1_full.get('tasks_failed') or 0)} mistókust · "
                f"{int(v1_full.get('tasks_total') or 0)} samtals",
            ),
        ])
    visual_callout = _v1_visual_callout(execution)
    if visual_callout:
        w.callout(visual_callout)

    # Teikningasafn
    if ds["files"]:
        w.heading("Teikningasafn og endurskoðanir")
        rows = []
        for f in ds["files"]:
            rows.append([
                _basename(f["rel_path"]),
                ", ".join(f["identifiers"]) or "—",
                ", ".join(f["revisions"]) or "—",
                ", ".join(f["scales"]) or "—",
                (
                    _FILE_STATUS_IS["alternative_required"]
                    if f.get("needs_alternative")
                    else _FILE_STATUS_IS.get(
                        str(f.get("status") or ""), str(f.get("status") or "—")
                    )
                ),
                str(f["page_count"] or "—"),
            ])
        w.table(["Skrá", "Teikning (auðkenni)", "Útgáfa", "Mælikvarði", "Staða", "Síður"],
                rows, [0.24, 0.30, 0.10, 0.12, 0.14, 0.10], size=7.6)

    # Samanburðir (aðskilið frá niðurstöðum)
    comparisons = data.get("comparisons") or {}
    observations = data.get("observations") or {}
    pc = comparisons.get("pair_coverage") or {}
    coverage_present = any(
        int(pc.get(k) or 0)
        for k in (
            "candidate_pairs_total", "planned_pairs", "pairs_compared",
            "pairs_refused", "pairs_unexamined", "pairs_not_eligible",
        )
    )
    if comparisons.get("count") or observations.get("count") or coverage_present:
        w.heading("Samanburðir og sjónræn sönnunargögn")
        w.text(
            "Samanburðir eru aðskildir frá niðurstöðum: „Samanburði lokið — gildi "
            "samsvara“ þýðir að skráð gildi samsvara samkvæmt staðfestum "
            "samanburðarforsendum, en ekki að hönnunin í heild sé rétt. Munur er "
            "tillaga sem krefst yfirferðar verkfræðings, og óleyst eða ófullnægjandi "
            "mat er aldrei jákvæð staðfesting. Sjónrænar lesningar eru ekki "
            "sjálfkrafa staðfesting.",
            size=8.4, color=MUTED, gap=6,
        )
        if observations.get("count"):
            rows = [
                ["Sjónrænar athuganir", str(observations.get("count", 0)), "Líkanlesningar"],
                ["Þar af krefjast frekari skoðunar", str(
                    observations.get("requires_further_inspection", 0)
                ), "Óstaðfest"],
            ]
            w.table(["Þáttur", "Fjöldi", "Athugasemd"], rows, [0.56, 0.14, 0.30])
        rows = []
        if comparisons.get("count"):
            current_items = [
                item
                for item in comparisons.get("items") or []
                if not item.get("machine_stale")
            ]
            group_counts = {
                "comparable_equal": 0,
                "comparable_different": 0,
                "not_comparable": 0,
                "unresolved": 0,
                "incomplete": 0,
                "other": 0,
            }
            for item in current_items:
                group_counts[
                    _comparison_group_key(_cmp_text(item.get("comparison_state")))
                ] += 1
            rows.extend([
                ["Núverandi samanburðir", str(len(current_items)), "Virkir fyrir núverandi heimildir"],
                ["Samanburði lokið — gildi samsvara", str(group_counts["comparable_equal"]),
                 "Gildi samsvara"],
                ["Mögulegur munur", str(group_counts["comparable_different"]),
                 "Tillaga — ekki staðfesting"],
                ["Ekki sambærilegt", str(group_counts["not_comparable"]),
                 "Hafnað vegna skilyrða"],
                ["Óleyst", str(group_counts["unresolved"]),
                 "Nauðsynleg tenging eða gögn liggja ekki fyrir"],
                ["Ófullnægjandi gögn", str(group_counts["incomplete"]),
                 "Mat ekki lokið"],
            ])
            if group_counts["other"]:
                rows.append([
                    "Óskilgreind niðurstaða", str(group_counts["other"]),
                    "Sjá einstaka samanburði",
                ])
            stale_count = int(comparisons.get("stale_count") or 0)
            if stale_count:
                rows.append([
                    "Eldri samanburðir (saga)", str(stale_count),
                    "Varðveittir; ekki taldir með í núverandi tölum",
                ])
        native_cmp = data.get("native_dimension_comparison") or {}
        if native_cmp:
            native_gap = cross_view_engineering_gap(native_cmp)
            native_complete = bool(
                native_cmp.get("status") == "completed"
                and not native_cmp.get("stale_index")
                and not native_cmp.get("stale_version")
                and not native_cmp.get("stale_evidence")
                and int(native_cmp.get("pairs_refused") or 0) == 0
                and native_gap is None
                and int(native_cmp.get("cross_view_pairs_refused") or 0) == 0
                and int(native_cmp.get("cross_view_refusal_events") or 0) == 0
                and int(native_cmp.get("cross_view_quarantined_candidates") or 0) == 0
                and cross_revision_engineering_gap(native_cmp) is None
                and int(
                    native_cmp.get("cross_revision_quarantined_candidates") or 0
                )
                == 0
            )
            coverage_note = "Staða: " + str(native_cmp.get("status") or "óþekkt")
            if native_gap:
                coverage_note = f"Samanburður milli sjónarhorna: {native_gap}"
            cross_revision_gap = cross_revision_engineering_gap(native_cmp)
            if cross_revision_gap and not native_gap:
                coverage_note = f"Samanburður milli útgáfa: {cross_revision_gap}"
            rows.extend([
                ["V1 gerðarstigur — pör metin",
                 str(native_cmp.get("pairs_admitted", 0)),
                 "Samanburði lokið eða vísað"],
                ["V1 gerðarstigur — pör hafnuð",
                 str(native_cmp.get("pairs_refused", 0)),
                 "Skilyrði uppfyllt ekki — ekki samþykki"],
                ["V1 gerðarstigur — viðfangsheild",
                 str(native_cmp.get("subject_pages_covered", 0)),
                 "Blaðsíður með sameiginlegt skilgreint viðfang"],
                ["V1 gerðarstigur — þekja",
                 ("Full" if native_complete else "Hluta"),
                 coverage_note],
            ])
            if int(native_cmp.get("cross_revision_pairs_considered") or 0):
                rows.extend([
                    ["Milli útgáfa — pör metin",
                     str(native_cmp.get("cross_revision_pairs_admitted", 0)),
                     "Skýrt aðgreindar útgáfur sömu grunnteikningar"],
                    ["Milli útgáfa — pör hafnuð",
                     str(native_cmp.get("cross_revision_pairs_refused", 0)),
                     "Óstaðfest grunnteikning, útgáfa eða samhengi"],
                    ["Milli útgáfa — breytingar",
                     str(native_cmp.get("cross_revision_different_comparisons", 0)),
                     "Breyting milli útgáfa — ekki hönnunarvilla"],
                ])
            if (
                int(native_cmp.get("grid_correspondence_systems_confirmed") or 0)
                or int(native_cmp.get("grid_correspondence_pairs_admitted") or 0)
                or int(native_cmp.get("grid_correspondence_pairs_refused") or 0)
            ):
                rows.extend([
                    ["Hnitnetssamsvörun — staðfest kerfi",
                     str(native_cmp.get("grid_correspondence_systems_confirmed", 0)),
                     "Staðfest með óháðum hnitnetssönnunargögnum"],
                    ["Hnitnetssamsvörun — gildisfrjáls kerfi",
                     str(native_cmp.get(
                         "grid_correspondence_value_independent_systems_confirmed", 0
                     )),
                     "Samsvörun byggð án þess að bera saman gildin"],
                    ["Hnitnetssamsvörun — ásapör borin saman",
                     str(native_cmp.get("grid_correspondence_pairs_admitted", 0)),
                     "Tegundarlegt samræmi — ekki líkamleg hnitlína"],
                    ["Hnitnetssamsvörun — gildisfrjáls ásapör",
                     str(native_cmp.get(
                         "grid_correspondence_value_independent_pairs_admitted", 0
                     )),
                     "Pör sem náðust án gildisjöfnuðar"],
                    ["Hnitnetssamsvörun — frábrugðin gildi",
                     str(native_cmp.get(
                         "grid_correspondence_different_comparisons", 0
                     )),
                     "Rannsóknarathugun — ekki staðfest galli"],
                    ["Hnitnetssamsvörun — pör hafnuð",
                     str(native_cmp.get("grid_correspondence_pairs_refused", 0)),
                     "Ósamræmi eða óstudd gildi í sama ásapari"],
                ])
            if (
                int(native_cmp.get("project_property_pairs_admitted") or 0)
                or int(native_cmp.get("project_property_identity_conflicts") or 0)
                or int(native_cmp.get("project_property_readings") or 0)
            ):
                rows.extend([
                    ["Verkefnaskýrðir eiginleikar — verkefni",
                     str(native_cmp.get("project_property_scopes", 0)),
                     "Skýrt prentað verkefnisnúmer og teikningaröð"],
                    ["Verkefnaskýrðir eiginleikar — lesin gildi",
                     str(native_cmp.get("project_property_readings", 0)),
                     "Hæðarmerki og steypuhulu-fyrirmæli úr frumtexta"],
                    ["Verkefnaskýrðir eiginleikar — pör borin saman",
                     str(native_cmp.get("project_property_pairs_admitted", 0)),
                     "Tegundarlegir eiginleikar — ekki líkamleg eining"],
                    ["Verkefnaskýrðir eiginleikar — frábrugðin gildi",
                     str(native_cmp.get(
                         "project_property_different_comparisons", 0
                     )),
                     "Rannsóknarathugun — ekki staðfest galli"],
                    ["Verkefnisnúmer sem víkja frá meirihluta",
                     str(native_cmp.get(
                         "project_property_identity_conflicts", 0
                     )),
                     "Skjalleg athugun — blað ekki blandað í samanburðinn"],
                ])
        if pc:
            rows.extend([
                ["Tengd teikningapör", str(pc.get("candidate_pairs_total", 0)),
                 "Framboð úr sambandsgrafi"],
                ["Pör áætluð", str(pc.get("planned_pairs", 0)),
                 "Hefðu sameiginlegt viðfang"],
                ["Pör metin", str(pc.get("pairs_compared", 0)),
                 "Samanburði lokið"],
                ["Pör hafnað", str(pc.get("pairs_refused", 0)),
                 "Ekki sambærileg með ástæðu"],
                ["Pör óskoðuð", str(pc.get("pairs_unexamined", 0)),
                 "Áætluð en engin niðurstaða"],
                ["Pör ekki hæf", str(pc.get("pairs_not_eligible", 0)),
                 "Ekkert sameiginlegt viðfang"],
            ])
        if rows:
            w.table(["Samanburður", "Fjöldi", "Staða"], rows, [0.52, 0.14, 0.34])
        current_comparison_count = len(
            [
                item
                for item in comparisons.get("items") or []
                if not item.get("machine_stale")
            ]
        )
        distinct_claims = int(comparisons.get("distinct_current_claims") or 0)
        if (
            current_comparison_count
            and 0 < distinct_claims < current_comparison_count
        ):
            w.text(
                f"{current_comparison_count} samanburðarfærslur byggja á "
                f"{distinct_claims} ólíkum gildisviðföngum. Sama gerð, eiginleiki, "
                "stefna og gildi geta endurtekið sig milli blaða og telst þá ekki "
                "sjálfstæð verkfræðileg niðurstaða.",
                size=8.4, color=MUTED, gap=4,
            )
        by_scope = comparisons.get("by_current_scope") or {}
        if (
            current_comparison_count
            and int(by_scope.get("type_level") or 0) == current_comparison_count
        ):
            w.text(
                "Allir sambykktir samanburðir eru á gerðarstigi (type_level): sama "
                "skráða gerð, eiginleiki og stefna. Þeir staðfesta ekki að um sama "
                "líkamlega einingu sé að ræða.",
                size=8.4, color=MUTED, gap=4,
            )
        if comparisons.get("count"):
            detail_items = comparisons.get("items") or []
            current_items = [
                item for item in detail_items if not item.get("machine_stale")
            ]
            stale_items = [
                item for item in detail_items if item.get("machine_stale")
            ]
            has_v2 = any(
                _cmp_text(item.get("comparison_kind")) == "v2_dimension_consistency"
                for item in detail_items
            )
            cap = MAX_COMPARISON_DETAILS_V2 if has_v2 else MAX_COMPARISON_DETAILS_LEGACY
            included_current = current_items[:cap]
            remaining = max(0, cap - len(included_current))
            included_stale = stale_items[:remaining]
            included = included_current + included_stale
            omitted = max(0, len(detail_items) - len(included))
            total_n = len(detail_items)
            current_n = len(current_items)
            included_n = len(included_current)
            stale_n = len(stale_items)
            if stale_n == 1:
                stale_note = (
                    " 1 þeirra er úreltur og er aðeins sýndur í sérstökum "
                    "sögukafla; hann er ekki talinn með í núverandi tölum."
                )
            elif stale_n > 1:
                stale_note = (
                    f" {stale_n} þeirra eru úreltir og eru aðeins sýndir í "
                    "sérstökum sögukafla; þeir eru ekki taldir með í núverandi tölum."
                )
            else:
                stale_note = ""
            intro = (
                "Einn vistaður samanburður er hluti af gagnagrunninum."
                if total_n == 1
                else f"Allir {total_n} vistaðir samanburðir eru hluti af gagnagrunninum."
            )
            current_phrase = (
                f"{current_n} er núverandi"
                if current_n == 1
                else f"{current_n} eru núverandi"
            )
            included_phrase = (
                f"{included_n} þeirra er lýst"
                if included_n == 1
                else f"{included_n} þeirra eru lýstir"
            )
            w.text(
                f"{intro} {current_phrase} og {included_phrase} hér með hráum og "
                "stöðluðum gildum, einingu, grundvelli/viðmiði og staðsetningu "
                "á báðum teikningum."
                + stale_note,
                size=8.4, color=MUTED, gap=6,
            )
            if omitted:
                w.text(
                    f"{omitted} samanburðir eru ekki taldir upp í þessari skýrslu "
                    f"(samtals {len(detail_items)}). Þeir eru varðveittir í gagnagrunninum "
                    "og aðgengilegir í Niðurstöðum.",
                    size=8.4, color=MUTED, gap=6,
                )

            def _render_comparison_states(items: list[dict]) -> None:
                by_state: dict[str, list[dict]] = {}
                for item in items:
                    key = _comparison_group_key(_cmp_text(item.get("comparison_state")))
                    by_state.setdefault(key, []).append(item)
                ordered = (
                    "comparable_equal", "comparable_different", "not_comparable",
                    "unresolved", "incomplete",
                )
                for state in ordered + tuple(
                    key for key in by_state if key not in ordered
                ):
                    state_items = by_state.get(state) or []
                    if not state_items:
                        continue
                    heading = (
                        presentation_is.comparison_state_label(state)
                        if state != "other"
                        else "Óskilgreind niðurstaða"
                    )
                    w.heading(f"{heading} ({len(state_items)})")
                    group_key = {
                        "comparable_equal": "equal",
                        "comparable_different": "different",
                        "not_comparable": "notComparable",
                        "unresolved": "unresolved",
                        "incomplete": "incomplete",
                    }.get(state, "unknown")
                    w.text(
                        presentation_is.comparison_group_note(group_key),
                        size=8.2, color=MUTED, gap=4,
                    )
                    for item in state_items:
                        w.key_values(_cmp_detail_pairs(item))

            _render_comparison_states(included_current)
            if included_stale:
                w.heading(
                    "Úreltir samanburðir — ekki staðfestir í núverandi greiningu "
                    f"({len(included_stale)})"
                )
                w.text(
                    "Þessi gögn eru varðveitt saga. Upprunateikningar hafa breyst, "
                    "horfið eða eru ekki læsilegar eftir greininguna, eða aðrar "
                    "gagnaskilyrður eru ekki lengur uppfylltar. Þau staðfesta ekki "
                    "núverandi skrár og eru ekki talin með í núverandi tölum.",
                    size=8.2, color=MUTED, gap=4,
                )
                for item in included_stale:
                    w.key_values(_cmp_detail_pairs(item))
        else:
            w.text(
                "Enginn sambærilegur samanburður var vistaður þótt sjónræn "
                "sönnunargögn liggi fyrir; það þýðir ekki að teikningarnar séu "
                "samhljóða.",
                size=8.4, color=MUTED, gap=6,
            )

    # Phase 22 package/reference review (read-only projection over the same run)
    _package_review_section(w, data, options, renderer, fonts, detailed=True)

    # AI/provider provenance and contribution, separate from engineering evidence
    _ai_section(w, data)

    # Niðurstöður eftir flokkum
    _issue_group_section(w, data, detailed=True)
    _issue_occurrence_index_section(w, data)

    any_included = False
    for key in GROUP_ORDER:
        if not groups.get(key):
            continue
        items = data["groups"][key]
        any_included = any_included or bool(items)
        w.heading(GROUP_TITLES_IS[key])
        w.text(GROUP_NOTE_IS[key], size=8.6, color=MUTED, gap=6)
        if not items:
            w.text("Engar niðurstöður í þessum flokki.", size=8.6, color=MUTED, gap=6)
            continue
        seen_issue_keys: set[str] = set()
        for item in items:
            issue_key = str(item.get("issue_key") or "")
            occurrence_count = int(item.get("issue_included_count") or 1)
            if occurrence_count > 1 and issue_key:
                if issue_key in seen_issue_keys:
                    # The full narrative is shown once per distinct issue. Every
                    # occurrence remains in the occurrence index and in the app.
                    continue
                seen_issue_keys.add(issue_key)
            _finding_block(w, item, data, options, renderer, fonts)
            if occurrence_count > 1:
                w.text(
                    f"Þetta mál hefur {occurrence_count} tilvik; öll eru skráð í "
                    "tilvikaskrá hér að framan og aðgengileg í yfirferðarviðmótinu.",
                    size=8.0, color=MUTED, gap=4,
                )

    if not any_included:
        w.callout("Engar niðurstöður féllu undir valið umfang skýrslunnar.")

    # Takmarkanir
    w.heading("Takmarkanir og fyrirvarar")
    for line in data.get("limitations", []):
        w.text("- " + line, size=8.6, color=INK, gap=2)
    w.y += 6
    w.callout(DISCLAIMER_IS)

    _finish_report(w, data, options, generated_at, revision, report_kind)
    return w.doc


def _incl(value: bool) -> str:
    return "Já" if value else "Nei"


#: Human-readable scope name for each preset, used only when the *resolved*
#: inclusion set matches that preset exactly.
_SCOPE_PRESET_LABELS = {
    "confirmed": "staðfestar niðurstöður",
    "reviewed": "yfirfarnar niðurstöður",
    "reviewed_incl_stale": "yfirfarnar niðurstöður, þ.m.t. úreltar",
    "all": "allar niðurstöður",
}

#: Per-group wording for the honest fallback, in report order.
_SCOPE_GROUP_LABELS = (
    ("confirmed", "staðfestar niðurstöður"),
    ("investigation", "niðurstöður til frekari rannsóknar"),
    ("unreviewed", "óyfirfarnar niðurstöður"),
    ("rejected", "hafnaðar/leystar niðurstöður"),
    ("stale", "úreltar niðurstöður"),
)


def _scope_label(options: "ReportOptions") -> str:
    """The stated scope, derived from the groups actually included.

    The scope preset is only a starting point: per-group include/exclude toggles
    refine it. The label must therefore describe the *resolved* inclusion set, so
    the report can never claim a narrower scope than the findings it contains
    (e.g. "staðfestar niðurstöður" while unreviewed candidates are included). An
    unrefined preset keeps its established name.
    """
    groups = options.resolved_groups()
    for name, defaults in options._SCOPE_DEFAULTS.items():
        if all(bool(groups[key]) == bool(defaults[key]) for key in defaults):
            return _SCOPE_PRESET_LABELS.get(name, name)
    parts = [label for key, label in _SCOPE_GROUP_LABELS if groups.get(key)]
    return ", ".join(parts) if parts else "engar niðurstöður"


def _basename(rel_path: str) -> str:
    return str(rel_path).replace("\\", "/").split("/")[-1]


def _format_date(raw: str) -> str:
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return dt.strftime("%d.%m.%Y %H:%M")
    except Exception:
        return str(raw)


def _cover_branding(w: _Writer, options: ReportOptions) -> None:
    """Draw caller-supplied branding; never fabricate a seal, signature or mark."""
    fitz = w.fitz
    company = (options.company_name or "").strip()
    logo = getattr(options, "logo_path", None)
    if logo and os.path.isfile(logo):
        try:
            pix = fitz.Pixmap(logo)
            max_w, max_h = 150.0, 56.0
            scale = min(max_w / pix.width, max_h / pix.height, 1.0)
            iw = pix.width * scale
            ih = pix.height * scale
            rect = fitz.Rect(PAGE_W - MARGIN_R - iw, 22.0, PAGE_W - MARGIN_R, 22.0 + ih)
            w.page.insert_image(rect, filename=logo)
        except Exception:  # pragma: no cover - defensive
            pass
    if company:
        w.fonts.insert(w.page, (MARGIN_L, 146), company,
                       fontname=w.fonts.reg_name, fontsize=10, color=(0.9, 0.93, 0.98))


def _cover(w: _Writer, data: dict, options: ReportOptions, generated_at: str,
           revision: str, *, title: str | None = None,
           subtitle: str | None = None) -> None:
    fitz = w.fitz
    report_kind = normalize_report_kind(options.report_kind)
    title = title or options.report_title or REPORT_KIND_TITLES_IS[report_kind]
    subtitle = subtitle or REPORT_KIND_SUBTITLES_IS[report_kind]
    w.new_page()
    page = w.page
    if w.template == TEMPLATE_VERKIS:
        # The branded header (drawn later by finish()) supplies the document title
        # and identity; the cover body starts below the header rule.
        w.y = 104.0
    else:
        page.draw_rect(fitz.Rect(0, 0, PAGE_W, 150), color=None, fill=ACCENT)
        w.fonts.insert(page, (MARGIN_L, 68), w._fit(title.upper(), 18, True, CONTENT_W),
                       fontname=w.fonts.bold_name, fontsize=18, color=(1, 1, 1))
        w.fonts.insert(page, (MARGIN_L, 94), w._fit(subtitle, 11, False, CONTENT_W),
                       fontname=w.fonts.reg_name, fontsize=11, color=(0.85, 0.9, 0.97))
        # The honest fallback scope can name every included group and is therefore
        # long. It must never run past the right margin (regression: ac4cbb0), so it
        # is wrapped inside the accent band (at most two lines, bounded by the
        # content width). The authoritative, fully wrapped scope remains in the body
        # ("Skýrslugerð og afmörkun"); the cover is only a bounded summary.
        scope_lines = w.wrap(f"Umfang: {_scope_label(options)}", CONTENT_W, 10.5)
        if len(scope_lines) > 2:
            scope_lines = scope_lines[:1] + [
                w._fit(" ".join(scope_lines[1:]), 10.5, False, CONTENT_W)
            ]
        for i, line in enumerate(scope_lines):
            w.fonts.insert(page, (MARGIN_L, 126 + 12 * i), line,
                           fontname=w.fonts.reg_name, fontsize=10.5,
                           color=(0.85, 0.9, 0.97))
        w.y = 185
        # Optional approved company branding. Never fabricated: only a logo/name the
        # caller actually supplied is drawn; otherwise the report is clean/unbranded.
        _cover_branding(w, options)

    project = data["project"]
    w.text(project.get("name") or "Ónefnt verkefni", size=18, bold=True, gap=2)
    meta = []
    if project.get("number"):
        meta.append(f"Verknúmer: {project['number']}")
    if project.get("discipline"):
        meta.append(f"Fagsvið: {project['discipline']}")
    if project.get("stage"):
        meta.append(f"Stig: {project['stage']}")
    if meta:
        w.text(" · ".join(meta), size=11, color=MUTED, gap=10)
    w.y += 4

    ds = data["drawing_set"]
    w.table(
        ["Skýrslueiginleiki", "Gildi"],
        [
            ["Skýrsluútgáfa", revision],
            ["Skýrsludagur", generated_at],
            ["Greiningarauðkenni (keyrsla)", data.get("run_id") or "—"],
            ["Tilkynnt af", options.generated_by or "—"],
            ["Fjöldi teikniskráa", str(ds["file_count"])],
            ["Fjöldi blaðsíðna", str(ds["page_count"])],
            ["Niðurstöður í skýrslu", str(len(data["included"]))],
        ],
        [0.42, 0.58],
    )
    w.callout(DISCLAIMER_IS)


# ---------------------------------------------------------------------------
# Phase 23 - management overview and package-reference reporting
# ---------------------------------------------------------------------------


_FINDING_CATEGORY_LABELS_IS = {
    "unexpected_duplicate_identifier": "Vænt tvötekning auðkennis",
    "drawing_set_consistency": "Samræmi teikningasafns",
    "broken_or_conflicting_relationship": "Rofin eða ósamræmd tengsl",
    "conflicting_drawing_identity": "Ósamræmi í auðkenni teikningar",
    "inconsistent_section_detail_identity": "Ósamræmi í snið- eða deili-auðkenni",
    "numbering_reference_consistency": "Samræmi númera og vísana",
    "dimension_chain_integrity": "Samfelld víddarkeðja stenst ekki samlagningu",
    "conflicting_explicit_property": "Mismunandi gildi fyrir sama skýrta eiginleika",
    "conflicting_project_identity": "Prentað verkefnisnúmer víkur frá safninu",
    "conflicting_marker_target": "Sama merki vísar á fleiri en eina markteikningu",
    "missing_or_unresolved_target": "Tilvísun á óskráða eða óleysta markteikningu",
    "ocr_documentary_coordination": "OCR-tilvísun úr skönnuðu blaði",
    "possible_discrepancy": "Mögulegt misræmi milli teikninga",
    "ambiguous_reference": "Tvíræð tilvísun",
    "revision_dimension_change": "Breyting á málsetningu milli teikningaútgáfa",
    "foundation_type_consistency": "Undirstaða á grunnmynd passar ekki við gerðarteikningu",
    "opening_property_consistency": "Hurða-/gluggategund ber ekki sama eiginleika í tveimur sýnum",
    "level_elevation_consistency": "GK-hæðarsamræmi milli teikninga",
    "dimension_chain_member_contradiction": "Hlutmál í víddarkeðju stemmir ekki við teiknaða lengd",
}


def _package_category_count(review: dict, category: str) -> int:
    for item in review.get("categories") or []:
        if item.get("category") == category:
            return int(item.get("distinct_target_count") or 0)
    return 0


def _finding_counts(data: dict) -> dict:
    """Counts for exactly the findings selected into this report.

    The management narrative must reconcile with the cover and the selected
    scope. Counting every group while the cover counts only ``included`` would
    present excluded/unreviewed findings as if they were in the report.
    """
    selected = list(data.get("included") or [])
    counts = {"unreviewed": 0, "investigation": 0, "confirmed": 0,
              "rejected": 0, "stale": 0}
    for item in selected:
        bucket = str(item.get("group") or item.get("review_status") or "").lower()
        if bucket in counts:
            counts[bucket] += 1
    counts["total"] = len(selected)
    counts["included"] = len(selected)
    counts["open"] = counts["unreviewed"] + counts["investigation"]
    return counts


def _comparison_subject(item: dict) -> str:
    if item.get("scope") == "duplicate_submission_type_level":
        direction = item.get("direction")
        suffix = (
            f" ({presentation_is.direction_label(str(direction))})"
            if direction and str(direction) not in ("not_applicable", "none")
            else ""
        )
        return f"Tvítekin innsending — sama teikning{suffix}"
    element = (
        item.get("element_identifier")
        or (item.get("source_evidence") or {}).get("element_identifier")
    )
    if not element:
        prop = item.get("property_name") or (item.get("source_evidence") or {}).get("property_name")
        element = presentation_is.property_label(prop) if prop else None
    if not element:
        element = presentation_is.comparison_type_label(item.get("comparison_type"))
    if not element or element == "–":
        element = "óþekkt viðfang"
    direction = item.get("direction")
    if direction and str(direction) not in ("not_applicable", "none"):
        return f"{element} ({presentation_is.direction_label(str(direction))})"
    return str(element)


def _comparison_subject_rows(comparisons: dict) -> list[dict]:
    """Group current pairwise comparisons by the engineering subject they concern.

    A management reader needs distinct subjects, not an inflated pairwise total.
    Stale comparisons are preserved history, not current evidence, so they are
    excluded here; the detailed report lists them separately. Pairs remain
    visible in the detailed report and in the application.
    """
    subjects: dict[str, dict] = {}
    for item in comparisons.get("items") or []:
        if item.get("machine_stale"):
            continue
        key = _comparison_subject(item)
        entry = subjects.setdefault(
            key,
            {
                "subject": key,
                "comparisons": 0,
                "equal": 0,
                "different": 0,
                "not_comparable": 0,
                "unresolved": 0,
                "incomplete": 0,
                "other": 0,
                "pairs": set(),
                "source": set(),
                "target": set(),
            },
        )
        entry["comparisons"] += 1
        state = _comparison_group_key(_cmp_text(item.get("comparison_state")))
        field = {
            "comparable_equal": "equal",
            "comparable_different": "different",
            "not_comparable": "not_comparable",
            "unresolved": "unresolved",
            "incomplete": "incomplete",
        }.get(state, "other")
        entry[field] += 1
        source = _cmp_side_label(item, "source")
        target = _cmp_side_label(item, "target")
        entry["pairs"].add((source, target))
        entry["source"].add(source)
        entry["target"].add(target)
    rows = []
    for entry in subjects.values():
        rows.append(
            {
                "subject": entry["subject"],
                "comparisons": entry["comparisons"],
                "pairs": len(entry["pairs"]),
                "source_drawings": len(entry["source"]),
                "target_drawings": len(entry["target"]),
                "equal": entry["equal"],
                "different": entry["different"],
                "not_comparable": entry["not_comparable"],
                "unresolved": entry["unresolved"],
                "incomplete": entry["incomplete"],
                "other": entry["other"],
            }
        )
    rows.sort(key=lambda row: (-row["different"], -row["comparisons"], row["subject"]))
    return rows


def _finding_category_rows(data: dict) -> list[dict]:
    rows: dict[str, dict] = {}
    for item in data.get("included") or []:
        bucket = str(item.get("group") or item.get("review_status") or "").lower()
        if bucket not in ("unreviewed", "investigation", "confirmed"):
            continue
        category = item.get("category") or item.get("rule_id") or "óþekktur flokkur"
        entry = rows.setdefault(
            category,
            {"category": category, "label": None, "count": 0, "unreviewed": 0,
             "investigation": 0, "confirmed": 0, "example": None},
        )
        entry["count"] += 1
        entry[bucket] += 1
        if entry["label"] is None:
            entry["label"] = item.get("title_is") or _FINDING_CATEGORY_LABELS_IS.get(category)
        if entry["example"] is None:
            entry["example"] = item.get("summary_is") or item.get("title_is")
    for entry in rows.values():
        entry["label"] = (
            entry["label"]
            or _FINDING_CATEGORY_LABELS_IS.get(entry["category"])
            or "Annar flokkur"
        )
    return sorted(rows.values(), key=lambda row: (-row["count"], row["category"]))


def _count_is(value: Any) -> str:
    try:
        return f"{int(value):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "0"


_ISSUE_CATEGORY_SHORT_IS = {
    "unexpected_duplicate_identifier": "Tvítekið auðkenni",
    "foundation_type_consistency": "Undirstöðugerð",
    "opening_property_consistency": "Opnunareiginleiki",
    "level_elevation_consistency": "GK-hæðarsamræmi",
    "dimension_chain_integrity": "Víddarkeðja",
    "drawing_set_consistency": "Teikningasafn",
    "missing_or_unresolved_target": "Óleyst tilvísun",
    "broken_or_conflicting_relationship": "Tengsl",
    "conflicting_drawing_identity": "Auðkenni",
    "inconsistent_section_detail_identity": "Snið/deili",
    "numbering_reference_consistency": "Númer/vísanir",
    "conflicting_explicit_property": "Eiginleiki",
    "conflicting_project_identity": "Verkefni",
}

_ISSUE_CLASS_IS = {
    "engineering": "Verkfræðilegt",
    "documentary": "Skjallegt",
    "model_observation": "Líkansathugun",
    "document_completeness": "Skjalleg lok",
}


def _issue_group_rows(data: dict, included_keys: set[str] | None = None) -> list[dict]:
    """Read-only rows for the distinct-issue table. Never used as findings."""

    rows: list[dict] = []
    for group in data.get("finding_issue_groups") or []:
        member_keys = set(group.get("member_keys") or ())
        if included_keys is not None:
            member_keys = member_keys & included_keys
            if not member_keys:
                continue
        occurrences = (
            len(member_keys)
            if included_keys is not None
            else int(group.get("occurrence_count") or 0)
        )
        rows.append(
            {
                "issue_key": group.get("issue_key"),
                "label": group.get("subject_is") or group.get("title_is") or "Yfirferðaratriði",
                "title": group.get("title_is"),
                "category": group.get("category"),
                "category_label": _ISSUE_CATEGORY_SHORT_IS.get(
                    group.get("category") or ""
                )
                or _FINDING_CATEGORY_LABELS_IS.get(
                    group.get("category") or "", group.get("category") or "Annar flokkur"
                ),
                "issue_class": group.get("issue_class"),
                "issue_class_label": _ISSUE_CLASS_IS.get(
                    group.get("issue_class") or "", "Óflokkað"
                ),
                "occurrences": occurrences,
                "total_occurrences": int(group.get("occurrence_count") or 0),
                "affected_drawings": int(group.get("affected_drawing_count") or 0),
                "affected_source_documents": int(
                    len(group.get("affected_source_documents") or ())
                ),
                "review_state": group.get("review_state"),
                "review_label": REVIEW_STATUS_IS.get(
                    group.get("review_state") or "", "Blandað"
                ),
                "current": int(group.get("current_count") or 0),
                "stale": int(group.get("stale_count") or 0),
                "package_context": group.get("package_context"),
            }
        )
    return rows


def _issue_occurrence_index_section(w: "_Writer", data: dict) -> None:
    """A compact, complete index of every repeated-group occurrence.

    The detailed narrative is shown once per distinct issue; this index keeps
    every occurrence's finding id, source document, target, review state and
    staleness visible. Full evidence remains available in the review workspace.
    """

    items = [
        item
        for item in data.get("included") or []
        if int(item.get("issue_occurrence_count") or 1) > 1
    ]
    if not items:
        return
    groups = data.get("issue_group_by_key") or {}
    w.heading(f"Tilvikaskrá fyrir endurtekin mál ({_count_is(len(items))})", size=11)
    w.text(
        "Hvert tilvik er skráð með auðkenni, uppruna, marki, stöðu og "
        "úreltum formerkjum. Ítarleg frásögn hvers máls er sýnd einu sinni hér "
        "að framan; full sönnunargögn eru aðgengileg í yfirferðarviðmótinu. "
        "Talan er fjöldi tilvika, ekki fjöldi sjálfstæðra mála.",
        size=8.2, color=MUTED, gap=5,
    )
    rows = []
    for item in sorted(
        items,
        key=lambda value: (
            str(value.get("issue_key") or ""),
            int(value.get("finding_id") or 0),
        ),
    ):
        group = groups.get(item.get("issue_key")) or {}
        label = group.get("subject_is") or group.get("title_is") or item.get("title_is") or "Mál"
        target = (
            item.get("evidence", {}).get("target", {}).get("drawing_identifier")
            or item.get("evidence", {}).get("target", {}).get("display_identifier")
            or "–"
        )
        rows.append([
            f"#{item.get('finding_id')}",
            str(label)[:54],
            str(item.get("source_identifier") or "–")[:36],
            str(target)[:28],
            REVIEW_STATUS_IS.get(item.get("review_status") or "", "Óyfirfarið"),
            "Já" if item.get("machine_stale") else "–",
        ])
    w.table(
        ["#", "Mál", "Uppruni", "Mark", "Staða", "Úrelt"],
        rows,
        [0.07, 0.36, 0.25, 0.16, 0.10, 0.06],
        size=7.0,
    )


def _issue_group_section(
    w: "_Writer", data: dict, *, detailed: bool
) -> None:
    rows = _issue_group_rows(data)
    if not rows:
        return
    included_keys = {
        f"{item.get('kind')}:{item.get('finding_id')}"
        for item in data.get("included") or []
        if item.get("finding_id") is not None
    }
    scoped_rows = _issue_group_rows(data, included_keys=included_keys)
    if not scoped_rows:
        return
    grouping = data.get("issue_grouping") or {}
    distinct = len(scoped_rows)
    occurrences = sum(row["occurrences"] for row in scoped_rows)
    w.heading("Mál og tilvik", size=11)
    w.text(
        f"Greiningin greinir {_count_is(distinct)} aðgreind yfirferðarmál sem byggja á "
        f"{_count_is(occurrences)} skráðum tilvikum í þessu vali. Mál er endurtekið atriði "
        "sem getur átt sér mörg tilvik í mörgum skrám; tilvikin eru ekki "
        "sjálfstæð hönnunarvilla hvert um sig. Ítarleg skýrsla heldur öllum "
        "tilvikum og sönnunargögnum.",
        size=8.4, color=MUTED, gap=5,
    )
    shown = scoped_rows if detailed else scoped_rows[:25]
    w.table(
        ["Mál", "Flokkur", "Tegund", "Tilvik", "Teikn.", "Staða"],
        [
            [
                str(row["label"])[:78],
                str(row["category_label"])[:42],
                row["issue_class_label"],
                _count_is(row["occurrences"]),
                _count_is(row["affected_drawings"]),
                row["review_label"],
            ]
            for row in shown
        ],
        [0.36, 0.25, 0.12, 0.08, 0.09, 0.10],
        size=7.6,
    )
    if len(scoped_rows) > len(shown):
        w.text(
            f"{len(scoped_rows) - len(shown)} mál til viðbótar eru í ítarlegu "
            "skýrslunni; hér er aðeins samantekt.",
            size=8.2, color=MUTED,
        )
    roles = (data.get("inventory") or {}).get("document_role_summary") or {}
    compiled = int(roles.get("compiled_or_repeated_candidate") or 0)
    if compiled:
        w.text(
            f"{compiled} upprunaskrá(r) eru líklega samantekt eða endurtekin "
            "framsetning teikninga sem einnig eru til sem einstakar skrár. Þær "
            "eru ekki útilokaðar sjálfkrafa; öll tilvik þeirra eru varðveitt hér "
            "og í niðurstöðum.",
            size=8.2, color=MUTED,
        )
    if grouping.get("stale_occurrences"):
        w.text(
            f"{int(grouping.get('stale_occurrences') or 0)} tilvik eru úrelt og "
            "teljast ekki með í núverandi staðfestingu; þau eru varðveitt sem saga.",
            size=8.2, color=MUTED,
        )


def _package_category_rows(review: dict) -> list[dict]:
    return [
        dict(item) for item in (review.get("categories") or [])
        if int(item.get("group_count") or 0) > 0
    ]


def _package_occurrence_side(occurrence: dict) -> dict | None:
    source = occurrence.get("source") or {}
    rect = source.get("evidence_bbox")
    if not rect or len(rect) != 4 or source.get("page_index") is None:
        return None
    if not source.get("rel_path"):
        return None
    return {
        "location": {
            "status": "exact",
            "rect": {"x0": rect[0], "y0": rect[1], "x1": rect[2], "y1": rect[3]},
        },
        "pdf": {"rel_path": source["rel_path"], "available": True},
        "page_index": source.get("page_index"),
        "page_uid": source.get("page_uid"),
        "drawing_identifier": source.get("drawing_identifier"),
    }


def _package_review_summary(w: _Writer, review: dict) -> None:
    counts = review.get("counts") or {}
    w.table(
        ["Þáttur í teikningasafni", "Fjöldi", "Athugasemd"],
        [
            ["Skráðar teikningar í safni", str(counts.get("supplied_drawings", 0)), "Grunnur yfirferðar"],
            ["Metin tilvísanaskrá", str(counts.get("evaluated_reference_records", 0)), "Prentuð auðkenni og sýnir"],
            ["Þarf að skoða - hópar", str(counts.get("review_groups", 0)), "Einn hópur á hvert auðkenni/vandamál"],
            ["Þarf að skoða - tilvik", str(counts.get("references_needing_review", 0)), "Staðsetningar í upprunateikningum"],
            ["Markteikning ekki í pakka", str(counts.get("distinct_targets_not_supplied", 0)), "Auðkenni, ekki staðfest skilyrt skjal"],
            ["Tilvísanir í óskráð auðkenni", str(counts.get("not_supplied_location_count", 0)), "Staðsetningar í upprunateikningum"],
            ["Þar af auðkennisafbrigði", str(_package_category_count(review, "referenced_identifier_variant_supplied")), "Mögulegt sama skjal - krefst staðfestingar"],
            ["Ófullnægjandi auðkenni", str(counts.get("ambiguous_reference_records", 0)), "Ekki er valið mark án sönnunar"],
            ["Marksýn fannst ekki", str(counts.get("target_view_not_located_records", 0)), "Markteikning er til; sýn óstaðfest"],
            ["Upprunasýn óstaðfest", str(counts.get("source_view_unresolved_records", 0)), "Ekki hægt að staðsetja upprunasýn"],
            ["Samtals geymd tilvik", str(counts.get("accounted_reference_records", 0)), "Reikningsskil án taps"],
        ],
        [0.46, 0.12, 0.42],
    )


def _drawing_set_group_pairs(group: dict) -> list[tuple[str, str]]:
    """User-facing reference-group fields, resolved through the shared contract.

    The persisted raw enum values are never rendered here. They remain available
    to the explicitly labelled technical record in the detailed report.
    """
    return [
        ("Tegund", str(group.get("category_title_is") or "Óþekktur flokkur")),
        ("Auðkenni tilvísunar", str(group.get("issue_key") or "—")),
        ("Markteikning", ", ".join(group.get("target_drawing_identifiers") or []) or "—"),
        (
            "Staða marks",
            presentation_is.drawing_set_availability_label(group.get("target_availability")),
        ),
        (
            "Tilvik / teikningar",
            f"{group.get('occurrence_count', 0)} / {group.get('source_drawing_count', 0)}",
        ),
        (
            "Sönnunargögn",
            presentation_is.drawing_set_evidence_label(group.get("evidence_state")),
        ),
        (
            "Rýnistaða",
            presentation_is.drawing_set_review_status_label(group.get("review_status")),
        ),
        ("Hvað var athugað", str(group.get("checked_is") or "—")),
        ("Af hverju", str(group.get("why_is") or "—")),
        ("Hvað þarf til", str(group.get("resolve_with_is") or "—")),
    ]


def _package_review_section(w: _Writer, data: dict, options: ReportOptions,
                            renderer: _EvidenceRenderer | None, fonts: Fonts, *,
                            detailed: bool) -> None:
    review = data.get("drawing_set_review") or {}
    w.heading("Teikningasafn og tilvísanir")
    if not review.get("available"):
        w.text(review.get("reason") or "Teikningasafnsyfirferð liggur ekki fyrir.",
               size=8.8, color=MUTED)
        return
    w.text(
        "Þessi hluti sýnir prentaðar tilvísanir í teikningunum og hvort markteikning "
        "finnist í því safni sem var lagt fram. Hann fullyrðir hvorki að tilvísun sé "
        "skilyrt afhending né að hönnun sé röng. Greiningin les auðkenni og staðsetningar "
        "úr PDF-myndinni; hún býr ekki til verkfræðilegan samanburð.",
        size=8.6, color=MUTED, gap=5,
    )
    _package_review_summary(w, review)
    counts = review.get("counts") or {}
    w.key_values([
        ("Prentuð tilvísunarskrá", str(counts.get("printed_reference_records", 0))),
        ("Þar af kallmerki", str(counts.get("callout_reference_records", 0))),
        ("Aðrir prentaðir textar", str(counts.get("other_printed_reference_records", 0))),
        ("Tilvísanir leystar í safni", str(counts.get("references_resolved_total", 0))),
        ("Aðgangsheimild sýna", str(counts.get("view_links_admitted", 0))),
        ("Aðrar faggreinar", "Óstaðfestar í þessum pakka"),
    ])
    category_rows = _package_category_rows(review)
    if category_rows:
        w.heading("Hópar eftir tegund", size=11)
        w.table(
            ["Tegund", "Hópar", "Tilvik", "Upprunateikningar", "Markauðkenni"],
            [
                [
                    row.get("title_is") or "Óþekktur flokkur",
                    str(row.get("group_count", 0)),
                    str(row.get("occurrence_count", 0)),
                    str(row.get("source_drawing_count", 0)),
                    str(row.get("distinct_target_count", 0)),
                ]
                for row in category_rows
            ],
            [0.44, 0.10, 0.10, 0.18, 0.18],
        )
        for row in category_rows:
            w.text(f"{row.get('title_is')}: {row.get('description_is')}",
                   size=8.2, color=MUTED, gap=3)

    groups = review.get("groups") or []
    if not groups:
        w.text("Engir tilvísunarhópar þurfa skoðun í þessu safni.", size=8.8, color=MUTED)
        return

    if detailed:
        w.heading("Allir tilvísunarhópar", size=11)
        w.text(
            "Hver hópur er auðkenndur með stöðugu, útgáfubundnu lykli. Staðsetningar "
            "eru sýndar með upprunateikningu, skrá og blaðsíðu; markteikning er aðeins "
            "opnuð þegar hún er til í safninu.",
            size=8.2, color=MUTED, gap=4,
        )
        for group in groups:
            w.ensure(70)
            w.text(str(group.get("title_is") or "Óþekktur hópur"),
                   size=10.4, bold=True, gap=2)
            w.key_values(_drawing_set_group_pairs(group))
            # Raw enum values remain available for traceability, but every line
            # is explicitly labelled as technical provenance. The user-facing
            # fields above never receive these tokens.
            technical = presentation_is.technical_label()
            w.key_values([
                (technical, f"tæknilegt: category={group.get('category') or '—'}"),
                (technical, f"tæknilegt: target_availability={group.get('target_availability') or '—'}"),
                (technical, f"tæknilegt: evidence_state={group.get('evidence_state') or '—'}"),
                (technical, f"tæknilegt: review_status={group.get('review_status') or '—'}"),
            ])
            occurrences = group.get("occurrences") or []
            if occurrences:
                row_values = []
                for occ in occurrences:
                    source = occ.get("source") or {}
                    target = occ.get("target") or {}
                    row_values.append([
                        str(occ.get("reference_id") or "—"),
                        str(occ.get("printed_reference") or occ.get("normalized_printed_reference") or "—"),
                        str(source.get("drawing_identifier") or "—"),
                        _basename(source.get("rel_path") or "") or "—",
                        _page_label(source.get("page_index")),
                        str(source.get("heading") or "—"),
                        str(target.get("drawing_identifier") or "—") if target else "—",
                    ])
                w.table(
                    ["Tilv.", "Prentað", "Upprunateikning", "Skrá", "Síða", "Sýn", "Markteikning"],
                    row_values, [0.07, 0.22, 0.19, 0.14, 0.06, 0.17, 0.15], size=7.0,
                )
    else:
        w.heading("Dæmi um tilvísanir sem þarfnast skoðunar", size=11)
        w.table(
            ["Tegund", "Markteikning", "Tilvik", "Upprunateikningar"],
            [
                [
                    str(group.get("title_is") or "Óþekktur hópur"),
                    ", ".join(group.get("target_drawing_identifiers") or []) or "—",
                    str(group.get("occurrence_count", 0)),
                    str(group.get("source_drawing_count", 0)),
                ]
                for group in groups[:12]
            ],
            [0.50, 0.26, 0.10, 0.14],
        )
        if len(groups) > 12:
            w.text(f"{len(groups) - 12} hópar til viðbótar eru í ítarlegu skýrslunni.",
                   size=8.2, color=MUTED)

    # Original source evidence for a bounded sample. The image is rendered from
    # the recorded PDF/bbox only; a missing/unavailable PDF never produces an
    # invented target image.
    if options.include_evidence and renderer is not None:
        limit = 12 if detailed else 4
        emitted = 0
        for group in groups:
            if emitted >= limit:
                break
            for occ in group.get("occurrences") or []:
                side = _package_occurrence_side(occ)
                if side is None:
                    continue
                info = renderer.render_side(side)
                if info is None:
                    continue
                rendered = info["rendered"]
                source = occ.get("source") or {}
                caption = (
                    f"Uppruni: {source.get('drawing_identifier') or '—'} · "
                    f"blaðsíða {_page_label(source.get('page_index'))} · "
                    f"{group.get('title_is') or 'Óþekktur hópur'}"
                )
                rect = w.image(rendered.image_bytes, rendered.img_width, rendered.img_height,
                               caption, max_h=260.0)
                _draw_anchor(w, rendered, rect, info)
                emitted += 1
                break
        if emitted == 0:
            w.text("Engin myndræn úrklippa var tiltæk fyrir þennan hluta.",
                   size=8.2, color=MUTED)


def _ai_section(w: _Writer, data: dict) -> None:
    """Provider provenance from persisted accounting, never from configuration.

    The section distinguishes configured / attempted / used / unknown. A
    configured provider name is not proof of use, a local refusal is not an
    external transmission, and a scripted fixture is not a live model.
    """
    ai = data.get("ai") or {}
    analysis = data.get("analysis") or {}
    v2 = (data.get("analysis_mode") or {}).get("v2") or {}
    state = str(ai.get("provider_state") or "unknown")
    model = str(analysis.get("model") or "").strip()
    responses = ai.get("external_provider_responses")
    local_refusals = ai.get("local_refused_provider_responses")
    scripted = ai.get("scripted_provider_responses")
    w.heading("Uppruni niðurstaðna")

    if state == "external_confirmed":
        rows = [
            ["Greiningarhamur", "Staðbundin greining + staðfest utanaðkomandi AI"],
            ["Líkan", model or "—"],
        ]
        if responses is not None:
            rows.append(
                ["Staðfest utanaðkomandi svör", str(int(responses))]
            )
            http_counts = ai.get("http_status_counts") or {}
            if http_counts:
                rows.append(
                    [
                        "HTTP-staða",
                        ", ".join(
                            f"{status}: {count}"
                            for status, count in sorted(http_counts.items())
                        ),
                    ]
                )
            rows.append(
                [
                    "Þar af tæknilega lesin (parse)",
                    str(int(ai.get("external_parsed_ok_responses") or 0)),
                ]
            )
        else:
            rows.append(["Lifandi beiðnir", str(int(ai.get("live_requests") or 0))])
        if local_refusals is not None:
            rows.append(["Staðbundin höfnun", str(int(local_refusals))])
        if scripted is not None:
            rows.append(["Prófunarsvör", str(int(scripted))])
        rows.extend(
            [
                [
                    "Líkansniðurstöður (utanaðkomandi)",
                    str(ai.get("visual_findings", 0)),
                ],
                [
                    "Staðbundnar OCR-studdaðar niðurstöður",
                    str(ai.get("ocr_assisted_findings", 0)),
                ],
                ["Líkanathuganir", str(ai.get("model_observations", 0))],
            ]
        )
        usage = ai.get("provider_usage") or {}
        if v2:
            rows.extend(
                [
                    ["Inntakstókar", str(usage.get("input_tokens", "—"))],
                    ["Úttakstókar", str(usage.get("output_tokens", "—"))],
                    [
                        "Mældur kostnaður (USD)",
                        "—"
                        if ai.get("measured_cost_usd") is None
                        else str(ai.get("measured_cost_usd")),
                    ],
                    [
                        "Hámarksáætlun (USD)",
                        "—"
                        if ai.get("estimated_cost_usd") is None
                        else str(ai.get("estimated_cost_usd")),
                    ],
                ]
            )
        if v2 and ai.get("provider_authorization"):
            rows.append(
                ["Heimild", "Vistuð, efnisbundin heimild fyrir þessu verkefni"]
            )
        rows.append(
            [
                "Ályktun",
                "Staðfest samskipti við utanaðkomandi þjónustu. Það staðfestir "
                "ekki að hvert svar hafi skilað nothæfri verkfræðiniðurstöðu og "
                "segir ekki eitt um hvaða efni var sent.",
            ]
        )
        w.table(["Þáttur", "Gildi"], rows, [0.40, 0.60])
        if ai.get("provider_fixture"):
            w.callout(
                "Þessi keyrsla notaði prófunarsvör (offline fixture); engin "
                "raunveruleg sending átti sér stað."
            )
        return

    if state == "attempted_refused_locally":
        refusals = int(local_refusals or 0)
        w.table(
            ["Þáttur", "Staða"],
            [
                [
                    "Greiningarhamur",
                    "Staðbundin greining; utanaðkomandi tilraun hafnað staðbundið",
                ],
                [
                    "DeepSeekþjónusta",
                    f"Uppsett; {refusals} tilraun(ir) hafnað staðbundið",
                ],
                ["Staðfest utanaðkomandi svör", "0"],
                [
                    "Líkansniðurstöður (utanaðkomandi)",
                    str(ai.get("visual_findings", 0)),
                ],
                [
                    "Staðbundnar OCR-studdaðar niðurstöður",
                    str(ai.get("ocr_assisted_findings", 0)),
                ],
                ["Líkanathuganir", str(ai.get("model_observations", 0))],
                [
                    "Ályktun",
                    "Ekkert utanaðkomandi svar barst; tilraunin var hafnað áður en "
                    "sending átti sér stað. Niðurstöður í skýrslunni eru staðbundnar "
                    "eða óstuddar tillögur.",
                ],
            ],
            [0.40, 0.60],
        )
        if ai.get("provider_fixture"):
            w.callout(
                "Þessi keyrsla notaði prófunarsvör (offline fixture); engin "
                "raunveruleg sending átti sér stað."
            )
        return

    if state == "scripted_local":
        w.table(
            ["Þáttur", "Staða"],
            [
                ["Greiningarhamur", "Staðbundin prófun (scripted fixture)"],
                ["DeepSeekþjónusta", "Ekki notuð"],
                [
                    "Prófunarsvör",
                    str(int(scripted)) if scripted is not None else "—",
                ],
                ["Staðfest utanaðkomandi svör", "0"],
                [
                    "Líkansniðurstöður (utanaðkomandi)",
                    str(ai.get("visual_findings", 0)),
                ],
                [
                    "Staðbundnar OCR-studdaðar niðurstöður",
                    str(ai.get("ocr_assisted_findings", 0)),
                ],
                ["Líkanathuganir", str(ai.get("model_observations", 0))],
                [
                    "Ályktun",
                    "Engin raunveruleg sending átti sér stað; prófunarsvör eru ekki "
                    "líkan í beinni notkun og ekki staðfesting á utanaðkomandi notkun.",
                ],
            ],
            [0.40, 0.60],
        )
        w.callout(
            "Þessi keyrsla notaði prófunarsvör (offline fixture); engin "
            "raunveruleg sending átti sér stað."
        )
        return

    if state == "configured_not_invoked":
        w.table(
            ["Þáttur", "Staða"],
            [
                ["Greiningarhamur", "Staðbundin greining"],
                ["DeepSeekþjónusta", "Uppsett en engin köllun eða svar skráð"],
                [
                    "Staðfest utanaðkomandi svör",
                    "0" if responses is not None else "—",
                ],
                [
                    "Líkansniðurstöður (utanaðkomandi)",
                    str(ai.get("visual_findings", 0)),
                ],
                [
                    "Staðbundnar OCR-studdaðar niðurstöður",
                    str(ai.get("ocr_assisted_findings", 0)),
                ],
                ["Líkanathuganir", str(ai.get("model_observations", 0))],
                [
                    "Ályktun",
                    "Ekki er hægt að staðfesta hvort þjónustan var notuð; engin "
                    "beiðni og ekkert svar eru skráð. Skýrslan fullyrðir ekki að "
                    "greiningin hafi verið alfarið staðbundin.",
                ],
            ],
            [0.40, 0.60],
        )
        return

    if state == "no_visual_pass":
        w.table(
            ["Þáttur", "Staða"],
            [
                ["Greiningarhamur", "Staðbundin greining"],
                ["DeepSeekþjónusta", "Engin sjónræn greining skráð"],
                ["Staðfest utanaðkomandi svör", "0"],
                [
                    "Líkansniðurstöður (utanaðkomandi)",
                    str(ai.get("visual_findings", 0)),
                ],
                [
                    "Staðbundnar OCR-studdaðar niðurstöður",
                    str(ai.get("ocr_assisted_findings", 0)),
                ],
                ["Líkanathuganir", str(ai.get("model_observations", 0))],
                [
                    "Ályktun",
                    "Engin sjónræn AI-keyrsla er skráð í þessari lotu; skýrslan "
                    "fullyrðir hvorki notkun né útilokun utanaðkomandi þjónustu.",
                ],
            ],
            [0.40, 0.60],
        )
        return

    if state == "unknown":
        w.table(
            ["Þáttur", "Staða"],
            [
                ["Greiningarhamur", "Óvíst"],
                ["DeepSeekþjónusta", "Ekki staðfest"],
                ["Staðfest utanaðkomandi svör", "Óþekkt"],
                [
                    "Líkansniðurstöður (utanaðkomandi)",
                    str(ai.get("visual_findings", 0)),
                ],
                [
                    "Staðbundnar OCR-studdaðar niðurstöður",
                    str(ai.get("ocr_assisted_findings", 0)),
                ],
                ["Líkanathuganir", str(ai.get("model_observations", 0))],
                [
                    "Ályktun",
                    "Ekki er hægt að staðfesta hvort utanaðkomandi þjónusta var "
                    "notuð; bókhald um beiðnir/svör vantar eða er óljóst. Skýrslan "
                    "fullyrðir ekki að greiningin sé staðbundin.",
                ],
            ],
            [0.40, 0.60],
        )
        return

    # offline_local: explicit local/deterministic execution with zero confirmed
    # external provider responses.
    w.table(
        ["Þáttur", "Staða"],
        [
            ["Greiningarhamur", "Staðbundin greining (engin utanaðkomandi sending)"],
            ["DeepSeekþjónusta", "Ekki notuð"],
            ["Staðfest utanaðkomandi svör", "0"],
            ["Líkansniðurstöður (utanaðkomandi)", str(ai.get("visual_findings", 0))],
            [
                "Staðbundnar OCR-studdaðar niðurstöður",
                str(ai.get("ocr_assisted_findings", 0)),
            ],
            ["Líkanathuganir", str(ai.get("model_observations", 0))],
            [
                "Ályktun",
                "Öll greining í skýrslunni er staðbundin; staðbundin OCR krefst "
                "engra utanaðkomandi þjónustu.",
            ],
        ],
        [0.40, 0.60],
    )
    if ai.get("provider_fixture"):
        w.callout(
            "Þessi keyrsla notaði prófunarsvör (offline fixture); engin "
            "raunveruleg sending átti sér stað."
        )


def _measurement_subject_note(analysis_cov: dict) -> str:
    """Truthful feature-span and withheld-subject coverage for the PDF reports.

    CONSTRUCTION REVIEW-18. Feature-line span subjects are a generic geometric
    spacing, not a building element, and a value-selected extent is withheld.
    The report names the class and the withholding count instead of letting the
    aggregate stage-E number imply that every subject is a grid or element.
    """

    measurement = analysis_cov.get("measurement_subject_coverage") or {}
    classes = measurement.get("subject_class_counts") or {}
    feature_spans = int(classes.get("feature_span") or 0)
    withheld = int(measurement.get("withheld_observations") or 0)
    reasons = measurement.get("withheld_by_reason") or {}
    value_dependent = int(
        reasons.get("annotation_geometry_selection_value_dependent") or 0
    )
    parts: list[str] = []
    if feature_spans:
        parts.append(
            f"Eiginleikaviðföng (mæld bil án einingarákvörðunar): {feature_spans}. "
            "Þau eru rúmfræðileg bil, ekki byggingareiningar, og engin þeirra eru "
            "sjálfkrafa borin saman eða túlkuð sem veggur, opnun eða burðareining."
        )
    if withheld:
        detail = (
            f"; þar af {value_dependent} vegna þess að prentað gildi stýrði vali á "
            "rúmfræði"
            if value_dependent
            else ""
        )
        parts.append(
            f"{withheld} viðfangsefnum var haldið eftir{detail}; nákvæm rök eru "
            "varðveitt í sönnunargögnum víddarákvarðana."
        )
    engineering = analysis_cov.get("engineering_evidence") or {}
    geometry_first = int(engineering.get("annotations_geometry_first_applied") or 0)
    contradicted = int(engineering.get("annotations_scale_contradicted") or 0)
    if geometry_first:
        parts.append(
            f"{geometry_first} viðfangsefni byggja á rúmfræðilegri samsvörun þar sem "
            "miðja prentaða textans og staðsetning hans við mælilínuna festa "
            "mælda lengd óháð prentuðu gildi; gildið er aðeins notað til "
            "staðfestingar."
        )
    if contradicted:
        parts.append(
            f"{contradicted} prentuð gildi stangast á við óháð mælda lengd á "
            "tilgreindum kvarða; misræmið er skráð með báðum gildum og er ekki "
            "staðfestur byggingargalli."
        )
    return " ".join(parts)


def _input_accountability_section(w: _Writer, data: dict) -> None:
    """Structured occurrence/page accountability (never collapses occurrences)."""
    inventory = data.get("inventory") or {}
    rec = inventory.get("reconciliation") or {}
    if not rec:
        return
    w.heading("Inntök og ábyrgð")
    w.text(
        "Talning hér aðskilur valin inntök, skráðar síður og einstakar "
        "sönnunarsíður. Endurtekið efni getur búið til fleiri inntök en eina "
        "einstaka sönnunarsíðu; það er ekki villa í talningunni.",
        size=8.8, color=MUTED, gap=4,
    )
    w.table(
        ["Þáttur", "Fjöldi"],
        [
            ["Valin inntök", str(int(rec.get("selected_occurrences") or 0))],
            ["PDF-inntök", str(int(rec.get("pdf_occurrences") or 0))],
            ["Óstudd inntök", str(int(rec.get("unsupported_inputs") or 0))],
            ["Fullunnin inntök", str(int(rec.get("processed_inputs") or 0))],
            ["Inntök sem mistókust", str(int(rec.get("failed_inputs") or 0))],
            ["Gölluð, ólæsileg eða dulrituð", str(int(rec.get("corrupted_unreadable_inputs") or 0))],
            ["Í bið eða frestað", str(
                int(rec.get("pending_inputs") or 0) + int(rec.get("deferred_inputs") or 0)
            )],
            ["Fundnar PDF-síður (tilvik)", str(int(rec.get("discovered_pdf_pages") or 0))],
            ["Skráðar síður (tilvik)", str(int(rec.get("registered_pages") or 0))],
            ["Einstakar sönnunarsíður", str(int(rec.get("unique_evidence_pages") or 0))],
            ["Endurnýtt sönnun (síðutilvik)", str(int(rec.get("shared_evidence_page_reuses") or 0))],
            ["Endurtekið efni (inntök)", str(int(rec.get("duplicate_content_inputs") or 0))],
            ["Einstakar takmarkaðar síður", str(int(rec.get("pages_limited_or_unreadable") or 0))],
            ["Takmörkunartilvik", str(int(rec.get("individual_limitation_events") or 0))],
            ["Verk í bið sem má keyra", str(int((rec.get("work_disposition") or {}).get("runnable_pending_tasks") or 0))],
            ["Verk í vinnslu", str(int((rec.get("work_disposition") or {}).get("active_tasks") or 0))],
            ["Verk sem mistókust (endanlegt)", str(int((rec.get("work_disposition") or {}).get("terminal_task_failures") or 0))],
            ["Óviss utanaðkomandi beiðni", str(int((rec.get("work_disposition") or {}).get("uncertain_external_requests") or 0))],
            ["Opin skilyrðisatriði", str(int((rec.get("work_disposition") or {}).get("mandatory_open_questions") or 0))],
            ["Opin ráðgefandi atriði", str(int((rec.get("work_disposition") or {}).get("advisory_open_questions") or 0))],
        ],
        [0.58, 0.42],
        size=8.2,
    )
    files = inventory.get("files") or []
    exceptions = [
        f for f in files
        if str(f.get("disposition") or "") != "processed"
        or str(f.get("status") or "") not in {"processed", "extracted"}
    ]
    if exceptions:
        w.text(f"Frávik og skýringar ({len(exceptions)})", size=9.2, bold=True, gap=3)
        rows = []
        for f in exceptions[:40]:
            rows.append([
                str(f.get("rel_path") or "—"),
                str(f.get("status") or "—"),
                str(f.get("disposition") or "—"),
                str(int(f.get("pages_discovered") or f.get("page_count") or 0)),
                str(f.get("reason") or f.get("duplicate_of") or ""),
            ])
        w.table(["Skrá", "Staða", "Vinnsla", "Síður", "Ástæða"], rows,
                [0.34, 0.16, 0.14, 0.08, 0.28], size=7.4)
        if len(exceptions) > 40:
            w.text(
                f"{len(exceptions) - 40} frekari frávik eru ekki listuð hér; "
                "heildarfjöldinn er í töflunni hér að ofan.",
                size=8.0, color=MUTED,
            )


def _management_body(w: _Writer, data: dict, options: ReportOptions,
                     renderer: _EvidenceRenderer | None, fonts: Fonts) -> None:
    project = data.get("project") or {}
    run = data.get("run") or {}
    run_detail = data.get("run_detail") or {}
    ds = data.get("drawing_set") or {}
    comparisons = data.get("comparisons") or {}
    review = data.get("drawing_set_review") or {}
    finding_counts = _finding_counts(data)
    subject_rows = _comparison_subject_rows(comparisons)
    ai = data.get("ai") or {}
    execution = _execution_status_projection(data, run, run_detail)
    v2 = execution["v2"]
    v2_execution = execution["v2_execution"]
    v2_durable = execution["v2_durable"]
    v2_failed = execution["v2_failed"]
    v2_interrupted = execution["v2_interrupted"]
    v2_stopped = execution["v2_stopped"]
    v2_paused = execution["v2_paused"]
    v2_running = execution["v2_running"]
    engineering_complete = execution["engineering_complete"]
    completed = execution["completed"]
    execution_label = execution["execution_label"]
    coverage = execution["coverage"]
    analysis_cov = data.get("analysis_coverage") or {}
    coverage_status = str(analysis_cov.get("overall_status") or "")
    w.new_page()
    w.heading("Yfirlit greiningar", space_before=0)
    w.callout(DISCLAIMER_IS)
    freshness = data.get("source_freshness") or {}
    if freshness and freshness.get("stale"):
        w.callout(
            "VIÐVÖRUN — UPPRUNAGÖGN BREYTT: Upprunateikningar hafa breyst, horfið "
            "eða eru ekki læsilegar eftir að greiningin var gerð. Niðurstöður í "
            "þessari skýrslu eru sögulegar og ekki staðfestar fyrir núverandi "
            "skrár. Keyra þarf nýja greiningu á breyttum skrám."
        )
    unavailable_warning = _source_verification_callout(freshness)
    if unavailable_warning:
        w.callout(unavailable_warning)
    w.table(
        ["Þáttur", "Niðurstaða"],
        [
            ["Verkefni", str(project.get("name") or "—")],
            ["Verknúmer", str(project.get("number") or "—")],
            ["Fagsvið", str(project.get("discipline") or "—")],
            ["Teikningar", f"{int(ds.get('file_count') or 0)} PDF · {int(ds.get('page_count') or 0)} blaðsíður"],
            ["Greiningarauðkenni", str(run.get("run_id") or data.get("run_id") or "—")],
            ["Greiningardagur", _format_date(str(run_detail.get("completed_at") or run_detail.get("created_at") or data.get("generated_at") or ""))],
            ["Vélarútgáfa", str(run_detail.get("engine_version") or "—")],
            ["Greiningarhamur", _provider_mode_label(ai)],
            ["Framkvæmdarstaða", execution_label],
            ["Verkfræðileg þekja", coverage],
        ],
        [0.34, 0.66],
    )
    if v2 and (
        v2_failed
        or v2_interrupted
        or v2_stopped
        or v2_paused
        or not engineering_complete
    ):
        v2_label = {
            "completed": "lokið",
            "failed": "mistókst",
            "interrupted": "rofnaði",
            "stopped": "stöðvað",
            "paused": "í bið",
            "pause_requested": "bið yfirvofandi",
            "running": "í vinnslu",
            "insufficient": "ófullnægjandi gögn",
        }.get(v2_execution, v2_execution or v2_durable or "óþekkt")
        if v2_durable == "insufficient" and v2_execution == "completed":
            v2_label = "tölvuvinnslu lokið með óleystum atriðum"
        w.text(
            "V2 verkfræðileg keyrsla: "
            + v2_label
            + (
                f". Ástæða: {v2.get('failure_reason')}"
                if v2.get("failure_reason")
                else ""
            )
            + f". Opin skilyrðisatriði: {int(v2.get('unresolved_mandatory') or 0)}; "
            f"virk verk: {int(v2.get('running_tasks') or 0)}; "
            f"biðverk: {int(v2.get('pending_tasks') or 0)}; "
            f"mistókst: {int(v2.get('failed_tasks') or 0)}. "
            "Tölvuvinnsluþrep er ekki sama og staðfest verkfræðileg þekja.",
            size=8.8, color=MUTED, gap=4,
        )
    visual_callout = _v1_visual_callout(execution)
    if visual_callout:
        w.callout(visual_callout)
    _input_accountability_section(w, data)

    if analysis_cov:
        identity_cov = analysis_cov.get("identity_coverage") or {}
        ocr_eng = analysis_cov.get("ocr_engineering_evidence") or {}
        eng = analysis_cov.get("engineering_evidence") or {}
        ocr_required = int(analysis_cov.get("ocr_required_pages") or 0)
        ocr_completed = int(analysis_cov.get("ocr_completed_pages") or 0)
        extraction_cov = analysis_cov.get("extraction") or {}
        w.text(
            f"Lesþekja: {_coverage_page_text(analysis_cov)}. "
            f"Innbyggður native-texti: "
            f"{max(0, int(extraction_cov.get('extracted') or 0) - int(extraction_cov.get('alternative_required') or 0))} "
            f"síður; aðra lestur þurftu "
            f"{int(extraction_cov.get('alternative_required') or 0)} síður. "
            f"Auðkenning: {int(identity_cov.get('resolved_pages') or 0)} leyst, "
            f"{int(identity_cov.get('ambiguous_pages') or 0)} tvíræð, "
            f"{int(identity_cov.get('unresolved_pages') or 0)} óleyst. "
            f"Staðbundin OCR: {ocr_required} síður þurftu OCR og "
            f"{ocr_completed} luku OCR með nothæfum texta. "
            f"Víddarákvarðanir: {int(eng.get('annotations_total') or 0)} skráðar; "
            f"{int(eng.get('annotations_supported') or 0)} studdar, "
            f"{int(eng.get('annotations_ambiguous') or 0)} tvíræðar, "
            f"{int(eng.get('annotations_observed') or 0)} áhorfsgögn, "
            f"{int(eng.get('annotations_refused') or 0)} hafnaðar og "
            f"{int(eng.get('annotations_partial') or 0)} að hluta. "
            f"Rúmfræðileg viðföng stigs D eða hærra: "
            f"{int(eng.get('qualified_geometric_spans') or 0)} á "
            f"{int(eng.get('pages_with_qualified_geometric_span') or 0)} síðum; "
            f"merkingarleg viðföng stigs E: "
            f"{int(eng.get('qualified_semantic_subjects') or 0)}. "
            f"Þar af grid-ásviðföng: "
            f"{int(((analysis_cov.get('measurement_subject_coverage') or {}).get('subject_class_counts') or {}).get('grid_axis_span') or 0)}; "
            "samanburðir úr þeim eru ekki skráðir þar sem milli-síðna grid-auðkenning er ekki staðfest. "
            f"{_measurement_subject_note(analysis_cov)} "
            f"Núll tillögur er ekki hrein verkfræðileg yfirferð. "
            f"Mæligögn úr staðbundnu OCR: {int(ocr_eng.get('annotations_total') or 0)} "
            f"skráð, þar af {int(ocr_eng.get('annotations_current') or 0)} með "
            f"gildandi inntökuskilyrði og {int(ocr_eng.get('annotations_stale') or 0)} "
            "úrelt. "
            f"{int(ocr_eng.get('geometry_corroborated') or 0)} gildra gagna eru studd "
            "af staðbundinni rúmfræði og mælikvarða. "
            f"{int(ocr_eng.get('comparison_admitted') or 0)} gildra gagna voru einnig "
            "studd skýrri einingu og skráðri gerðartengingu og gengu í "
            "deterministic V1 samanburð sem ráðgefandi vísbending. OCR-gildi eru "
            "ráðgefandi þar til sjálfstæð rúmfræði staðfestir þau; þau eru ekki "
            "staðfestir gallar. "
            f"{int(ocr_eng.get('annotations_stale') or 0)} úrelt OCR-gögn eru ekki "
            "talin með í gildum verkfræðigögnum og bíða endurvakningar; þau gengu "
            "ekki í gildan núverandi samanburð."
        )
        doc_cov = analysis_cov.get("ocr_documentary_coverage") or {}
        if int(doc_cov.get("candidates_total") or 0):
            w.text(
                "OCR-ráðgefandi tilvísanir í teikningatexta: "
                f"{int(doc_cov.get('candidates_total') or 0)} á "
                f"{int(doc_cov.get('pages_with_candidates') or 0)} síðum; "
                f"{int(doc_cov.get('corroborated_total') or 0)} passa við þekkt "
                "auðkenni í safninu og "
                f"{int(doc_cov.get('not_present_total') or 0)} passa ekki við "
                "innflutt auðkenni. Þær eru ráðgefandi og búa ekki til tilvísanir, "
                "niðurstöður eða staðfesta vöntun.",
                size=8.6, color=MUTED, gap=6,
            )
        doc_qual = analysis_cov.get("ocr_documentary_qualification") or {}
        if int(doc_qual.get("qualified_total") or 0):
            w.text(
                "OCR-tilvísanir sem uppfylla endurtekna athugun: "
                f"{int(doc_qual.get('qualified_total') or 0)} á "
                f"{int(doc_qual.get('qualified_observations') or 0)} athugunum. "
                "Þær eru aðeins yfirferðarbeiðnir (R-D2) og staðfesta hvorki "
                "villu né vantaða teikningu.",
                size=8.6, color=MUTED, gap=6,
            )
        chain_cov = analysis_cov.get("dimension_chain_coverage") or {}
        if int(chain_cov.get("qualified_chains") or 0):
            w.text(
                "Samfelld víddarkeðja: "
                f"{int(chain_cov.get('qualified_chains') or 0)} keðja athuguð á "
                f"{int(chain_cov.get('pages_applicable') or 0)} blaðsíðum; "
                f"{int(chain_cov.get('consistent_exact') or 0)} samsvara nákvæmlega, "
                f"{int(chain_cov.get('consistent_within_rounding') or 0)} innan "
                f"námundunarmarka og "
                f"{int(chain_cov.get('arithmetic_disagreements') or 0)} með "
                "samlagningarmun. Keðjutengslin eru staðfest af víddarlínum, "
                "endamörkum, sýn og mælikvarða án notkunar prentaðra gilda; "
                "mismunur er vélræn ábending, ekki staðfest hönnunarvilla.",
                size=8.6, color=MUTED, gap=6,
            )
            if int(chain_cov.get("raster_qualified_chains") or 0):
                w.text(
                    "Þar af eru "
                    f"{int(chain_cov.get('raster_qualified_chains') or 0)} keðjur "
                    "rasterhæfðar úr skönnuðum teikningum: OCR-texti studdur af "
                    "raunverulegum víddarlínum, endamörkum, skráðum mælikvarða og "
                    "einingu. Þær eru aðskildar frá native PDF-vektorheimild og eru "
                    "ábendingar, ekki staðfesting.",
                    size=8.6, color=MUTED, gap=6,
                )
        elif str(chain_cov.get("status") or "") == "not_applicable":
            w.text(
                "Samfelld víddarkeðja: engin hæf samfelld keðja með samsíða "
                "heildarmáli fannst í þessari keyrslu; það er ekki jákvæð "
                "staðfesting á að víddir séu réttar.",
                size=8.6, color=MUTED, gap=6,
            )
        foundation_cov = analysis_cov.get("foundation_pad_coverage") or {}
        if int(foundation_cov.get("completed_checks") or 0):
            w.text(
                "Undirstöðugerð á grunnmynd: "
                f"{int(foundation_cov.get('type_definitions') or 0)} gerðir og "
                f"{int(foundation_cov.get('occurrences') or 0)} staðsetningar "
                f"skilgreindar; {int(foundation_cov.get('completed_checks') or 0)} "
                f"samanburðir, {int(foundation_cov.get('consistent') or 0)} "
                f"samræmast og {int(foundation_cov.get('inconsistent') or 0)} "
                "víkja frá gerð. Pörun byggir á prentuðu gerðarmerki og lokuðu "
                "rúmfræðilegu þversniði, ekki á jöfnum prentuðum gildum; "
                "mismunur er vélræn ábending, ekki staðfest hönnunarvilla og "
                "ekki fullyrðing um sama líkamlega undirstöðu.",
                size=8.6, color=MUTED, gap=6,
            )
        elif str(foundation_cov.get("status") or "") == "partial":
            w.text(
                "Undirstöðugerð á grunnmynd: gerðar- eða grunnmyndargögn fundust "
                "en enginn samanburður var samþykktur; það er ekki staðfesting á "
                "að stærðir séu réttar.",
                size=8.6, color=MUTED, gap=6,
            )
        opening_cov = analysis_cov.get("opening_schedule_coverage") or {}
        if int(opening_cov.get("completed_checks") or 0):
            w.text(
                "Hurða- og gluggategundir: "
                f"{int(opening_cov.get('schedule_pages') or 0)} skráningarsíða og "
                f"{int(opening_cov.get('types_defined') or 0)} skráðar tegundir; "
                f"{int(opening_cov.get('completed_checks') or 0)} prentuð "
                "opnunartákn athuguð, "
                f"{int(opening_cov.get('consistent') or 0)} skráð og "
                f"{int(opening_cov.get('inconsistent') or 0)} ekki skráð. "
                "Samsvörun byggir á prentuðu merki og teikningaseríu, ekki á "
                "jöfnum mældum gildum; óskráð merki er rannsóknarathugun um "
                "skráningarvöntun, ekki staðfest hönnunarvilla og ekki fullyrðing "
                "um eina líkamlega hurð eða glugga.",
                size=8.6, color=MUTED, gap=6,
            )
        elif str(opening_cov.get("status") or "") == "partial":
            w.text(
                "Hurða- og gluggategundir: skráning fannst en engin hæf "
                "opnunartákn voru borin saman; það er ekki staðfesting á að "
                "merkingar séu réttar.",
                size=8.6, color=MUTED, gap=6,
            )
        property_cov = analysis_cov.get("opening_property_coverage") or {}
        if int(property_cov.get("completed_checks") or 0) or int(
            property_cov.get("incompatible_basis_pairs") or 0
        ):
            w.text(
                "Hurða- og gluggaeiginleikar: "
                f"{int(property_cov.get('observations') or 0)} mælingar á "
                f"{int(property_cov.get('schedule_pages') or 0)} skráningarsíðu og "
                f"{int(property_cov.get('hole_pages') or 0)} gatmálsblaði; "
                f"{int(property_cov.get('completed_checks') or 0)} samanburðir á sama "
                f"mæligrunni ({int(property_cov.get('distinct_claims') or 0)} ólík "
                f"tegund/eiginleiki), {int(property_cov.get('consistent') or 0)} samræmast og "
                f"{int(property_cov.get('inconsistent') or 0)} víkja frá. "
                f"{int(property_cov.get('incompatible_basis_pairs') or 0)} pör "
                "smíðamála og gatmála voru hafnað sem ósamrýmanlegum mæligrunni "
                f"({int(property_cov.get('incompatible_basis_claims') or 0)} ólík "
                "tegund/eiginleiki); "
                "engin skjalfest umreikningsheimild var notuð og tölulegur munur "
                "er ekki staðfest ósamræmi.",
                size=8.6, color=MUTED, gap=6,
            )
        elif str(property_cov.get("status") or "") == "partial":
            w.text(
                "Hurða- og gluggaeiginleikar: opnunargögn fundust en enginn "
                "samanburður var samþykktur á sama mæligrunni; það er ekki "
                "staðfesting á að stærðir séu réttar.",
                size=8.6, color=MUTED, gap=6,
            )
        level_cov = analysis_cov.get("level_consistency_coverage") or {}
        if int(level_cov.get("completed_checks") or 0):
            w.text(
                "GK-hæðarsamræmi milli teikninga: "
                f"{int(level_cov.get('pages_with_level_sets') or 0)} blaðsíður "
                "með GK-hæðarsett; "
                f"{int(level_cov.get('completed_checks') or 0)} samanburðir, "
                f"{int(level_cov.get('consistent') or 0)} samræmast og "
                f"{int(level_cov.get('inconsistent') or 0)} víkja frá. "
                "Hæðir eru paraðar eftir hækkandi röð innan settsins, ekki eftir "
                "tölugildinu; mismunur er vélræn ábending milli teikninga, ekki "
                "staðfest hönnunarvilla, ekki útgáfuröð og ekki fullyrðing um "
                "sama líkamlega ástand.",
                size=8.6, color=MUTED, gap=6,
            )
        elif int(level_cov.get("pages_with_level_sets") or 0):
            w.text(
                "GK-hæðarsamræmi milli teikninga: hæðarsett fundust en enginn "
                "samanburður var samþykktur; það er ekki staðfesting á að hæðir "
                "séu réttar.",
                size=8.6, color=MUTED, gap=6,
            )
        cov_limitations = analysis_cov.get("limitations") or []
        if cov_limitations:
            shown = "; ".join(
                str(item).strip().rstrip(".") for item in cov_limitations[:6]
            )
            w.text(f"Takmarkanir greiningar: {shown}.")

    w.heading("Niðurstöður verkfræðilegs samanburðar")
    by_state = _comparison_state_counts(comparisons)
    equal = int(by_state.get("comparable_equal", 0))
    different = (
        int(by_state.get("comparable_different", 0))
        + int(by_state.get("conflicting_source_observations", 0))
        + int(by_state.get("source_conflict", 0))
    )
    current_comparisons = [
        item
        for item in (comparisons.get("items") or [])
        if not item.get("machine_stale")
    ]
    current_count = comparisons.get("current_count")
    if current_count is None:
        current_count = comparisons.get("count") or len(current_comparisons)
    stale_count = int(comparisons.get("stale_count") or 0)
    cross_revision_changed = sum(
        1
        for item in current_comparisons
        if item.get("classification") == "revision_change"
        and item.get("comparison_state") == "comparable_different"
    )
    other_different = max(0, different - cross_revision_changed)
    revision_note = (
        f" {cross_revision_changed} samanburður var flokkaður sem breyting milli "
        "skýrt aðgreindra teikningaútgáfa, ekki sem mögulegur galli; hann krefst "
        "samt mannlegrar yfirferðar."
        if cross_revision_changed
        else ""
    )
    stale_note = (
        f" {stale_count} eldri samanburður er varðveittur sem saga og er ekki "
        "talinn með í núverandi tölum."
        if stale_count
        else ""
    )
    w.text(
        f"Greiningin framkvæmdi {int(current_count)} núverandi samanburði "
        f"á {len(subject_rows)} ólíkum verkfræðilegum viðföngum. Þar af lauk "
        f"{equal} samanburði með samsvarandi skráðum gildum og {other_different} sýndi "
        "mögulegan mun sem krefst yfirferðar verkfræðings."
        + revision_note
        + stale_note
        + " Niðurstaðan er samanburður á skráðum gögnum, ekki staðfesting á hönnun; "
        "fjöldi samanburða er ekki fjöldi staðfestra galla.",
        size=9.2, gap=4,
    )
    management_native = data.get("native_dimension_comparison") or {}
    grid_admitted = int(
        management_native.get("grid_correspondence_pairs_admitted") or 0
    )
    grid_systems = int(
        management_native.get("grid_correspondence_systems_confirmed") or 0
    )
    grid_value_independent = int(
        management_native.get(
            "grid_correspondence_value_independent_systems_confirmed"
        )
        or 0
    )
    grid_different = int(
        management_native.get("grid_correspondence_different_comparisons") or 0
    )
    if grid_admitted:
        if grid_value_independent:
            sentence = (
                f"{grid_admitted} hnitnetsbil voru borin saman innan "
                f"{grid_value_independent} gildisfrjálsra hnitnetssamsvarana "
                "milli blaða. Samsvörunin byggðist á óháðum hnitnetssönnunargögnum "
                "en ekki á því að mældu gildin væru jöfn. "
            )
        else:
            sentence = (
                f"{grid_admitted} hnitnetsbil voru borin saman innan "
                f"{grid_systems} staðfestra hnitnetssamsvarana milli blaða. "
            )
        if grid_different:
            sentence += (
                f"{grid_different} þeirra sýndu frábrugðið skráð gildi og eru "
                "rannsóknarathuganir, ekki staðfestir gallar. "
            )
        sentence += (
            "Þetta er tegundarlegt samræmi í staðfestu hnitneti, ekki staðfest "
            "líkamleg hnitlína og ekki verkfræðilegt samþykki."
        )
        w.text(sentence, size=8.8, color=MUTED, gap=4)
    project_property_admitted = int(
        management_native.get("project_property_pairs_admitted") or 0
    )
    project_property_different = int(
        management_native.get("project_property_different_comparisons") or 0
    )
    project_identity_conflicts = int(
        management_native.get("project_property_identity_conflicts") or 0
    )
    if project_property_admitted or project_identity_conflicts:
        sentence = (
            f"{project_property_admitted} skýrðir eiginleikar voru bornir saman "
            "innan skýrts verkefnisviðs (hæðarmerki og steypuhulu-fyrirmæli). "
            "Samsvörunin byggist á prentuðu eiginleikamerki og sama verkefnisviði, "
            "en ekki á því að gildin séu jöfn. "
        )
        if project_property_different:
            sentence += (
                f"{project_property_different} þeirra sýndu frábrugðið skráð gildi "
                "og eru rannsóknarathuganir, ekki staðfestir gallar. "
            )
        if project_identity_conflicts:
            sentence += (
                f"{project_identity_conflicts} blað/plötur bera annað prentað "
                "verkefnisnúmer en meirihluti raðarinnar og voru ekki blönduð í "
                "samanburðinn; þau krefjast skjallegrar staðfestingar. "
            )
        sentence += (
            "Þetta er tegundarlegt verkefnissamræmi, ekki staðfest líkamleg eining "
            "og ekki verkfræðilegt samþykki."
        )
        w.text(sentence, size=8.8, color=MUTED, gap=4)
    distinct_claims = comparisons.get("distinct_current_claims")
    if (
        distinct_claims is not None
        and int(current_count) > 0
        and int(distinct_claims) > 0
    ):
        w.text(
            f"{int(current_count)} samanburðarfærslur byggja á "
            f"{int(distinct_claims)} ólíkum gildisviðföngum. Sama gerð, eiginleiki, "
            "stefna og gildi geta endurtekið sig milli blaða og telst þá ekki "
            "sjálfstæð verkfræðileg niðurstaða; færslurnar eru varðveittar sem "
            "aðskilin sönnunargögn.",
            size=8.8, color=MUTED, gap=4,
        )
    management_by_scope = comparisons.get("by_current_scope") or {}
    if (
        int(current_count) > 0
        and int(management_by_scope.get("type_level") or 0) == int(current_count)
    ):
        w.text(
            "Allir sambykktir samanburðir eru á gerðarstigi (type_level): sama "
            "skráða gerð, eiginleiki og stefna. Þeir staðfesta ekki að um sama "
            "líkamlega einingu sé að ræða.",
            size=8.8, color=MUTED, gap=4,
        )
    total_comparisons = int(
        comparisons.get("current_count")
        if comparisons.get("current_count") is not None
        else comparisons.get("count") or 0
    )
    other_comparisons = total_comparisons - equal - different
    if other_comparisons > 0:
        w.text(
            f"{other_comparisons} samanburðir eru ekki í flokki samsvarandi eða "
            "mögulegs munar; þeir eru óleystir, ófullnægjandi eða ekki sambærilegir "
            "og eru ekki jákvæð staðfesting.",
            size=8.8, color=MUTED, gap=4,
        )
    w.text(
        presentation_is.human_review_statement()
        if equal > 0
        else "Enginn núverandi samanburður leiddi til samsvarandi skráðra gilda; "
        "skýrslan staðfestir ekki samræmi í núverandi gögnum."
        if total_comparisons > 0
        else "Enginn núverandi samanburður er til; "
        f"{stale_count} eldri samanburður er aðeins varðveitt saga og staðfestir "
        "ekkert í núverandi gögnum."
        if stale_count
        else "Enginn samanburður var framkvæmdur; skýrslan staðfestir ekkert "
        "samræmi skráðra gilda.",
        size=8.8, color=MUTED, gap=4,
    )
    if review.get("available"):
        rc = review.get("counts") or {}
        w.text(
            f"Í teikningasafninu voru metin {int(rc.get('evaluated_reference_records') or 0)} "
            f"tilvísanatilvik og myndaðir {int(rc.get('review_groups') or 0)} hópar sem "
            f"þarfnast skoðunar ({int(rc.get('references_needing_review') or 0)} tilvik). "
            f"{int(rc.get('distinct_targets_not_supplied') or 0)} markauðkenni fundust ekki "
            f"í pakkanum og bera {int(rc.get('not_supplied_location_count') or 0)} tilvísanir "
            f"í {int(rc.get('not_supplied_source_drawing_count') or 0)} upprunateikningum; "
            "það er pakkaathugun, ekki staðfesting á að skjali vanti.",
            size=9.2, gap=4,
        )
    total_n = int(finding_counts["total"])
    open_n = int(finding_counts["open"])
    confirmed_n = int(finding_counts["confirmed"])
    rejected_n = int(finding_counts["rejected"])
    stale_n = int(finding_counts["stale"])
    w.text(
        (f"{total_n} niðurstaða er" if total_n == 1 else f"{total_n} niðurstöður eru")
        + " í þessari skýrslu: "
        + (
            f"{open_n} bíður mannlegrar yfirferðar, "
            if open_n == 1
            else f"{open_n} bíða mannlegrar yfirferðar, "
        )
        + (
            f"{confirmed_n} er staðfest af manni, "
            if confirmed_n == 1
            else f"{confirmed_n} eru staðfestar af manni, "
        )
        + (
            f"{rejected_n} hafnað eða leyst og "
            if rejected_n == 1
            else f"{rejected_n} hafnað eða leystar og "
        )
        + (f"{stale_n} úreltur." if stale_n == 1 else f"{stale_n} úreltar."),
        size=9.2, gap=4,
    )

    if subject_rows:
        w.heading("Samanburðir eftir viðfangi", size=11)
        w.table(
            ["Viðfang", "Samanburðir", "Pör", "Gildi samsvara", "Mögulegur munur", "Ekki sambærilegt", "Óleyst/vantar gögn"],
            [
                [
                    row["subject"], str(row["comparisons"]), str(row["pairs"]),
                    str(row["equal"]), str(row["different"]), str(row["not_comparable"]),
                    str(row["unresolved"] + row["incomplete"] + row["other"]),
                ]
                for row in subject_rows[:20]
            ],
            [0.28, 0.12, 0.08, 0.12, 0.13, 0.13, 0.14],
            size=7.8,
        )
        other_total = sum(row["other"] for row in subject_rows)
        if other_total:
            w.text(
                f"{other_total} samanburðir hafa óskilgreinda stöðu og eru taldir með "
                "óleystum eða ófullnægjandi samanburði; þeir eru ekki jákvæð staðfesting.",
                size=8.0, color=MUTED,
            )
        if len(subject_rows) > 20:
            w.text(f"{len(subject_rows) - 20} viðföng til viðbótar eru í ítarlegu skýrslunni.",
                   size=8.2, color=MUTED)

    category_rows = _finding_category_rows(data)
    if category_rows:
        w.heading("Fyrirspurnir sem þarfnast skoðunar", size=11)
        w.table(
            ["Flokkur", "Niðurstöður", "Óyfirfarnar", "Til rannsóknar", "Dæmi"],
            [
                [
                    row["label"], str(row["count"]), str(row["unreviewed"]),
                    str(row["investigation"]), str(row.get("example") or "—")[:70],
                ]
                for row in category_rows[:12]
            ],
            [0.30, 0.125, 0.115, 0.12, 0.34],
            size=7.8,
        )

    _issue_group_section(w, data, detailed=False)

    # EV-3D: the management report carries the same R-J7 numeric evidence and
    # advisory wording for current findings, bounded to a short list.
    chain_member_items = [
        item
        for item in (data.get("included") or [])
        if isinstance(item.get("chain_member"), dict)
        and item.get("chain_member")
        and not item.get("machine_stale")
    ]
    if chain_member_items:
        w.heading("Hlutmál í víddarkeðju (R-J7)", size=11)
        w.text(
            "Athugunin nær aðeins til víddarmerkja sem mynda samfellda keðju "
            "með samsíða heildarmáli; hlutmál utan slíkrar keðju eru ekki "
            "metin. Ábending er vélræn og er ekki staðfest hönnunarvilla.",
            size=8.4, color=MUTED, gap=3,
        )
        for item in chain_member_items[:10]:
            w.text(
                f"#{item['finding_id']} {item.get('summary_is') or item.get('title_is') or ''}",
                size=8.8, bold=True, gap=2,
            )
            _chain_member_evidence_block(w, item)
        if len(chain_member_items) > 10:
            w.text(
                f"{len(chain_member_items) - 10} frekari R-J7 ábendingar eru í "
                "ítarlegu skýrslunni.",
                size=8.2, color=MUTED,
            )

    # CORE 3A-R: a management reader must still be able to see which two views
    # and which two readings the advisory claim is about. The category table
    # above is a summary; this section carries the exact evidence (wrapped, never
    # clipped to a fixed column width).
    cross_view_items = [
        item
        for item in (data.get("included") or [])
        if isinstance(item.get("cross_view"), dict) and item.get("cross_view")
    ]
    if cross_view_items:
        w.heading("Sömu teikning — mismunandi sjónarhorn", size=11)
        w.text(
            "Eftirfarandi niðurstöður bera saman sama skýra S-merki í tveimur "
            "aðskildum sjónarhornum á sömu teikningu. Þær eru vísbendingar á "
            "gerðarstigi, ekki staðfesting á einstakri steypu eða súlu.",
            size=8.4, color=MUTED,
        )
        for item in cross_view_items[:12]:
            _cross_view_evidence_block(w, item)
        if len(cross_view_items) > 12:
            w.text(
                f"{len(cross_view_items) - 12} frekari samanburður milli "
                "sjónarhorna er í ítarlegu skýrslunni.",
                size=8.2, color=MUTED,
            )

    if review.get("available"):
        w.heading("Teikningasafn og pakkaþekja", size=11)
        _package_review_summary(w, review)
        cats = _package_category_rows(review)
        if cats:
            w.table(
                ["Tegund", "Hópar", "Tilvik", "Upprunateikningar"],
                [
                    [row.get("title_is") or "Óþekktur flokkur", str(row.get("group_count", 0)),
                     str(row.get("occurrence_count", 0)), str(row.get("source_drawing_count", 0))]
                    for row in cats
                ],
                [0.58, 0.12, 0.12, 0.18],
            )

    # A few real, source-grounded examples. These are deliberately selected from
    # different evidence families, never manufactured to fill a page. An example
    # is emitted only when its source evidence can actually be opened and
    # verified, so a missing source never leaves a heading that promises images.
    example_items = [
        item
        for item in (comparisons.get("items") or [])
        if not item.get("machine_stale")
        and _comparison_group_key(_cmp_text(item.get("comparison_state")))
        in ("comparable_different", "comparable_equal")
    ]
    package_occurrences = []
    if review.get("available"):
        groups = review.get("groups") or []
        if groups:
            package_occurrences = list(groups[0].get("occurrences") or [])

    example_entries: list[dict] = []
    if options.include_evidence and renderer is not None:
        for item in example_items:
            if len(example_entries) >= 4:
                break
            images = []
            for side_key, label in (
                ("source_side", "Uppruni"),
                ("target_side", "Viðmið"),
            ):
                side = item.get(side_key)
                if not side:
                    continue
                info = renderer.render_side(side)
                if info is not None:
                    images.append((label, side_key, side, info))
            if images:
                example_entries.append(
                    {"item": item, "images": images, "occurrence": None}
                )
        if len(example_entries) < 4:
            for occ in package_occurrences:
                side = _package_occurrence_side(occ)
                if side is None:
                    continue
                info = renderer.render_side(side)
                if info is None:
                    continue
                example_entries.append(
                    {"item": None, "images": [("Tilvísun", None, side, info)], "occurrence": occ}
                )
                break

    if example_entries and renderer is not None:
        w.heading("Dæmi með upprunasönnunargögnum", size=11)
        for entry in example_entries:
            item = entry["item"]
            if item is not None:
                w.text(
                    f"{_comparison_subject(item)} · {_cmp_side_label(item, 'source')} → "
                    f"{_cmp_side_label(item, 'target')}",
                    size=9.0, bold=True, gap=2,
                )
                w.text(
                    presentation_is.comparison_state_label(
                        _cmp_text(item.get("comparison_state"))
                    ),
                    size=8.2, color=MUTED, gap=2,
                )
            for label, side_key, side, info in entry["images"]:
                rendered = info["rendered"]
                if item is not None and side_key is not None:
                    caption = (
                        f"{label}: {_cmp_side_label(item, side_key.split('_')[0])} · "
                        f"blaðsíða {_page_label(side.get('page_index'))}"
                    )
                else:
                    occ = entry["occurrence"] or {}
                    source = occ.get("source") or {}
                    caption = (
                        f"Tilvísun: {source.get('drawing_identifier') or '—'} · "
                        f"blaðsíða {_page_label(source.get('page_index'))}"
                    )
                rect = w.image(rendered.image_bytes, rendered.img_width, rendered.img_height,
                               caption, max_h=200.0)
                _draw_anchor(w, rendered, rect, info)

    # The limitations are a distinct final section rather than two orphan lines
    # at the bottom of an evidence page.
    w.new_page()
    w.heading("Það sem greiningin gat ekki staðfest", space_before=0)
    for line in data.get("limitations", []):
        w.text("- " + line, size=8.8, color=INK, gap=3)
    w.y += 4
    w.text(
        "Verkfræðingur verður að yfirfara hverja niðurstöðu sem er merkt óyfirfarin, "
        "opin eða til rannsóknar. Skýrslan er vinnugagn, ekki samþykki, vottun eða "
        "hönnunaryfirlýsing.",
        size=8.8, color=INK, gap=4,
    )


def _finish_report(w: _Writer, data: dict, options: ReportOptions,
                   generated_at: str, revision: str, kind: str) -> None:
    project = data.get("project") or {}
    title = options.report_title or REPORT_KIND_TITLES_IS[kind]
    subtitle = REPORT_KIND_SUBTITLES_IS[kind]
    if w.template == TEMPLATE_VERKIS:
        company = (options.company_name or "").strip() or "Verkís hf."
        header = {
            "title": title,
            "subtitle": subtitle,
            "logo_path": options.logo_path,
            "meta": [
                ("Skýrsla nr.", revision),
                ("Verkefni nr.", project.get("number") or "—"),
                ("Dagsetning", generated_at),
            ],
        }
        w.finish(
            "",
            f"{company} · {title}",
            f"{project.get('number') or '—'} · Útgáfa {revision} · {generated_at}",
            header=header,
        )
    else:
        banner = f"{title} · {project.get('name') or '—'} · Verknr. {project.get('number') or '—'}"
        w.finish(
            banner,
            f"Greining: {data.get('run_id') or '—'} · Útgáfa {revision}",
            generated_at,
        )


_CROSS_VIEW_PROPERTY_IS = {
    "cross_section_width": "breidd",
    "cross_section_depth": "dýpt",
    "cross_section_area": "flatarmál",
}


def _reading_text(side: dict) -> str:
    value = side.get("value")
    if value is None:
        value = side.get("raw_value")
    unit = side.get("unit") or "mm"
    if value is None:
        return "—"
    return f"{value:g} {unit}" if isinstance(value, (int, float)) else f"{value} {unit}"


def _source_folder_label(value) -> str:
    """The source folder NAME only (EV-14B F1).

    A report may be shared with a client or employer, so it never prints the
    absolute source root, a parent component, a drive letter or a user
    directory. A path with no folder name of its own (a drive root or a UNC
    root such as ``\\\\server\\share``) prints an em dash instead.
    """

    raw = str(value or "").strip()
    if not raw:
        return "—"
    windows = PureWindowsPath(raw)
    if windows.name:
        return windows.name
    if windows.drive or raw.startswith(("/", "\\")):
        return "—"
    return PurePosixPath(raw).name or "—"


def _mm_display(value) -> str:
    """Whole millimetres when within 0.5 mm of one, otherwise one decimal."""

    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not math.isfinite(number):
        # EV-14B F3: a corrupt persisted R-J7 value must degrade to a stated
        # "unknown", never crash the whole report.
        return "—"
    nearest = int(number + 0.5) if number >= 0 else int(number - 0.5)
    if abs(number - nearest) <= 0.5:
        return str(nearest)
    return f"{number:.1f}"


def _chain_member_evidence_block(w: _Writer, item: dict) -> bool:
    """EV-3D R-J7: the persisted two-anchor numeric evidence.

    The printed value, the value-free drawn length, the overall printed value
    and the geometric sum all come from the review contract projection. The
    block states explicitly that the check does not choose a correct value.
    """

    cm = item.get("chain_member") or {}
    if not isinstance(cm, dict) or not cm:
        return False
    member = cm.get("member") or {}
    overall = cm.get("overall") or {}
    w.ensure(34)
    w.text(
        "Rúmfræðileg sönnun R-J7 (hlutmál í víddarkeðju)",
        size=9.2,
        bold=True,
        color=ACCENT,
        gap=2,
    )
    member_value = member.get("printed_text") or _mm_display(
        member.get("printed_mm")
    )
    overall_value = overall.get("printed_text") or _mm_display(
        overall.get("printed_mm")
    )
    w.key_values(
        [
            ("Prentað hlutmál", f"{member_value} mm"),
            ("Teiknuð lengd hlutmáls", f"{_mm_display(member.get('geometric_mm'))} mm"),
            ("Prentað heildarmál", f"{overall_value} mm"),
            (
                "Samtala teiknaðra hlutmála",
                f"{_mm_display(overall.get('geometric_sum_mm'))} mm",
            ),
        ]
    )
    w.text(
        "Gildin koma úr skráðum greiningargögnum. Ábendingin segir ekki til um "
        "hvort hlutmálið eða teiknuð lengd er rétt og er ekki staðfest "
        "hönnunarvilla.",
        size=8.4,
        color=MUTED,
        gap=4,
    )
    return True


def _cross_view_evidence_block(w: _Writer, item: dict) -> bool:
    """Render the exact two-view evidence without truncating headings/values.

    The block uses wrapped paragraphs rather than a fixed-width table so a long
    printed view heading cannot be clipped, and it never invents a value: both
    readings and both chain keys come from the persisted comparison.
    """

    cv = item.get("cross_view") or {}
    if not isinstance(cv, dict) or not cv:
        return False
    source = cv.get("source") or {}
    target = cv.get("target") or {}
    property_name = str(cv.get("property_name") or "")
    property_label = _CROSS_VIEW_PROPERTY_IS.get(property_name) or property_name or "—"
    element = str(cv.get("element_identifier") or "—")
    drawing = str(cv.get("drawing_identifier") or "—")
    page = _page_label(cv.get("page_index"))
    source_heading = str(
        source.get("view_heading") or source.get("view_key") or "sjónarhorn 1"
    )
    target_heading = str(
        target.get("view_heading") or target.get("view_key") or "sjónarhorn 2"
    )
    w.ensure(40)
    w.text(
        "Samanburður milli sjónarhorna á sömu teikningu (gerðarstig)",
        size=9.2, bold=True, color=ACCENT, gap=2,
    )
    w.text(
        f"Viðfang: {element} · eiginleiki: {property_label} · "
        f"stefna: {cv.get('direction') or '—'}",
        size=8.6, gap=2,
    )
    w.text(
        f"Teikning: {drawing} · blaðsíða {page}"
        + (f" · skrá {cv.get('rel_path')}" if cv.get("rel_path") else ""),
        size=8.6, gap=2,
    )
    for label, heading, side in (
        ("Sjónarhorn 1", source_heading, source),
        ("Sjónarhorn 2", target_heading, target),
    ):
        coordinates = ""
        if side.get("pdf_x") is not None and side.get("pdf_y") is not None:
            coordinates = (
                f" · staðsetning {float(side['pdf_x']):.1f}, "
                f"{float(side['pdf_y']):.1f} pt"
            )
        chain = side.get("chain_key")
        w.text(
            f"{label} „{heading}“: {_reading_text(side)}{coordinates}"
            + (f" · keðja {str(chain)[:12]}" if chain else ""),
            size=8.6, gap=2,
        )
    consistency = (
        "Samræmi sjónarhorna og keðja var staðfest í vistuðum samanburði."
        if cv.get("attribution_consistent")
        else "VIÐVÖRUN: uppruni sjónarhorna/keðja í þessari niðurstöðu er ekki "
        "staðfestur; berið gildin saman við teikninguna."
    )
    w.text(
        consistency + " Þetta er aðeins vísbending á gerðarstigi sem krefst "
        "mannlegrar yfirferðar; það staðfestir ekki hönnunarvillu.",
        size=8.4, color=MUTED, gap=4,
    )
    return True


def _revision_pair_evidence_block(w: _Writer, item: dict) -> bool:
    """Render the two explicit revisions and their exact readings.

    The block never asserts which revision is newer and never turns a changed
    value into a confirmed defect. Both revision identities, values, units,
    drawing identity, page, coordinates and chain keys come from the persisted
    comparison/finding projection.
    """

    pair = item.get("revision_pair") or {}
    if not isinstance(pair, dict) or not pair:
        return False
    source = pair.get("source") or {}
    target = pair.get("target") or {}
    property_name = str(pair.get("property_name") or "")
    property_label = _CROSS_VIEW_PROPERTY_IS.get(property_name) or property_name or "—"
    element = str(pair.get("element_identifier") or "—")
    base = str(pair.get("base_identifier") or "—")
    w.ensure(44)
    w.text(
        "Breyting milli teikningaútgáfa (gerðarstig)",
        size=9.2, bold=True, color=ACCENT, gap=2,
    )
    w.text(
        f"Viðfang: {element} · eiginleiki: {property_label} · "
        f"stefna: {pair.get('direction') or '—'}",
        size=8.6, gap=2,
    )
    w.text(f"Grunnteikning: {base}", size=8.6, gap=2)
    identity = pair.get("identity_evidence")
    if isinstance(identity, dict) and identity:
        identity_source = identity.get("source")
        identity_target = identity.get("target")
        if not isinstance(identity_source, dict):
            identity_source = {}
        if not isinstance(identity_target, dict):
            identity_target = {}
        left_printed = identity_source.get("printed_titleblock_identifier") or "—"
        right_printed = identity_target.get("printed_titleblock_identifier") or "—"
        ambiguity_checked = bool(identity.get("ambiguity_evaluated"))
        competing = bool(identity.get("competing_titleblock_identifiers"))
        identity_note = (
            "engin tvíræðni í vistuðum auðkennisgögnum"
            if ambiguity_checked and not competing
            else "tvíræðni eða ófullnægjandi auðkennisgögn"
        )
        w.text(
            "Prentað auðkenni í titilblokk: "
            f"útgáfa 1 {left_printed} · útgáfa 2 {right_printed} · "
            f"samþykki {identity_source.get('agreement') or '—'}/"
            f"{identity_target.get('agreement') or '—'} · {identity_note}.",
            size=8.6, gap=2,
        )
    for label, side in (("Útgáfa 1", source), ("Útgáfa 2", target)):
        coordinates = ""
        if side.get("pdf_x") is not None and side.get("pdf_y") is not None:
            coordinates = (
                f" · staðsetning {float(side['pdf_x']):.1f}, "
                f"{float(side['pdf_y']):.1f} pt"
            )
        chain = side.get("chain_key")
        w.text(
            f"{label} {side.get('revision') or '—'}: {_reading_text(side)}"
            f" · blaðsíða {_page_label(side.get('page_index'))}"
            + (f" · skrá {side.get('rel_path')}" if side.get("rel_path") else "")
            + coordinates
            + (f" · keðja {str(chain)[:12]}" if chain else ""),
            size=8.6, gap=2,
        )
    delta_value = pair.get("delta")
    if isinstance(delta_value, (int, float)):
        unit = str(source.get("unit") or target.get("unit") or "mm")
        w.text(
            f"Mismunur að stærð: {abs(float(delta_value)):g} {unit} "
            "(formerki er ekki túlkað sem tímaröð).",
            size=8.6, gap=2,
        )
    order_note = (
        "Röð útgáfa er ekki staðfest af heimildum; hvorki er fullyrt að önnur "
        "útgáfan sé nýrri né að breytingin sé leiðrétting."
        if not pair.get("revision_order_known")
        else "Röð útgáfa er studd af skráðum heimildum."
    )
    attribution = (
        "Staðsetning gilda og útgáfuauðkenna var staðfest í vistuðum samanburði."
        if pair.get("attribution_consistent")
        else "VIÐVÖRUN: uppruni útgáfu, gildis eða keðju í þessari niðurstöðu er "
        "ekki staðfestur; berið gildin beint saman við teikningarnar."
    )
    w.text(
        order_note + " " + attribution + " Þetta er breyting milli útgáfa, ekki "
        "staðfest hönnunarvilla, og krefst mannlegrar verkfræðilegrar yfirferðar.",
        size=8.4, color=MUTED, gap=4,
    )
    return True


def _finding_block(w: _Writer, item: dict, data: dict, options: ReportOptions,
                   renderer: _EvidenceRenderer | None, fonts: Fonts) -> None:
    w.ensure(64)
    sev = SEVERITY_IS.get(item.get("severity"), "Óþekkt alvarleiki")
    conf = CONFIDENCE_IS.get(item.get("confidence"), "Óþekkt gæðastig")
    status = REVIEW_STATUS_IS.get(item.get("review_status"), "Óþekkt yfirferðarstaða")
    origin = item.get("origin")
    is_native_comparison = origin in {
        "native_dimension_comparison",
        "v1_ocr_assisted_comparison",
        "v2_deterministic_comparison",
    }
    kind_is = (
        "Vélræn samanburður - V1 skilgreind gerð (OCR-studningur)"
        if origin == "v1_ocr_assisted_comparison"
        else "Vélræn samanburður - V1 skilgreind gerð"
        if origin == "native_dimension_comparison"
        else "Vélræn samanburður - V2 skilgreind gerð"
        if origin == "v2_deterministic_comparison"
        else "Vélræn niðurstaða - Phase 3"
        if item["kind"] == "phase3_finding"
        else "Sjónræn niðurstaða - Phase 4"
    )
    # The finding's classification comes from a deterministic rule for a Phase 3
    # finding and from the vision model for a Phase 4 finding. Name the actual
    # provenance so a deterministic finding is never called an AI proposal.
    origin_is = (
        "vélræn"
        if item["kind"] == "phase3_finding" or is_native_comparison
        else "gervigreind"
    )
    header = f"#{item['finding_id']} · {kind_is} · {item.get('rule_id') or '—'}"
    w.ensure(30)
    w.page.draw_rect(w.fitz.Rect(MARGIN_L, w.y, PAGE_W - MARGIN_R, w.y + 20),
                     color=None, fill=(0.94, 0.96, 0.99))
    fonts.insert(w.page, (MARGIN_L + 6, w.y + 13.5), header,
                 fontname=fonts.bold_name, fontsize=9.6, color=ACCENT)
    w.y += 26

    w.key_values([
        (f"Flokkur - {origin_is}", CATEGORY_IS.get(item.get("category"), "Annar flokkur")),
        (f"Alvarleiki - {origin_is}", sev),
        (f"Gæði sönnunargagna - {origin_is}", conf),
        ("Yfirferðarstaða - mannleg", status),
    ])
    w.text(item.get("title_is") or "—", size=11, bold=True, gap=2)
    if item.get("summary_is"):
        w.text(item["summary_is"], size=9.2, gap=3)
    if item.get("detail_is"):
        w.text(presentation_is.localize_finding_detail(item["detail_is"]), size=9.0, color=(0.2, 0.22, 0.26), gap=3)
    _cross_view_evidence_block(w, item)
    _chain_member_evidence_block(w, item)
    _revision_pair_evidence_block(w, item)
    if item.get("duplicate_claims"):
        w.text(
            "Sama vélræna niðurstaða barst einnig frá V2 á sömu síðum og með "
            "sömu gildum. Hún er varðveitt í gagnasögunni en er ekki talin sem "
            "sjálfstæð villa eða tvöföld niðurstaða.",
            size=8.4, color=MUTED, gap=3,
        )
    if item.get("uncertainty_is"):
        w.text("Óvissa: " + item["uncertainty_is"], size=8.6, color=MUTED, gap=4)

    # Human review
    if item.get("reviewed_by") or item.get("reviewed_at") or item.get("review_note"):
        w.text("Mannleg yfirferð", size=9.2, bold=True, color=ACCENT, gap=2)
        w.key_values([
            ("Yfirferðarmaður", item.get("reviewed_by") or "—"),
            ("Tími síðustu yfirferðar", _format_date(item.get("reviewed_at") or "")),
        ])
        w.text("Skýring: " + (item.get("review_note") or "—"), size=8.8, gap=4)

    # Evidence references (text)
    _evidence_text(w, item)

    # Evidence excerpts (images)
    if options.include_evidence and renderer is not None:
        _evidence_images(w, item, renderer)

    # Review history
    if options.include_history:
        key = f"{item['kind']}:{item['finding_id']}"
        events = (data.get("history_by_key") or {}).get(key) or []
        w.text("Söguskrá yfirferðar", size=9.2, bold=True, color=ACCENT, gap=2)
        if not data["review_history"].get("audit_events_available"):
            w.text("Söguskrá er ekki tiltæk í þessum (eldri) gagnagrunni.", size=8.4, color=MUTED)
        elif not events:
            w.text("Engir atburðir skráðir.", size=8.4, color=MUTED)
        else:
            rows = [[
                _format_date(e.get("reviewed_at") or ""),
                REVIEW_STATUS_IS.get(e.get("new_status"), "Óþekkt yfirferðarstaða"),
                e.get("reviewed_by") or "—",
                e.get("note") or "",
            ] for e in events]
            w.table(["Tími", "Ný staða", "Aðili", "Skýring"], rows, [0.22, 0.16, 0.20, 0.42], size=7.6)
    w.y += 8


_EVIDENCE_KIND_IS = {
    "marker": "merki",
    "reference": "tilvísun",
    "target_reference": "tilvísun (samhengi)",
    "comparison_anchor": "samanburður",
    "comparison_region": "samanburður",
    "visual_observation": "sjónræn athugun",
    "evidence": "staðsetning",
    "chain_member_text": "hlutmál í víddarkeðju",
    "chain_overall_text": "heildarmál víddarkeðju",
    "chain_member_sibling": "annað hlutmál í keðjunni",
    "chain_member_extent": "teiknuð lengd hlutmáls",
}


def _page_label(value) -> str:
    try:
        return str(int(value) + 1)
    except (TypeError, ValueError):
        return "—"


def _evidence_text(w: _Writer, item: dict) -> None:
    ev = item.get("evidence") or {}
    sides = []
    for key in ("source_locations", "target_locations"):
        for side in ev.get(key) or []:
            if key == "target_locations" and not side.get("observed_evidence", True):
                role = "Tilvísun"
            elif key == "target_locations":
                role = "Viðmið"
            else:
                role = "Heimild"
            sides.append((role, side))
    if not sides:
        return
    w.text("Sönnunargögn (staðsetningar og tilvísanir)", size=9.2, bold=True,
           color=ACCENT, gap=2)
    rows = []
    for role, side in sides:
        loc = side.get("location") or {}
        pdf = side.get("pdf") or {}
        resolution = side.get("reference_resolution") or {}
        observed = bool(side.get("observed_evidence", True))
        if observed:
            role_key = str(side.get("evidence_role") or "evidence")
            kind = _EVIDENCE_KIND_IS.get(role_key, role_key)
            location_state = EVIDENCE_STATUS_IS.get(
                loc.get("status"), loc.get("status") or "—"
            )
        else:
            kind = "tilvísun (aðeins samhengi)"
            location_state = (
                resolution.get("label_is")
                or EVIDENCE_STATUS_IS.get(loc.get("status"), loc.get("status") or "—")
            )
            if not resolution.get("pdf_available"):
                location_state = f"{location_state} · ekkert PDF"
        rows.append([
            role,
            kind,
            side.get("drawing_identifier") or "—",
            _basename(pdf.get("rel_path") or "") or "—",
            _page_label(side.get("page_index")),
            location_state,
            (loc.get("source_text") or "")[:70] or "—",
        ])
    w.table(["Hlutverk", "Tegund", "Teikning", "Skrá", "Síða", "Staða", "Texti"],
            rows, [0.09, 0.13, 0.19, 0.13, 0.05, 0.17, 0.24], size=7.2)
    if any(not bool(s.get("observed_evidence", True)) for _r, s in sides):
        w.text(
            "Athugið: „Tilvísun“ er auðkenning markteikningar sem vísað er til. "
            "Hún er ekki staðfest sönnunargagn á markteikningunni; PDF-ið er opnað "
            "sem samhengi og engar hnit eru fundnar upp. Ef PDF vantar er það "
            "sérstaklega tekið fram.",
            size=7.8, color=MUTED, gap=3,
        )


def _evidence_images(w: _Writer, item: dict, renderer: _EvidenceRenderer) -> None:
    ev = item.get("evidence") or {}
    for role, key, label in (("source", "source_locations", "Heimild"),
                             ("target", "target_locations", "Viðmið")):
        for side in ev.get(key) or []:
            if not side.get("observed_evidence", True):
                continue
            info = renderer.render_side(side)
            if not info:
                continue
            rendered = info["rendered"]
            pdf = side.get("pdf") or {}
            drawing = side.get("drawing_identifier") or _basename(pdf.get("rel_path") or "")
            status_is = EVIDENCE_STATUS_IS.get(info["status"], info["status"])
            caption = (f"{label}: {drawing} · blaðsíða {_page_label(side.get('page_index'))} · "
                       f"{status_is} · skrá {_basename(pdf.get('rel_path') or '')}")
            rect = w.image(rendered.image_bytes, rendered.img_width, rendered.img_height,
                           caption, max_h=300.0)
            _draw_anchor(w, rendered, rect, info)


def _draw_anchor(w: _Writer, rendered, placed, info: dict) -> None:
    """Mark the recorded anchor on the placed excerpt (never invented geometry)."""
    ix0, iy0, ix1, iy1 = placed
    if ix1 <= ix0 or iy1 <= iy0:
        return
    pw = ix1 - ix0
    ph = iy1 - iy0

    def map_pt(x: float, y: float) -> tuple[float, float]:
        px, py = rendered.pdf_to_pixel(x, y)
        return (ix0 + px / rendered.img_width * pw, iy0 + py / rendered.img_height * ph)

    fitz = w.fitz
    if info.get("rect"):
        r = info["rect"]
        a = map_pt(r["x0"], r["y0"])
        b = map_pt(r["x1"], r["y1"])
        box = fitz.Rect(min(a[0], b[0]) - 2, min(a[1], b[1]) - 2,
                        max(a[0], b[0]) + 2, max(a[1], b[1]) + 2)
        box = box & fitz.Rect(ix0, iy0, ix1, iy1)
        w.page.draw_rect(box, color=(0.85, 0.1, 0.1), width=1.0)
    else:
        ax, ay = info["anchor"]
        c = map_pt(ax, ay)
        w.page.draw_circle(c, radius=7, color=(0.85, 0.1, 0.1), width=1.0)
        w.page.draw_line((c[0] - 10, c[1]), (c[0] + 10, c[1]), color=(0.85, 0.1, 0.1), width=0.8)
        w.page.draw_line((c[0], c[1] - 10), (c[0], c[1] + 10), color=(0.85, 0.1, 0.1), width=0.8)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def build_review_report_pdf(
    db: Database, run_id: str, *, options: ReportOptions, output_path: str | Path,
    fonts: Fonts | None = None,
) -> ReportResult:
    """Build the A4 PDF report and write it to ``output_path`` atomically.

    The database is only read. The original PDFs are only read. On any failure
    the partially written temporary file is removed and the target path is left
    untouched.
    """
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    data = collect_report_data(db, run_id, options)
    fonts = fonts or Fonts()
    renderer = _EvidenceRenderer(db, run_id, options) if options.include_evidence else None
    warnings: list[str] = []

    tmp = output.with_name(f"~{output.name}.{os.getpid()}.pdf")
    page_count = 0
    try:
        doc = render_report(data, options, fonts, renderer)
        doc.save(str(tmp), garbage=4, deflate=True)
        page_count = doc.page_count
        doc.close()
        os.replace(tmp, output)
    except Exception:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:  # pragma: no cover - defensive
            pass
        raise
    finally:
        if renderer is not None:
            renderer.close()

    freshness = data.get("source_freshness") or {}
    if freshness.get("stale"):
        warnings.append(
            "Upprunateikningar hafa breyst eða horfið; niðurstöður eru sögulegar "
            "og ekki staðfestar fyrir núverandi skrár."
        )
    elif freshness.get("verification_limited"):
        warnings.append(
            "Ekki tókst að sannreyna upprunateikningar (t.d. upprunamappa er ekki "
            "aðgengileg). Núverandi vélræn staðfesting er felld niður; þetta er "
            "ekki fullyrðing um að skrárnar hafi breyst."
        )
    raw = output.read_bytes()
    result = ReportResult(
        output_path=str(output),
        page_count=page_count,
        included_findings=len(data["included"]),
        excluded_findings=max(0, int((data["counts"] or {}).get("total", 0)) - len(data["included"])),
        evidence_images=(renderer.images_emitted if renderer is not None else 0),
        evidence_unavailable=(renderer.unavailable if renderer is not None else 0),
        sha256=hashlib.sha256(raw).hexdigest(),
        size_bytes=len(raw),
        generated_at=data["generated_at"],
        buckets={key: len(data["groups"][key]) for key in GROUP_ORDER},
        warnings=warnings,
        template=normalize_template(options.template),
        report_kind=normalize_report_kind(options.report_kind),
    )
    return result


__all__ = [
    "REPORT_TYPE",
    "REPORT_VERSION",
    "REPORT_KIND_MANAGEMENT",
    "REPORT_KIND_DETAILED",
    "REPORT_KINDS",
    "REPORT_KIND_TITLES_IS",
    "normalize_report_kind",
    "TEMPLATE_DEFAULT",
    "TEMPLATE_VERKIS",
    "REPORT_TEMPLATES",
    "normalize_template",
    "ReportOptions",
    "ReportResult",
    "Fonts",
    "collect_report_data",
    "build_review_report_pdf",
]
